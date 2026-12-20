"""Opaque secrets: generated with `secrets`, stored only as SHA-256."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import string

_BASE62 = string.ascii_letters + string.digits


def new_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)


def new_base62(length: int) -> str:
    return "".join(secrets.choice(_BASE62) for _ in range(length))


def hash_token(token: str) -> bytes:
    return hashlib.sha256(token.encode("utf-8")).digest()


def tokens_match(token: str, stored_hash: bytes) -> bool:
    return hmac.compare_digest(hash_token(token), bytes(stored_hash))
