"""
Identifiers (M2-02): UUIDv7 in the database, prefixed strings in the API.

    encode("org", uuid) -> "org_0190f3b2c4e87a3b9c1d2e3f4a5b6c7d"
    decode("org", "org_…") -> UUID      (wrong prefix or malformed -> NotFound)
"""

from __future__ import annotations

import os
import time
import uuid

PREFIXES = frozenset({
    "org", "usr", "prj", "dst", "mdl", "mdv", "pol", "plv", "run",
    "ctl", "pck", "evt", "job", "ntc", "key", "inv", "ses",
})


class InvalidId(LookupError):
    """A malformed or wrongly-prefixed id. Callers map it to 404 resource.not_found."""


def uuid7() -> uuid.UUID:
    """RFC 9562 UUIDv7: 48-bit Unix milliseconds, then random bits (time-ordered)."""
    ms = time.time_ns() // 1_000_000
    rand = int.from_bytes(os.urandom(10), "big")
    value = (ms & ((1 << 48) - 1)) << 80
    value |= 0x7 << 76                                   # version
    value |= ((rand >> 68) & 0xFFF) << 64               # rand_a (12 bits)
    value |= 0b10 << 62                                  # variant
    value |= rand & ((1 << 62) - 1)                      # rand_b (62 bits)
    return uuid.UUID(int=value)


def encode(prefix: str, value: uuid.UUID) -> str:
    if prefix not in PREFIXES:
        raise ValueError(f"unknown id prefix {prefix!r}")
    return f"{prefix}_{value.hex}"


def decode(prefix: str, text: str) -> uuid.UUID:
    expected = prefix + "_"
    if not isinstance(text, str) or not text.startswith(expected) or len(text) != len(expected) + 32:
        raise InvalidId(text)
    try:
        return uuid.UUID(hex=text[len(expected):])
    except ValueError as exc:
        raise InvalidId(text) from exc
