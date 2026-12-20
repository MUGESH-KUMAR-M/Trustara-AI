"""Identity and tenancy: sessions, email tokens, orgs, memberships,
invitations, API keys, idempotency records, row-level security (M2-01, M2-08).

Revision ID: 0001_v1_core
Revises: 0000_legacy
Create Date: 2026-12-20
"""
from pathlib import Path

from alembic import op
from sqlalchemy.util import await_only

revision = "0001_v1_core"
down_revision = "0000_legacy"
branch_labels = None
depends_on = None

_SQL = Path(__file__).with_name("0001_v1_core.sql")


def upgrade() -> None:
    raw = op.get_bind().connection.driver_connection
    await_only(raw.execute(_SQL.read_text(encoding="utf-8")))


def downgrade() -> None:
    raw = op.get_bind().connection.driver_connection
    await_only(raw.execute("""
        DROP FUNCTION IF EXISTS auth_find_invitation(bytea), auth_find_api_key(bytea);
        DROP TABLE IF EXISTS idempotency_records, api_keys, invitations, memberships, orgs,
            email_tokens, sessions CASCADE;
        DROP FUNCTION IF EXISTS memberships_keep_last_owner(), orgs_region_immutable(),
            app_current_org(), app_current_user();
        DROP INDEX IF EXISTS ux_users_email_lower, ux_users_uid;
        ALTER TABLE users DROP COLUMN IF EXISTS uid, DROP COLUMN IF EXISTS email_verified_at,
            DROP COLUMN IF EXISTS locale, DROP COLUMN IF EXISTS mfa_totp_secret_enc,
            DROP COLUMN IF EXISTS mfa_pending_secret_enc, DROP COLUMN IF EXISTS mfa_recovery_hashes,
            DROP COLUMN IF EXISTS is_platform_admin, DROP COLUMN IF EXISTS last_login_at,
            DROP COLUMN IF EXISTS deleted_at;
    """))
