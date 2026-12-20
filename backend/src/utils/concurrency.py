"""
Off-loading helpers for CPU-bound work.

The API is served by a single uvicorn worker. Model training, SHAP
explanation and data cleaning are synchronous, CPU-bound and can run for
minutes. Called directly from an `async def` handler they block the event
loop, so *every* other user's request — including health probes — stalls
until they finish.

`run_cpu_bound` moves that work onto a worker thread. The loop stays
responsive and concurrent users are isolated from each other. The pool is
deliberately small: these tasks are memory-hungry (a full DataFrame plus a
fitted model each), so unbounded concurrency would exhaust the pod's
memory limit before it exhausted the CPU.
"""

from __future__ import annotations

import asyncio
import functools
import logging
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")

# Bounded on purpose - see the module docstring.
MAX_CPU_WORKERS = int(os.getenv("CPU_WORKER_THREADS", "4"))

_executor: ThreadPoolExecutor | None = None
_executor_lock = threading.Lock()


def _get_executor() -> ThreadPoolExecutor:
    """The shared pool, created on first use and again after a shutdown
    (a second application lifespan in the same process must still work)."""
    global _executor
    with _executor_lock:
        if _executor is None:
            _executor = ThreadPoolExecutor(max_workers=MAX_CPU_WORKERS, thread_name_prefix="trustai-cpu")
        return _executor

# Caps how many heavy jobs may be in flight at once, queueing the rest so a
# burst of training requests cannot exhaust memory.
_slots = asyncio.Semaphore(MAX_CPU_WORKERS)


async def run_cpu_bound(func: Callable[..., T], *args: Any, **kwargs: Any) -> T:
    """
    Run a blocking, CPU-bound callable without stalling the event loop.

    Usage:
        results = await run_cpu_bound(builder.auto_build, X, y, test_size=0.2)
    """
    loop = asyncio.get_running_loop()
    call = functools.partial(func, *args, **kwargs)
    async with _slots:
        return await loop.run_in_executor(_get_executor(), call)


def shutdown_executor(wait: bool = True) -> None:
    """Drain the pool on application shutdown."""
    global _executor
    with _executor_lock:
        pool, _executor = _executor, None
    if pool is not None:
        logger.info("Shutting down CPU worker pool")
        pool.shutdown(wait=wait)
