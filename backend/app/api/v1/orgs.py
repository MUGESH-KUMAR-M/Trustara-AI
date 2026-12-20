"""/v1 organizations, members, invitations and API keys (M2-07, M2-09)."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, Header, Query, Request, Response
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.api.v1.auth import _slug
from app.api.v1.schemas import (
    ApiKeyCreatedOut, ApiKeyIn, ApiKeyOut, InvitationIn, InvitationOut, MemberListOut, MembershipOut,
    OrgCreateIn, OrgListOut, OrgOut, OrgPatchIn, RolePatchIn,
)
from app.auth.deps import OrgContext, Principal, get_session_principal, require
from app.auth.mailer import get_mailer
from app.auth.rbac import SCOPE_PERM, SCOPES, Perm, role_allows
from app.auth.tokens import hash_token, new_base62, new_token
from app.config import get_settings
from app.core.ids import InvalidId, decode, encode, uuid7
from app.core.problems import Problem
from app.db.tx import tenant_tx

router = APIRouter(tags=["orgs"])
keys_router = APIRouter(prefix="/api-keys", tags=["keys"])

INVITATION_TTL = timedelta(days=7)
ORG_COLUMNS = "id, name, slug, region, plan, default_locale, llm_mode, retention_days, created_at"


def _org_out(row: Any) -> OrgOut:
    return OrgOut(id=encode("org", row.id), name=row.name, slug=str(row.slug), region=row.region, plan=row.plan,
                  default_locale=row.default_locale, llm_mode=row.llm_mode, retention_days=row.retention_days,
                  created_at=row.created_at)


def _is_last_owner_error(exc: DBAPIError) -> bool:
    return "last owner" in str(exc.orig)


# ── Idempotency (docs/04 §1) ───────────────────────────────────────
async def _idempotent_replay(scope: str, key: str | None, method: str, path: str, body: dict[str, Any]
                             ) -> tuple[bytes, Response | None]:
    request_hash = hashlib.sha256(json.dumps(body, sort_keys=True, default=str).encode()).digest()
    if not key:
        return request_hash, None
    async with tenant_tx() as conn:
        row = (await conn.execute(text("""
            SELECT request_hash, response_status, response_body FROM idempotency_records
            WHERE scope = :s AND key = :k AND method = :m AND path = :p AND created_at > now() - interval '24 hours'
        """), {"s": scope, "k": key, "m": method, "p": path})).first()
    if row is None:
        return request_hash, None
    if bytes(row.request_hash) != request_hash:
        raise Problem(409, "idempotency.mismatch", "This Idempotency-Key was used with a different request body.")
    return request_hash, Response(content=json.dumps(row.response_body), status_code=row.response_status,
                                  media_type="application/json")


async def _idempotent_store(conn, scope: str, key: str | None, method: str, path: str,  # type: ignore[no-untyped-def]
                            request_hash: bytes, status: int, body: dict[str, Any]) -> None:
    if not key:
        return
    await conn.execute(text("""
        INSERT INTO idempotency_records (scope, key, method, path, request_hash, response_status, response_body)
        VALUES (:s, :k, :m, :p, :h, :st, CAST(:b AS jsonb))
        ON CONFLICT (scope, key) DO UPDATE SET method = EXCLUDED.method, path = EXCLUDED.path,
            request_hash = EXCLUDED.request_hash, response_status = EXCLUDED.response_status,
            response_body = EXCLUDED.response_body, created_at = now()
    """), {"s": scope, "k": key, "m": method, "p": path, "h": request_hash, "st": status,
           "b": json.dumps(body, default=str)})


# ── Orgs ───────────────────────────────────────────────────────────
@router.get("/orgs", response_model=OrgListOut)
async def list_orgs(principal: Principal = Depends(get_session_principal)) -> OrgListOut:
    async with tenant_tx(user_id=principal.user_id) as conn:
        rows = (await conn.execute(text(f"""
            SELECT {', '.join('o.' + c for c in ORG_COLUMNS.split(', '))} FROM orgs o
            JOIN memberships m ON m.org_id = o.id
            WHERE m.user_id = :u AND o.deleted_at IS NULL ORDER BY o.created_at
        """), {"u": principal.user_id})).all()
    return OrgListOut(data=[_org_out(r) for r in rows])


@router.post("/orgs", status_code=201, response_model=OrgOut)
async def create_org(
    body: OrgCreateIn,
    request: Request,
    principal: Principal = Depends(get_session_principal),
    idempotency_key: str | None = Header(None, alias="Idempotency-Key", max_length=64),
) -> Any:
    scope = f"usr:{principal.user_uid}"
    request_hash, replay = await _idempotent_replay(scope, idempotency_key, "POST", "/v1/orgs", body.model_dump())
    if replay is not None:
        return replay
    org_id = uuid7()
    async with tenant_tx(org_id=org_id, user_id=principal.user_id) as conn:
        row = (await conn.execute(text(f"""
            INSERT INTO orgs (id, name, slug, region, default_locale) VALUES (:id, :n, :s, :r, :l)
            RETURNING {ORG_COLUMNS}
        """), {"id": org_id, "n": body.name, "s": _slug(body.name), "r": body.region,
               "l": body.default_locale})).one()
        await conn.execute(text("INSERT INTO memberships (org_id, user_id, role) VALUES (:o, :u, 'owner')"),
                           {"o": org_id, "u": principal.user_id})
        out = _org_out(row)
        await _idempotent_store(conn, scope, idempotency_key, "POST", "/v1/orgs", request_hash, 201,
                                out.model_dump(mode="json"))
    return out


@router.get("/orgs/{org_id}", response_model=OrgOut)
async def get_org(ctx: OrgContext = Depends(require(Perm.READ, "projects:read", org_from_path=True))) -> OrgOut:
    async with tenant_tx(org_id=ctx.org_id) as conn:
        row = (await conn.execute(text(f"SELECT {ORG_COLUMNS} FROM orgs WHERE id = :id"), {"id": ctx.org_id})).one()
    return _org_out(row)


@router.patch("/orgs/{org_id}", response_model=OrgOut)
async def patch_org(body: OrgPatchIn, ctx: OrgContext = Depends(require(Perm.MANAGE, org_from_path=True))) -> OrgOut:
    changes = body.model_dump(exclude_none=True)
    async with tenant_tx(org_id=ctx.org_id) as conn:
        if changes:
            sets = ", ".join(f"{k} = :{k}" for k in changes)
            await conn.execute(text(f"UPDATE orgs SET {sets} WHERE id = :id"), {**changes, "id": ctx.org_id})
        row = (await conn.execute(text(f"SELECT {ORG_COLUMNS} FROM orgs WHERE id = :id"), {"id": ctx.org_id})).one()
    return _org_out(row)


# ── Members ────────────────────────────────────────────────────────
@router.get("/orgs/{org_id}/members", response_model=MemberListOut)
async def list_members(
    ctx: OrgContext = Depends(require(Perm.READ, org_from_path=True)),
    limit: int = Query(25, ge=1, le=100),
    cursor: str | None = Query(None, max_length=40),
) -> MemberListOut:
    offset = int(cursor) if cursor and cursor.isdigit() else 0
    async with tenant_tx(org_id=ctx.org_id) as conn:
        rows = (await conn.execute(text("""
            SELECT m.role, m.created_at, u.uid, u.email, o.name FROM memberships m
            JOIN users u ON u.id = m.user_id JOIN orgs o ON o.id = m.org_id
            WHERE m.org_id = :o ORDER BY m.created_at, u.id LIMIT :lim OFFSET :off
        """), {"o": ctx.org_id, "lim": limit + 1, "off": offset})).all()
    org = encode("org", ctx.org_id)
    data = [MembershipOut(org_id=org, org_name=r.name, user_id=encode("usr", r.uid), email=r.email, role=r.role,
                          joined_at=r.created_at) for r in rows[:limit]]
    return MemberListOut(data=data, next_cursor=str(offset + limit) if len(rows) > limit else None)


async def _member_user_id(conn, org_id, user_ref: str) -> tuple[int, str]:  # type: ignore[no-untyped-def]
    try:
        uid = decode("usr", user_ref)
    except InvalidId:
        raise Problem(404, "resource.not_found", "Unknown member.")
    row = (await conn.execute(text("""
        SELECT u.id, m.role FROM users u JOIN memberships m ON m.user_id = u.id
        WHERE u.uid = :uid AND m.org_id = :o
    """), {"uid": uid, "o": org_id})).first()
    if row is None:
        raise Problem(404, "resource.not_found", "Unknown member.")
    return row.id, row.role


@router.patch("/orgs/{org_id}/members/{user_id}", response_model=MembershipOut)
async def change_role(user_id: str, body: RolePatchIn,
                      ctx: OrgContext = Depends(require(Perm.MANAGE, org_from_path=True))) -> MembershipOut:
    async with tenant_tx(org_id=ctx.org_id) as conn:
        target_id, current = await _member_user_id(conn, ctx.org_id, user_id)
        if "owner" in (current, body.role) and ctx.role != "owner":
            raise Problem(403, "org.role_insufficient", "Only an owner can grant or change the owner role.")
        try:
            await conn.execute(text("UPDATE memberships SET role = :r WHERE org_id = :o AND user_id = :u"),
                               {"r": body.role, "o": ctx.org_id, "u": target_id})
        except DBAPIError as exc:
            if _is_last_owner_error(exc):
                raise Problem(409, "resource.conflict", "An organization must keep at least one owner.")
            raise
        row = (await conn.execute(text("""
            SELECT m.role, m.created_at, u.uid, u.email, o.name FROM memberships m JOIN users u ON u.id = m.user_id
            JOIN orgs o ON o.id = m.org_id WHERE m.org_id = :o AND m.user_id = :u
        """), {"o": ctx.org_id, "u": target_id})).one()
    return MembershipOut(org_id=encode("org", ctx.org_id), org_name=row.name, user_id=encode("usr", row.uid),
                         email=row.email, role=row.role, joined_at=row.created_at)


@router.delete("/orgs/{org_id}/members/{user_id}", status_code=204)
async def remove_member(user_id: str, ctx: OrgContext = Depends(require(Perm.READ, org_from_path=True))) -> Response:
    async with tenant_tx(org_id=ctx.org_id) as conn:
        target_id, current = await _member_user_id(conn, ctx.org_id, user_id)
        leaving_self = target_id == ctx.principal.user_id
        if not leaving_self and not role_allows(ctx.role, Perm.MANAGE):
            raise Problem(403, "org.role_insufficient", "Your role does not allow removing members.")
        if current == "owner" and not leaving_self and ctx.role != "owner":
            raise Problem(403, "org.role_insufficient", "Only an owner can remove an owner.")
        try:
            await conn.execute(text("DELETE FROM memberships WHERE org_id = :o AND user_id = :u"),
                               {"o": ctx.org_id, "u": target_id})
        except DBAPIError as exc:
            if _is_last_owner_error(exc):
                raise Problem(409, "resource.conflict", "An organization must keep at least one owner.")
            raise
    return Response(status_code=204)


# ── Invitations ────────────────────────────────────────────────────
@router.post("/orgs/{org_id}/invitations", status_code=201, response_model=InvitationOut)
async def invite(body: InvitationIn, ctx: OrgContext = Depends(require(Perm.MANAGE, org_from_path=True))
                 ) -> InvitationOut:
    token = new_token()
    expires = datetime.now(timezone.utc) + INVITATION_TTL
    inv_id = uuid7()
    async with tenant_tx(org_id=ctx.org_id) as conn:
        await conn.execute(text("""
            INSERT INTO invitations (id, org_id, email, role, token_hash, invited_by, expires_at)
            VALUES (:id, :o, :e, :r, :h, :by, :exp)
        """), {"id": inv_id, "o": ctx.org_id, "e": body.email.lower(), "r": body.role, "h": hash_token(token),
               "by": ctx.principal.user_id, "exp": expires})
        org_name = (await conn.execute(text("SELECT name FROM orgs WHERE id = :o"), {"o": ctx.org_id})).scalar_one()
    link = f"{get_settings().PUBLIC_APP_URL}/invitations/accept?token={token}"
    await get_mailer().send(body.email.lower(), f"You're invited to {org_name} on Trustara",
                            f"{ctx.principal.email} invited you to join {org_name} as {body.role}.\n"
                            f"Accept: {link}\nThe invitation expires in 7 days.")
    return InvitationOut(id=encode("inv", inv_id), email=body.email.lower(), role=body.role, expires_at=expires)


@router.post("/invitations/{token}:accept", response_model=MembershipOut)
async def accept_invitation(token: str, principal: Principal = Depends(get_session_principal)) -> MembershipOut:
    async with tenant_tx(user_id=principal.user_id) as conn:
        inv = (await conn.execute(text("SELECT * FROM auth_find_invitation(:h)"), {"h": hash_token(token)})).first()
        if inv is None or inv.accepted_at is not None or inv.expires_at <= datetime.now(timezone.utc):
            raise Problem(400, "auth.token_invalid", "This invitation is invalid, used or expired.")
        if str(inv.email).lower() != principal.email.lower():
            raise Problem(403, "org.forbidden", "This invitation was sent to a different email address.")
        await conn.execute(text("SELECT set_config('app.org_id', :o, true)"), {"o": str(inv.org_id)})
        await conn.execute(text("""
            INSERT INTO memberships (org_id, user_id, role, invited_by) VALUES (:o, :u, :r, :by)
            ON CONFLICT (org_id, user_id) DO NOTHING
        """), {"o": inv.org_id, "u": principal.user_id, "r": inv.role, "by": inv.invited_by})
        await conn.execute(text("UPDATE invitations SET accepted_at = now() WHERE id = :id"), {"id": inv.id})
        row = (await conn.execute(text("""
            SELECT m.role, m.created_at, o.name FROM memberships m JOIN orgs o ON o.id = m.org_id
            WHERE m.org_id = :o AND m.user_id = :u
        """), {"o": inv.org_id, "u": principal.user_id})).one()
    return MembershipOut(org_id=encode("org", inv.org_id), org_name=row.name, user_id=encode("usr", principal.user_uid),
                         email=principal.email, role=row.role, joined_at=row.created_at)


# ── API keys ───────────────────────────────────────────────────────
def _key_out(row: Any) -> ApiKeyOut:
    return ApiKeyOut(id=encode("key", row.id), name=row.name, prefix=row.prefix, scopes=list(row.scopes),
                     created_by=encode("usr", row.creator_uid) if row.creator_uid else None,
                     created_at=row.created_at, last_used_at=row.last_used_at, expires_at=row.expires_at)


KEY_SELECT = """
    SELECT k.id, k.name, k.prefix, k.scopes, k.created_at, k.last_used_at, k.expires_at, u.uid AS creator_uid
    FROM api_keys k LEFT JOIN users u ON u.id = k.created_by
"""


@keys_router.get("", response_model=list[ApiKeyOut])
async def list_keys(ctx: OrgContext = Depends(require(Perm.MANAGE))) -> list[ApiKeyOut]:
    async with tenant_tx(org_id=ctx.org_id) as conn:
        rows = (await conn.execute(text(KEY_SELECT + " WHERE k.org_id = :o AND k.revoked_at IS NULL "
                                        "ORDER BY k.created_at DESC"), {"o": ctx.org_id})).all()
    return [_key_out(r) for r in rows]


@keys_router.post("", status_code=201, response_model=ApiKeyCreatedOut)
async def create_key(body: ApiKeyIn, ctx: OrgContext = Depends(require(Perm.MANAGE))) -> ApiKeyCreatedOut:
    unknown = sorted(set(body.scopes) - SCOPES)
    if unknown:
        raise Problem(422, "validation.failed", "Unknown scope(s).",
                      errors=[{"field": "scopes", "message": f"unknown: {', '.join(unknown)}"}])
    if any(not role_allows(ctx.role, SCOPE_PERM[s]) for s in body.scopes):
        raise Problem(403, "org.role_insufficient", "A key cannot have more access than your role.")
    if body.expires_at and body.expires_at <= datetime.now(timezone.utc):
        raise Problem(422, "validation.failed", "expires_at must be in the future.")
    env = "live" if get_settings().ENVIRONMENT == "production" else "test"
    secret = f"tsk_{env}_{new_base62(32)}"
    key_id = uuid7()
    async with tenant_tx(org_id=ctx.org_id) as conn:
        await conn.execute(text("""
            INSERT INTO api_keys (id, org_id, created_by, name, prefix, secret_hash, scopes, expires_at)
            VALUES (:id, :o, :by, :n, :p, :h, :s, :exp)
        """), {"id": key_id, "o": ctx.org_id, "by": ctx.principal.user_id, "n": body.name, "p": secret[:12],
               "h": hash_token(secret), "s": sorted(set(body.scopes)), "exp": body.expires_at})
        row = (await conn.execute(text(KEY_SELECT + " WHERE k.id = :id"), {"id": key_id})).one()
    return ApiKeyCreatedOut(**_key_out(row).model_dump(), secret=secret)


@keys_router.delete("/{key_id}", status_code=204)
async def revoke_key(key_id: str, ctx: OrgContext = Depends(require(Perm.MANAGE))) -> Response:
    try:
        kid = decode("key", key_id)
    except InvalidId:
        raise Problem(404, "resource.not_found", "Unknown API key.")
    async with tenant_tx(org_id=ctx.org_id) as conn:
        done = (await conn.execute(text("""
            UPDATE api_keys SET revoked_at = now() WHERE id = :id AND org_id = :o AND revoked_at IS NULL RETURNING id
        """), {"id": kid, "o": ctx.org_id})).first()
    if done is None:
        raise Problem(404, "resource.not_found", "Unknown API key.")
    return Response(status_code=204)
