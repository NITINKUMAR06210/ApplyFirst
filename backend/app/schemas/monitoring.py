from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class MonitoringEventCreate(BaseModel):
    job_posting_id: str | None = None
    channel: str = Field(default="manual", max_length=64)
    summary: str = Field(min_length=3)
    occurred_at: datetime | None = None
    extra: dict | None = None


class MonitoringEventOut(BaseModel):
    id: str
    job_posting_id: str | None = None
    channel: str
    summary: str
    occurred_at: str
    extra: dict | None = None


class MonitoringEventListOut(BaseModel):
    items: list[MonitoringEventOut]


class MonitoringSummaryOut(BaseModel):
    total_events: int
    linked_to_jobs: int


class MonitoringAnalyticsOut(BaseModel):
    pipeline_by_status: dict[str, int]
    email_messages_total: int
    email_messages_linked: int
    assisted_apply_runs_total: int
    assisted_apply_runs_completed: int
