from __future__ import annotations

from pydantic import BaseModel, Field


class DryRunOut(BaseModel):
    plan: dict
    run_id: str | None = None


class ConfirmIn(BaseModel):
    idempotency_key: str = Field(min_length=8, max_length=64)
    consent_acknowledged: bool = False


class AssistedRunOut(BaseModel):
    id: str
    status: str
    target_domain: str | None = None
    plan_json: dict | None = None
    consent_at: str | None = None
    confirmed_at: str | None = None
    finished_at: str | None = None
    error: str | None = None
    created_at: str


class AssistedRunListOut(BaseModel):
    items: list[AssistedRunOut]
