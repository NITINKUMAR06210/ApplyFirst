"""RSS feed ingestion used by API and background workers."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.job_feed_source import JobFeedSource
from app.models.job_feed_suggestion import JobFeedSuggestion
from app.models.user_profile import UserProfile
from app.services.discovery_policy import hostname_from_url, throttle_domain
from app.services.relevance_score import score_against_profile
from app.services.rss_feeds import fetch_feed_entries


async def ingest_rss_feed(session: AsyncSession, feed_id: uuid.UUID) -> dict:
    """Pull entries from feed_id and insert pending suggestions. Updates scheduling metadata."""
    q = await session.execute(select(JobFeedSource).where(JobFeedSource.id == feed_id))
    row = q.scalar_one_or_none()
    if row is None:
        return {"error": "feed_not_found"}

    now = datetime.now(timezone.utc)
    row.last_fetched_at = now
    interval = max(60, int(row.poll_interval_seconds or 3600))
    row.next_scheduled_at = now + timedelta(seconds=interval)

    profile = (
        await session.execute(select(UserProfile).where(UserProfile.user_id == row.user_id))
    ).scalar_one_or_none()
    structured = profile.structured_data if profile else None

    entries, err = await fetch_feed_entries(row.feed_url)
    if err:
        row.last_error = err
        await session.commit()
        return {"error": err, "created": 0}

    row.last_error = None

    q_urls = await session.execute(
        select(JobFeedSuggestion.url).where(
            JobFeedSuggestion.user_id == row.user_id,
            JobFeedSuggestion.status == "pending",
            JobFeedSuggestion.url.isnot(None),
        )
    )
    seen_urls = {u for (u,) in q_urls.all() if u}

    created = 0
    for ent in entries:
        link = ent.get("link")
        dom = hostname_from_url(link if isinstance(link, str) else "")
        await throttle_domain(dom)

        if isinstance(link, str) and link in seen_urls:
            continue
        desc = ent.get("summary") or ""
        title = ent.get("title") or "Untitled role"
        if len(desc) < 30:
            desc = (
                desc + "\n\nSuggestion from RSS — open the posting link and expand this description when accepted."
            ).strip()

        score = score_against_profile(title, desc, structured)
        if score < 0:
            score = 0.0
        if score > 1:
            score = 1.0

        sug = JobFeedSuggestion(
            user_id=row.user_id,
            feed_source_id=row.id,
            title=title[:500],
            company=None,
            url=link,
            description=desc[:120_000],
            status="pending",
            raw_payload={"title": ent.get("title"), "link": link},
            relevance_score=score,
        )
        session.add(sug)
        if isinstance(link, str):
            seen_urls.add(link)
        created += 1

    await session.commit()
    return {"created": created}


async def find_due_feeds(session: AsyncSession, limit: int = 50) -> list[uuid.UUID]:
    now = datetime.now(timezone.utc)
    q = await session.execute(
        select(JobFeedSource.id)
        .where(JobFeedSource.enabled.is_(True))
        .where((JobFeedSource.next_scheduled_at.is_(None)) | (JobFeedSource.next_scheduled_at <= now))
        .order_by(JobFeedSource.next_scheduled_at.asc().nullsfirst())
        .limit(limit)
    )
    return [r for (r,) in q.all()]
