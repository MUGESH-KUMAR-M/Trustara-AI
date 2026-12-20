"""The server secret (SECRET_KEY) used to derive CSRF tokens."""

from __future__ import annotations

from app.config import get_settings

_DEV_FALLBACK = "trustara-insecure-development-secret-do-not-deploy"


def server_secret() -> bytes:
    """SECRET_KEY; app.config refuses to start a deployed environment without one."""
    key = get_settings().SECRET_KEY.strip()
    return (key or _DEV_FALLBACK).encode()
