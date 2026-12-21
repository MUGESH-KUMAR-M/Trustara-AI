"""
Celery application (M3-06).

Queues: ``heavy`` (training, profiling, SHAP, pickle loading — sandboxed
container), ``light`` (bookkeeping), ``llm`` (prose generation, later).

Run:  celery -A app.workers.celery_app worker -Q heavy -c 2
      celery -A app.workers.celery_app worker -Q light,llm -c 4
      celery -A app.workers.celery_app beat
"""

from __future__ import annotations

from celery import Celery
from celery.schedules import crontab
from celery.signals import worker_process_init

from app.config import get_settings

settings = get_settings()

celery_app = Celery("trustara", broker=settings.REDIS_URL, include=["app.workers.tasks"])
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_backend=None,                     # job state lives in core.jobs, not in Celery
    task_ignore_result=True,
    task_acks_late=True,                     # a crashed worker re-delivers instead of losing the job
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,            # long jobs: do not hoard messages
    task_default_queue="light",
    task_routes={
        "trustara.heavy.*": {"queue": "heavy"},
        "trustara.light.*": {"queue": "light"},
        "trustara.llm.*": {"queue": "llm"},
    },
    broker_connection_retry_on_startup=True,
    beat_schedule={
        "purge-idempotency-records": {
            "task": "trustara.light.purge_idempotency_records",
            "schedule": crontab(minute=17),           # hourly
        },
    },
)


@worker_process_init.connect
def _per_process_engine(**_: object) -> None:
    """Each worker process gets its own NullPool engine (one event loop per task)."""
    from sqlalchemy.ext.asyncio import create_async_engine
    from sqlalchemy.pool import NullPool

    from app.db.db_manager import DATABASE_URL
    from app.db.tx import use_engine

    use_engine(create_async_engine(DATABASE_URL, poolclass=NullPool))
