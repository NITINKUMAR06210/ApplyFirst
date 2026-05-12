"""Heuristic (no-LLM) resume parser fallback.

This parser is intentionally simple and conservative:
- extracts common section blocks
- infers skills using a curated vocabulary + token overlap
- builds minimal structured payload compatible with ProfileStructured
"""

from __future__ import annotations

import re
from collections import Counter

from app.schemas.profile import ProfileStructured

_SKILL_VOCAB = {
    "python",
    "java",
    "javascript",
    "typescript",
    "react",
    "nextjs",
    "nodejs",
    "fastapi",
    "flask",
    "django",
    "sql",
    "postgresql",
    "mysql",
    "mongodb",
    "redis",
    "docker",
    "kubernetes",
    "aws",
    "gcp",
    "azure",
    "git",
    "rest",
    "graphql",
    "pandas",
    "numpy",
    "scikit-learn",
    "tensorflow",
    "pytorch",
    "nlp",
    "llm",
    "langchain",
    "linux",
    "ci/cd",
}

_SECTION_ALIASES = {
    "summary": ("summary", "profile", "objective"),
    "skills": ("skills", "technical skills", "tech stack", "core skills"),
    "experience": ("experience", "work experience", "professional experience"),
    "education": ("education", "academic"),
    "projects": ("projects", "project"),
}


def parse_resume_local(resume_text: str) -> tuple[dict, str]:
    text = _normalize_text(resume_text)
    sections = _split_sections(text)

    summary = _first_nonempty_line(sections.get("summary", ""))
    skills = _extract_skills(sections.get("skills", ""), text)
    experience = _extract_experience(sections.get("experience", ""))
    education = _extract_education(sections.get("education", ""))
    projects = _extract_projects(sections.get("projects", ""))

    structured = ProfileStructured(
        summary=summary,
        skills=skills,
        experience=experience,
        education=education,
        projects=projects,
    ).model_dump(mode="json")

    preview = _confidence_preview(structured)
    return structured, preview


def _normalize_text(text: str) -> str:
    lines = [ln.strip() for ln in text.replace("\r\n", "\n").split("\n")]
    lines = [ln for ln in lines if ln]
    return "\n".join(lines)


def _split_sections(text: str) -> dict[str, str]:
    lines = text.split("\n")
    current = "summary"
    buckets: dict[str, list[str]] = {k: [] for k in _SECTION_ALIASES}
    buckets[current] = []
    for ln in lines:
        key = _match_section(ln)
        if key:
            current = key
            continue
        buckets.setdefault(current, []).append(ln)
    return {k: "\n".join(v).strip() for k, v in buckets.items()}


def _match_section(line: str) -> str | None:
    clean = re.sub(r"[^a-zA-Z ]+", " ", line).lower().strip()
    for key, aliases in _SECTION_ALIASES.items():
        if any(clean == a for a in aliases):
            return key
    return None


def _first_nonempty_line(block: str) -> str | None:
    for ln in block.split("\n"):
        ln = ln.strip()
        if ln:
            return ln
    return None


def _extract_skills(skills_block: str, full_text: str) -> list[str]:
    found = set()
    source = f"{skills_block}\n{full_text}".lower()
    for skill in _SKILL_VOCAB:
        pattern = r"\b" + re.escape(skill).replace(r"\ ", r"\s+") + r"\b"
        if re.search(pattern, source):
            found.add(skill)
    # pull common comma-separated entries from skills block
    for token in re.split(r"[,|\n/]+", skills_block):
        t = token.strip().lower()
        if 2 <= len(t) <= 30 and re.fullmatch(r"[a-z0-9.+#/\- ]+", t):
            if t in _SKILL_VOCAB:
                found.add(t)
    return sorted(found)


def _extract_experience(block: str) -> list[dict]:
    if not block:
        return []
    lines = [ln.strip("•- ").strip() for ln in block.split("\n") if ln.strip()]
    entries: list[dict] = []
    current: dict | None = None
    date_re = re.compile(r"(20\d{2}|19\d{2}|present)", re.IGNORECASE)
    for ln in lines:
        if date_re.search(ln) and ("," in ln or "|" in ln or "-" in ln):
            if current:
                entries.append(current)
            current = {
                "title": ln,
                "company": None,
                "location": None,
                "start_date": None,
                "end_date": None,
                "bullets": [],
            }
        else:
            if current is None:
                current = {
                    "title": ln,
                    "company": None,
                    "location": None,
                    "start_date": None,
                    "end_date": None,
                    "bullets": [],
                }
            else:
                current["bullets"].append(ln)
    if current:
        entries.append(current)
    return entries[:8]


def _extract_education(block: str) -> list[dict]:
    if not block:
        return []
    rows = []
    for ln in block.split("\n"):
        ln = ln.strip("•- ").strip()
        if not ln:
            continue
        year = re.search(r"(20\d{2}|19\d{2})", ln)
        rows.append(
            {
                "degree": ln,
                "institution": None,
                "year": year.group(1) if year else None,
                "details": None,
            }
        )
    return rows[:5]


def _extract_projects(block: str) -> list[dict]:
    if not block:
        return []
    lines = [ln.strip("•- ").strip() for ln in block.split("\n") if ln.strip()]
    projects = []
    for ln in lines[:10]:
        parts = re.split(r"[:|-]\s+", ln, maxsplit=1)
        name = parts[0].strip()[:120]
        desc = parts[1].strip() if len(parts) > 1 else None
        projects.append({"name": name, "description": desc, "tech_stack": []})
    return projects


def _confidence_preview(structured: dict) -> str:
    skills = structured.get("skills") or []
    exp = structured.get("experience") or []
    projects = structured.get("projects") or []
    top = ", ".join(skills[:5]) if skills else "general software development"
    strength = [
        f"Profile appears strongest in {top}.",
        f"Detected {len(exp)} experience entries and {len(projects)} project entries.",
    ]
    freq = Counter(skill.split()[0] for skill in skills)
    if freq:
        common = ", ".join([k for k, _ in freq.most_common(3)])
        strength.append(f"Most repeated capability areas: {common}.")
    strength.append("This is an automated local parse and can be refined manually.")
    return " ".join(strength)
