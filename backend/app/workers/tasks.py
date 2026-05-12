"""Background tasks for discovery, email monitoring, and assisted-apply execution."""

from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.crypto import decrypt_secret
from app.db.session import AsyncSessionLocal
from app.models.apply_audit_log import ApplyAuditLog
from app.models.assisted_apply_run import AssistedApplyRun
from app.models.email_connection import EmailConnection
from app.models.email_message import EmailMessage
from app.models.job_posting import JobPosting
from app.models.monitoring_event import MonitoringEvent
from app.services.assisted_apply_engine import execute_assisted_apply
from app.services.email_classifier import classify_email, suggest_job_match
from app.services.feed_ingestion import find_due_feeds, ingest_rss_feed
from app.services.imap_sync import fetch_imap_messages
from app.services.worker_dlq import record_dead_letter

logger = logging.getLogger(__name__)


async def discovery_poll_batch(ctx: dict) -> None:
    if not settings.worker_enabled or not settings.feature_discovery_autopull:
        return
    async with AsyncSessionLocal() as session:
        try:
            ids = await find_due_feeds(session, limit=50)
        except Exception as e:
            logger.exception("discovery schedule query failed")
            async with AsyncSessionLocal() as s2:
                await record_dead_letter(s2, queue_name="arq", task_name="discovery_poll_batch", error=str(e))
            return

    for fid in ids:
        async with AsyncSessionLocal() as session:
            try:
                await ingest_rss_feed(session, fid)
            except Exception as e:
                logger.exception("ingest feed %s failed", fid)
                async with AsyncSessionLocal() as s2:
                    await record_dead_letter(
                        s2,
                        queue_name="arq",
                        task_name="ingest_rss_feed",
                        error=str(e),
                        payload={"feed_id": str(fid)},
                    )


async def email_poll_batch(ctx: dict) -> None:
    if not settings.worker_enabled or not settings.feature_monitoring_providers:
        return
    async with AsyncSessionLocal() as session:
        q = await session.execute(
            select(EmailConnection.id).where(EmailConnection.enabled.is_(True), EmailConnection.provider == "imap")
        )
        cids = [r for r in q.scalars().all()]

    for cid in cids:
        async with AsyncSessionLocal() as session:
            conn = await session.get(EmailConnection, cid)
            if conn is None:
                continue
            await _sync_one_imap(session, conn)


async def _sync_one_imap(session: AsyncSession, conn: EmailConnection) -> None:
    try:
        if not conn.imap_host or not conn.username or not conn.password_encrypted:
            conn.last_error = "Incomplete IMAP configuration"
            await session.commit()
            return
        pwd = decrypt_secret(settings.secret_key, conn.password_encrypted)
        cursor = (conn.sync_cursor or {}).get("last_uid")
        last_uid = int(cursor) if cursor is not None else None

        msgs, new_uid = await asyncio.to_thread(
            fetch_imap_messages,
            host=conn.imap_host,
            port=int(conn.imap_port or 993),
            use_ssl=bool(conn.imap_use_ssl),
            username=conn.username,
            password=pwd,
            last_uid=last_uid,
        )

        jobs_q = await session.execute(
            select(JobPosting.title, JobPosting.id).where(JobPosting.user_id == conn.user_id)
        )
        job_rows = jobs_q.all()
        title_map: list[tuple[str, uuid.UUID]] = [(str(t), jid) for t, jid in job_rows]

        for m in msgs:
            exists = await session.execute(
                select(EmailMessage.id).where(
                    EmailMessage.connection_id == conn.id,
                    EmailMessage.external_uid == m["external_uid"],
                )
            )
            if exists.scalar_one_or_none():
                continue
            cls = classify_email(m.get("subject") or "", m.get("snippet") or "")
            jid = suggest_job_match(m.get("subject") or "", [(t, i) for t, i in title_map])
            row = EmailMessage(
                user_id=conn.user_id,
                connection_id=conn.id,
                external_uid=m["external_uid"],
                subject=m.get("subject"),
                from_address=m.get("from_address"),
                snippet=m.get("snippet"),
                received_at=m["received_at"],
                job_posting_id=jid,
                link_status="suggested" if jid else "unlinked",
                classification=cls,
                raw_headers=m.get("raw_headers"),
            )
            session.add(row)

            tags = cls.get("tags") or []
            if "interview_signal" in tags or "offer_signal" in tags:
                session.add(
                    MonitoringEvent(
                        user_id=conn.user_id,
                        job_posting_id=jid,
                        channel="email",
                        summary=f"Inbox: {m.get('subject') or '(no subject)'}",
                        occurred_at=m["received_at"],
                        extra={"from": m.get("from_address"), "tags": tags},
                    )
                )

        conn.sync_cursor = {"last_uid": new_uid} if new_uid is not None else conn.sync_cursor
        conn.last_sync_at = datetime.now(timezone.utc)
        conn.last_error = None
        await session.commit()
    except Exception as e:
        logger.exception("imap sync failed")
        conn.last_error = str(e)[:2000]
        await session.commit()
        async with AsyncSessionLocal() as s2:
            await record_dead_letter(
                s2,
                queue_name="arq",
                task_name="email_poll_batch",
                error=str(e),
                payload={"connection_id": str(conn.id)},
            )


async def run_assisted_apply(ctx: dict, run_id: str) -> None:
    if not settings.worker_enabled or not settings.feature_assisted_apply_execution:
        return
    try:
        rid = uuid.UUID(run_id)
    except ValueError:
        return
    async with AsyncSessionLocal() as session:
        run = await session.get(AssistedApplyRun, rid)
        if run is None or run.status != "queued":
            return
        plan = run.plan_json or {}
        try:
            summary = execute_assisted_apply(plan)
            run.status = "completed"
            run.finished_at = datetime.now(timezone.utc)
            run.error = None
            session.add(
                ApplyAuditLog(
                    user_id=run.user_id,
                    job_posting_id=run.job_posting_id,
                    action="assisted_apply_executed",
                    detail=summary,
                )
            )
            await session.commit()
        except Exception as e:
            run.status = "failed"
            run.error = str(e)[:8000]
            run.finished_at = datetime.now(timezone.utc)
            await session.commit()
            async with AsyncSessionLocal() as s2:
                await record_dead_letter(
                    s2,
                    queue_name="arq",
                    task_name="run_assisted_apply",
                    error=str(e),
                    payload={"run_id": run_id},
                )
