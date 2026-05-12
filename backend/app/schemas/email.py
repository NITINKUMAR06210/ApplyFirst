from __future__ import annotations

from pydantic import BaseModel, Field


class EmailConnectionCreate(BaseModel):
    provider: str = Field(default="imap", max_length=32)
    label: str | None = Field(default=None, max_length=200)
    imap_host: str = Field(min_length=3, max_length=255)
    imap_port: int = Field(default=993, ge=1, le=65535)
    imap_use_ssl: bool = True
    username: str = Field(min_length=1, max_length=320)
    password: str = Field(min_length=1, max_length=500)


class EmailConnectionOut(BaseModel):
    id: str
    provider: str
    label: str | None = None
    imap_host: str | None = None
    imap_port: int
    imap_use_ssl: bool
    username: str | None = None
    enabled: bool
    last_sync_at: str | None = None
    last_error: str | None = None
    created_at: str


class EmailConnectionListOut(BaseModel):
    items: list[EmailConnectionOut]


class EmailMessageOut(BaseModel):
    id: str
    connection_id: str
    subject: str | None = None
    from_address: str | None = None
    snippet: str | None = None
    received_at: str
    job_posting_id: str | None = None
    link_status: str
    classification: dict | None = None


class EmailMessageListOut(BaseModel):
    items: list[EmailMessageOut]


class EmailMessageLinkPatch(BaseModel):
    job_posting_id: str | None = None
    link_status: str | None = Field(default=None, max_length=32)
