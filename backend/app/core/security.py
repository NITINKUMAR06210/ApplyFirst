"""Authentication helpers for JWT issuance and verification.

The API supports bearer tokens and httpOnly cookie transport for the same JWT payload.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

from app.config import settings


def hash_password(password: str) -> str:
    pwd = password.encode("utf-8")
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(pwd, salt).decode("ascii")


def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("ascii"))


def create_access_token(user_id: uuid.UUID) -> str:
    expire = datetime.now(tz=UTC) + timedelta(minutes=settings.access_token_expire_minutes)
    payload = {"sub": str(user_id), "exp": expire, "typ": "access"}
    return jwt.encode(payload, settings.secret_key, algorithm="HS256")


def create_refresh_token(user_id: uuid.UUID) -> str:
    expire = datetime.now(tz=UTC) + timedelta(minutes=settings.refresh_token_expire_minutes)
    payload = {"sub": str(user_id), "exp": expire, "typ": "refresh"}
    return jwt.encode(payload, settings.secret_key, algorithm="HS256")


def decode_access_token(token: str) -> uuid.UUID:
    payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
    typ = payload.get("typ")
    if typ not in (None, "access"):
        raise jwt.InvalidTokenError("invalid token type")
    sub = payload.get("sub")
    if not sub:
        raise jwt.InvalidTokenError("missing sub")
    return uuid.UUID(str(sub))


def decode_refresh_token(token: str) -> uuid.UUID:
    payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
    typ = payload.get("typ")
    if typ != "refresh":
        raise jwt.InvalidTokenError("invalid token type")
    sub = payload.get("sub")
    if not sub:
        raise jwt.InvalidTokenError("missing sub")
    return uuid.UUID(str(sub))
