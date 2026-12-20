-- 0001_v1_core: identity and tenancy (docs/05 §3.1, task M2-01, RLS from M2-08).
--
-- The legacy integer users.id stays the primary key until the M3 backfill;
-- users.uid is the public identifier (rendered as usr_…).

CREATE EXTENSION IF NOT EXISTS citext;

-- ── users: new columns ──────────────────────────────────────────────
ALTER TABLE users ADD COLUMN IF NOT EXISTS uid uuid;
UPDATE users SET uid = gen_random_uuid() WHERE uid IS NULL;
ALTER TABLE users ALTER COLUMN uid SET NOT NULL;
ALTER TABLE users ALTER COLUMN uid SET DEFAULT gen_random_uuid();
CREATE UNIQUE INDEX IF NOT EXISTS ux_users_uid ON users(uid);
ALTER TABLE users ADD COLUMN IF NOT EXISTS email_verified_at timestamptz;
ALTER TABLE users ADD COLUMN IF NOT EXISTS locale text NOT NULL DEFAULT 'en';
ALTER TABLE users ADD COLUMN IF NOT EXISTS mfa_totp_secret_enc bytea;
ALTER TABLE users ADD COLUMN IF NOT EXISTS mfa_pending_secret_enc bytea;
ALTER TABLE users ADD COLUMN IF NOT EXISTS mfa_recovery_hashes text[];
ALTER TABLE users ADD COLUMN IF NOT EXISTS is_platform_admin boolean NOT NULL DEFAULT false;
ALTER TABLE users ADD COLUMN IF NOT EXISTS last_login_at timestamptz;
ALTER TABLE users ADD COLUMN IF NOT EXISTS deleted_at timestamptz;
-- Accounts created before email verification existed are grandfathered.
UPDATE users SET email_verified_at = COALESCE(created_at, now()) WHERE email_verified_at IS NULL;
-- Case-insensitive uniqueness without changing the legacy column type.
CREATE UNIQUE INDEX IF NOT EXISTS ux_users_email_lower ON users (lower(email));

-- ── sessions ────────────────────────────────────────────────────────
CREATE TABLE sessions (
    id uuid PRIMARY KEY,
    user_id integer NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash bytea NOT NULL UNIQUE,
    csrf_hash bytea NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    last_seen_at timestamptz NOT NULL DEFAULT now(),
    rotated_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL,
    idle_expires_at timestamptz NOT NULL,
    ip inet,
    user_agent text,
    revoked_at timestamptz
);
CREATE INDEX ix_sessions_user ON sessions(user_id);

-- ── email_tokens ────────────────────────────────────────────────────
CREATE TABLE email_tokens (
    id uuid PRIMARY KEY,
    user_id integer NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    purpose text NOT NULL CHECK (purpose IN ('verify_email', 'password_reset')),
    token_hash bytea NOT NULL UNIQUE,
    created_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL,
    used_at timestamptz
);
CREATE INDEX ix_email_tokens_user ON email_tokens(user_id);

-- ── orgs ────────────────────────────────────────────────────────────
CREATE TABLE orgs (
    id uuid PRIMARY KEY,
    name text NOT NULL CHECK (char_length(name) BETWEEN 2 AND 120),
    slug citext NOT NULL UNIQUE,
    region text NOT NULL CHECK (region IN ('in', 'eu', 'us')),
    plan text NOT NULL DEFAULT 'free' CHECK (plan IN ('free', 'starter', 'pro', 'enterprise')),
    default_locale text NOT NULL DEFAULT 'en',
    llm_mode text NOT NULL DEFAULT 'off' CHECK (llm_mode IN ('off', 'local_only', 'any')),
    retention_days integer NOT NULL DEFAULT 730 CHECK (retention_days BETWEEN 30 AND 3650),
    settings jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    deleted_at timestamptz
);

CREATE FUNCTION orgs_region_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.region IS DISTINCT FROM OLD.region THEN
        RAISE EXCEPTION 'org region is immutable' USING ERRCODE = 'check_violation';
    END IF;
    NEW.updated_at = now();
    RETURN NEW;
END;
$$;
CREATE TRIGGER trg_orgs_region_immutable BEFORE UPDATE ON orgs
    FOR EACH ROW EXECUTE FUNCTION orgs_region_immutable();

-- ── memberships ─────────────────────────────────────────────────────
CREATE TABLE memberships (
    org_id uuid NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    user_id integer NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    role text NOT NULL CHECK (role IN ('owner', 'admin', 'builder', 'reviewer', 'viewer')),
    invited_by integer REFERENCES users(id) ON DELETE SET NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (org_id, user_id)
);
CREATE INDEX ix_memberships_user ON memberships(user_id);

-- An org must always keep at least one owner. Deleting the org itself
-- (cascade) is allowed: by then the org row is already gone.
CREATE FUNCTION memberships_keep_last_owner() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.role = 'owner' AND (TG_OP = 'DELETE' OR NEW.role <> 'owner') THEN
        IF EXISTS (SELECT 1 FROM orgs WHERE id = OLD.org_id) AND NOT EXISTS (
            SELECT 1 FROM memberships
            WHERE org_id = OLD.org_id AND role = 'owner' AND user_id <> OLD.user_id
        ) THEN
            RAISE EXCEPTION 'cannot remove or demote the last owner' USING ERRCODE = 'P0001', HINT = 'last_owner';
        END IF;
    END IF;
    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER trg_memberships_keep_last_owner BEFORE UPDATE OR DELETE ON memberships
    FOR EACH ROW EXECUTE FUNCTION memberships_keep_last_owner();

-- ── invitations ─────────────────────────────────────────────────────
CREATE TABLE invitations (
    id uuid PRIMARY KEY,
    org_id uuid NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    email citext NOT NULL,
    role text NOT NULL CHECK (role IN ('admin', 'builder', 'reviewer', 'viewer')),
    token_hash bytea NOT NULL UNIQUE,
    invited_by integer REFERENCES users(id) ON DELETE SET NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL,
    accepted_at timestamptz
);
CREATE INDEX ix_invitations_org ON invitations(org_id);

-- ── api_keys ────────────────────────────────────────────────────────
CREATE TABLE api_keys (
    id uuid PRIMARY KEY,
    org_id uuid NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    created_by integer REFERENCES users(id) ON DELETE SET NULL,
    name text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 120),
    prefix text NOT NULL,
    secret_hash bytea NOT NULL UNIQUE,
    scopes text[] NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    last_used_at timestamptz,
    expires_at timestamptz,
    revoked_at timestamptz
);
CREATE INDEX ix_api_keys_org ON api_keys(org_id);

-- ── idempotency_records ─────────────────────────────────────────────
CREATE TABLE idempotency_records (
    scope text NOT NULL,              -- 'usr:<uid>' or 'key:<id>'
    key text NOT NULL CHECK (char_length(key) BETWEEN 1 AND 64),
    method text NOT NULL,
    path text NOT NULL,
    request_hash bytea NOT NULL,
    response_status integer NOT NULL,
    response_body jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (scope, key)
);
CREATE INDEX ix_idempotency_created ON idempotency_records(created_at);

-- ── Row-level security (M2-08) ──────────────────────────────────────
-- The application should connect as a role that is a member of
-- trustara_app (not the table owner, which bypasses RLS). Each request sets
-- `SET LOCAL app.org_id` / `app.user_id`; with no setting, no tenant row is visible.
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'trustara_app') THEN
        CREATE ROLE trustara_app NOLOGIN;
    END IF;
END;
$$;

CREATE FUNCTION app_current_org() RETURNS uuid LANGUAGE sql STABLE AS $$
    SELECT NULLIF(current_setting('app.org_id', true), '')::uuid
$$;
CREATE FUNCTION app_current_user() RETURNS integer LANGUAGE sql STABLE AS $$
    SELECT NULLIF(current_setting('app.user_id', true), '')::integer
$$;

ALTER TABLE orgs ENABLE ROW LEVEL SECURITY;
CREATE POLICY orgs_tenant ON orgs USING (
    id = app_current_org()
    OR EXISTS (SELECT 1 FROM memberships m WHERE m.org_id = orgs.id AND m.user_id = app_current_user())
);

ALTER TABLE memberships ENABLE ROW LEVEL SECURITY;
CREATE POLICY memberships_tenant ON memberships USING (
    org_id = app_current_org() OR user_id = app_current_user()
);

ALTER TABLE invitations ENABLE ROW LEVEL SECURITY;
CREATE POLICY invitations_tenant ON invitations USING (org_id = app_current_org());

ALTER TABLE api_keys ENABLE ROW LEVEL SECURITY;
CREATE POLICY api_keys_tenant ON api_keys USING (org_id = app_current_org());

GRANT SELECT, INSERT, UPDATE, DELETE ON users, sessions, email_tokens, orgs, memberships,
    invitations, api_keys, idempotency_records TO trustara_app;
GRANT USAGE ON SEQUENCE users_id_seq TO trustara_app;

-- Token lookups happen before the org is known; these definer functions are
-- the only way past RLS, and they return a row only for an exact hash match.
CREATE FUNCTION auth_find_api_key(p_hash bytea)
RETURNS TABLE (id uuid, org_id uuid, created_by integer, scopes text[], expires_at timestamptz,
               revoked_at timestamptz, last_used_at timestamptz)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS $$
    SELECT k.id, k.org_id, k.created_by, k.scopes, k.expires_at, k.revoked_at, k.last_used_at
    FROM api_keys k WHERE k.secret_hash = p_hash
$$;

CREATE FUNCTION auth_find_invitation(p_hash bytea)
RETURNS TABLE (id uuid, org_id uuid, email citext, role text, invited_by integer,
               expires_at timestamptz, accepted_at timestamptz)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS $$
    SELECT i.id, i.org_id, i.email, i.role, i.invited_by, i.expires_at, i.accepted_at
    FROM invitations i WHERE i.token_hash = p_hash
$$;
REVOKE ALL ON FUNCTION auth_find_api_key(bytea), auth_find_invitation(bytea) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION auth_find_api_key(bytea), auth_find_invitation(bytea) TO trustara_app;
