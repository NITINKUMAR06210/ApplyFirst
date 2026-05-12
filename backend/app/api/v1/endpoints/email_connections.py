"""Email inbox connections (IMAP) for Stage E monitoring."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.crypto import encrypt_secret
from app.db.session import get_session
from app.dependencies import get_current_user
from app.models.email_connection import EmailConnection
from app.models.email_message import EmailMessage
from app.models.user import User
from app.schemas.email import (
    EmailConnectionCreate,
    EmailConnectionListOut,
    EmailConnectionOut,
    EmailMessageLinkPatch,
    EmailMessageListOut,
    EmailMessageOut,
)

router = APIRouter()


def _conn_out(row: EmailConnection) -> EmailConnectionOut:
    return EmailConnectionOut(
        id=str(row.id),
        provider=row.provider,
        label=row.label,
        imap_host=row.imap_host,
        imap_port=int(row.imap_port),
        imap_use_ssl=bool(row.imap_use_ssl),
        username=row.username,
        enabled=row.enabled,
        last_sync_at=row.last_sync_at.isoformat() if row.last_sync_at else None,
        last_error=row.last_error,
        created_at=row.created_at.isoformat(),
    )


@router.get("", response_model=EmailConnectionListOut)
async def list_connections(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    q = await session.execute(select(EmailConnection).where(EmailConnection.user_id == user.id).order_by(desc(EmailConnection.created_at)))
    return EmailConnectionListOut(items=[_conn_out(r) for r in q.scalars().all()])


@router.post("", response_model=EmailConnectionOut)
async def create_connection(
    body: EmailConnectionCreate,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    if not settings.feature_monitoring_providers:
        raise HTTPException(status_code=404, detail="Monitoring providers feature disabled")
    if body.provider != "imap":
        raise HTTPException(status_code=400, detail="Only imap provider is supported in this release")
    enc = encrypt_secret(settings.secret_key, body.password)
    row = EmailConnection(
        user_id=user.id,
        provider="imap",
        label=body.label,
        imap_host=body.imap_host.strip(),
        imap_port=body.imap_port,
        imap_use_ssl=body.imap_use_ssl,
        username=body.username.strip(),
        password_encrypted=enc,
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return _conn_out(row)


@router.delete("/{connection_id}")
async def delete_connection(
    connection_id: str,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    try:
        cid = uuid.UUID(connection_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid id") from None
    q = await session.execute(select(EmailConnection).where(EmailConnection.id == cid, EmailConnection.user_id == user.id))
    row = q.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Not found")
    await session.delete(row)
    await session.commit()
    return {"deleted": True}


@router.get("/messages", response_model=EmailMessageListOut)
async def list_messages(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    q = await session.execute(
        select(EmailMessage).where(EmailMessage.user_id == user.id).order_by(desc(EmailMessage.received_at)).limit(200)
    )
    rows = q.scalars().all()
    return EmailMessageListOut(
        items=[
            EmailMessageOut(
                id=str(m.id),
                connection_id=str(m.connection_id),
                subject=m.subject,
                from_address=m.from_address,
                snippet=m.snippet,
                received_at=m.received_at.isoformat(),
                job_posting_id=str(m.job_posting_id) if m.job_posting_id else None,
                link_status=m.link_status,
                classification=m.classification,
            )
            for m in rows
        ]
    )


@router.patch("/messages/{message_id}", response_model=EmailMessageOut)
async def patch_message_link(
    message_id: str,
    body: EmailMessageLinkPatch,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    try:
        mid = uuid.UUID(message_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid id") from None
    q = await session.execute(select(EmailMessage).where(EmailMessage.id == mid, EmailMessage.user_id == user.id))
    m = q.scalar_one_or_none()
    if m is None:
        raise HTTPException(status_code=404, detail="Not found")
    if body.job_posting_id is not None:
        if body.job_posting_id == "":
            m.job_posting_id = None
        else:
            try:
                m.job_posting_id = uuid.UUID(body.job_posting_id)
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid job_posting_id") from None
    if body.link_status is not None:
        m.link_status = body.link_status
    await session.commit()
    await session.refresh(m)
    return EmailMessageOut(
        id=str(m.id),
        connection_id=str(m.connection_id),
        subject=m.subject,
        from_address=m.from_address,
        snippet=m.snippet,
        received_at=m.received_at.isoformat(),
        job_posting_id=str(m.job_posting_id) if m.job_posting_id else None,
        link_status=m.link_status,
        classification=m.classification,
    )
