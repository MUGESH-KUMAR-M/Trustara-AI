"""
Background jobs (M3-06): rows in core.jobs, executed by Celery workers.

API side (async):   job = await enqueue(org_id, kind, params, user_id=..., ref=(type, id))
                    await request_cancel(org_id, job_id)
Worker side (sync): execute(job_id, org_id, handler)   # handler(ctx) -> result dict

Lifecycle: queued → running → succeeded | failed | cancelled.
Cancellation: the flag is set in the row and the Celery task is revoked; a
running handler stops at its next ``ctx.check_cancelled()``.
"""

from __future__ import annotations

import asyncio
import json
import time
import uuid
from dataclasses import dataclass
from typing import Any, Callable

from sqlalchemy import text

from app.core.ids import uuid7
from app.core.logging import get_logger
from app.db.tx import tenant_tx

logger = get_logger(__name__)

# kind -> (celery task name, queue)
KINDS: dict[str, tuple[str, str]] = {
    "dataset.profile": ("trustara.heavy.profile_dataset", "heavy"),
    "model.validate": ("trustara.heavy.validate_model_version", "heavy"),
    "model.train": ("trustara.heavy.train_model_version", "heavy"),
}

TERMINAL = frozenset({"succeeded", "failed", "cancelled"})


class JobCancelled(Exception):
    pass


class JobFailure(Exception):
    """An expected failure with a stable code and a user-safe message."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


# ── API side ───────────────────────────────────────────────────────
JOB_COLUMNS = ("id, kind, status, progress, stage, params, result, error, ref_type, ref_id, created_at, "
               "started_at, finished_at, cancel_requested")


async def enqueue(org_id: uuid.UUID, kind: str, params: dict[str, Any], *, user_id: int | None,
                  ref: tuple[str, uuid.UUID] | None = None) -> uuid.UUID:
    from app.workers.celery_app import celery_app

    task_name, queue = KINDS[kind]
    job_id = uuid7()
    async with tenant_tx(org_id=org_id) as conn:
        await conn.execute(text("""
            INSERT INTO core.jobs (id, org_id, kind, params, created_by, ref_type, ref_id, celery_task_id)
            VALUES (:id, :o, :k, CAST(:p AS jsonb), :u, :rt, :ri, :tid)
        """), {"id": job_id, "o": org_id, "k": kind, "p": json.dumps(params), "u": user_id,
               "rt": ref[0] if ref else None, "ri": ref[1] if ref else None, "tid": str(job_id)})
    # Publishing is a blocking Redis call: keep it off the event loop.
    await asyncio.to_thread(celery_app.send_task, task_name, args=[str(job_id), str(org_id)],
                            task_id=str(job_id), queue=queue)
    return job_id


async def get_job(org_id: uuid.UUID, job_id: uuid.UUID) -> Any:
    async with tenant_tx(org_id=org_id) as conn:
        return (await conn.execute(text(f"SELECT {JOB_COLUMNS} FROM core.jobs WHERE id = :id AND org_id = :o"),
                                   {"id": job_id, "o": org_id})).first()


async def request_cancel(org_id: uuid.UUID, job_id: uuid.UUID) -> Any:
    from app.workers.celery_app import celery_app

    async with tenant_tx(org_id=org_id) as conn:
        row = (await conn.execute(text("""
            UPDATE core.jobs SET cancel_requested = true,
                   status = CASE WHEN status = 'queued' THEN 'cancelled' ELSE status END,
                   finished_at = CASE WHEN status = 'queued' THEN now() ELSE finished_at END
            WHERE id = :id AND org_id = :o RETURNING status
        """), {"id": job_id, "o": org_id})).first()
    if row is not None:
        await asyncio.to_thread(celery_app.control.revoke, str(job_id))
    return await get_job(org_id, job_id)


# ── Worker side ────────────────────────────────────────────────────
@dataclass
class JobContext:
    job_id: uuid.UUID
    org_id: uuid.UUID
    params: dict[str, Any]
    created_by: int | None
    _last_check: float = 0.0
    _last_progress: float = 0.0

    def progress(self, percent: int, stage: str | None = None) -> None:
        """Record progress (throttled to one write per 0.5 s unless the stage changes)."""
        now = time.monotonic()
        if stage is None and now - self._last_progress < 0.5:
            return
        self._last_progress = now
        asyncio.run(_update(self.org_id, self.job_id, progress=max(0, min(100, percent)), stage=stage))

    def check_cancelled(self) -> None:
        """Raise JobCancelled if cancellation was requested (checks at most once per second)."""
        now = time.monotonic()
        if now - self._last_check < 1.0:
            return
        self._last_check = now
        if asyncio.run(_cancel_requested(self.org_id, self.job_id)):
            raise JobCancelled()


async def _update(org_id: uuid.UUID, job_id: uuid.UUID, **fields: Any) -> None:
    sets = ", ".join(f"{k} = COALESCE(:{k}, {k})" for k in fields)
    async with tenant_tx(org_id=org_id) as conn:
        await conn.execute(text(f"UPDATE core.jobs SET {sets} WHERE id = :id"), {**fields, "id": job_id})


async def _cancel_requested(org_id: uuid.UUID, job_id: uuid.UUID) -> bool:
    async with tenant_tx(org_id=org_id) as conn:
        return bool((await conn.execute(text("SELECT cancel_requested FROM core.jobs WHERE id = :id"),
                                        {"id": job_id})).scalar())


async def _start(org_id: uuid.UUID, job_id: uuid.UUID) -> Any:
    async with tenant_tx(org_id=org_id) as conn:
        return (await conn.execute(text("""
            UPDATE core.jobs SET status = 'running', started_at = now(), attempts = attempts + 1, stage = 'starting'
            WHERE id = :id AND status IN ('queued', 'running') AND NOT cancel_requested
            RETURNING params, created_by
        """), {"id": job_id})).first()


async def _finish(org_id: uuid.UUID, job_id: uuid.UUID, status: str, result: dict[str, Any] | None,
                  error: dict[str, str] | None) -> None:
    async with tenant_tx(org_id=org_id) as conn:
        await conn.execute(text("""
            UPDATE core.jobs SET status = :s, finished_at = now(), result = CAST(:r AS jsonb),
                   error = CAST(:e AS jsonb), progress = CASE WHEN :s = 'succeeded' THEN 100 ELSE progress END,
                   stage = :s
            WHERE id = :id
        """), {"s": status, "r": json.dumps(result) if result is not None else None,
               "e": json.dumps(error) if error is not None else None, "id": job_id})


def execute(job_id: str, org_id: str, handler: Callable[[JobContext], dict[str, Any] | None]) -> str:
    """Run one job through its lifecycle. Returns the final status."""
    jid, oid = uuid.UUID(job_id), uuid.UUID(org_id)
    started = asyncio.run(_start(oid, jid))
    if started is None:                                   # cancelled before it started, or already done
        logger.info("job_skipped", job_id=job_id)
        return "skipped"
    ctx = JobContext(jid, oid, dict(started.params or {}), started.created_by)
    try:
        result = handler(ctx)
    except JobCancelled:
        asyncio.run(_finish(oid, jid, "cancelled", None, None))
        return "cancelled"
    except JobFailure as exc:
        asyncio.run(_finish(oid, jid, "failed", None, {"code": exc.code, "message": exc.message}))
        return "failed"
    except Exception:
        logger.exception("job_crashed", job_id=job_id)
        asyncio.run(_finish(oid, jid, "failed", None, {"code": "internal.error",
                                                       "message": "The job failed unexpectedly."}))
        return "failed"
    asyncio.run(_finish(oid, jid, "succeeded", result or {}, None))
    return "succeeded"
