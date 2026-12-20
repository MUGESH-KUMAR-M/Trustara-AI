"""
/v1 authentication (M2-04, M2-05, M2-06).

Registration and password-reset responses are identical whether or not the
email exists (no account enumeration).
"""

from __future__ import annotations

import hashlib
import re
from datetime import datetime, timedelta, timezone

import pyotp
from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import text

from app.api.v1.schemas import (
    CodeIn, EmailIn, LoginIn, MembershipOut, MeOut, RecoveryCodesOut, RegisterIn, ResetConfirmIn,
    TokenIn, TotpBeginOut,
)
from app.auth import crypto
from app.auth.deps import Principal, get_principal, get_session_principal
from app.auth.mailer import get_mailer
from app.auth.passwords import DUMMY_HASH, hash_password, verify_password
from app.auth.sessions import clear_session_cookies, create_session, csrf_for, revoke_all_sessions, revoke_session
from app.auth.tokens import hash_token, new_base62, new_token
from app.config import get_settings
from app.core.ids import encode, uuid7
from app.core.logging import get_logger
from app.core.problems import Problem
from app.core.ratelimit import client_ip, enforce, limit_by_ip
from app.db.tx import tenant_tx

router = APIRouter(prefix="/auth", tags=["auth"])
me_router = APIRouter(tags=["auth"])
logger = get_logger(__name__)

VERIFY_TTL = timedelta(hours=24)
RESET_TTL = timedelta(hours=1)
RECOVERY_ALPHABET = "abcdefghijklmnopqrstuvwxyz234567"
TOTP_ISSUER = "Trustara"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _invalid_token() -> Problem:
    return Problem(400, "auth.token_invalid", "This link is invalid or has expired. Request a new one.")


async def _issue_email_token(conn, user_id: int, purpose: str, ttl: timedelta) -> str:  # type: ignore[no-untyped-def]
    token = new_token()
    await conn.execute(text("""
        INSERT INTO email_tokens (id, user_id, purpose, token_hash, expires_at)
        VALUES (:id, :u, :p, :h, :exp)
    """), {"id": uuid7(), "u": user_id, "p": purpose, "h": hash_token(token), "exp": _now() + ttl})
    return token


async def _consume_email_token(conn, token: str, purpose: str):  # type: ignore[no-untyped-def]
    row = (await conn.execute(text("""
        UPDATE email_tokens SET used_at = now()
        WHERE token_hash = :h AND purpose = :p AND used_at IS NULL AND expires_at > now()
        RETURNING user_id
    """), {"h": hash_token(token), "p": purpose})).first()
    if row is None:
        raise _invalid_token()
    return row.user_id


def _slug(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40] or "org"
    return f"{base}-{new_base62(6).lower()}"


async def ensure_personal_org(user_id: int, full_name: str | None, email: str) -> None:
    """First login of a user without any org (e.g. a legacy account) creates a personal one."""
    async with tenant_tx(user_id=user_id) as conn:
        if (await conn.execute(text("SELECT 1 FROM memberships WHERE user_id = :u LIMIT 1"), {"u": user_id})).first():
            return
        org_id = uuid7()
        name = f"{(full_name or email.split('@')[0]).strip()[:100]}'s workspace"
        await conn.execute(text("SELECT set_config('app.org_id', :o, true)"), {"o": str(org_id)})
        await conn.execute(text("INSERT INTO orgs (id, name, slug, region) VALUES (:id, :n, :s, 'in')"),
                           {"id": org_id, "n": name if len(name) >= 2 else "My workspace", "s": _slug(name)})
        await conn.execute(text("INSERT INTO memberships (org_id, user_id, role) VALUES (:o, :u, 'owner')"),
                           {"o": org_id, "u": user_id})


async def build_me(user_id: int, csrf_token: str | None) -> MeOut:
    async with tenant_tx(user_id=user_id) as conn:
        u = (await conn.execute(text("""
            SELECT uid, email, full_name, email_verified_at, mfa_totp_secret_enc, locale FROM users WHERE id = :id
        """), {"id": user_id})).one()
        rows = (await conn.execute(text("""
            SELECT m.org_id, o.name, m.role, m.created_at FROM memberships m JOIN orgs o ON o.id = m.org_id
            WHERE m.user_id = :id AND o.deleted_at IS NULL ORDER BY m.created_at
        """), {"id": user_id})).all()
    uid = encode("usr", u.uid)
    return MeOut(
        id=uid, email=u.email, full_name=u.full_name, email_verified=u.email_verified_at is not None,
        mfa_enabled=u.mfa_totp_secret_enc is not None, locale=u.locale, csrf_token=csrf_token,
        memberships=[MembershipOut(org_id=encode("org", r.org_id), org_name=r.name, user_id=uid, email=u.email,
                                   role=r.role, joined_at=r.created_at) for r in rows],
    )


# ── Registration and verification ──────────────────────────────────
@router.post("/register", status_code=202, dependencies=[Depends(limit_by_ip("register", 5, 600))])
async def register(body: RegisterIn) -> Response:
    settings = get_settings()
    mailer = get_mailer()
    password_hash = hash_password(body.password)        # always: equal timing either way
    email = body.email.lower()
    async with tenant_tx() as conn:
        existing = (await conn.execute(text("SELECT id FROM users WHERE lower(email) = :e"), {"e": email})).first()
        if existing:
            token = None
        else:
            verified = None if settings.REQUIRE_EMAIL_VERIFICATION else _now()
            user = (await conn.execute(text("""
                INSERT INTO users (uid, email, hashed_password, full_name, locale, email_verified_at)
                VALUES (:uid, :e, :h, :n, :l, :v) RETURNING id
            """), {"uid": uuid7(), "e": email, "h": password_hash, "n": body.full_name, "l": body.locale,
                   "v": verified})).one()
            token = await _issue_email_token(conn, user.id, "verify_email", VERIFY_TTL) if verified is None else None
    if existing:
        await mailer.send(email, "Your Trustara account",
                          "Someone tried to create a Trustara account with this address, which already has one.\n"
                          f"Sign in at {settings.PUBLIC_APP_URL}/login or reset your password there.")
    elif token:
        await mailer.send(email, "Verify your email for Trustara",
                          f"Confirm your address: {settings.PUBLIC_APP_URL}/verify-email?token={token}\n"
                          "The link expires in 24 hours.")
    return Response(status_code=202)


@router.post("/verify-email", status_code=204)
async def verify_email(body: TokenIn) -> Response:
    async with tenant_tx() as conn:
        user_id = await _consume_email_token(conn, body.token, "verify_email")
        await conn.execute(text("UPDATE users SET email_verified_at = COALESCE(email_verified_at, now()) WHERE id = :u"),
                           {"u": user_id})
    return Response(status_code=204)


# ── Sessions ───────────────────────────────────────────────────────
def _check_second_factor(secret_enc: bytes, hashes: list[str] | None, code: str | None) -> list[str] | None:
    """Return the remaining recovery hashes if a recovery code was used, [] if TOTP was used."""
    if not code:
        raise Problem(401, "auth.mfa_required", "Enter the 6-digit code from your authenticator app.")
    if re.fullmatch(r"[0-9]{6}", code):
        secret = crypto.decrypt(secret_enc, b"totp").decode()
        if pyotp.TOTP(secret).verify(code, valid_window=1):
            return None
        raise Problem(401, "auth.invalid_credentials", "Incorrect email, password or code.")
    digest = hashlib.sha256(code.encode()).hexdigest()
    if hashes and digest in hashes:
        return [h for h in hashes if h != digest]
    raise Problem(401, "auth.invalid_credentials", "Incorrect email, password or code.")


@router.post("/login", response_model=MeOut)
async def login(body: LoginIn, request: Request, response: Response) -> MeOut:
    settings = get_settings()
    email = body.email.lower()
    await enforce(response, f"login:{client_ip(request)}:{email}", 10, 900)
    async with tenant_tx() as conn:
        u = (await conn.execute(text("""
            SELECT id, hashed_password, is_active, deleted_at, email_verified_at, mfa_totp_secret_enc,
                   mfa_recovery_hashes, full_name, email FROM users WHERE lower(email) = :e
        """), {"e": email})).first()
    ok, upgraded = verify_password(body.password, u.hashed_password if u else DUMMY_HASH)
    if u is None or not ok or not u.is_active or u.deleted_at is not None:
        raise Problem(401, "auth.invalid_credentials", "Incorrect email, password or code.")
    if settings.REQUIRE_EMAIL_VERIFICATION and u.email_verified_at is None:
        raise Problem(403, "auth.email_unverified", "Verify your email address first; check your inbox for the link.")

    remaining_codes = None
    if u.mfa_totp_secret_enc is not None:
        remaining_codes = _check_second_factor(u.mfa_totp_secret_enc, u.mfa_recovery_hashes, body.totp_code)

    async with tenant_tx(user_id=u.id) as conn:
        if upgraded:
            await conn.execute(text("UPDATE users SET hashed_password = :h WHERE id = :id"), {"h": upgraded, "id": u.id})
        if remaining_codes is not None:
            await conn.execute(text("UPDATE users SET mfa_recovery_hashes = :r WHERE id = :id"),
                               {"r": remaining_codes, "id": u.id})
    await ensure_personal_org(u.id, u.full_name, u.email)
    csrf = await create_session(response, u.id, request)
    logger.info("login", user_id=u.id)
    return await build_me(u.id, csrf)


@router.post("/logout", status_code=204)
async def logout(principal: Principal = Depends(get_session_principal)) -> Response:
    assert principal.session is not None
    await revoke_session(principal.session.session_id)
    response = Response(status_code=204)
    clear_session_cookies(response)
    return response


# ── Password reset ─────────────────────────────────────────────────
@router.post("/password-reset/request", status_code=202, dependencies=[Depends(limit_by_ip("reset", 5, 600))])
async def password_reset_request(body: EmailIn) -> Response:
    settings = get_settings()
    async with tenant_tx() as conn:
        u = (await conn.execute(text("SELECT id FROM users WHERE lower(email) = :e AND deleted_at IS NULL"),
                                {"e": body.email.lower()})).first()
        token = await _issue_email_token(conn, u.id, "password_reset", RESET_TTL) if u else None
    if token:
        await get_mailer().send(body.email.lower(), "Reset your Trustara password",
                                f"Choose a new password: {settings.PUBLIC_APP_URL}/reset-password?token={token}\n"
                                "The link expires in 1 hour. If you did not ask for this, ignore this email.")
    return Response(status_code=202)


@router.post("/password-reset/confirm", status_code=204)
async def password_reset_confirm(body: ResetConfirmIn) -> Response:
    async with tenant_tx() as conn:
        user_id = await _consume_email_token(conn, body.token, "password_reset")
        await conn.execute(text("UPDATE users SET hashed_password = :h, updated_at = now() WHERE id = :u"),
                           {"h": hash_password(body.new_password), "u": user_id})
    await revoke_all_sessions(user_id)
    return Response(status_code=204)


# ── TOTP 2FA ───────────────────────────────────────────────────────
@router.post("/totp", response_model=TotpBeginOut)
async def totp_begin(principal: Principal = Depends(get_session_principal)) -> TotpBeginOut:
    secret = pyotp.random_base32()
    async with tenant_tx(user_id=principal.user_id) as conn:
        await conn.execute(text("UPDATE users SET mfa_pending_secret_enc = :s WHERE id = :id"),
                           {"s": crypto.encrypt(secret.encode(), b"totp"), "id": principal.user_id})
    uri = pyotp.TOTP(secret).provisioning_uri(name=principal.email, issuer_name=TOTP_ISSUER)
    return TotpBeginOut(otpauth_uri=uri, secret=secret)


@router.post("/totp/confirm", response_model=RecoveryCodesOut)
async def totp_confirm(body: CodeIn, principal: Principal = Depends(get_session_principal)) -> RecoveryCodesOut:
    async with tenant_tx(user_id=principal.user_id) as conn:
        row = (await conn.execute(text("SELECT mfa_pending_secret_enc FROM users WHERE id = :id"),
                                  {"id": principal.user_id})).one()
        if row.mfa_pending_secret_enc is None:
            raise Problem(409, "resource.conflict", "Start enrolment first.")
        secret = crypto.decrypt(row.mfa_pending_secret_enc, b"totp").decode()
        if not pyotp.TOTP(secret).verify(body.code, valid_window=1):
            raise Problem(422, "validation.failed", "That code is not valid. Check the time on your device.")
        import secrets as _secrets

        codes = ["".join(_secrets.choice(RECOVERY_ALPHABET) for _ in range(5)) + "-"
                 + "".join(_secrets.choice(RECOVERY_ALPHABET) for _ in range(5)) for _ in range(10)]
        await conn.execute(text("""
            UPDATE users SET mfa_totp_secret_enc = mfa_pending_secret_enc, mfa_pending_secret_enc = NULL,
                   mfa_recovery_hashes = :h WHERE id = :id
        """), {"h": [hashlib.sha256(c.encode()).hexdigest() for c in codes], "id": principal.user_id})
    return RecoveryCodesOut(recovery_codes=codes)


# ── Me ─────────────────────────────────────────────────────────────
@me_router.get("/me", response_model=MeOut)
async def me(principal: Principal = Depends(get_principal)) -> MeOut:
    csrf = csrf_for(principal.session.session_id) if principal.session else None
    return await build_me(principal.user_id, csrf)
