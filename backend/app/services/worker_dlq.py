"""Dead-letter persistence for worker failures."""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.worker_dead_letter import WorkerDeadLetter


async def record_dead_letter(
    session: AsyncSession,
    *,
    queue_name: str,
    task_name: str,
    error: str,
    payload: dict | None = None,
) -> None:
    pl = payload
    if pl is not None:
        raw = str(pl)
        max_len = max(100, settings.dead_letter_max_payload_kb * 1024)
        if len(raw) > max_len:
            pl = {"_truncated": True, "preview": raw[:max_len]}
    row = WorkerDeadLetter(
        id=uuid.uuid4(),
        queue_name=queue_name,
        task_name=task_name,
        payload=pl,
        error=error[:8000],
    )
    session.add(row)
    await session.commit()
