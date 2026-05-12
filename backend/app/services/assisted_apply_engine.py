"""Assisted-apply planning (dry-run) and stub execution with audit trail."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

from app.models.job_posting import JobPosting
from app.models.user_profile import UserProfile


def build_dry_run_plan(job: JobPosting, profile: UserProfile | None) -> dict[str, Any]:
    portal = job.application_portal_url or job.url
    dom = ""
    if portal:
        dom = (urlparse(portal).hostname or "").lower()
    summary = ""
    if profile and profile.structured_data and isinstance(profile.structured_data, dict):
        summary = str(profile.structured_data.get("summary") or "")[:400]

    steps: list[dict[str, Any]] = [
        {
            "id": "verify_consent",
            "description": "Confirm assisted-apply opt-in and employer ToS allow automation for this domain.",
            "requires_human_confirmation": True,
        },
        {
            "id": "open_portal",
            "description": f"Open application flow at {portal or '(missing URL — add portal URL in CRM)'}",
            "requires_human_confirmation": True,
            "target_domain": dom,
        },
        {
            "id": "map_profile_fields",
            "description": "Map structured profile fields into employer form fields (name, email, phone, work history).",
            "requires_human_confirmation": True,
            "preview_source": "user_profile.structured_data",
        },
        {
            "id": "attach_materials",
            "description": "Attach latest tailored resume/cover letter versions saved on this job.",
            "requires_human_confirmation": True,
        },
        {
            "id": "final_review",
            "description": "Human reviews filled form and submits (no silent submit in production default).",
            "requires_human_confirmation": True,
        },
    ]

    risk_notes = [
        "Automated submission may violate some employers' terms — domain policy must explicitly allow ApplyFirst.",
        "This build records an immutable audit trail; it does not bypass CAPTCHA or login walls.",
    ]
    if not dom:
        risk_notes.append("Target domain unknown — set application portal URL before execution.")

    return {
        "portal_url": portal,
        "target_domain": dom or None,
        "profile_summary_preview": summary,
        "steps": steps,
        "risk_notes": risk_notes,
        "execution_mode": "human_in_the_loop_default",
    }


def summarize_execution_stub(plan: dict[str, Any]) -> dict[str, Any]:
    """Deterministic stub runner used when Playwright/real browser is not configured."""
    return {
        "status": "completed_stub",
        "message": "Recorded execution plan — integrate Playwright for real browser automation.",
        "steps_acknowledged": [s["id"] for s in plan.get("steps", [])],
    }


def execute_assisted_apply(plan: dict[str, Any]) -> dict[str, Any]:
    """Pluggable executor entrypoint.

    This keeps the worker call site stable while allowing future site adapters.
    """
    return summarize_execution_stub(plan)
