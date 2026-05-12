from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class JobPreviewFromUrlIn(BaseModel):
    url: str = Field(min_length=8, max_length=2048)


class JobPreviewFromUrlOut(BaseModel):
    title: str
    company: str | None = None
    description: str
    url: str
    warnings: list[str] = Field(default_factory=list)


class JobCreate(BaseModel):
    title: str = Field(min_length=2, max_length=300)
    company: str | None = Field(default=None, max_length=300)
    source: str | None = Field(default=None, max_length=120)
    url: str | None = Field(default=None, max_length=2048)
    description: str = Field(min_length=30)
    pipeline_status: str = Field(default="discovered", max_length=32)
    notes: str | None = None


class JobUpdate(BaseModel):
    pipeline_status: str | None = Field(default=None, max_length=32)
    notes: str | None = None
    title: str | None = Field(default=None, max_length=300)
    company: str | None = Field(default=None, max_length=300)
    source: str | None = Field(default=None, max_length=120)
    url: str | None = Field(default=None, max_length=2048)
    description: str | None = Field(default=None, min_length=30)
    applied_at: datetime | None = None
    application_portal_url: str | None = Field(default=None, max_length=2048)
    follow_up_at: datetime | None = None
    contact_name: str | None = Field(default=None, max_length=300)
    contact_email: str | None = Field(default=None, max_length=320)
    interview_rounds: int | None = Field(default=None, ge=0, le=99)
    offer_summary: str | None = None
    assisted_apply_opt_in: bool | None = None


class JobOut(BaseModel):
    id: str
    title: str
    company: str | None = None
    source: str | None = None
    url: str | None = None
    description: str
    pipeline_status: str
    notes: str | None = None
    applied_at: datetime | None = None
    application_portal_url: str | None = None
    follow_up_at: datetime | None = None
    contact_name: str | None = None
    contact_email: str | None = None
    interview_rounds: int = 0
    offer_summary: str | None = None
    assisted_apply_opt_in: bool = False
    created_at: str
    updated_at: str


class JobListOut(BaseModel):
    items: list[JobOut]


class JobMaterialCreate(BaseModel):
    kind: str = Field(min_length=3, max_length=40)
    content: str = Field(min_length=10)
    sent_with_application: bool = False


class JobMaterialOut(BaseModel):
    id: str
    kind: str
    content: str
    sent_with_application: bool
    created_at: str


class JobMaterialListOut(BaseModel):
    items: list[JobMaterialOut]


class ApplyAuditCreate(BaseModel):
    action: str = Field(min_length=3, max_length=120)
    detail: dict | None = None


class ApplyAuditOut(BaseModel):
    id: str
    action: str
    detail: dict | None = None
    created_at: str


class ApplyAuditListOut(BaseModel):
    items: list[ApplyAuditOut]
