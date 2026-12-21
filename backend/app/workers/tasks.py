"""
Celery tasks (M3-06/07). Each task is a thin wrapper: ``execute`` handles the
job lifecycle, the handler does the work with the engine.

Heavy tasks run in the sandboxed heavy worker (non-root, read-only FS). That
is the only place pickled models are loaded (CLAUDE.md rule 7).
"""

from __future__ import annotations

import asyncio
import hashlib
import io
import json
import uuid
from typing import Any

import pandas as pd
from sqlalchemy import text

from app.core.logging import get_logger
from app.db.tx import tenant_tx
from app.jobs import JobContext, JobFailure, execute
from app.storage import StorageError, get_storage
from app.workers.celery_app import celery_app

logger = get_logger(__name__)

ENGINE_VERSION = "trustara-engine/0.1.0"
MAX_ROWS = 5_000_000


# ── helpers ────────────────────────────────────────────────────────
def read_table(data: bytes, filename: str) -> pd.DataFrame:
    name = filename.lower()
    try:
        if name.endswith(".csv"):
            return pd.read_csv(io.BytesIO(data), na_values=["?", "Null"], keep_default_na=True, low_memory=False)
        if name.endswith(".parquet"):
            return pd.read_parquet(io.BytesIO(data))
        if name.endswith((".xlsx", ".xls")):
            return pd.read_excel(io.BytesIO(data))
    except Exception as exc:
        raise JobFailure("dataset.unreadable", "The file could not be read as a table.") from exc
    raise JobFailure("upload.unsupported_type", "Supported formats: CSV, Parquet, Excel.")


async def _row(sql: str, org_id: uuid.UUID, **params: Any) -> Any:
    async with tenant_tx(org_id=org_id) as conn:
        return (await conn.execute(text(sql), params)).first()


async def _exec(sql: str, org_id: uuid.UUID, **params: Any) -> None:
    async with tenant_tx(org_id=org_id) as conn:
        await conn.execute(text(sql), params)


def load_dataset_frame(ctx: JobContext, dataset_id: uuid.UUID) -> tuple[pd.DataFrame, Any]:
    ds = asyncio.run(_row("""
        SELECT id, filename, storage_key, status, sha256 FROM core.datasets WHERE id = :id AND org_id = :o
    """, ctx.org_id, id=dataset_id, o=ctx.org_id))
    if ds is None or ds.storage_key is None:
        raise JobFailure("resource.not_found", "The dataset no longer exists.")
    try:
        data = get_storage().get_bytes(ds.storage_key)
    except StorageError as exc:
        raise JobFailure("dataset.unreadable", "The uploaded file is missing from storage.") from exc
    # The client declared the hash at registration; verify it here (CPU work stays out of the API).
    if ds.sha256 is not None and hashlib.sha256(data).digest() != bytes(ds.sha256):
        raise JobFailure("validation.failed", "The uploaded file does not match the declared SHA-256.")
    df = read_table(data, ds.filename)
    if len(df) > MAX_ROWS:
        raise JobFailure("dataset.unreadable", f"Datasets are limited to {MAX_ROWS:,} rows.")
    return df, ds


# ── dataset profiling ──────────────────────────────────────────────
def profile_dataset(ctx: JobContext) -> dict[str, Any]:
    import trustara_engine as te
    from trustara_engine.data.health import DataHealthChecker

    dataset_id = uuid.UUID(ctx.params["dataset_id"])
    try:
        ctx.progress(5, "reading")
        df, ds = load_dataset_frame(ctx, dataset_id)
        ctx.check_cancelled()
        ctx.progress(40, "profiling")
        profile = te.profile(df)
        ctx.check_cancelled()
        ctx.progress(70, "health checks")
        health = DataHealthChecker().analyze_full_health(df.copy())
        profile["health"] = json.loads(json.dumps(health, default=str))
        schema = [{"name": c["name"], "dtype": c["dtype"], "semantic_type": c["kind"]} for c in profile["column_profiles"]]
        asyncio.run(_save_profile(ctx.org_id, dataset_id, profile, schema, health.get("overall_score"), df))
        return {"dataset_id": str(dataset_id), "rows": profile["rows"], "columns": profile["columns"]}
    except JobFailure as exc:
        asyncio.run(_exec("UPDATE core.datasets SET status = 'failed', error = CAST(:e AS jsonb) WHERE id = :id",
                          ctx.org_id, id=dataset_id, e=json.dumps({"code": exc.code, "message": exc.message})))
        raise


async def _save_profile(org_id: uuid.UUID, dataset_id: uuid.UUID, profile: dict[str, Any],
                        schema: list[dict[str, str]], health_score: Any, df: pd.DataFrame) -> None:
    from app.core.ids import uuid7

    import trustara_engine as te

    async with tenant_tx(org_id=org_id) as conn:
        await conn.execute(text("""
            INSERT INTO core.dataset_profiles (id, org_id, dataset_id, engine_version, profile, legacy_health_score)
            VALUES (:id, :o, :d, :v, CAST(:p AS jsonb), :h)
            ON CONFLICT (dataset_id) DO UPDATE SET profile = EXCLUDED.profile, engine_version = EXCLUDED.engine_version,
                legacy_health_score = EXCLUDED.legacy_health_score, created_at = now()
        """), {"id": uuid7(), "o": org_id, "d": dataset_id, "v": ENGINE_VERSION,
               "p": te.canonical_json(profile).decode(), "h": int(health_score) if health_score is not None else None})
        await conn.execute(text("""
            UPDATE core.datasets SET status = 'ready', rows = :r, columns = :c, schema = CAST(:s AS jsonb),
                   fingerprint = :f, error = NULL WHERE id = :id
        """), {"r": profile["rows"], "c": profile["columns"], "s": json.dumps(schema), "f": profile["fingerprint"],
               "id": dataset_id})
        # Bridge period: make the upload visible to the legacy analysis pages.
        from app.services.bridge import register_legacy_dataset

        await register_legacy_dataset(conn, dataset_id, df)


# ── model versions ─────────────────────────────────────────────────
ADAPTER_FORMAT = {"sklearn_joblib": "sklearn_joblib", "xgboost_json": "xgboost_json",
                  "lightgbm_text": "lightgbm_text", "onnx": "onnx"}


def validate_model_version(ctx: JobContext) -> dict[str, Any]:
    """Load an uploaded model with the right adapter and record its feature schema."""
    from trustara_engine.models.adapters import UnsupportedFormat, load_model

    version_id = uuid.UUID(ctx.params["model_version_id"])
    mv = asyncio.run(_row("SELECT id, format, storage_key, feature_schema, sha256 FROM core.model_versions WHERE id = :id",
                          ctx.org_id, id=version_id))
    if mv is None:
        raise JobFailure("resource.not_found", "The model version no longer exists.")
    try:
        ctx.progress(10, "loading")
        data = get_storage().get_bytes(mv.storage_key)
        if mv.sha256 is not None and hashlib.sha256(data).digest() != bytes(mv.sha256):
            raise UnsupportedFormat("the uploaded file does not match the declared SHA-256")
        declared = [f["name"] for f in (mv.feature_schema or [])] or None
        # Pickles are loaded only here, in the sandboxed heavy worker.
        adapter = load_model(ADAPTER_FORMAT[mv.format], data, feature_names=declared,
                             allow_pickle=(mv.format == "sklearn_joblib"))
        schema = [{"name": n} for n in adapter.feature_names]
        sha = hashlib.sha256(data).digest()
        asyncio.run(_exec("""
            UPDATE core.model_versions SET status = 'ready', feature_schema = CAST(:fs AS jsonb), sha256 = :sha,
                   error = NULL WHERE id = :id
        """, ctx.org_id, fs=json.dumps(schema), sha=sha, id=version_id))
        return {"model_version_id": str(version_id), "features": len(schema)}
    except (UnsupportedFormat, StorageError) as exc:
        msg = str(exc) if isinstance(exc, UnsupportedFormat) else "The uploaded model file is missing."
        asyncio.run(_exec("UPDATE core.model_versions SET status = 'failed', error = CAST(:e AS jsonb) WHERE id = :id",
                          ctx.org_id, id=version_id, e=json.dumps({"code": "model.unsupported_format", "message": msg})))
        raise JobFailure("model.unsupported_format", msg) from exc


def train_model_version(ctx: JobContext) -> dict[str, Any]:
    """Train on a dataset with the engine; store the fitted pipeline envelope-encrypted."""
    import joblib

    import trustara_engine as te
    from app.core.ids import uuid7
    from app.storage.envelope import seal

    version_id = uuid.UUID(ctx.params["model_version_id"])
    spec = ctx.params["spec"]
    try:
        ctx.progress(5, "reading")
        df, _ = load_dataset_frame(ctx, uuid.UUID(ctx.params["dataset_id"]))
        ctx.check_cancelled()
        ctx.progress(30, "training")
        try:
            trained = te.train(df, te.TrainSpec(target=spec["target"], features=tuple(spec["features"]) if spec.get("features") else None,
                                                algorithm=spec.get("algorithm", "random_forest"),
                                                test_size=float(spec.get("test_size", 0.2)), seed=int(spec.get("seed", 42))))
        except ValueError as exc:
            raise JobFailure("validation.failed", str(exc)) from exc
        ctx.check_cancelled()
        ctx.progress(85, "saving")
        buf = io.BytesIO()
        joblib.dump(trained.pipeline, buf)
        raw = buf.getvalue()
        sealed = seal(raw, str(version_id).encode())
        key_id = uuid7()
        storage_key = f"org/{ctx.org_id}/models/{version_id}/pipeline.joblib.enc"
        get_storage().put_bytes(storage_key, sealed.ciphertext)
        schema = [{"name": f, "dtype": str(df[f].dtype)} for f in trained.features]
        asyncio.run(_finish_training(ctx.org_id, version_id, key_id, sealed.wrapped_key, storage_key,
                                     hashlib.sha256(raw).digest(), schema, trained.summary()))
        return {"model_version_id": str(version_id), "metrics": trained.metrics}
    except JobFailure as exc:
        asyncio.run(_exec("UPDATE core.model_versions SET status = 'failed', error = CAST(:e AS jsonb) WHERE id = :id",
                          ctx.org_id, id=version_id, e=json.dumps({"code": exc.code, "message": exc.message})))
        raise


async def _finish_training(org_id: uuid.UUID, version_id: uuid.UUID, key_id: uuid.UUID, wrapped: bytes,
                           storage_key: str, sha: bytes, schema: list[dict[str, str]], summary: dict[str, Any]) -> None:
    import trustara_engine as te

    async with tenant_tx(org_id=org_id) as conn:
        await conn.execute(text("INSERT INTO core.data_keys (id, org_id, wrapped_key) VALUES (:id, :o, :w)"),
                           {"id": key_id, "o": org_id, "w": wrapped})
        await conn.execute(text("""
            UPDATE core.model_versions SET status = 'ready', storage_key = :k, sha256 = :sha, data_key_id = :dk,
                   feature_schema = CAST(:fs AS jsonb), metrics = CAST(:m AS jsonb), error = NULL WHERE id = :id
        """), {"k": storage_key, "sha": sha, "dk": key_id, "fs": json.dumps(schema),
               "m": te.canonical_json(summary).decode(), "id": version_id})


# ── Celery entry points ────────────────────────────────────────────
@celery_app.task(name="trustara.heavy.profile_dataset")
def profile_dataset_task(job_id: str, org_id: str) -> str:
    return execute(job_id, org_id, profile_dataset)


@celery_app.task(name="trustara.heavy.validate_model_version")
def validate_model_version_task(job_id: str, org_id: str) -> str:
    return execute(job_id, org_id, validate_model_version)


@celery_app.task(name="trustara.heavy.train_model_version")
def train_model_version_task(job_id: str, org_id: str) -> str:
    return execute(job_id, org_id, train_model_version)


@celery_app.task(name="trustara.light.purge_idempotency_records")
def purge_idempotency_records() -> int:
    async def run() -> int:
        async with tenant_tx() as conn:
            result = await conn.execute(text("DELETE FROM idempotency_records WHERE created_at < now() - interval '24 hours'"))
            return int(result.rowcount or 0)
    return asyncio.run(run())
