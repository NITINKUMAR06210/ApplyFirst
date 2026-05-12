"""Deterministic ATS-style analysis for tailored resume drafts."""

from __future__ import annotations

from dataclasses import dataclass

from app.services.matching import _tokens


@dataclass
class KeywordHit:
    keyword: str
    job_count: int
    draft_count: int


@dataclass
class AtsAnalysisResult:
    ats_score: float
    matched_keywords: list[KeywordHit]
    missing_keywords: list[str]
    recommendations: list[str]


def analyze_tailored_resume(job_description: str, tailored_text: str) -> AtsAnalysisResult:
    job_tokens = _tokens(job_description)
    draft_tokens = _tokens(tailored_text)

    job_freq: dict[str, int] = {}
    for token in job_tokens:
        job_freq[token] = job_freq.get(token, 0) + 1

    draft_freq: dict[str, int] = {}
    for token in draft_tokens:
        draft_freq[token] = draft_freq.get(token, 0) + 1

    ranked = sorted(job_freq, key=lambda x: job_freq[x], reverse=True)[:35]
    matched_hits: list[KeywordHit] = []
    missing: list[str] = []
    for token in ranked:
        dcount = draft_freq.get(token, 0)
        if dcount > 0:
            matched_hits.append(KeywordHit(keyword=token, job_count=job_freq[token], draft_count=dcount))
        else:
            missing.append(token)

    coverage = len(matched_hits) / max(1, len(ranked))
    density_bonus = min(0.15, sum(min(2, hit.draft_count) for hit in matched_hits) / max(1, len(ranked)) * 0.08)
    ats_score = round(max(0.0, min(1.0, coverage + density_bonus)), 4)

    recommendations: list[str] = []
    if missing:
        recommendations.append(f"Add evidence for missing keywords: {', '.join(missing[:6])}.")
    if ats_score < 0.65:
        recommendations.append("Increase alignment by weaving role-specific terminology into impact bullets.")
    if any(hit.draft_count >= 6 for hit in matched_hits):
        recommendations.append("Reduce repeated terms and vary phrasing to avoid keyword stuffing.")
    if not recommendations:
        recommendations.append("Keyword coverage is solid; focus on measurable outcomes per bullet.")

    return AtsAnalysisResult(
        ats_score=ats_score,
        matched_keywords=matched_hits,
        missing_keywords=missing[:20],
        recommendations=recommendations,
    )
