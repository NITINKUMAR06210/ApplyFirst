"""LLM-assisted resume structuring (truthful extraction only)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

import httpx

from app.schemas.profile import ProfileStructured

_JSON_PROMPT = """You are an assistant that converts resume plain text into structured JSON for a job-matching product.

Rules:
- Extract ONLY facts that appear in the resume text. Do NOT invent employers, dates, degrees, skills, or achievements.
- If something is unclear, omit it or leave empty strings / empty arrays.
- Normalize skill names lightly (trim whitespace) but do not add skills that are not implied in the text.
- Bullets should be short phrases or sentences taken from or tightly summarized from the resume.

Return a single JSON object with this exact shape (keys required):
{
  "summary": string or null,
  "skills": string[],
  "experience": [
    {
      "title": string,
      "company": string or null,
      "location": string or null,
      "start_date": string or null,
      "end_date": string or null,
      "bullets": string[]
    }
  ],
  "education": [
    {
      "degree": string or null,
      "institution": string or null,
      "year": string or null,
      "details": string or null
    }
  ],
  "projects": [
    {
      "name": string,
      "description": string or null,
      "tech_stack": string[]
    }
  ],
  "confidence_preview": string
}

The "confidence_preview" field must be 2-4 sentences describing notable strengths implied by the resume
(skills themes, seniority, domains). Stay grounded in the supplied text.

Resume text:
"""


def _extract_json_object(raw: str) -> dict:
    text = raw.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        if len(lines) >= 2:
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    match = re.search(r"\{[\s\S]*\}", text)
    if not match:
        raise ValueError("Model response did not contain a JSON object")
    return json.loads(match.group(0))


@dataclass
class LLMRuntime:
    provider: str
    api_key: str
    base_url: str | None
    model: str | None


def _default_model(provider: str) -> str:
    if provider == "groq":
        return "llama-3.3-70b-versatile"
    if provider == "anthropic":
        return "claude-3-5-haiku-20241022"
    return "gpt-4o-mini"


def normalize_openai_compatible_base_url(base_url: str | None) -> str | None:
    """Strip accidental /chat/completions suffix so callers append /chat/completions once."""
    if not base_url:
        return None
    u = base_url.strip().rstrip("/")
    low = u.lower()
    suffix = "/chat/completions"
    if low.endswith(suffix):
        u = u[: -len(suffix)].rstrip("/")
    return u or None


def openai_compatible_api_base(provider: str, base_url: str | None) -> str:
    """Resolve OpenAI-compatible REST root (…/v1) used for POST …/chat/completions."""
    bu = normalize_openai_compatible_base_url(base_url)
    if bu:
        return bu.rstrip("/")
    if provider == "custom":
        raise ValueError(
            "Custom provider requires base_url pointing to an OpenAI-compatible API root "
            "(e.g. https://api.groq.com/openai/v1), not the full …/chat/completions URL."
        )
    if provider == "groq":
        return "https://api.groq.com/openai/v1"
    return "https://api.openai.com/v1"


def _openai_base(provider: str, base_url: str | None) -> str:
    return openai_compatible_api_base(provider, base_url)


async def parse_resume_structured(runtime: LLMRuntime, resume_text: str, *, timeout_s: float = 120.0) -> tuple[dict, str]:
    """Call LLM and return (structured dict without confidence_preview key merged into ProfileStructured shape, preview str)."""

    clipped = resume_text.strip()
    if len(clipped) > 14_000:
        clipped = clipped[:14_000] + "\n\n[truncated for parsing]"

    model = runtime.model or _default_model(runtime.provider)
    user_prompt = _JSON_PROMPT + clipped

    if runtime.provider == "anthropic":
        preview = await _anthropic_messages(runtime.api_key, model, user_prompt, timeout_s)
    else:
        json_mode = runtime.provider in {"openai", "custom"}
        preview = await _openai_compatible_chat(runtime, model, user_prompt, timeout_s, json_mode=json_mode)

    data = _extract_json_object(preview)
    conf = data.pop("confidence_preview", None)
    conf_str = conf.strip() if isinstance(conf, str) else json.dumps(conf)
    validated = ProfileStructured.model_validate(data)
    return validated.model_dump(mode="json"), conf_str


async def _openai_compatible_chat(
    runtime: LLMRuntime,
    model: str,
    user_prompt: str,
    timeout_s: float,
    *,
    json_mode: bool,
) -> str:
    base = _openai_base(runtime.provider, runtime.base_url)
    url = f"{base}/chat/completions"
    payload: dict = {
        "model": model,
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": "You output only JSON matching the user schema."},
            {"role": "user", "content": user_prompt},
        ],
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    headers = {"Authorization": f"Bearer {runtime.api_key}", "Content-Type": "application/json"}
    async with httpx.AsyncClient(timeout=timeout_s) as client:
        resp = await client.post(url, headers=headers, json=payload)
        if resp.status_code >= 400 and json_mode:
            payload.pop("response_format", None)
            resp = await client.post(url, headers=headers, json=payload)
        resp.raise_for_status()
        body = resp.json()
    try:
        return body["choices"][0]["message"]["content"]
    except (KeyError, IndexError) as exc:
        raise ValueError(f"Unexpected chat completions payload: {body}") from exc


async def _anthropic_messages(api_key: str, model: str, user_prompt: str, timeout_s: float) -> str:
    url = "https://api.anthropic.com/v1/messages"
    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }
    payload = {
        "model": model,
        "max_tokens": 4096,
        "temperature": 0.2,
        "messages": [{"role": "user", "content": user_prompt}],
    }
    async with httpx.AsyncClient(timeout=timeout_s) as client:
        resp = await client.post(url, headers=headers, json=payload)
        resp.raise_for_status()
        body = resp.json()
    blocks = body.get("content") or []
    texts = [b.get("text", "") for b in blocks if b.get("type") == "text"]
    if not texts:
        raise ValueError(f"Unexpected Anthropic payload: {body}")
    return "\n".join(texts)
