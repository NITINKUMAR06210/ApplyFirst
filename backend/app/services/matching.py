"""Resume-job matching with local NLP; optional LLM explanation enrichment."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from functools import lru_cache

import httpx
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.services.llm_resume_parse import LLMRuntime, openai_compatible_api_base
from app.services.llm_runtime import format_llm_client_error

_STOPWORDS = {
    "the",
    "and",
    "for",
    "with",
    "you",
    "your",
    "this",
    "that",
    "have",
    "will",
    "our",
    "are",
    "from",
    "into",
    "using",
    "use",
    "job",
    "role",
    "work",
    "team",
    "years",
    "year",
    "experience",
    "required",
    "preferred",
}

_SKILL_SYNONYMS = {
    "postgres": "postgresql",
    "postgresql": "postgresql",
    "node": "nodejs",
    "nodejs": "nodejs",
    "js": "javascript",
    "ts": "typescript",
    "k8s": "kubernetes",
    "ml": "machine_learning",
    "ai": "artificial_intelligence",
    "restful": "rest",
    "dotnet": ".net",
}


@dataclass
class MatchResult:
    overall: float
    semantic: float
    keyword: float
    exp_align: float
    completeness: float
    matched_keywords: list[str]
    missing_keywords: list[str]
    explanation: str
    strengths: list[str]
    risks: list[str]
    improvement_suggestions: list[str]
    llm_note: str | None = None


def compute_match(profile_structured: dict, job_title: str | None, job_description: str) -> MatchResult:
    profile_text = _profile_to_text(profile_structured)
    semantic = _semantic_similarity_embeddings(profile_text, f"{job_title or ''}\n{job_description}")
    matched, missing, keyword_score = _keyword_overlap(profile_text, job_description)
    exp_align = _experience_alignment(profile_text, job_description)
    completeness = _profile_completeness(profile_structured)
    overall = 0.4 * semantic + 0.3 * keyword_score + 0.2 * exp_align + 0.1 * completeness
    overall = round(max(0.0, min(1.0, overall)), 4)
    explanation = _explain(overall, semantic, keyword_score, exp_align, matched, missing)
    strengths, risks, improvement_suggestions = _explain_lists(overall, semantic, keyword_score, exp_align, matched, missing)
    return MatchResult(
        overall=overall,
        semantic=round(semantic, 4),
        keyword=round(keyword_score, 4),
        exp_align=round(exp_align, 4),
        completeness=round(completeness, 4),
        matched_keywords=matched[:25],
        missing_keywords=missing[:25],
        explanation=explanation,
        strengths=strengths,
        risks=risks,
        improvement_suggestions=improvement_suggestions,
    )


def _profile_to_text(structured: dict) -> str:
    parts: list[str] = []
    if structured.get("summary"):
        parts.append(str(structured["summary"]))
    for s in structured.get("skills", []):
        parts.append(str(s))
    for exp in structured.get("experience", []):
        parts.append(str(exp.get("title", "")))
        parts.extend(str(b) for b in exp.get("bullets", []))
    for edu in structured.get("education", []):
        parts.append(str(edu.get("degree", "")))
        parts.append(str(edu.get("institution", "")))
    for p in structured.get("projects", []):
        parts.append(str(p.get("name", "")))
        parts.append(str(p.get("description", "")))
        parts.extend(str(x) for x in p.get("tech_stack", []))
    return "\n".join(x for x in parts if x and x.strip())


def _semantic_similarity(profile_text: str, jd_text: str) -> float:
    docs = [profile_text or " ", jd_text or " "]
    vec = TfidfVectorizer(ngram_range=(1, 2), stop_words="english", min_df=1)
    mat = vec.fit_transform(docs)
    score = float(cosine_similarity(mat[0:1], mat[1:2])[0][0])
    if math.isnan(score):
        return 0.0
    return max(0.0, min(1.0, score))


@lru_cache(maxsize=1)
def _embedding_model():
    try:
        from sentence_transformers import SentenceTransformer  # type: ignore

        return SentenceTransformer("all-MiniLM-L6-v2")
    except Exception:
        return None


def _semantic_similarity_embeddings(profile_text: str, jd_text: str) -> float:
    model = _embedding_model()
    if model is None:
        return _semantic_similarity(profile_text, jd_text)
    try:
        vectors = model.encode([profile_text or " ", jd_text or " "], normalize_embeddings=True)
        score = float(vectors[0] @ vectors[1])
        if math.isnan(score):
            return _semantic_similarity(profile_text, jd_text)
        return max(0.0, min(1.0, score))
    except Exception:
        return _semantic_similarity(profile_text, jd_text)


def _tokens(text: str) -> list[str]:
    toks = re.findall(r"[a-zA-Z][a-zA-Z0-9+.#/-]{1,}", text.lower())
    out: list[str] = []
    for t in toks:
        if t in _STOPWORDS or len(t) <= 2:
            continue
        out.append(_SKILL_SYNONYMS.get(t, t))
    return out


def _keyword_overlap(profile_text: str, jd_text: str) -> tuple[list[str], list[str], float]:
    jd_toks = _tokens(jd_text)
    prof_toks = set(_tokens(profile_text))
    freq: dict[str, int] = {}
    for t in jd_toks:
        freq[t] = freq.get(t, 0) + 1
    ranked = sorted(freq, key=lambda k: freq[k], reverse=True)[:40]
    matched = [t for t in ranked if t in prof_toks]
    missing = [t for t in ranked if t not in prof_toks]
    score = len(matched) / max(1, len(ranked))
    return matched, missing, score


def _experience_alignment(profile_text: str, jd_text: str) -> float:
    prof_years = _extract_years(profile_text)
    jd_years = _extract_years(jd_text)
    if jd_years is None:
        return 0.7 if prof_years is not None else 0.5
    if prof_years is None:
        return 0.2
    if prof_years >= jd_years:
        return 1.0
    gap = jd_years - prof_years
    return max(0.2, 1.0 - 0.2 * gap)


def _extract_years(text: str) -> float | None:
    txt = text.lower()
    numbers = [float(m.group(1)) for m in re.finditer(r"(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)", txt)]
    if numbers:
        return max(numbers)
    spans = []
    for m in re.finditer(r"(20\d{2}|19\d{2})\s*[-–to]+\s*(present|20\d{2}|19\d{2})", txt):
        start = int(m.group(1))
        end_raw = m.group(2)
        end = 2026 if end_raw == "present" else int(end_raw)
        if end >= start:
            spans.append(float(end - start))
    if spans:
        return max(spans)
    return None


def _profile_completeness(structured: dict) -> float:
    checks = [
        bool(structured.get("summary")),
        bool(structured.get("skills")),
        bool(structured.get("experience")),
        bool(structured.get("education")),
        bool(structured.get("projects")),
    ]
    return sum(1 for x in checks if x) / len(checks)


def _explain(
    overall: float,
    semantic: float,
    keyword: float,
    exp_align: float,
    matched: list[str],
    missing: list[str],
) -> str:
    return (
        f"Overall fit {overall*100:.1f}% (semantic {semantic*100:.1f}%, "
        f"keywords {keyword*100:.1f}%, experience {exp_align*100:.1f}%). "
        f"Matched keywords include: {', '.join(matched[:6]) or 'none'}. "
        f"Top gaps: {', '.join(missing[:6]) or 'none'}."
    )


def _explain_lists(
    overall: float,
    semantic: float,
    keyword: float,
    exp_align: float,
    matched: list[str],
    missing: list[str],
) -> tuple[list[str], list[str], list[str]]:
    strengths: list[str] = []
    risks: list[str] = []
    improvements: list[str] = []

    if semantic >= 0.65:
        strengths.append("Your resume context is semantically aligned with the role requirements.")
    if keyword >= 0.5:
        strengths.append(f"Strong keyword coverage across JD terms such as {', '.join(matched[:5])}.")
    if exp_align >= 0.8:
        strengths.append("Experience depth appears aligned with the requested years/seniority.")

    if keyword < 0.35:
        risks.append("Low keyword alignment may reduce ATS shortlist probability.")
    if missing:
        risks.append(f"Important gaps include {', '.join(missing[:5])}.")
    if exp_align < 0.45:
        risks.append("Experience alignment appears below the requested level.")

    if missing:
        improvements.append(f"Add concrete evidence for missing skills: {', '.join(missing[:6])}.")
    improvements.append("Quantify impact with metrics (latency, revenue, scale, conversion) in bullets.")
    if overall < 0.7:
        improvements.append("Prioritize a tailored resume version before applying to this role.")
    else:
        improvements.append("Match quality is strong; refine only the top missing terms before applying.")

    return strengths[:3], risks[:3], improvements[:4]


async def optional_llm_match_note(
    runtime: LLMRuntime | None,
    profile_structured: dict,
    job_title: str | None,
    jd: str,
    local_explanation: str,
) -> tuple[str | None, str | None]:
    """Returns (note, error). error is set when the LLM call fails."""
    if runtime is None:
        return None, None
    prompt = (
        "Given this local match result, provide 2 concise improvement bullets and 1 risk note.\n"
        f"Local explanation: {local_explanation}\n"
        f"Job title: {job_title or ''}\n"
        f"Job description: {jd[:4000]}\n"
        f"Profile JSON: {str(profile_structured)[:4000]}"
    )
    try:
        if runtime.provider == "anthropic":
            return await _anthropic_note(runtime.api_key, runtime.model or "claude-3-5-haiku-20241022", prompt), None
        return await _openai_like_note(runtime, prompt), None
    except Exception as exc:  # noqa: BLE001
        return None, format_llm_client_error(exc)


async def _openai_like_note(runtime: LLMRuntime, prompt: str) -> str:
    url = f"{openai_compatible_api_base(runtime.provider, runtime.base_url)}/chat/completions"
    model = runtime.model or ("llama-3.3-70b-versatile" if runtime.provider == "groq" else "gpt-4o-mini")
    payload = {
        "model": model,
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": "Be concise and practical."},
            {"role": "user", "content": prompt},
        ],
    }
    headers = {"Authorization": f"Bearer {runtime.api_key}", "Content-Type": "application/json"}
    async with httpx.AsyncClient(timeout=45) as client:
        resp = await client.post(url, headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()
    return data["choices"][0]["message"]["content"]


async def _anthropic_note(api_key: str, model: str, prompt: str) -> str:
    headers = {"x-api-key": api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"}
    payload = {"model": model, "max_tokens": 512, "messages": [{"role": "user", "content": prompt}]}
    async with httpx.AsyncClient(timeout=45) as client:
        resp = await client.post("https://api.anthropic.com/v1/messages", headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()
    blocks = data.get("content") or []
    texts = [b.get("text", "") for b in blocks if b.get("type") == "text"]
    return "\n".join(texts).strip()
