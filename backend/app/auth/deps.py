"""
Request authentication and authorisation for /v1 (M2-04, M2-07, M2-09).

* Browser: session cookie (+ X-CSRF-Token on mutating requests).
* Machines: `Authorization: Bearer tsk_…` API key bound to one org.
* The org comes from the auth context only: the `Trustara-Org` header (or the
  path for /orgs/{org_id}) for sessions, the key itself for API keys.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Awaitable, Callable

from fastapi import Depends, Request, Response
from sqlalchemy import text

from app.auth.rbac import Perm, role_allows
from app.auth.sessions import MUTATING, SessionUser, csrf_ok, load_session
from app.auth.tokens import hash_token
from app.core.ids import InvalidId, decode
from app.core.problems import Problem
from app.db.tx import tenant_tx

API_KEY_PREFIX = "tsk_"


@dataclass
class Principal:
    user_id: int
    user_uid: uuid.UUID
    email: str
    session: SessionUser | None = None
    api_key_id: uuid.UUID | None = None
    api_key_org: uuid.UUID | None = None
    api_key_scopes: frozenset[str] = field(default_factory=frozenset)

    @property
    def rate_key(self) -> str:
        return f"key:{self.api_key_id}" if self.api_key_id else f"usr:{self.user_uid}"


@dataclass
class OrgContext:
    principal: Principal
    org_id: uuid.UUID
    role: str


def _unauthenticated() -> Problem:
    return Problem(401, "auth.required", "Sign in or provide a valid API key.",
                   headers={"WWW-Authenticate": 'Bearer realm="trustara"'})


async def _principal_from_api_key(token: str) -> Principal:
    now = datetime.now(timezone.utc)
    async with tenant_tx() as conn:
        key = (await conn.execute(text("SELECT * FROM auth_find_api_key(:h)"), {"h": hash_token(token)})).first()
        if key is None or key.revoked_at is not None or (key.expires_at and now >= key.expires_at):
            raise _unauthenticated()
        user = (await conn.execute(text(
            "SELECT id, uid, email, is_active, deleted_at FROM users WHERE id = :id"), {"id": key.created_by})).first()
        if user is None or not user.is_active or user.deleted_at is not None:
            raise _unauthenticated()
        if key.last_used_at is None or now - key.last_used_at >= timedelta(minutes=1):
            await conn.execute(text("SELECT set_config('app.org_id', :o, true)"), {"o": str(key.org_id)})
            await conn.execute(text("UPDATE api_keys SET last_used_at = :now WHERE id = :id"),
                               {"now": now, "id": key.id})
    return Principal(user_id=user.id, user_uid=user.uid, email=user.email, api_key_id=key.id,
                     api_key_org=key.org_id, api_key_scopes=frozenset(key.scopes))


async def get_principal(request: Request, response: Response) -> Principal:
    authz = request.headers.get("authorization", "")
    if authz[:7].lower() == "bearer " and authz[7:].strip().startswith(API_KEY_PREFIX):
        return await _principal_from_api_key(authz[7:].strip())

    session = await load_session(request, response)
    if session is None:
        raise _unauthenticated()
    if request.method in MUTATING and not csrf_ok(request, session):
        raise Problem(403, "auth.csrf_failed", "Missing or invalid X-CSRF-Token header.")
    async with tenant_tx(user_id=session.user_id) as conn:
        user = (await conn.execute(text("SELECT uid, email FROM users WHERE id = :id"),
                                   {"id": session.user_id})).first()
    if user is None:
        raise _unauthenticated()
    return Principal(user_id=session.user_id, user_uid=user.uid, email=user.email, session=session)


async def get_session_principal(principal: Principal = Depends(get_principal)) -> Principal:
    """Endpoints about the person (account, 2FA, orgs list) are not for API keys."""
    if principal.api_key_id is not None:
        raise Problem(403, "org.forbidden", "This endpoint needs a signed-in user, not an API key.")
    return principal


async def member_role(org_id: uuid.UUID, user_id: int) -> str | None:
    async with tenant_tx(org_id=org_id, user_id=user_id) as conn:
        row = (await conn.execute(text(
            "SELECT m.role FROM memberships m JOIN orgs o ON o.id = m.org_id "
            "WHERE m.org_id = :o AND m.user_id = :u AND o.deleted_at IS NULL"),
            {"o": org_id, "u": user_id})).first()
    return row.role if row else None


def require(perm: Perm, scope: str | None = None, *, org_from_path: bool = False
            ) -> Callable[..., Awaitable[OrgContext]]:
    """
    Dependency: resolve the org from the auth context and check the RBAC matrix.

    `scope` is the API-key scope this endpoint accepts; None = sessions only.
    An API key never exceeds the current role of the user who created it.
    """
    async def dependency(request: Request, principal: Principal = Depends(get_principal)) -> OrgContext:
        raw = request.path_params.get("org_id") if org_from_path else request.headers.get("trustara-org")
        try:
            requested = decode("org", raw) if raw else None
        except InvalidId:
            raise Problem(404, "resource.not_found", "Unknown organization.")

        if principal.api_key_id is not None:
            if scope is None or scope not in principal.api_key_scopes:
                raise Problem(403, "org.role_insufficient", "The API key lacks the scope for this endpoint.")
            assert principal.api_key_org is not None
            if requested is not None and requested != principal.api_key_org:
                raise Problem(403, "org.forbidden", "The API key belongs to a different organization.")
            org_id = principal.api_key_org
        else:
            if requested is None:
                raise Problem(400, "org.forbidden", "Send the Trustara-Org header with the organization id.")
            org_id = requested

        role = await member_role(org_id, principal.user_id)
        if role is None:
            raise Problem(403, "org.forbidden", "You are not a member of this organization.")
        if not role_allows(role, perm):
            raise Problem(403, "org.role_insufficient", "Your role does not allow this action.")
        return OrgContext(principal=principal, org_id=org_id, role=role)

    return dependency
