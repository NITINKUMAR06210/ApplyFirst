"""RSS/Atom suggestions (Stage D). User-triggered pulls only — no background spam."""

from __future__ import annotations

import asyncio
from typing import Any
from urllib.parse import urlparse

import feedparser
import httpx

from app.config import settings


async def fetch_feed_entries(feed_url: str, *, max_entries: int = 40) -> tuple[list[dict[str, Any]], str | None]:
    """Returns entries [{title, link, summary, raw}], error_message."""
    parsed = urlparse(feed_url.strip())
    if parsed.scheme not in ("http", "https"):
        return [], "Feed URL must be http(s)"

    timeout = httpx.Timeout(settings.job_fetch_timeout_seconds)
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        resp = await client.get(
            feed_url,
            headers={
                "User-Agent": settings.job_fetch_user_agent,
                "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
            },
        )
        if resp.status_code >= 400:
            return [], f"HTTP {resp.status_code}"

    raw = resp.content

    def _parse() -> Any:
        return feedparser.parse(raw)

    parsed_feed = await asyncio.to_thread(_parse)

    if getattr(parsed_feed, "bozo", False) and not getattr(parsed_feed, "entries", None):
        return [], "Could not parse feed XML"

    entries: list[dict[str, Any]] = []
    for ent in getattr(parsed_feed, "entries", [])[:max_entries]:
        title = (getattr(ent, "title", None) or "Untitled role").strip()
        link = getattr(ent, "link", None)
        if isinstance(link, str):
            link = link.strip() or None
        summary = ""
        if getattr(ent, "summary", None):
            summary = str(ent.summary)
        elif getattr(ent, "description", None):
            summary = str(ent.description)
        entries.append({"title": title[:500], "link": link, "summary": summary[:8000]})
    return entries, None
