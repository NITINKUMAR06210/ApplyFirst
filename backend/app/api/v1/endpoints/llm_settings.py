from cryptography.fernet import InvalidToken
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.responses import Response

from app.config import settings
from app.core.crypto import decrypt_secret, encrypt_secret
from app.db.session import get_session
from app.dependencies import get_current_user
from app.models.user import User
from app.models.user_llm_settings import UserLLMSettings
from app.schemas.llm_settings import LLMSettingsPublic, LLMSettingsUpsert
from app.services.llm_resume_parse import normalize_openai_compatible_base_url
from app.services.llm_runtime import format_llm_client_error, load_llm_runtime_from_db
from app.services.matching import _anthropic_note, _openai_like_note

router = APIRouter()


def _mask_last4(api_key: str) -> str:
    if len(api_key) >= 4:
        return api_key[-4:]
    return "****"


def _public_from_row(
    row: UserLLMSettings | None,
    decrypted_key: str | None,
    *,
    warning: str | None = None,
) -> LLMSettingsPublic:
    if row is None or not row.api_key_ciphertext:
        return LLMSettingsPublic(configured=False)
    key_last4 = _mask_last4(decrypted_key) if decrypted_key else None
    return LLMSettingsPublic(
        configured=True,
        provider=row.provider,
        base_url=row.base_url,
        model=row.model,
        key_last4=key_last4,
        warning=warning,
    )


@router.get("", response_model=LLMSettingsPublic)
async def get_llm_settings(user: User = Depends(get_current_user)):
    row = user.llm_settings
    decrypted = None
    warning = None
    if row and row.api_key_ciphertext:
        try:
            decrypted = decrypt_secret(settings.secret_key, row.api_key_ciphertext)
        except InvalidToken:
            warning = (
                "Stored API key cannot be decrypted. This usually means SECRET_KEY in .env changed after the key was "
                "saved. Paste a new API key below and click Save."
            )
            decrypted = None
    return _public_from_row(row, decrypted, warning=warning)


@router.put("", response_model=LLMSettingsPublic)
async def upsert_llm_settings(
    body: LLMSettingsUpsert,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    row = user.llm_settings
    if row is None:
        row = UserLLMSettings(user_id=user.id)
        session.add(row)

    if body.api_key:
        ciphertext = encrypt_secret(settings.secret_key, body.api_key)
        last4 = _mask_last4(body.api_key)
        row.api_key_ciphertext = ciphertext
    elif row.api_key_ciphertext:
        try:
            decrypted = decrypt_secret(settings.secret_key, row.api_key_ciphertext)
        except InvalidToken:
            raise HTTPException(
                status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Stored credential could not be decrypted (check SECRET_KEY consistency)",
            ) from None
        last4 = _mask_last4(decrypted)
    else:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail="api_key is required the first time you configure LLM settings",
        )

    row.provider = body.provider.strip()
    if body.base_url is not None and body.base_url.strip():
        row.base_url = normalize_openai_compatible_base_url(body.base_url.strip())
    else:
        row.base_url = None
    row.model = (body.model.strip() or None) if body.model is not None else None

    await session.commit()
    await session.refresh(row)

    return LLMSettingsPublic(
        configured=True,
        provider=row.provider,
        base_url=row.base_url,
        model=row.model,
        key_last4=last4,
    )


@router.post("/test-connection")
async def test_llm_connection(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    """Lightweight call to verify provider, URL, model, and API key."""
    runtime, err = await load_llm_runtime_from_db(session, user.id)
    if err:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=err) from None
    if runtime is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="LLM is not configured. Save an API key first.")
    try:
        if runtime.provider == "anthropic":
            text = await _anthropic_note(
                runtime.api_key,
                runtime.model or "claude-3-5-haiku-20241022",
                "Reply with exactly the word: ok",
            )
        else:
            text = await _openai_like_note(runtime, "Reply with exactly the word: ok")
    except Exception as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=format_llm_client_error(exc)) from exc
    return {"ok": True, "reply_preview": (text or "")[:200]}


@router.delete("", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
async def delete_llm_settings(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    row = user.llm_settings
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="LLM settings not configured")
    await session.delete(row)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
