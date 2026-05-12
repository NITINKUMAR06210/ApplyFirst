"""Manual RSS/Atom feed subscriptions + suggestion inbox (Stage D)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, nullslast, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.endpoints.jobs import _to_job_out
from app.config import settings
from app.db.session import get_session
from app.dependencies import get_current_user
from app.models.job_feed_source import JobFeedSource
from app.models.job_feed_suggestion import JobFeedSuggestion
from app.models.job_posting import JobPosting
from app.models.user import User
from app.schemas.feeds import (
    FeedSourceCreate,
    FeedSourceListOut,
    FeedSourceOut,
    FeedSourceUpdate,
    FeedSuggestionListOut,
    FeedSuggestionOut,
    FeedSuggestionPatch,
    FeedSuggestionPatchResult,
)
from app.services.feed_ingestion import ingest_rss_feed

router = APIRouter()


def _source_out(row: JobFeedSource) -> FeedSourceOut:
    return FeedSourceOut(
        id=str(row.id),
        feed_url=row.feed_url,
        label=row.label,
        enabled=row.enabled,
        poll_interval_seconds=int(row.poll_interval_seconds or 3600),
        next_scheduled_at=row.next_scheduled_at.isoformat() if row.next_scheduled_at else None,
        last_fetched_at=row.last_fetched_at.isoformat() if row.last_fetched_at else None,
        last_error=row.last_error,
        created_at=row.created_at.isoformat(),
    )


def _suggestion_out(row: JobFeedSuggestion) -> FeedSuggestionOut:
    return FeedSuggestionOut(
        id=str(row.id),
        feed_source_id=str(row.feed_source_id) if row.feed_source_id else None,
        title=row.title,
        company=row.company,
        url=row.url,
        description=row.description,
        status=row.status,
        relevance_score=row.relevance_score,
        created_at=row.created_at.isoformat(),
    )


@router.get("", response_model=FeedSourceListOut)
async def list_feed_sources(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    q = await session.execute(select(JobFeedSource).where(JobFeedSource.user_id == user.id).order_by(desc(JobFeedSource.created_at)))
    return FeedSourceListOut(items=[_source_out(r) for r in q.scalars().all()])


@router.post("", response_model=FeedSourceOut)
async def create_feed_source(
    body: FeedSourceCreate,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    row = JobFeedSource(user_id=user.id, feed_url=body.feed_url.strip(), label=body.label)
    row.next_scheduled_at = datetime.now(timezone.utc)
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return _source_out(row)


@router.patch("/{feed_id}", response_model=FeedSourceOut)
async def patch_feed_source(
    feed_id: str,
    body: FeedSourceUpdate,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    try:
        fid = uuid.UUID(feed_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid feed id") from None
    q = await session.execute(select(JobFeedSource).where(JobFeedSource.id == fid, JobFeedSource.user_id == user.id))
    row = q.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Feed not found")
    if body.label is not None:
        row.label = body.label
    if body.enabled is not None:
        row.enabled = body.enabled
    if body.poll_interval_seconds is not None:
        row.poll_interval_seconds = body.poll_interval_seconds
    await session.commit()
    await session.refresh(row)
    return _source_out(row)


@router.delete("/{feed_id}")
async def delete_feed_source(
    feed_id: str,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    try:
        fid = uuid.UUID(feed_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid feed id") from None
    q = await session.execute(select(JobFeedSource).where(JobFeedSource.id == fid, JobFeedSource.user_id == user.id))
    row = q.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Feed not found")
    await session.delete(row)
    await session.commit()
    return {"deleted": True}


@router.post("/{feed_id}/pull")
async def pull_feed(
    feed_id: str,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    try:
        fid = uuid.UUID(feed_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid feed id") from None
    q = await session.execute(select(JobFeedSource).where(JobFeedSource.id == fid, JobFeedSource.user_id == user.id))
    row = q.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Feed not found")

    _ = user
    result = await ingest_rss_feed(session, fid)
    if result.get("error"):
        raise HTTPException(status_code=502, detail=result["error"])
    return {"created_suggestions": result.get("created", 0)}


@router.get("/suggestions/list", response_model=FeedSuggestionListOut)
async def list_suggestions(
    status: str | None = None,
    min_relevance: float | None = None,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    stmt = (
        select(JobFeedSuggestion)
        .where(JobFeedSuggestion.user_id == user.id)
        .order_by(nullslast(desc(JobFeedSuggestion.relevance_score)), desc(JobFeedSuggestion.created_at))
    )
    if status:
        stmt = stmt.where(JobFeedSuggestion.status == status)
    threshold = settings.discovery_min_relevance_score if min_relevance is None else min_relevance
    if threshold > 0:
        stmt = stmt.where(
            (JobFeedSuggestion.relevance_score.is_(None)) | (JobFeedSuggestion.relevance_score >= float(threshold))
        )
    q = await session.execute(stmt)
    return FeedSuggestionListOut(items=[_suggestion_out(r) for r in q.scalars().all()])


@router.patch("/suggestions/{suggestion_id}", response_model=FeedSuggestionPatchResult)
async def patch_suggestion(
    suggestion_id: str,
    body: FeedSuggestionPatch,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    try:
        sid = uuid.UUID(suggestion_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid suggestion id") from None
    q = await session.execute(select(JobFeedSuggestion).where(JobFeedSuggestion.id == sid, JobFeedSuggestion.user_id == user.id))
    sug = q.scalar_one_or_none()
    if sug is None:
        raise HTTPException(status_code=404, detail="Suggestion not found")

    if sug.status != "pending":
        raise HTTPException(status_code=400, detail="Suggestion already resolved")

    if body.status == "dismissed":
        sug.status = "dismissed"
        await session.commit()
        return FeedSuggestionPatchResult(suggestion_id=str(sug.id), status=sug.status, job=None)

    if sug.relevance_score is not None and sug.relevance_score < settings.discovery_min_relevance_score:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Suggestion relevance {sug.relevance_score:.2f} is below threshold "
                f"{settings.discovery_min_relevance_score:.2f}. Dismiss or raise threshold policy."
            ),
        )

    desc = sug.description or ""
    if len(desc) < 30:
        desc = (desc + "\n\nImported from feed suggestion.").strip()

    job = JobPosting(
        user_id=user.id,
        title=sug.title[:300],
        company=sug.company,
        source="rss_suggestion",
        url=sug.url,
        description=desc[:120_000],
        pipeline_status="discovered",
        notes=None,
    )
    sug.status = "accepted"
    session.add(job)
    await session.commit()
    await session.refresh(job)
    return FeedSuggestionPatchResult(suggestion_id=str(sug.id), status=sug.status, job=_to_job_out(job))
