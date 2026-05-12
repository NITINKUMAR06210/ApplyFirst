from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session
from app.dependencies import get_current_user
from app.models.user import User
from app.models.user_profile import UserProfile
from app.schemas.ai import (
    CoverLetterRequest,
    ProfileRefineRequest,
    ResumeRewriteRequest,
    TailoringAnalyzeOut,
    TailoringAnalyzeRequest,
    TailoringKeywordHit,
    TextOut,
)
from app.services.ats_tailoring import analyze_tailored_resume
from app.services.llm_resume_parse import LLMRuntime
from app.services.llm_runtime import load_llm_runtime_from_db
from app.services.matching import _openai_like_note

router = APIRouter()


async def _runtime(session: AsyncSession, user_id) -> LLMRuntime:
    runtime, err = await load_llm_runtime_from_db(session, user_id)
    if err:
        raise HTTPException(status_code=400, detail=err) from None
    if runtime is None:
        raise HTTPException(status_code=400, detail="Configure LLM settings first.")
    return runtime


@router.post("/profile-refine", response_model=TextOut)
async def profile_refine(
    body: ProfileRefineRequest,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    profile = (await session.execute(select(UserProfile).where(UserProfile.user_id == user.id))).scalar_one_or_none()
    if profile is None or not profile.structured_data:
        raise HTTPException(status_code=400, detail="Profile not available. Upload resume first.")
    runtime = await _runtime(session, user.id)
    prompt = (
        "Refine this profile summary to be concise, truthful, ATS-friendly. Keep facts unchanged.\n"
        f"Target role: {body.target_role or ''}\n"
        f"Profile JSON: {profile.structured_data}"
    )
    return TextOut(text=await _openai_like_note(runtime, prompt))


@router.post("/resume-rewrite", response_model=TextOut)
async def resume_rewrite(
    body: ResumeRewriteRequest,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    profile = (await session.execute(select(UserProfile).where(UserProfile.user_id == user.id))).scalar_one_or_none()
    if profile is None or not profile.structured_data:
        raise HTTPException(status_code=400, detail="Profile not available. Upload resume first.")
    runtime = await _runtime(session, user.id)
    prompt = (
        "Rewrite this resume profile to align with the job description while staying truthful. "
        "Use ATS-friendly sections and bullets. Output plain text only.\n"
        f"Profile JSON: {profile.structured_data}\nJob Description:\n{body.job_description}"
    )
    return TextOut(text=await _openai_like_note(runtime, prompt))


@router.post("/tailoring-analyze", response_model=TailoringAnalyzeOut)
async def tailoring_analyze(
    body: TailoringAnalyzeRequest,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    _ = (session, user)
    result = analyze_tailored_resume(body.job_description, body.tailored_text)
    return TailoringAnalyzeOut(
        ats_score=result.ats_score,
        matched_keywords=[
            TailoringKeywordHit(keyword=h.keyword, job_count=h.job_count, draft_count=h.draft_count)
            for h in result.matched_keywords
        ],
        missing_keywords=result.missing_keywords,
        recommendations=result.recommendations,
    )


@router.post("/cover-letter", response_model=TextOut)
async def cover_letter(
    body: CoverLetterRequest,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    profile = (await session.execute(select(UserProfile).where(UserProfile.user_id == user.id))).scalar_one_or_none()
    if profile is None or not profile.structured_data:
        raise HTTPException(status_code=400, detail="Profile not available. Upload resume first.")
    runtime = await _runtime(session, user.id)
    prompt = (
        "Write a short, professional cover letter (200-300 words), truthful to the profile.\n"
        f"Job Title: {body.job_title}\nCompany: {body.company or ''}\n"
        f"Job Description:\n{body.job_description}\nProfile:\n{profile.structured_data}"
    )
    return TextOut(text=await _openai_like_note(runtime, prompt))
