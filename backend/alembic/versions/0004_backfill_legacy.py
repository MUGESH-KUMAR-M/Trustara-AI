"""Backfill: personal orgs for legacy users, legacy projects into core.projects (M3-08).

Revision ID: 0004_backfill_legacy
Revises: 0003_model_version_size
Create Date: 2026-12-21
"""
from pathlib import Path

from alembic import op
from sqlalchemy.util import await_only

revision = "0004_backfill_legacy"
down_revision = "0003_model_version_size"
branch_labels = None
depends_on = None


def upgrade() -> None:
    raw = op.get_bind().connection.driver_connection
    await_only(raw.execute(Path(__file__).with_name("0004_backfill_legacy.sql").read_text(encoding="utf-8")))


def downgrade() -> None:
    # Backfilled rows are left in place (they are real data now); only the column goes.
    op.execute("ALTER TABLE core.datasets DROP COLUMN IF EXISTS legacy_file_id")
