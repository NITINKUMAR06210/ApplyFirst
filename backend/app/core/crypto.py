"""Symmetric encryption for user-supplied LLM API keys at rest.

Fernet is acceptable for MVP (envelope encryption with a key derived from SECRET_KEY).

Production note: Prefer integrating a secrets manager (e.g. AWS Secrets Manager, HashiCorp Vault,
or Doppler) for master key material, rotation, audit trails, and operational security instead of
relying solely on an application-level SECRET_KEY derivation.
"""

from __future__ import annotations

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken


def _fernet(secret_key: str) -> Fernet:
    digest = hashlib.sha256(secret_key.encode("utf-8")).digest()
    key = base64.urlsafe_b64encode(digest)
    return Fernet(key)


def encrypt_secret(secret_key: str, plaintext: str) -> str:
    token = _fernet(secret_key).encrypt(plaintext.encode("utf-8"))
    return token.decode("ascii")


def decrypt_secret(secret_key: str, ciphertext: str) -> str:
    raw = _fernet(secret_key).decrypt(ciphertext.encode("ascii"))
    return raw.decode("utf-8")


def try_decrypt_secret(secret_key: str, ciphertext: str | None) -> str | None:
    if not ciphertext:
        return None
    try:
        return decrypt_secret(secret_key, ciphertext)
    except InvalidToken:
        return None
