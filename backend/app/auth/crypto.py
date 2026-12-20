"""AES-256-GCM for small secrets at rest (TOTP seeds), keyed by APP_MASTER_KEY."""

from __future__ import annotations

import hashlib
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.config import get_settings


def _key() -> bytes:
    settings = get_settings()
    key = settings.master_key_bytes
    if key is not None:
        return key
    if settings.is_deployed:
        raise RuntimeError("APP_MASTER_KEY is not configured")
    # Development/test only: a stable key derived from SECRET_KEY (or a constant).
    return hashlib.sha256(("trustara-dev-master:" + settings.SECRET_KEY).encode()).digest()


def encrypt(plaintext: bytes, associated_data: bytes = b"") -> bytes:
    nonce = os.urandom(12)
    return nonce + AESGCM(_key()).encrypt(nonce, plaintext, associated_data)


def decrypt(blob: bytes, associated_data: bytes = b"") -> bytes:
    data = bytes(blob)
    return AESGCM(_key()).decrypt(data[:12], data[12:], associated_data)
