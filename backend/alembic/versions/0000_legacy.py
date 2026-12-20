"""Baseline: the legacy schema as it stood at M1-05 (formerly database/schema.sql).

Idempotent (IF NOT EXISTS / DROP TRIGGER IF EXISTS), so it also applies
cleanly to databases created by the old init_db() splitter. Released
migrations are never edited; schema changes go in new revisions.

Revision ID: 0000_legacy
Revises:
Create Date: 2026-12-20
"""
from pathlib import Path

from alembic import op
from sqlalchemy.util import await_only

revision = "0000_legacy"
down_revision = None
branch_labels = None
depends_on = None

_SQL = Path(__file__).with_name("0000_legacy.sql")


def upgrade() -> None:
    # asyncpg runs a multi-statement script (including $$-quoted function
    # bodies) natively when it is sent without parameters, inside the
    # migration's transaction.
    raw = op.get_bind().connection.driver_connection
    await_only(raw.execute(_SQL.read_text(encoding="utf-8")))


def downgrade() -> None:
    raise NotImplementedError("The baseline cannot be downgraded; restore from a backup instead.")
