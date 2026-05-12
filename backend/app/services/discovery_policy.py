"""Domain-aware rate limiting for discovery ingestion (Redis-backed)."""

from __future__ import annotations

import asyncio
from urllib.parse import urlparse

from app.config import settings
from app.db.redis_client import get_redis


async def throttle_domain(domain: str) -> None:
    """Best-effort per-domain QPS cap using a Redis token bucket approximation."""
    if not domain:
        return
    key = f"discovery:rl:{domain.lower()}"
    qps = max(0.05, float(settings.discovery_domain_qps))
    interval = 1.0 / qps
    try:
        r = await get_redis()
        prev = await r.get(key)
        if prev:
            await asyncio.sleep(interval)
        await r.set(key, "1", ex=max(1, int(interval * 2)))
    except Exception:
        await asyncio.sleep(interval)


def hostname_from_url(url: str | None) -> str:
    if not url:
        return ""
    try:
        return (urlparse(url).hostname or "").lower()
    except Exception:
        return ""
