"""Projects, datasets, profiles, models, model versions, jobs, data keys, usage
events and alerts in schema `core`, with row-level security (M3-05).

Revision ID: 0002_v1_data
Revises: 0001_v1_core
Create Date: 2026-12-20
"""
from pathlib import Path

from alembic import op
from sqlalchemy.util import await_only

revision = "0002_v1_data"
down_revision = "0001_v1_core"
branch_labels = None
depends_on = None


def upgrade() -> None:
    raw = op.get_bind().connection.driver_connection
    await_only(raw.execute(Path(__file__).with_name("0002_v1_data.sql").read_text(encoding="utf-8")))


def downgrade() -> None:
    raw = op.get_bind().connection.driver_connection
    await_only(raw.execute("DROP SCHEMA IF EXISTS core CASCADE"))
