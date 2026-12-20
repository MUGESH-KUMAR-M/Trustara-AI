"""
Per-object envelope encryption (M3-04, data_keys).

Each object gets its own random 256-bit data key; the object is AES-256-GCM
encrypted with it, and the data key is itself encrypted ("wrapped") with the
master key (APP_MASTER_KEY). Store the wrapped key next to the object's row
(table data_keys). Deleting the wrapped key makes the object unreadable
(crypto-shredding), without touching the storage bucket.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.auth import crypto

MAGIC = b"TSE1"          # format marker + version


@dataclass(frozen=True)
class Sealed:
    ciphertext: bytes
    wrapped_key: bytes


def seal(plaintext: bytes, context: bytes = b"") -> Sealed:
    data_key = AESGCM.generate_key(bit_length=256)
    nonce = os.urandom(12)
    body = AESGCM(data_key).encrypt(nonce, plaintext, MAGIC + context)
    return Sealed(ciphertext=MAGIC + nonce + body, wrapped_key=crypto.encrypt(data_key, b"data_key" + context))


def open_sealed(ciphertext: bytes, wrapped_key: bytes, context: bytes = b"") -> bytes:
    if not ciphertext.startswith(MAGIC):
        raise ValueError("not an envelope-encrypted object")
    data_key = crypto.decrypt(wrapped_key, b"data_key" + context)
    nonce, body = ciphertext[4:16], ciphertext[16:]
    return AESGCM(data_key).decrypt(nonce, body, MAGIC + context)
