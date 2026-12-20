"""
/v1 identity and tenancy (M2): registration, verification, sessions + CSRF,
password reset, TOTP, orgs/RBAC, invitations, API keys, idempotency, RLS,
rate limits and the legacy-route bridge.

Needs PostgreSQL (and optionally Redis): runs when DATABASE_URL is set.
"""

import asyncio
import os
import re
import uuid

import pyotp
import pytest

pytestmark = pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="needs a live PostgreSQL (set DATABASE_URL)")

PASSWORD = "correct-horse-battery-1"


@pytest.fixture(scope="module")
def app_client():
    from fastapi.testclient import TestClient
    from app.main import app

    # https: the session cookies are Secure and __Host- prefixed.
    with TestClient(app, base_url="https://testserver") as c:
        yield c


@pytest.fixture(autouse=True)
def _fresh_limits(app_client):
    from app.core import ratelimit
    app_client.portal.call(ratelimit.reset)          # on the app's event loop
    yield


def _sql(query, params=None):
    """Run SQL as the table owner (bypasses RLS) on a private connection."""
    import asyncpg

    async def run():
        url = os.environ["DATABASE_URL"].replace("postgresql+asyncpg://", "postgresql://")
        conn = await asyncpg.connect(url)
        try:
            return await conn.fetch(query, *(params or []))
        finally:
            await conn.close()
    return asyncio.run(run())


def _last_link(path):
    from app.auth.mailer import console_outbox
    for msg in reversed(console_outbox()):
        m = re.search(re.escape(path) + r"\?token=([\w-]+)", msg.body)
        if m:
            return m.group(1)
    raise AssertionError(f"no {path} link in the outbox")


def _new_client(app_client):
    """A separate cookie jar on the same event loop as the app (pooled
    connections are bound to the loop that created them)."""
    from fastapi.testclient import TestClient
    client = TestClient(app_client.app, base_url="https://testserver")
    client.portal = app_client.portal
    return client


def signup(client, email=None, name="Test User"):
    """Register, verify and log in. Returns (email, me_json)."""
    email = email or f"u-{uuid.uuid4().hex[:10]}@example.com"
    assert client.post("/v1/auth/register", json={"email": email, "password": PASSWORD, "full_name": name}).status_code == 202
    assert client.post("/v1/auth/verify-email", json={"token": _last_link("/verify-email")}).status_code == 204
    r = client.post("/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    client.headers["X-CSRF-Token"] = r.json()["csrf_token"]
    return email, r.json()


# ── Registration / verification ─────────────────────────────────────
def test_register_does_not_reveal_existing_accounts(app_client):
    c = _new_client(app_client)
    email, _ = signup(c)
    again = _new_client(app_client).post("/v1/auth/register",
                                         json={"email": email, "password": PASSWORD, "full_name": "X"})
    assert again.status_code == 202 and again.content == b""


def test_login_requires_verified_email_and_tokens_are_single_use(app_client):
    c = _new_client(app_client)
    email = f"u-{uuid.uuid4().hex[:10]}@example.com"
    c.post("/v1/auth/register", json={"email": email, "password": PASSWORD, "full_name": "V"})
    r = c.post("/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 403 and r.json()["code"] == "auth.email_unverified"
    assert r.headers["content-type"].startswith("application/problem+json")
    token = _last_link("/verify-email")
    assert c.post("/v1/auth/verify-email", json={"token": token}).status_code == 204
    assert c.post("/v1/auth/verify-email", json={"token": token}).json()["code"] == "auth.token_invalid"


def test_short_password_rejected_as_problem(app_client):
    r = _new_client(app_client).post("/v1/auth/register", json={"email": "a@example.com", "password": "short", "full_name": "A"})
    assert r.status_code == 422
    body = r.json()
    assert body["code"] == "validation.failed" and body["errors"][0]["field"] == "password"


def test_wrong_password_and_unknown_email_look_the_same(app_client):
    c = _new_client(app_client)
    email, _ = signup(c)
    a = _new_client(app_client).post("/v1/auth/login", json={"email": email, "password": "wrong-password-123"})
    b = _new_client(app_client).post("/v1/auth/login", json={"email": "nobody@example.com", "password": "wrong-password-123"})
    assert a.status_code == b.status_code == 401
    assert a.json()["code"] == b.json()["code"] == "auth.invalid_credentials"


# ── Sessions and CSRF ───────────────────────────────────────────────
def test_login_sets_host_prefixed_cookies_and_creates_personal_org(app_client):
    c = _new_client(app_client)
    _, me = signup(c)
    assert "__Host-trustara_session" in c.cookies and "__Host-trustara_csrf" in c.cookies
    assert me["id"].startswith("usr_") and me["email_verified"] is True
    assert len(me["memberships"]) == 1 and me["memberships"][0]["role"] == "owner"
    assert c.get("/v1/me").json()["csrf_token"] == me["csrf_token"]        # stable across calls


def test_mutation_without_csrf_header_is_rejected(app_client):
    c = _new_client(app_client)
    signup(c)
    token = c.headers.pop("X-CSRF-Token")
    r = c.post("/v1/orgs", json={"name": "Acme", "region": "in"})
    assert r.status_code == 403 and r.json()["code"] == "auth.csrf_failed"
    r = c.post("/v1/orgs", json={"name": "Acme", "region": "in"}, headers={"X-CSRF-Token": "forged"})
    assert r.status_code == 403
    assert c.post("/v1/orgs", json={"name": "Acme", "region": "in"}, headers={"X-CSRF-Token": token}).status_code == 201


def test_idle_and_absolute_expiry(app_client):
    c = _new_client(app_client)
    _, me = signup(c)
    uid = uuid.UUID(hex=me["id"][4:])
    _sql("UPDATE sessions SET idle_expires_at = now() - interval '1 second' "
         "WHERE user_id = (SELECT id FROM users WHERE uid = $1)", [uid])
    assert c.get("/v1/me").status_code == 401

    c2 = _new_client(app_client)
    c2.post("/v1/auth/login", json={"email": me["email"], "password": PASSWORD})
    _sql("UPDATE sessions SET expires_at = now() - interval '1 second' WHERE user_id = "
         "(SELECT id FROM users WHERE uid = $1) AND revoked_at IS NULL", [uid])
    assert c2.get("/v1/me").status_code == 401


def test_token_rotates_after_an_hour_of_activity(app_client):
    c = _new_client(app_client)
    _, me = signup(c)
    old = c.cookies["__Host-trustara_session"]
    uid = uuid.UUID(hex=me["id"][4:])
    _sql("UPDATE sessions SET rotated_at = now() - interval '2 hours' "
         "WHERE user_id = (SELECT id FROM users WHERE uid = $1)", [uid])
    r = c.get("/v1/me")
    assert r.status_code == 200
    new = c.cookies["__Host-trustara_session"]
    assert new != old
    stale = _new_client(app_client)
    stale.cookies.set("__Host-trustara_session", old, domain="testserver")
    assert stale.get("/v1/me").status_code == 401
    assert r.json()["csrf_token"] == me["csrf_token"]                    # CSRF survives rotation


def test_logout_revokes_the_session(app_client):
    c = _new_client(app_client)
    signup(c)
    token = c.cookies["__Host-trustara_session"]
    assert c.post("/v1/auth/logout").status_code == 204
    replay = _new_client(app_client)
    replay.cookies.set("__Host-trustara_session", token, domain="testserver")
    assert replay.get("/v1/me").status_code == 401


# ── Password reset ──────────────────────────────────────────────────
def test_password_reset_revokes_every_session(app_client):
    c = _new_client(app_client)
    email, _ = signup(c)
    other = _new_client(app_client)
    other.post("/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert _new_client(app_client).post("/v1/auth/password-reset/request",
                                        json={"email": "nobody@example.com"}).status_code == 202
    assert _new_client(app_client).post("/v1/auth/password-reset/request", json={"email": email}).status_code == 202
    token = _last_link("/reset-password")
    new_pw = "a-brand-new-password-9"
    assert _new_client(app_client).post("/v1/auth/password-reset/confirm",
                                        json={"token": token, "new_password": new_pw}).status_code == 204
    assert c.get("/v1/me").status_code == 401 and other.get("/v1/me").status_code == 401
    assert _new_client(app_client).post("/v1/auth/password-reset/confirm",
                                        json={"token": token, "new_password": new_pw}).status_code == 400
    assert _new_client(app_client).post("/v1/auth/login", json={"email": email, "password": new_pw}).status_code == 200


# ── TOTP ────────────────────────────────────────────────────────────
def test_totp_enrolment_login_and_recovery_codes(app_client):
    c = _new_client(app_client)
    email, _ = signup(c)
    begin = c.post("/v1/auth/totp").json()
    assert begin["otpauth_uri"].startswith("otpauth://totp/Trustara")
    totp = pyotp.TOTP(begin["secret"])
    assert c.post("/v1/auth/totp/confirm", json={"code": "000000" if totp.now() != "000000" else "111111"}).status_code == 422
    codes = c.post("/v1/auth/totp/confirm", json={"code": totp.now()}).json()["recovery_codes"]
    assert len(codes) == 10 and len(set(codes)) == 10

    r = _new_client(app_client).post("/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 401 and r.json()["code"] == "auth.mfa_required"
    ok = _new_client(app_client).post("/v1/auth/login", json={"email": email, "password": PASSWORD, "totp_code": totp.now()})
    assert ok.status_code == 200 and ok.json()["mfa_enabled"] is True
    first = _new_client(app_client).post("/v1/auth/login", json={"email": email, "password": PASSWORD, "totp_code": codes[0]})
    assert first.status_code == 200
    reused = _new_client(app_client).post("/v1/auth/login", json={"email": email, "password": PASSWORD, "totp_code": codes[0]})
    assert reused.status_code == 401


# ── Orgs, RBAC, invitations ─────────────────────────────────────────
def test_org_roles_invitations_and_last_owner(app_client):
    owner = _new_client(app_client)
    owner_email, owner_me = signup(owner)
    org = owner.post("/v1/orgs", json={"name": "Acme Lending", "region": "in"}).json()
    org_id = org["id"]
    assert org_id.startswith("org_") and org["plan"] == "free" and org["llm_mode"] == "off"

    member = _new_client(app_client)
    member_email, member_me = signup(member)
    outsider = _new_client(app_client)
    signup(outsider)

    assert outsider.get(f"/v1/orgs/{org_id}").json()["code"] == "org.forbidden"

    inv = owner.post(f"/v1/orgs/{org_id}/invitations", json={"email": member_email, "role": "viewer"})
    assert inv.status_code == 201 and inv.json()["id"].startswith("inv_")
    token = _last_link("/invitations/accept")
    assert outsider.post(f"/v1/invitations/{token}:accept").json()["code"] == "org.forbidden"   # wrong email
    joined = member.post(f"/v1/invitations/{token}:accept")
    assert joined.status_code == 200 and joined.json()["role"] == "viewer"
    assert member.post(f"/v1/invitations/{token}:accept").status_code == 400                   # single use

    assert member.get(f"/v1/orgs/{org_id}").status_code == 200
    r = member.patch(f"/v1/orgs/{org_id}", json={"name": "Hacked"})
    assert r.status_code == 403 and r.json()["code"] == "org.role_insufficient"

    member_uid = member_me["id"]
    assert owner.patch(f"/v1/orgs/{org_id}/members/{member_uid}", json={"role": "admin"}).json()["role"] == "admin"
    r = member.patch(f"/v1/orgs/{org_id}/members/{member_uid}", json={"role": "owner"})
    assert r.status_code == 403                                                                  # admin cannot grant owner

    r = owner.patch(f"/v1/orgs/{org_id}/members/{owner_me['id']}", json={"role": "viewer"})
    assert r.status_code == 409 and r.json()["code"] == "resource.conflict"                     # last owner
    assert owner.delete(f"/v1/orgs/{org_id}/members/{owner_me['id']}").status_code == 409

    members = owner.get(f"/v1/orgs/{org_id}/members").json()["data"]
    assert {m["role"] for m in members} == {"owner", "admin"}
    assert owner.patch(f"/v1/orgs/{org_id}", json={"llm_mode": "local_only", "retention_days": 365}).json()["retention_days"] == 365


def test_wrong_prefix_is_not_found(app_client):
    c = _new_client(app_client)
    signup(c)
    r = c.get("/v1/orgs/prj_0190f3b2c4e87a3b9c1d2e3f4a5b6c7d")
    assert r.status_code == 404 and r.json()["code"] == "resource.not_found"


def test_region_is_immutable_in_the_database(app_client):
    c = _new_client(app_client)
    signup(c)
    org = c.post("/v1/orgs", json={"name": "Regional", "region": "eu"}).json()
    import asyncpg
    with pytest.raises(asyncpg.exceptions.CheckViolationError):
        _sql("UPDATE orgs SET region = 'us' WHERE id = $1", [uuid.UUID(hex=org["id"][4:])])


# ── Idempotency ─────────────────────────────────────────────────────
def test_idempotent_org_creation(app_client):
    c = _new_client(app_client)
    signup(c)
    key = uuid.uuid4().hex
    a = c.post("/v1/orgs", json={"name": "Once", "region": "in"}, headers={"Idempotency-Key": key})
    b = c.post("/v1/orgs", json={"name": "Once", "region": "in"}, headers={"Idempotency-Key": key})
    assert a.status_code == b.status_code == 201 and a.json() == b.json()
    assert [o["name"] for o in c.get("/v1/orgs").json()["data"]].count("Once") == 1
    clash = c.post("/v1/orgs", json={"name": "Other", "region": "in"}, headers={"Idempotency-Key": key})
    assert clash.status_code == 409 and clash.json()["code"] == "idempotency.mismatch"


# ── API keys ────────────────────────────────────────────────────────
def test_api_keys_scopes_org_binding_and_revocation(app_client):
    c = _new_client(app_client)
    _, me = signup(c)
    org_id = me["memberships"][0]["org_id"]
    hdr = {"Trustara-Org": org_id}
    created = c.post("/v1/api-keys", json={"name": "ci", "scopes": ["projects:read"]}, headers=hdr)
    assert created.status_code == 201, created.text
    secret = created.json()["secret"]
    assert re.fullmatch(r"tsk_test_[A-Za-z0-9]{32}", secret) and created.json()["prefix"] == secret[:12]
    assert "secret" not in c.get("/v1/api-keys", headers=hdr).json()[0]

    bot = _new_client(app_client)
    bot.headers["Authorization"] = f"Bearer {secret}"
    assert bot.get(f"/v1/orgs/{org_id}").status_code == 200
    assert bot.patch(f"/v1/orgs/{org_id}", json={"name": "Nope"}).json()["code"] == "org.role_insufficient"
    other_org = c.post("/v1/orgs", json={"name": "Second", "region": "in"}).json()["id"]
    assert bot.get(f"/v1/orgs/{other_org}").json()["code"] == "org.forbidden"
    assert bot.get("/v1/orgs").status_code == 403                           # person-only endpoint

    assert c.post("/v1/api-keys", json={"name": "x", "scopes": ["root"]}, headers=hdr).status_code == 422
    assert c.delete(f"/v1/api-keys/{created.json()['id']}", headers=hdr).status_code == 204
    assert bot.get(f"/v1/orgs/{org_id}").status_code == 401


def test_api_key_cannot_outlive_its_creators_role(app_client):
    owner = _new_client(app_client)
    _, me = signup(owner)
    org_id = owner.post("/v1/orgs", json={"name": "Keys Inc", "region": "in"}).json()["id"]
    admin = _new_client(app_client)
    admin_email, admin_me = signup(admin)
    owner.post(f"/v1/orgs/{org_id}/invitations", json={"email": admin_email, "role": "admin"})
    admin.post(f"/v1/invitations/{_last_link('/invitations/accept')}:accept")
    secret = admin.post("/v1/api-keys", json={"name": "k", "scopes": ["projects:read"]},
                        headers={"Trustara-Org": org_id}).json()["secret"]
    bot = _new_client(app_client)
    bot.headers["Authorization"] = f"Bearer {secret}"
    assert bot.get(f"/v1/orgs/{org_id}").status_code == 200
    owner.delete(f"/v1/orgs/{org_id}/members/{admin_me['id']}")
    assert bot.get(f"/v1/orgs/{org_id}").json()["code"] == "org.forbidden"


# ── Row-level security ──────────────────────────────────────────────
def test_rls_hides_tenant_rows_without_or_with_the_wrong_org(app_client):
    c = _new_client(app_client)
    _, me = signup(c)
    org = uuid.UUID(hex=me["memberships"][0]["org_id"][4:])
    other = uuid.uuid4()

    import asyncpg

    async def as_app_role(setting):
        url = os.environ["DATABASE_URL"].replace("postgresql+asyncpg://", "postgresql://")
        conn = await asyncpg.connect(url)
        try:
            async with conn.transaction():
                await conn.execute("SET LOCAL ROLE trustara_app")
                if setting is not None:
                    await conn.execute("SELECT set_config('app.org_id', $1, true)", str(setting))
                return [await conn.fetchval(f"SELECT count(*) FROM {t} WHERE org_id = $1", org)
                        for t in ("memberships", "invitations", "api_keys")] + [
                    await conn.fetchval("SELECT count(*) FROM orgs WHERE id = $1", org)]
        finally:
            await conn.close()

    assert asyncio.run(as_app_role(None)) == [0, 0, 0, 0]
    assert asyncio.run(as_app_role(other)) == [0, 0, 0, 0]
    assert asyncio.run(as_app_role(org))[0] == 1 and asyncio.run(as_app_role(org))[3] == 1


# ── Rate limits ─────────────────────────────────────────────────────
def test_login_rate_limit(app_client):
    c = _new_client(app_client)
    email = f"rl-{uuid.uuid4().hex[:8]}@example.com"
    statuses = [c.post("/v1/auth/login", json={"email": email, "password": "wrong-password-123"}) for _ in range(11)]
    assert [r.status_code for r in statuses[:10]] == [401] * 10
    last = statuses[10]
    assert last.status_code == 429 and last.json()["code"] == "rate.limited"
    assert int(last.headers["Retry-After"]) > 0 and last.headers["RateLimit-Remaining"] == "0"


# ── Legacy bridge ───────────────────────────────────────────────────
def test_legacy_routes_accept_the_session_cookie_with_csrf(app_client):
    c = _new_client(app_client)
    signup(c)
    assert c.get("/api/projects/").status_code == 200
    token = c.headers.pop("X-CSRF-Token")
    assert c.post("/api/projects/", params={"name": "NoCsrf"}).status_code == 403
    assert c.post("/api/projects/", params={"name": "WithCsrf"}, headers={"X-CSRF-Token": token}).status_code == 200


def test_legacy_bcrypt_hash_upgraded_to_argon2_on_login(app_client):
    import bcrypt

    email = f"legacy-{uuid.uuid4().hex[:8]}@example.com"
    legacy = bcrypt.hashpw(PASSWORD.encode(), bcrypt.gensalt()).decode()
    _sql("INSERT INTO users (email, hashed_password, full_name, email_verified_at) VALUES ($1, $2, 'Old', now())",
         [email, legacy])
    r = _new_client(app_client).post("/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200
    stored = _sql("SELECT hashed_password FROM users WHERE email = $1", [email])[0]["hashed_password"]
    assert stored.startswith("$argon2id$")
    assert len(r.json()["memberships"]) == 1                                     # personal org on first login
