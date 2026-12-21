"""
Transactions with tenant context (M2-08).

    async with tenant_tx(org_id=org.id, user_id=user.id) as conn:
        await conn.execute(text("SELECT ..."), {...})

Sets `app.org_id` / `app.user_id` with set_config(..., is_local=true), the
parameterised form of SET LOCAL, so row-level security policies see them for
exactly this transaction.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from app.db.db_manager import engine as _api_engine

_engine: AsyncEngine = _api_engine


def use_engine(new: AsyncEngine) -> None:
    """Workers call this once per process: each task runs in its own event loop,
    so they use a NullPool engine instead of the API's pooled one."""
    global _engine
    _engine = new


def current_engine() -> AsyncEngine:
    return _engine


@asynccontextmanager
async def tenant_tx(org_id: uuid.UUID | None = None, user_id: int | None = None) -> AsyncIterator[AsyncConnection]:
    async with _engine.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.org_id', :org, true), set_config('app.user_id', :usr, true)"),
            {"org": str(org_id) if org_id else "", "usr": str(user_id) if user_id is not None else ""},
        )
        yield conn
