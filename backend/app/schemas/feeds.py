from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.jobs import JobOut


class FeedSourceCreate(BaseModel):
    feed_url: str = Field(min_length=8, max_length=2048)
    label: str | None = Field(default=None, max_length=200)


class FeedSourceOut(BaseModel):
    id: str
    feed_url: str
    label: str | None = None
    enabled: bool
    poll_interval_seconds: int = 3600
    next_scheduled_at: str | None = None
    last_fetched_at: str | None = None
    last_error: str | None = None
    created_at: str


class FeedSourceUpdate(BaseModel):
    label: str | None = Field(default=None, max_length=200)
    enabled: bool | None = None
    poll_interval_seconds: int | None = Field(default=None, ge=60, le=86400)


class FeedSourceListOut(BaseModel):
    items: list[FeedSourceOut]


class FeedSuggestionOut(BaseModel):
    id: str
    feed_source_id: str | None = None
    title: str
    company: str | None = None
    url: str | None = None
    description: str
    status: str
    relevance_score: float | None = None
    created_at: str


class FeedSuggestionListOut(BaseModel):
    items: list[FeedSuggestionOut]


class FeedSuggestionPatch(BaseModel):
    status: Literal["accepted", "dismissed"]


class FeedSuggestionPatchResult(BaseModel):
    suggestion_id: str
    status: str
    job: JobOut | None = None
