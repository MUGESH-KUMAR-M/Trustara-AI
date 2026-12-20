"""
Alembic environment.

* The URL comes from app.config and runs on asyncpg (Apache-2.0), the same
  driver the API uses; no LGPL psycopg2 dependency.
* A transaction-level advisory lock serialises concurrent `upgrade` runs, so
  several API replicas starting at once cannot race on DDL.
"""

import asyncio

from alembic import context
from sqlalchemy import Connection, pool, text
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import get_settings

MIGRATION_LOCK_ID = 7_274_740_001  # arbitrary, constant across releases


def _url() -> str:
    override = context.config.get_main_option("sqlalchemy.url")
    url = override or get_settings().database_url
    if not url:
        raise RuntimeError("No database configured: set DATABASE_URL (see .env.example)")
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
    return url


def run_migrations_offline() -> None:
    context.configure(url=_url(), literal_binds=True, dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()


def _do_run(connection: Connection) -> None:
    context.configure(connection=connection, transaction_per_migration=False)
    with context.begin_transaction():
        connection.execute(text("SELECT pg_advisory_xact_lock(:id)"), {"id": MIGRATION_LOCK_ID})
        context.run_migrations()


async def run_migrations_online() -> None:
    engine = create_async_engine(_url(), poolclass=pool.NullPool)
    try:
        async with engine.connect() as connection:
            await connection.run_sync(_do_run)
    finally:
        await engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
