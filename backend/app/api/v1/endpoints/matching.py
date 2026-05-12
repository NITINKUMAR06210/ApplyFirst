from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session
from app.dependencies import get_current_user
from app.models.job_match_record import JobMatchRecord
from app.models.job_posting import JobPosting
from app.models.matching_feedback import MatchingFeedback
from app.models.user import User
from app.models.user_profile import UserProfile
from app.schemas.matching import (
    MatchManyRequest,
    MatchRecordOut,
    MatchingBreakdown,
    MatchingFeedbackIn,
    MatchingFeedbackOut,
    MatchingRequest,
    MatchingResponse,
)
from app.services.llm_runtime import load_llm_runtime_from_db
from app.services.matching import compute_match, optional_llm_match_note

router = APIRouter()


@router.post("/score", response_model=MatchingResponse)
async def score_job_match(
    body: MatchingRequest,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    q = await session.execute(select(UserProfile).where(UserProfile.user_id == user.id))
    profile = q.scalar_one_or_none()
    if profile is None or not profile.structured_data:
        raise HTTPException(status_code=400, detail="Upload and parse a resume profile first.")

    result = compute_match(profile.structured_data, body.job_title, body.job_description)
    llm_note: str | None = None
    llm_note_error: str | None = None
    if body.use_llm:
        runtime, load_err = await load_llm_runtime_from_db(session, user.id)
        if load_err:
            llm_note_error = load_err
        elif runtime:
            llm_note, call_err = await optional_llm_match_note(
                runtime,
                profile.structured_data,
                body.job_title,
                body.job_description,
                result.explanation,
            )
            if call_err:
                llm_note_error = call_err
        else:
            llm_note_error = "LLM is not configured. Save your API key under LLM settings."

    return MatchingResponse(
        overall_score=result.overall,
        breakdown=MatchingBreakdown(
            semantic_similarity=result.semantic,
            keyword_overlap=result.keyword,
            experience_alignment=result.exp_align,
            profile_completeness=result.completeness,
        ),
        matched_keywords=result.matched_keywords,
        missing_keywords=result.missing_keywords,
        explanation=result.explanation,
        strengths=result.strengths,
        risks=result.risks,
        improvement_suggestions=result.improvement_suggestions,
        llm_note=llm_note,
        llm_note_error=llm_note_error,
    )


@router.post("/jobs/{job_id}/score", response_model=MatchingResponse)
async def score_saved_job(
    job_id: str,
    use_llm: bool = False,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    try:
        jid = uuid.UUID(job_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid job id") from None

    q = await session.execute(select(JobPosting).where(JobPosting.id == jid, JobPosting.user_id == user.id))
    job = q.scalar_one_or_none()
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")

    profile = (await session.execute(select(UserProfile).where(UserProfile.user_id == user.id))).scalar_one_or_none()
    if profile is None or not profile.structured_data:
        raise HTTPException(status_code=400, detail="Upload and parse a resume profile first.")

    result = compute_match(profile.structured_data, job.title, job.description)
    llm_note: str | None = None
    llm_note_error: str | None = None
    if use_llm:
        runtime, load_err = await load_llm_runtime_from_db(session, user.id)
        if load_err:
            llm_note_error = load_err
        elif runtime:
            llm_note, call_err = await optional_llm_match_note(
                runtime, profile.structured_data, job.title, job.description, result.explanation
            )
            if call_err:
                llm_note_error = call_err
        else:
            llm_note_error = "LLM is not configured. Save your API key under LLM settings."

    rec = JobMatchRecord(
        user_id=user.id,
        job_posting_id=job.id,
        overall_score=result.overall,
        breakdown={
            "semantic_similarity": result.semantic,
            "keyword_overlap": result.keyword,
            "experience_alignment": result.exp_align,
            "profile_completeness": result.completeness,
        },
        matched_keywords=result.matched_keywords,
        missing_keywords=result.missing_keywords,
        explanation=result.explanation,
        llm_note=llm_note,
    )
    session.add(rec)
    await session.commit()
    await session.refresh(rec)

    return MatchingResponse(
        overall_score=result.overall,
        breakdown=MatchingBreakdown(**rec.breakdown),
        matched_keywords=result.matched_keywords,
        missing_keywords=result.missing_keywords,
        explanation=result.explanation,
        strengths=result.strengths,
        risks=result.risks,
        improvement_suggestions=result.improvement_suggestions,
        llm_note=llm_note,
        llm_note_error=llm_note_error,
    )


@router.post("/compare-multiple", response_model=list[MatchingResponse])
async def compare_multiple_jobs(
    body: MatchManyRequest,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    profile = (await session.execute(select(UserProfile).where(UserProfile.user_id == user.id))).scalar_one_or_none()
    if profile is None or not profile.structured_data:
        raise HTTPException(status_code=400, detail="Upload and parse a resume profile first.")

    ids: list[uuid.UUID] = []
    for x in body.job_ids:
        try:
            ids.append(uuid.UUID(x))
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid job id: {x}") from None

    q = await session.execute(select(JobPosting).where(JobPosting.user_id == user.id, JobPosting.id.in_(ids)))
    jobs = q.scalars().all()
    by_id = {j.id: j for j in jobs}
    out: list[MatchingResponse] = []
    runtime, load_err = (None, None)
    if body.use_llm:
        runtime, load_err = await load_llm_runtime_from_db(session, user.id)

    for jid in ids:
        job = by_id.get(jid)
        if not job:
            continue
        result = compute_match(profile.structured_data, job.title, job.description)
        llm_note: str | None = None
        llm_note_error: str | None = None
        if body.use_llm:
            if load_err:
                llm_note_error = load_err
            elif runtime:
                llm_note, call_err = await optional_llm_match_note(
                    runtime, profile.structured_data, job.title, job.description, result.explanation
                )
                if call_err:
                    llm_note_error = call_err
            else:
                llm_note_error = "LLM is not configured. Save your API key under LLM settings."
        out.append(
            MatchingResponse(
                overall_score=result.overall,
                breakdown=MatchingBreakdown(
                    semantic_similarity=result.semantic,
                    keyword_overlap=result.keyword,
                    experience_alignment=result.exp_align,
                    profile_completeness=result.completeness,
                ),
                matched_keywords=result.matched_keywords,
                missing_keywords=result.missing_keywords,
                explanation=result.explanation,
                strengths=result.strengths,
                risks=result.risks,
                improvement_suggestions=result.improvement_suggestions,
                llm_note=llm_note,
                llm_note_error=llm_note_error,
            )
        )
    out.sort(key=lambda x: x.overall_score, reverse=True)
    return out


@router.get("/records", response_model=list[MatchRecordOut])
async def list_match_records(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    q = await session.execute(
        select(JobMatchRecord).where(JobMatchRecord.user_id == user.id).order_by(JobMatchRecord.created_at.desc()).limit(100)
    )
    return [
        MatchRecordOut(
            id=str(r.id),
            job_posting_id=str(r.job_posting_id),
            overall_score=r.overall_score,
            explanation=r.explanation,
            created_at=r.created_at.isoformat(),
        )
        for r in q.scalars().all()
    ]


@router.post("/feedback", response_model=MatchingFeedbackOut)
async def submit_matching_feedback(
    body: MatchingFeedbackIn,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    job_id = None
    if body.job_posting_id:
        try:
            job_id = uuid.UUID(body.job_posting_id)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid job id") from None

        q = await session.execute(select(JobPosting).where(JobPosting.id == job_id, JobPosting.user_id == user.id))
        if q.scalar_one_or_none() is None:
            raise HTTPException(status_code=404, detail="Job not found")

    row = MatchingFeedback(
        user_id=user.id,
        job_posting_id=job_id,
        verdict=body.verdict,
        overall_score=body.overall_score,
        job_title=(body.job_title or "").strip()[:300] or None,
        notes=body.notes,
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return MatchingFeedbackOut(
        id=str(row.id),
        verdict=row.verdict,
        overall_score=row.overall_score,
        job_posting_id=str(row.job_posting_id) if row.job_posting_id else None,
        job_title=row.job_title,
        notes=row.notes,
        created_at=row.created_at.isoformat(),
    )
