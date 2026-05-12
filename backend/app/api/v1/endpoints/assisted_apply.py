"""Assisted apply dry-run + queued execution (Stage F)."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db.session import get_session
from app.dependencies import get_current_user
from app.models.assisted_apply_run import AssistedApplyRun
from app.models.job_match_record import JobMatchRecord
from app.models.job_posting import JobPosting
from app.models.user import User
from app.models.user_profile import UserProfile
from app.schemas.assisted_apply import AssistedRunListOut, AssistedRunOut, ConfirmIn, DryRunOut
from app.services.assisted_apply_engine import build_dry_run_plan
from app.workers.arq_pool import get_arq_pool

router = APIRouter()


def _parse_allowlist(raw: str) -> list[str]:
    return [x.strip().lower() for x in raw.split(",") if x.strip()]


def _domain_allowed(domain: str | None) -> bool:
    if not domain:
        return False
    allow = _parse_allowlist(settings.assisted_apply_domain_allowlist)
    if not allow:
        return True
    dom = domain.lower()
    return any(dom == s or dom.endswith("." + s) for s in allow)


async def _owned_job(session: AsyncSession, user_id: uuid.UUID, job_id: str) -> JobPosting:
    try:
        jid = uuid.UUID(job_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid job id") from None
    q = await session.execute(select(JobPosting).where(JobPosting.id == jid, JobPosting.user_id == user_id))
    job = q.scalar_one_or_none()
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


def _run_out(r: AssistedApplyRun) -> AssistedRunOut:
    return AssistedRunOut(
        id=str(r.id),
        status=r.status,
        target_domain=r.target_domain,
        plan_json=r.plan_json,
        consent_at=r.consent_at.isoformat() if r.consent_at else None,
        confirmed_at=r.confirmed_at.isoformat() if r.confirmed_at else None,
        finished_at=r.finished_at.isoformat() if r.finished_at else None,
        error=r.error,
        created_at=r.created_at.isoformat(),
    )


@router.post("/{job_id}/assisted-apply/dry-run", response_model=DryRunOut)
async def assisted_dry_run(
    job_id: str,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    if not settings.feature_assisted_apply_execution:
        raise HTTPException(status_code=404, detail="Assisted apply disabled")
    job = await _owned_job(session, user.id, job_id)
    if not job.assisted_apply_opt_in:
        raise HTTPException(status_code=400, detail="Enable assisted_apply_opt_in on this job first")
    profile = (await session.execute(select(UserProfile).where(UserProfile.user_id == user.id))).scalar_one_or_none()
    plan = build_dry_run_plan(job, profile)
    run = AssistedApplyRun(
        user_id=user.id,
        job_posting_id=job.id,
        status="dry_run",
        target_domain=plan.get("target_domain"),
        plan_json=plan,
        consent_at=datetime.now(timezone.utc),
    )
    session.add(run)
    await session.commit()
    await session.refresh(run)
    return DryRunOut(plan=plan, run_id=str(run.id))


@router.post("/{job_id}/assisted-apply/confirm", response_model=AssistedRunOut)
async def assisted_confirm(
    job_id: str,
    body: ConfirmIn,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    if not settings.feature_assisted_apply_execution:
        raise HTTPException(status_code=404, detail="Assisted apply disabled")
    if not body.consent_acknowledged:
        raise HTTPException(status_code=400, detail="consent_acknowledged required")
    job = await _owned_job(session, user.id, job_id)
    if not job.assisted_apply_opt_in:
        raise HTTPException(status_code=400, detail="Enable assisted_apply_opt_in on this job first")

    profile = (await session.execute(select(UserProfile).where(UserProfile.user_id == user.id))).scalar_one_or_none()
    plan = build_dry_run_plan(job, profile)

    if not _domain_allowed(plan.get("target_domain")):
        raise HTTPException(
            status_code=400,
            detail="Target domain is not in assisted apply allowlist policy.",
        )

    weekly_since = datetime.now(timezone.utc) - timedelta(days=7)
    weekly_runs = (
        await session.execute(
            select(func.count())
            .select_from(AssistedApplyRun)
            .where(
                AssistedApplyRun.user_id == user.id,
                AssistedApplyRun.confirmed_at.isnot(None),
                AssistedApplyRun.confirmed_at >= weekly_since,
            )
        )
    ).scalar_one()
    if int(weekly_runs or 0) >= int(settings.assisted_apply_weekly_limit):
        raise HTTPException(
            status_code=400,
            detail=f"Weekly assisted apply limit reached ({settings.assisted_apply_weekly_limit}).",
        )

    latest_score = (
        await session.execute(
            select(JobMatchRecord.overall_score)
            .where(JobMatchRecord.user_id == user.id, JobMatchRecord.job_posting_id == job.id)
            .order_by(JobMatchRecord.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if latest_score is None or float(latest_score) < float(settings.assisted_apply_min_job_score):
        raise HTTPException(
            status_code=400,
            detail=(
                f"Job score below assisted apply threshold ({settings.assisted_apply_min_job_score:.2f}). "
                "Run matching and improve profile alignment first."
            ),
        )

    dup = await session.execute(
        select(AssistedApplyRun).where(
            AssistedApplyRun.user_id == user.id,
            AssistedApplyRun.job_posting_id == job.id,
            AssistedApplyRun.idempotency_key == body.idempotency_key,
        )
    )
    existing = dup.scalar_one_or_none()
    if existing:
        return _run_out(existing)

    run = AssistedApplyRun(
        user_id=user.id,
        job_posting_id=job.id,
        status="queued",
        target_domain=plan.get("target_domain"),
        plan_json=plan,
        consent_at=datetime.now(timezone.utc),
        confirmed_at=datetime.now(timezone.utc),
        idempotency_key=body.idempotency_key,
    )
    session.add(run)
    await session.commit()
    await session.refresh(run)

    pool = await get_arq_pool()
    await pool.enqueue_job("run_assisted_apply", str(run.id))

    return _run_out(run)


@router.get("/{job_id}/assisted-apply/runs", response_model=AssistedRunListOut)
async def assisted_list_runs(
    job_id: str,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    job = await _owned_job(session, user.id, job_id)
    q = await session.execute(
        select(AssistedApplyRun)
        .where(AssistedApplyRun.job_posting_id == job.id, AssistedApplyRun.user_id == user.id)
        .order_by(desc(AssistedApplyRun.created_at))
    )
    return AssistedRunListOut(items=[_run_out(r) for r in q.scalars().all()])


@router.get("/{job_id}/assisted-apply/policy")
async def assisted_policy(
    job_id: str,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    job = await _owned_job(session, user.id, job_id)
    profile = (await session.execute(select(UserProfile).where(UserProfile.user_id == user.id))).scalar_one_or_none()
    plan = build_dry_run_plan(job, profile)

    weekly_since = datetime.now(timezone.utc) - timedelta(days=7)
    weekly_runs = (
        await session.execute(
            select(func.count())
            .select_from(AssistedApplyRun)
            .where(
                AssistedApplyRun.user_id == user.id,
                AssistedApplyRun.confirmed_at.isnot(None),
                AssistedApplyRun.confirmed_at >= weekly_since,
            )
        )
    ).scalar_one()
    latest_score = (
        await session.execute(
            select(JobMatchRecord.overall_score)
            .where(JobMatchRecord.user_id == user.id, JobMatchRecord.job_posting_id == job.id)
            .order_by(JobMatchRecord.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    target_domain = plan.get("target_domain")
    return {
        "target_domain": target_domain,
        "domain_allowed": _domain_allowed(target_domain),
        "weekly_limit": int(settings.assisted_apply_weekly_limit),
        "weekly_used": int(weekly_runs or 0),
        "min_job_score": float(settings.assisted_apply_min_job_score),
        "latest_job_score": float(latest_score) if latest_score is not None else None,
    }
