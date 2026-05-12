"""Application outcome logging MVP (Stage E) — manual events today; inbox automation later."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session
from app.dependencies import get_current_user
from app.models.assisted_apply_run import AssistedApplyRun
from app.models.email_connection import EmailConnection
from app.models.email_message import EmailMessage
from app.models.job_posting import JobPosting
from app.models.monitoring_event import MonitoringEvent
from app.models.user import User
from app.schemas.monitoring import (
    MonitoringAnalyticsOut,
    MonitoringEventCreate,
    MonitoringEventListOut,
    MonitoringEventOut,
    MonitoringSummaryOut,
)

router = APIRouter()


async def _maybe_job(session: AsyncSession, user_id: uuid.UUID, job_id: str | None) -> uuid.UUID | None:
    if not job_id:
        return None
    try:
        jid = uuid.UUID(job_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid job_posting_id") from None
    q = await session.execute(select(JobPosting).where(JobPosting.id == jid, JobPosting.user_id == user_id))
    job = q.scalar_one_or_none()
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return jid


@router.post("/events", response_model=MonitoringEventOut)
async def create_event(
    body: MonitoringEventCreate,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    jp = await _maybe_job(session, user.id, body.job_posting_id)
    occurred = body.occurred_at if body.occurred_at is not None else datetime.now(timezone.utc)
    if occurred.tzinfo is None:
        occurred = occurred.replace(tzinfo=timezone.utc)

    row = MonitoringEvent(
        user_id=user.id,
        job_posting_id=jp,
        channel=body.channel,
        summary=body.summary,
        occurred_at=occurred,
        extra=body.extra,
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return MonitoringEventOut(
        id=str(row.id),
        job_posting_id=str(row.job_posting_id) if row.job_posting_id else None,
        channel=row.channel,
        summary=row.summary,
        occurred_at=row.occurred_at.isoformat(),
        extra=row.extra,
    )


@router.get("/events", response_model=MonitoringEventListOut)
async def list_events(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    q = await session.execute(select(MonitoringEvent).where(MonitoringEvent.user_id == user.id).order_by(MonitoringEvent.occurred_at.desc()))
    rows = q.scalars().all()
    return MonitoringEventListOut(
        items=[
            MonitoringEventOut(
                id=str(r.id),
                job_posting_id=str(r.job_posting_id) if r.job_posting_id else None,
                channel=r.channel,
                summary=r.summary,
                occurred_at=r.occurred_at.isoformat(),
                extra=r.extra,
            )
            for r in rows
        ]
    )


@router.get("/analytics", response_model=MonitoringAnalyticsOut)
async def monitoring_analytics(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    pipeline_rows = (
        await session.execute(
            select(JobPosting.pipeline_status, func.count())
            .where(JobPosting.user_id == user.id)
            .group_by(JobPosting.pipeline_status)
        )
    ).all()
    pipeline_by_status = {str(status): int(cnt) for status, cnt in pipeline_rows}

    email_total = (
        await session.execute(select(func.count()).select_from(EmailMessage).where(EmailMessage.user_id == user.id))
    ).scalar_one()
    email_linked = (
        await session.execute(
            select(func.count())
            .select_from(EmailMessage)
            .where(EmailMessage.user_id == user.id, EmailMessage.job_posting_id.isnot(None))
        )
    ).scalar_one()

    ar_total = (
        await session.execute(
            select(func.count()).select_from(AssistedApplyRun).where(AssistedApplyRun.user_id == user.id)
        )
    ).scalar_one()
    ar_done = (
        await session.execute(
            select(func.count())
            .select_from(AssistedApplyRun)
            .where(AssistedApplyRun.user_id == user.id, AssistedApplyRun.status == "completed")
        )
    ).scalar_one()

    return MonitoringAnalyticsOut(
        pipeline_by_status=pipeline_by_status,
        email_messages_total=int(email_total or 0),
        email_messages_linked=int(email_linked or 0),
        assisted_apply_runs_total=int(ar_total or 0),
        assisted_apply_runs_completed=int(ar_done or 0),
    )


@router.get("/summary", response_model=MonitoringSummaryOut)
async def monitoring_summary(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    total = (
        await session.execute(select(func.count()).select_from(MonitoringEvent).where(MonitoringEvent.user_id == user.id))
    ).scalar_one()
    linked = (
        await session.execute(
            select(func.count())
            .select_from(MonitoringEvent)
            .where(MonitoringEvent.user_id == user.id, MonitoringEvent.job_posting_id.isnot(None))
        )
    ).scalar_one()
    return MonitoringSummaryOut(total_events=int(total or 0), linked_to_jobs=int(linked or 0))


@router.get("/alerts")
async def monitoring_alerts(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    stale_cutoff = datetime.now(timezone.utc).timestamp() - (30 * 60)
    q = await session.execute(select(EmailConnection).where(EmailConnection.user_id == user.id))
    conns = q.scalars().all()
    stale_ids: list[str] = []
    error_ids: list[str] = []
    for c in conns:
        if c.last_error:
            error_ids.append(str(c.id))
        if c.last_sync_at and c.last_sync_at.timestamp() < stale_cutoff:
            stale_ids.append(str(c.id))
    return {
        "stale_connection_ids": stale_ids,
        "error_connection_ids": error_ids,
        "stale_count": len(stale_ids),
        "error_count": len(error_ids),
    }
