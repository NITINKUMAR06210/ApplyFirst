from __future__ import annotations

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.crypto import try_decrypt_secret
from app.core.security import decode_access_token
from app.db.session import get_session
from app.models.user import User
from app.config import settings

security = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    request: Request | None = None,
    session: AsyncSession = Depends(get_session),
) -> User:
    token = None
    using_cookie_auth = False
    if credentials is not None:
        token = credentials.credentials
    else:
        token = request.cookies.get(settings.auth_cookie_name) if request else None
        using_cookie_auth = bool(token)

    if not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")

    if using_cookie_auth and request and request.method.upper() not in {"GET", "HEAD", "OPTIONS"}:
        csrf_cookie = request.cookies.get(settings.csrf_cookie_name)
        csrf_header = request.headers.get(settings.csrf_header_name)
        if not csrf_cookie or not csrf_header or csrf_cookie != csrf_header:
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="CSRF token missing or invalid")

    try:
        user_id = decode_access_token(token)
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Invalid token") from None
    result = await session.execute(
        select(User).options(selectinload(User.llm_settings)).where(User.id == user_id),
    )
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return user


async def get_llm_api_key(user: User = Depends(get_current_user)) -> str | None:
    """Decrypt stored LLM API key for future server-side LLM calls. Never return via HTTP."""

    settings_row = user.llm_settings
    if settings_row is None or not settings_row.api_key_ciphertext:
        return None
    from app.config import settings as app_settings

    return try_decrypt_secret(app_settings.secret_key, settings_row.api_key_ciphertext)
