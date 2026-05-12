"""Heuristic classification + job linking hints for inbound mail."""

from __future__ import annotations

import re
from typing import Any


def classify_email(subject: str, snippet: str) -> dict[str, Any]:
    text = f"{subject}\n{snippet}".lower()
    tags: list[str] = []
    if re.search(r"\b(application|applied|submitted|thank you for applying)\b", text):
        tags.append("application_signal")
    if re.search(r"\b(interview|schedule|phone screen|zoom)\b", text):
        tags.append("interview_signal")
    if re.search(r"\b(offer|compensation|salary)\b", text):
        tags.append("offer_signal")
    if re.search(r"\b(reject|not move forward|unfortunately)\b", text):
        tags.append("rejection_signal")
    return {"tags": tags, "confidence": 0.6 if tags else 0.2}


def suggest_job_match(subject: str, job_titles: list[tuple[str, Any]]) -> Any | None:
    """Return job id if a known title appears as substring in subject."""
    subj_l = (subject or "").lower()
    best = None
    best_len = 0
    for title, jid in job_titles:
        t = (title or "").strip().lower()
        if len(t) >= 6 and t in subj_l and len(t) > best_len:
            best = jid
            best_len = len(t)
    return best
