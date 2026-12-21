"""Record the declared size of uploaded model artifacts (checked on :complete).

Revision ID: 0003_model_version_size
Revises: 0002_v1_data
Create Date: 2026-12-21
"""
from alembic import op

revision = "0003_model_version_size"
down_revision = "0002_v1_data"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE core.model_versions ADD COLUMN size_bytes bigint CHECK (size_bytes >= 0)")


def downgrade() -> None:
    op.execute("ALTER TABLE core.model_versions DROP COLUMN size_bytes")
