"""Run Alembic migrations programmatically (startup and tooling)."""

from pathlib import Path

from alembic import command
from alembic.config import Config

BACKEND_DIR = Path(__file__).resolve().parents[2]


def alembic_config() -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    return cfg


def upgrade_to_head() -> None:
    """Blocking; call from a worker thread in async code."""
    command.upgrade(alembic_config(), "head")
