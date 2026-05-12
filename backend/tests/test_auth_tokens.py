import uuid

import jwt

from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_access_token,
    decode_refresh_token,
)


def test_access_token_roundtrip():
    user_id = uuid.uuid4()
    token = create_access_token(user_id)
    assert decode_access_token(token) == user_id


def test_refresh_token_roundtrip():
    user_id = uuid.uuid4()
    token = create_refresh_token(user_id)
    assert decode_refresh_token(token) == user_id


def test_access_decoder_rejects_refresh_token():
    user_id = uuid.uuid4()
    refresh = create_refresh_token(user_id)
    try:
        decode_access_token(refresh)
        assert False, "expected InvalidTokenError"
    except jwt.InvalidTokenError:
        assert True


def test_refresh_decoder_rejects_access_token():
    user_id = uuid.uuid4()
    access = create_access_token(user_id)
    try:
        decode_refresh_token(access)
        assert False, "expected InvalidTokenError"
    except jwt.InvalidTokenError:
        assert True
