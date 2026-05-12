# All future scraping/automation code must respect platform Terms of Service and robots.txt.
# Implement rate limiting and delays. This system aims for quality high-confidence applications, not mass spam.

"""Job ingestion/storage + pipeline tracking."""

from __future__ import annotations

import uuid
from typing import Literal
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import asc, desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session
from app.dependencies import get_current_user
from app.models.apply_audit_log import ApplyAuditLog
from app.models.job_application_material import JobApplicationMaterial
from app.models.job_posting import JobPosting
from app.models.user import User
from app.schemas.jobs import (
    ApplyAuditCreate,
    ApplyAuditListOut,
    ApplyAuditOut,
    JobCreate,
    JobListOut,
    JobMaterialCreate,
    JobMaterialListOut,
    JobMaterialOut,
    JobOut,
    JobPreviewFromUrlIn,
    JobPreviewFromUrlOut,
    JobUpdate,
)
from app.config import settings as app_settings
from app.observability.limiter import limiter
from app.services.job_url_fetch import preview_job_from_url

router = APIRouter()


def _to_job_out(job: JobPosting) -> JobOut:
    return JobOut(
        id=str(job.id),
        title=job.title,
        company=job.company,
        source=job.source,
        url=job.url,
        description=job.description,
        pipeline_status=job.pipeline_status,
        notes=job.notes,
        applied_at=job.applied_at,
        application_portal_url=job.application_portal_url,
        follow_up_at=job.follow_up_at,
        contact_name=job.contact_name,
        contact_email=job.contact_email,
        interview_rounds=job.interview_rounds,
        offer_summary=job.offer_summary,
        assisted_apply_opt_in=job.assisted_apply_opt_in,
        created_at=job.created_at.isoformat(),
        updated_at=job.updated_at.isoformat(),
    )


async def _get_owned_job(session: AsyncSession, user_id: uuid.UUID, job_id: str) -> JobPosting:
    try:
        jid = uuid.UUID(job_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid job id") from None
    q = await session.execute(select(JobPosting).where(JobPosting.id == jid, JobPosting.user_id == user_id))
    job = q.scalar_one_or_none()
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.get("", response_model=JobListOut)
async def list_jobs(
    pipeline_status: str | None = None,
    sort: Literal["created_at", "applied_at", "updated_at"] = "created_at",
    order: Literal["asc", "desc"] = "desc",
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    col_map = {
        "created_at": JobPosting.created_at,
        "updated_at": JobPosting.updated_at,
        "applied_at": JobPosting.applied_at,
    }
    order_col = col_map[sort]
    stmt = select(JobPosting).where(JobPosting.user_id == user.id)
    if pipeline_status:
        stmt = stmt.where(JobPosting.pipeline_status == pipeline_status)
    stmt = stmt.order_by(desc(order_col) if order == "desc" else asc(order_col))
    q = await session.execute(stmt)
    return JobListOut(items=[_to_job_out(j) for j in q.scalars().all()])


@router.post("/preview-from-url", response_model=JobPreviewFromUrlOut)
@limiter.limit(f"{app_settings.rate_limit_preview_url_per_minute}/minute")
async def preview_job_url(
    request: Request,
    body: JobPreviewFromUrlIn,
    user: User = Depends(get_current_user),
):
    _ = user
    try:
        out = await preview_job_from_url(body.url)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except PermissionError as e:
        msg = str(e)
        if msg.startswith("HTTP 403"):
            host = urlparse(body.url).hostname or "blocked-site"
            fallback_desc = (
                "This site blocked automated fetch (HTTP 403), so full description could not be imported.\n\n"
                "Paste the job description manually in this preview, then save."
            )
            return JobPreviewFromUrlOut(
                title=f"Job from {host}",
                company=None,
                description=fallback_desc,
                url=body.url.strip(),
                warnings=[
                    "Source blocked automated fetch (HTTP 403).",
                    "Manual paste is required for accurate matching/tailoring.",
                ],
            )
        raise HTTPException(status_code=403, detail=msg) from e
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e)) from e
    except Exception:
        raise HTTPException(status_code=502, detail="Could not fetch page") from None
    return JobPreviewFromUrlOut(
        title=out.title,
        company=out.company,
        description=out.description,
        url=out.resolved_url,
        warnings=out.warnings,
    )


@router.post("", response_model=JobOut)
async def create_job(
    body: JobCreate,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    job = JobPosting(
        user_id=user.id,
        title=body.title,
        company=body.company,
        source=body.source,
        url=body.url,
        description=body.description,
        pipeline_status=body.pipeline_status,
        notes=body.notes,
    )
    session.add(job)
    await session.commit()
    await session.refresh(job)
    return _to_job_out(job)


@router.get("/{job_id}/materials", response_model=JobMaterialListOut)
async def list_materials(
    job_id: str,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    job = await _get_owned_job(session, user.id, job_id)
    q = await session.execute(
        select(JobApplicationMaterial)
        .where(JobApplicationMaterial.job_posting_id == job.id)
        .order_by(desc(JobApplicationMaterial.created_at))
    )
    rows = q.scalars().all()
    return JobMaterialListOut(
        items=[
            JobMaterialOut(
                id=str(m.id),
                kind=m.kind,
                content=m.content,
                sent_with_application=m.sent_with_application,
                created_at=m.created_at.isoformat(),
            )
            for m in rows
        ]
    )


@router.post("/{job_id}/materials", response_model=JobMaterialOut)
async def create_material(
    job_id: str,
    body: JobMaterialCreate,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    job = await _get_owned_job(session, user.id, job_id)
    m = JobApplicationMaterial(
        user_id=user.id,
        job_posting_id=job.id,
        kind=body.kind,
        content=body.content,
        sent_with_application=body.sent_with_application,
    )
    session.add(m)
    await session.commit()
    await session.refresh(m)
    return JobMaterialOut(
        id=str(m.id),
        kind=m.kind,
        content=m.content,
        sent_with_application=m.sent_with_application,
        created_at=m.created_at.isoformat(),
    )


@router.get("/{job_id}/apply-audit", response_model=ApplyAuditListOut)
async def list_apply_audit(
    job_id: str,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    job = await _get_owned_job(session, user.id, job_id)
    q = await session.execute(
        select(ApplyAuditLog).where(ApplyAuditLog.job_posting_id == job.id).order_by(desc(ApplyAuditLog.created_at))
    )
    rows = q.scalars().all()
    return ApplyAuditListOut(
        items=[
            ApplyAuditOut(id=str(r.id), action=r.action, detail=r.detail, created_at=r.created_at.isoformat())
            for r in rows
        ]
    )


@router.post("/{job_id}/apply-audit", response_model=ApplyAuditOut)
async def create_apply_audit(
    job_id: str,
    body: ApplyAuditCreate,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    job = await _get_owned_job(session, user.id, job_id)
    row = ApplyAuditLog(user_id=user.id, job_posting_id=job.id, action=body.action, detail=body.detail)
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return ApplyAuditOut(id=str(row.id), action=row.action, detail=row.detail, created_at=row.created_at.isoformat())


@router.patch("/{job_id}", response_model=JobOut)
async def update_job(
    job_id: str,
    body: JobUpdate,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    job = await _get_owned_job(session, user.id, job_id)

    for field in (
        "pipeline_status",
        "notes",
        "title",
        "company",
        "source",
        "url",
        "description",
        "applied_at",
        "application_portal_url",
        "follow_up_at",
        "contact_name",
        "contact_email",
        "interview_rounds",
        "offer_summary",
        "assisted_apply_opt_in",
    ):
        val = getattr(body, field)
        if val is not None:
            setattr(job, field, val)
    await session.commit()
    await session.refresh(job)
    return _to_job_out(job)


@router.delete("/{job_id}")
async def delete_job(
    job_id: str,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    job = await _get_owned_job(session, user.id, job_id)
    await session.delete(job)
    await session.commit()
    return {"deleted": True}
