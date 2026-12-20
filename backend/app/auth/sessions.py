"""
Browser sessions (M2-04).

* Opaque 256-bit token in an HttpOnly cookie; only its SHA-256 is stored.
* Idle timeout 12 h (sliding), absolute lifetime 7 days.
* The token is rotated after every hour of activity.
* CSRF: mutating requests must send `X-CSRF-Token`. The token is
  HMAC(SECRET_KEY, session id): stable for the session's life (so several
  tabs and token rotation do not invalidate it), set in a readable cookie and
  returned by login and /v1/me (a frontend on another subdomain cannot read
  the API's cookie). Nothing secret about it is stored.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from fastapi import Request, Response
from sqlalchemy import text

import base64
import hashlib
import hmac

from app.auth.tokens import hash_token, new_token
from app.config import get_settings
from app.core.ids import uuid7
from app.db.tx import tenant_tx

IDLE = timedelta(hours=12)
ABSOLUTE = timedelta(days=7)
ROTATE_AFTER = timedelta(hours=1)
TOUCH_EVERY = timedelta(minutes=1)
MUTATING = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def cookie_names() -> tuple[str, str]:
    if get_settings().SESSION_COOKIE_SECURE:
        return "__Host-trustara_session", "__Host-trustara_csrf"
    return "trustara_session", "trustara_csrf"


@dataclass
class SessionUser:
    session_id: str
    user_id: int
    csrf_hash: bytes


def csrf_for(session_id: str) -> str:
    from app.auth.secret import server_secret

    mac = hmac.new(server_secret(), f"csrf:{session_id}".encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(mac).decode().rstrip("=")


def _ip_or_none(value: str | None) -> str | None:
    """client.host is not always an IP (unix sockets, some proxies)."""
    import ipaddress

    try:
        return str(ipaddress.ip_address(value)) if value else None
    except ValueError:
        return None


def _now() -> datetime:
    return datetime.now(timezone.utc)


def set_session_cookies(response: Response, token: str, csrf: str) -> None:
    session_name, csrf_name = cookie_names()
    secure = get_settings().SESSION_COOKIE_SECURE
    max_age = int(ABSOLUTE.total_seconds())
    response.set_cookie(session_name, token, max_age=max_age, path="/", secure=secure, httponly=True, samesite="lax")
    response.set_cookie(csrf_name, csrf, max_age=max_age, path="/", secure=secure, httponly=False, samesite="lax")


def clear_session_cookies(response: Response) -> None:
    session_name, csrf_name = cookie_names()
    secure = get_settings().SESSION_COOKIE_SECURE
    for name in (session_name, csrf_name):
        response.delete_cookie(name, path="/", secure=secure, samesite="lax")


async def create_session(response: Response, user_id: int, request: Request) -> str:
    """Start a session and set its cookies. Returns the CSRF token."""
    token = new_token()
    session_id = uuid7()
    csrf = csrf_for(str(session_id))
    now = _now()
    ip = _ip_or_none(request.client.host if request.client else None)
    async with tenant_tx(user_id=user_id) as conn:
        await conn.execute(text("""
            INSERT INTO sessions (id, user_id, token_hash, csrf_hash, created_at, last_seen_at, rotated_at,
                                  expires_at, idle_expires_at, ip, user_agent)
            VALUES (:id, :uid, :th, :ch, :now, :now, :now, :exp, :idle, CAST(:ip AS inet), :ua)
        """), {"id": session_id, "uid": user_id, "th": hash_token(token), "ch": hash_token(csrf), "now": now,
               "exp": now + ABSOLUTE, "idle": now + IDLE, "ip": ip,
               "ua": (request.headers.get("user-agent") or "")[:400]})
        await conn.execute(text("UPDATE users SET last_login_at = :now WHERE id = :uid"), {"now": now, "uid": user_id})
    set_session_cookies(response, token, csrf)
    return csrf


async def load_session(request: Request, response: Response | None) -> SessionUser | None:
    """Validate the session cookie; slide the idle window and rotate the token when due."""
    session_name, _ = cookie_names()
    token = request.cookies.get(session_name)
    if not token:
        return None
    now = _now()
    async with tenant_tx() as conn:
        row = (await conn.execute(text("""
            SELECT s.id, s.user_id, s.csrf_hash, s.expires_at, s.idle_expires_at, s.revoked_at,
                   s.last_seen_at, s.rotated_at, u.is_active, u.deleted_at
            FROM sessions s JOIN users u ON u.id = s.user_id
            WHERE s.token_hash = :th
        """), {"th": hash_token(token)})).first()
        if (row is None or row.revoked_at is not None or now >= row.expires_at or now >= row.idle_expires_at
                or not row.is_active or row.deleted_at is not None):
            return None

        if now - row.rotated_at >= ROTATE_AFTER and response is not None:
            new = new_token()
            await conn.execute(text("""
                UPDATE sessions SET token_hash = :th, rotated_at = :now, last_seen_at = :now,
                       idle_expires_at = LEAST(:idle, expires_at) WHERE id = :id
            """), {"th": hash_token(new), "now": now, "idle": now + IDLE, "id": row.id})
            secure = get_settings().SESSION_COOKIE_SECURE
            remaining = int((row.expires_at - now).total_seconds())
            response.set_cookie(session_name, new, max_age=remaining, path="/", secure=secure,
                                httponly=True, samesite="lax")
        elif now - row.last_seen_at >= TOUCH_EVERY:
            await conn.execute(text("""
                UPDATE sessions SET last_seen_at = :now, idle_expires_at = LEAST(:idle, expires_at) WHERE id = :id
            """), {"now": now, "idle": now + IDLE, "id": row.id})
    return SessionUser(session_id=str(row.id), user_id=row.user_id, csrf_hash=bytes(row.csrf_hash))


def csrf_ok(request: Request, session: SessionUser) -> bool:
    supplied = request.headers.get("x-csrf-token", "")
    return bool(supplied) and hmac.compare_digest(supplied, csrf_for(session.session_id))


async def revoke_session(session_id: str) -> None:
    async with tenant_tx() as conn:
        await conn.execute(text("UPDATE sessions SET revoked_at = now() WHERE id = :id AND revoked_at IS NULL"),
                           {"id": session_id})


async def revoke_all_sessions(user_id: int) -> None:
    async with tenant_tx(user_id=user_id) as conn:
        await conn.execute(text("UPDATE sessions SET revoked_at = now() WHERE user_id = :u AND revoked_at IS NULL"),
                           {"u": user_id})
