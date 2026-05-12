"""Load per-user LLM credentials for server-side calls."""

from __future__ import annotations

import uuid

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.crypto import decrypt_secret
from app.models.user_llm_settings import UserLLMSettings
from app.services.llm_resume_parse import LLMRuntime, normalize_openai_compatible_base_url, openai_compatible_api_base


def format_llm_client_error(exc: BaseException) -> str:
    if isinstance(exc, httpx.HTTPStatusError):
        snippet = ""
        try:
            snippet = (exc.response.text or "")[:400]
        except Exception:
            pass
        return f"HTTP {exc.response.status_code} from LLM API. {snippet or str(exc)}".strip()[:800]
    return str(exc)[:800]


async def load_llm_runtime_from_db(
    session: AsyncSession,
    user_id: uuid.UUID,
) -> tuple[LLMRuntime | None, str | None]:
    """
    Returns (runtime, error).

    - (None, None): no LLM row / no ciphertext — optional LLM simply off.
    - (None, msg): credentials present but unusable (decrypt, bad base URL, etc.).
    - (runtime, None): ready to call provider.
    """
    q = await session.execute(select(UserLLMSettings).where(UserLLMSettings.user_id == user_id))
    row = q.scalar_one_or_none()
    if row is None or not row.api_key_ciphertext:
        return None, None
    try:
        api_key = decrypt_secret(settings.secret_key, row.api_key_ciphertext)
    except Exception:
        return None, (
            "Stored LLM API key could not be decrypted. This usually happens if SECRET_KEY in .env changed "
            "after you saved the key. Re-enter your API key on LLM settings and save again."
        )

    provider = (row.provider or "openai").strip().lower()
    bu = normalize_openai_compatible_base_url(row.base_url)
    model = (row.model or "").strip() or None

    if provider == "custom" and not bu:
        return None, "Custom provider requires Base URL (OpenAI-compatible root, typically ending in /v1)."

    try:
        openai_compatible_api_base(provider, bu)
    except ValueError as e:
        return None, str(e)

    return LLMRuntime(provider=provider, api_key=api_key, base_url=bu, model=model), None
