"""Lightweight JD ↔ profile overlap score for suggestion ranking."""

from __future__ import annotations

import re
from typing import Any


def _tokens(text: str) -> set[str]:
    return {t.lower() for t in re.findall(r"[A-Za-z0-9+#]{3,}", text or "")}


def _skills_from_profile(structured: dict[str, Any] | None) -> set[str]:
    if not structured:
        return set()
    skills: list[str] = []
    raw = structured.get("skills")
    if isinstance(raw, list):
        for s in raw:
            if isinstance(s, str):
                skills.append(s)
            elif isinstance(s, dict) and "name" in s:
                skills.append(str(s["name"]))
    text_blob = " ".join(
        [
            str(structured.get("summary") or ""),
            " ".join(skills),
        ]
    )
    return _tokens(text_blob)


def score_against_profile(title: str, description: str, structured_profile: dict[str, Any] | None) -> float:
    prof_toks = _skills_from_profile(structured_profile)
    jd_toks = _tokens(f"{title}\n{description}")
    if not jd_toks or not prof_toks:
        return 0.0
    inter = len(jd_toks & prof_toks)
    union = len(jd_toks | prof_toks)
    return round(inter / union, 4) if union else 0.0
