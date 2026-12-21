"""
/v1 projects, datasets, models, model versions and jobs (M3-07).

Uploads never pass through the API: the client registers the file, PUTs it
to a presigned URL, then calls ``:complete``; a worker verifies the hash and
profiles (datasets) or validates (models) it. Anything CPU-heavy is a job.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.auth.deps import OrgContext, require
from app.auth.rbac import Perm
from app.config import get_settings
from app.core.ids import InvalidId, decode, encode, uuid7
from app.core.problems import Problem
from app.db.tx import tenant_tx
from app.jobs import enqueue, get_job, request_cancel
from app.storage import get_storage

router = APIRouter(tags=["projects"])

CONTENT_TYPES = {
    "text/csv": "csv",
    "application/vnd.apache.parquet": "parquet",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": "xlsx",
}
MODEL_FORMATS = {"sklearn_joblib": "joblib", "xgboost_json": "json", "lightgbm_text": "txt", "onnx": "onnx"}


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _id(prefix: str, value: str, what: str) -> uuid.UUID:
    try:
        return decode(prefix, value)
    except InvalidId:
        raise Problem(404, "resource.not_found", f"Unknown {what}.")


def _page(limit: int, cursor: str | None) -> int:
    return int(cursor) if cursor and cursor.isdigit() else 0


# ── Schemas ────────────────────────────────────────────────────────
class ProjectIn(Strict):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(None, max_length=2000)


class ProjectPatch(Strict):
    name: str | None = Field(None, min_length=1, max_length=120)
    description: str | None = Field(None, max_length=2000)


class ProjectOut(BaseModel):
    id: str
    name: str
    description: str | None
    legacy_project_id: str | None = Field(None, description="Bridge period: id used by the legacy /api pages")
    created_at: datetime
    updated_at: datetime


class ProjectList(BaseModel):
    data: list[ProjectOut]
    next_cursor: str | None


class DatasetIn(Strict):
    filename: str = Field(min_length=1, max_length=255)
    content_type: Literal["text/csv", "application/vnd.apache.parquet",
                          "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"]
    size_bytes: int = Field(ge=1)
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    role: Literal["training", "evaluation", "scoring_batch", "baseline"] = "evaluation"
    contains_personal_data: bool = True


class DatasetOut(BaseModel):
    id: str
    project_id: str
    filename: str
    role: str
    status: str
    content_type: str | None
    size_bytes: int | None
    rows: int | None
    columns: int | None
    schema_: list[dict[str, Any]] | None = Field(None, alias="schema", serialization_alias="schema")
    fingerprint: str | None
    legacy_file_id: str | None = Field(None, description="Bridge period: id used by the legacy /api pages")
    contains_personal_data: bool
    error: dict[str, Any] | None
    created_at: datetime

    model_config = ConfigDict(populate_by_name=True)


class DatasetList(BaseModel):
    data: list[DatasetOut]
    next_cursor: str | None


class UploadOut(BaseModel):
    url: str
    method: str
    headers: dict[str, str]
    expires_in: int


class DatasetCreated(BaseModel):
    dataset: DatasetOut
    upload: UploadOut


class JobOut(BaseModel):
    id: str
    kind: str
    status: str
    progress: int
    stage: str | None
    result: dict[str, Any] | None
    error: dict[str, Any] | None
    ref: dict[str, str] | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class ModelIn(Strict):
    name: str = Field(min_length=1, max_length=120)
    task: Literal["binary_classification", "multiclass_classification", "regression"]
    decision_description: str | None = Field(None, max_length=2000)


class ModelOut(BaseModel):
    id: str
    project_id: str
    name: str
    task: str
    decision_description: str | None
    created_at: datetime


class FeatureIn(Strict):
    name: str = Field(min_length=1, max_length=200)
    dtype: str | None = None


class VersionIn(Strict):
    source: Literal["upload", "train", "predictions_only"]
    # upload
    format: Literal["sklearn_joblib", "xgboost_json", "lightgbm_text", "onnx"] | None = None
    size_bytes: int | None = Field(None, ge=1)
    sha256: str | None = Field(None, pattern=r"^[a-f0-9]{64}$")
    feature_schema: list[FeatureIn] | None = None
    # train
    dataset_id: str | None = None
    target_column: str | None = None
    feature_columns: list[str] | None = None
    excluded_columns: list[str] | None = None
    algorithm: Literal["logistic", "random_forest", "xgboost", "lightgbm"] = "random_forest"
    test_size: float = Field(0.2, ge=0.1, le=0.5)


class VersionOut(BaseModel):
    id: str
    model_id: str
    version: int
    source: str
    format: str | None
    status: str
    feature_schema: list[dict[str, Any]] | None
    metrics: dict[str, Any] | None
    training_dataset_id: str | None
    error: dict[str, Any] | None
    created_at: datetime


class VersionCreated(BaseModel):
    version: VersionOut
    upload: UploadOut | None = None
    job: JobOut | None = None


# ── Serialisers ────────────────────────────────────────────────────
def _project(r: Any) -> ProjectOut:
    return ProjectOut(id=encode("prj", r.id), name=r.name, description=r.description, created_at=r.created_at,
                      updated_at=r.updated_at, legacy_project_id=r.legacy_id)


def _dataset(r: Any) -> DatasetOut:
    return DatasetOut(id=encode("dst", r.id), project_id=encode("prj", r.project_id), filename=r.filename, role=r.role,
                      status=r.status, content_type=r.content_type, size_bytes=r.size_bytes, rows=r.rows,
                      columns=r.columns, schema=r.schema, fingerprint=r.fingerprint, legacy_file_id=r.legacy_file_id,
                      contains_personal_data=r.contains_personal_data, error=r.error, created_at=r.created_at)


def _job(r: Any) -> JobOut:
    ref = None
    if r.ref_type and r.ref_id:
        prefix = {"dataset": "dst", "model_version": "mdv"}.get(r.ref_type, "job")
        ref = {"type": r.ref_type, "id": encode(prefix, r.ref_id)}
    return JobOut(id=encode("job", r.id), kind=r.kind, status=r.status, progress=r.progress, stage=r.stage,
                  result=r.result, error=r.error, ref=ref, created_at=r.created_at, started_at=r.started_at,
                  finished_at=r.finished_at)


def _model(r: Any) -> ModelOut:
    return ModelOut(id=encode("mdl", r.id), project_id=encode("prj", r.project_id), name=r.name, task=r.task,
                    decision_description=r.decision_description, created_at=r.created_at)


def _version(r: Any) -> VersionOut:
    return VersionOut(id=encode("mdv", r.id), model_id=encode("mdl", r.model_id), version=r.version, source=r.source,
                      format=r.format, status=r.status, feature_schema=r.feature_schema, metrics=r.metrics,
                      training_dataset_id=encode("dst", r.training_dataset_id) if r.training_dataset_id else None,
                      error=r.error, created_at=r.created_at)


def _accepted(job_row: Any) -> Response:
    body = _job(job_row)
    return Response(content=body.model_dump_json(), status_code=202, media_type="application/json",
                    headers={"Location": f"/v1/jobs/{body.id}"})


PROJECT_COLS = "id, name, description, created_at, updated_at, legacy_id"
DATASET_COLS = ("id, project_id, filename, role, status, content_type, size_bytes, rows, columns, schema, fingerprint, "
                "contains_personal_data, error, created_at, storage_key, data_key_id, legacy_file_id")
VERSION_COLS = ("id, model_id, version, source, format, status, feature_schema, metrics, training_dataset_id, error, "
                "created_at, storage_key, size_bytes")


async def _project_or_404(conn: Any, org_id: uuid.UUID, project_id: uuid.UUID) -> Any:
    row = (await conn.execute(text(f"SELECT {PROJECT_COLS} FROM core.projects WHERE id = :id AND org_id = :o "
                                   "AND archived_at IS NULL"), {"id": project_id, "o": org_id})).first()
    if row is None:
        raise Problem(404, "resource.not_found", "Unknown project.")
    return row


# ── Projects ───────────────────────────────────────────────────────
@router.get("/projects", response_model=ProjectList)
async def list_projects(ctx: OrgContext = Depends(require(Perm.READ, "projects:read")),
                        limit: int = Query(25, ge=1, le=100), cursor: str | None = Query(None, max_length=20)
                        ) -> ProjectList:
    off = _page(limit, cursor)
    async with tenant_tx(org_id=ctx.org_id) as conn:
        rows = (await conn.execute(text(f"""
            SELECT {PROJECT_COLS} FROM core.projects WHERE org_id = :o AND archived_at IS NULL
            ORDER BY created_at DESC, id LIMIT :l OFFSET :off
        """), {"o": ctx.org_id, "l": limit + 1, "off": off})).all()
    return ProjectList(data=[_project(r) for r in rows[:limit]], next_cursor=str(off + limit) if len(rows) > limit else None)


@router.post("/projects", status_code=201, response_model=ProjectOut)
async def create_project(body: ProjectIn, ctx: OrgContext = Depends(require(Perm.WRITE, "projects:write"))) -> ProjectOut:
    try:
        async with tenant_tx(org_id=ctx.org_id) as conn:
            row = (await conn.execute(text(f"""
                INSERT INTO core.projects (id, org_id, name, description, created_by) VALUES (:id, :o, :n, :d, :u)
                RETURNING {PROJECT_COLS}
            """), {"id": uuid7(), "o": ctx.org_id, "n": body.name.strip(), "d": body.description,
                   "u": ctx.principal.user_id})).one()
            from app.services.bridge import ensure_legacy_project

            await ensure_legacy_project(conn, row.id, ctx.principal.user_id)
            row = await _project_or_404(conn, ctx.org_id, row.id)
    except IntegrityError:
        raise Problem(409, "resource.conflict", "A project with this name already exists.")
    return _project(row)


@router.get("/projects/{project_id}", response_model=ProjectOut)
async def get_project(project_id: str, ctx: OrgContext = Depends(require(Perm.READ, "projects:read"))) -> ProjectOut:
    async with tenant_tx(org_id=ctx.org_id) as conn:
        return _project(await _project_or_404(conn, ctx.org_id, _id("prj", project_id, "project")))


@router.patch("/projects/{project_id}", response_model=ProjectOut)
async def patch_project(project_id: str, body: ProjectPatch,
                        ctx: OrgContext = Depends(require(Perm.WRITE, "projects:write"))) -> ProjectOut:
    pid = _id("prj", project_id, "project")
    changes = body.model_dump(exclude_unset=True)
    try:
        async with tenant_tx(org_id=ctx.org_id) as conn:
            await _project_or_404(conn, ctx.org_id, pid)
            if changes:
                sets = ", ".join(f"{k} = :{k}" for k in changes)
                await conn.execute(text(f"UPDATE core.projects SET {sets} WHERE id = :id"), {**changes, "id": pid})
            row = await _project_or_404(conn, ctx.org_id, pid)
    except IntegrityError:
        raise Problem(409, "resource.conflict", "A project with this name already exists.")
    return _project(row)


@router.delete("/projects/{project_id}", status_code=204)
async def archive_project(project_id: str, ctx: OrgContext = Depends(require(Perm.WRITE, "projects:write"))) -> Response:
    pid = _id("prj", project_id, "project")
    async with tenant_tx(org_id=ctx.org_id) as conn:
        await _project_or_404(conn, ctx.org_id, pid)
        await conn.execute(text("UPDATE core.projects SET archived_at = now() WHERE id = :id"), {"id": pid})
    return Response(status_code=204)


# ── Datasets ───────────────────────────────────────────────────────
@router.get("/projects/{project_id}/datasets", response_model=DatasetList, tags=["datasets"])
async def list_datasets(project_id: str, ctx: OrgContext = Depends(require(Perm.READ, "projects:read")),
                        limit: int = Query(25, ge=1, le=100), cursor: str | None = Query(None, max_length=20)
                        ) -> DatasetList:
    pid = _id("prj", project_id, "project")
    off = _page(limit, cursor)
    async with tenant_tx(org_id=ctx.org_id) as conn:
        await _project_or_404(conn, ctx.org_id, pid)
        rows = (await conn.execute(text(f"""
            SELECT {DATASET_COLS} FROM core.datasets WHERE org_id = :o AND project_id = :p AND status <> 'deleted'
            ORDER BY created_at DESC, id LIMIT :l OFFSET :off
        """), {"o": ctx.org_id, "p": pid, "l": limit + 1, "off": off})).all()
    return DatasetList(data=[_dataset(r) for r in rows[:limit]], next_cursor=str(off + limit) if len(rows) > limit else None)


@router.post("/projects/{project_id}/datasets", status_code=201, response_model=DatasetCreated, tags=["datasets"])
async def register_dataset(project_id: str, body: DatasetIn,
                           ctx: OrgContext = Depends(require(Perm.WRITE, "datasets:write"))) -> DatasetCreated:
    settings = get_settings()
    if body.size_bytes > settings.max_upload_bytes:
        raise Problem(413, "upload.too_large", f"Files are limited to {settings.MAX_UPLOAD_MB} MB.")
    ext = CONTENT_TYPES[body.content_type]
    if not body.filename.lower().endswith("." + ext) and not (ext == "xlsx" and body.filename.lower().endswith(".xls")):
        raise Problem(422, "upload.unsupported_type", f"The file name must end in .{ext} for {body.content_type}.")
    pid = _id("prj", project_id, "project")
    dataset_id = uuid7()
    key = f"org/{ctx.org_id}/datasets/{dataset_id}/source.{ext}"
    async with tenant_tx(org_id=ctx.org_id) as conn:
        await _project_or_404(conn, ctx.org_id, pid)
        row = (await conn.execute(text(f"""
            INSERT INTO core.datasets (id, org_id, project_id, filename, role, status, storage_key, content_type,
                                       size_bytes, sha256, contains_personal_data, created_by)
            VALUES (:id, :o, :p, :fn, :role, 'pending_upload', :k, :ct, :sz, :sha, :pd, :u)
            RETURNING {DATASET_COLS}
        """), {"id": dataset_id, "o": ctx.org_id, "p": pid, "fn": body.filename, "role": body.role, "k": key,
               "ct": body.content_type, "sz": body.size_bytes, "sha": bytes.fromhex(body.sha256),
               "pd": body.contains_personal_data, "u": ctx.principal.user_id})).one()
    up = get_storage().presign_put(key, body.content_type, max_bytes=body.size_bytes)
    return DatasetCreated(dataset=_dataset(row), upload=UploadOut(url=up.url, method=up.method, headers=up.headers,
                                                                   expires_in=up.expires_in))


async def _dataset_or_404(conn: Any, org_id: uuid.UUID, dataset_id: uuid.UUID) -> Any:
    row = (await conn.execute(text(f"SELECT {DATASET_COLS} FROM core.datasets WHERE id = :id AND org_id = :o "
                                   "AND status <> 'deleted'"), {"id": dataset_id, "o": org_id})).first()
    if row is None:
        raise Problem(404, "resource.not_found", "Unknown dataset.")
    return row


@router.post("/datasets/{dataset_id}:complete", status_code=202, tags=["datasets"])
async def complete_dataset(dataset_id: str, ctx: OrgContext = Depends(require(Perm.WRITE, "datasets:write"))) -> Response:
    did = _id("dst", dataset_id, "dataset")
    async with tenant_tx(org_id=ctx.org_id) as conn:
        ds = await _dataset_or_404(conn, ctx.org_id, did)
        if ds.status not in ("pending_upload", "failed"):
            raise Problem(409, "resource.conflict", f"The dataset is already {ds.status}.")
    storage = get_storage()
    if not storage.exists(ds.storage_key):
        raise Problem(422, "validation.failed", "The file has not been uploaded yet.")
    if storage.size(ds.storage_key) != ds.size_bytes:
        raise Problem(422, "validation.failed", "The uploaded file's size does not match the declared size.")
    async with tenant_tx(org_id=ctx.org_id) as conn:
        await conn.execute(text("UPDATE core.datasets SET status = 'profiling', error = NULL WHERE id = :id"), {"id": did})
    job_id = await enqueue(ctx.org_id, "dataset.profile", {"dataset_id": str(did)}, user_id=ctx.principal.user_id,
                           ref=("dataset", did))
    return _accepted(await get_job(ctx.org_id, job_id))


@router.get("/datasets/{dataset_id}", response_model=DatasetOut, tags=["datasets"])
async def get_dataset(dataset_id: str, ctx: OrgContext = Depends(require(Perm.READ, "projects:read"))) -> DatasetOut:
    async with tenant_tx(org_id=ctx.org_id) as conn:
        return _dataset(await _dataset_or_404(conn, ctx.org_id, _id("dst", dataset_id, "dataset")))


@router.get("/datasets/{dataset_id}/profile", tags=["datasets"])
async def get_profile(dataset_id: str, ctx: OrgContext = Depends(require(Perm.READ, "projects:read"))) -> Any:
    did = _id("dst", dataset_id, "dataset")
    async with tenant_tx(org_id=ctx.org_id) as conn:
        ds = await _dataset_or_404(conn, ctx.org_id, did)
        row = (await conn.execute(text("SELECT profile, engine_version, legacy_health_score, created_at "
                                       "FROM core.dataset_profiles WHERE dataset_id = :d"), {"d": did})).first()
    if row is None:
        if ds.status == "failed":
            raise Problem(409, "run.not_ready", (ds.error or {}).get("message", "Profiling failed."))
        raise Problem(409, "run.not_ready", "Profiling has not finished yet.")
    return {"dataset_id": encode("dst", did), "engine_version": row.engine_version,
            "health_score": row.legacy_health_score, "created_at": row.created_at.isoformat(), **row.profile}


@router.delete("/datasets/{dataset_id}", status_code=204, tags=["datasets"])
async def delete_dataset(dataset_id: str, ctx: OrgContext = Depends(require(Perm.WRITE, "datasets:write"))) -> Response:
    did = _id("dst", dataset_id, "dataset")
    async with tenant_tx(org_id=ctx.org_id) as conn:
        ds = await _dataset_or_404(conn, ctx.org_id, did)
        await conn.execute(text("""
            UPDATE core.datasets SET status = 'deleted', deleted_at = now(), storage_key = NULL WHERE id = :id
        """), {"id": did})
        if ds.data_key_id:
            await conn.execute(text("UPDATE core.data_keys SET wrapped_key = NULL, destroyed_at = now() WHERE id = :k"),
                               {"k": ds.data_key_id})
    if ds.storage_key:
        get_storage().delete(ds.storage_key)
    return Response(status_code=204)


# ── Models and versions ────────────────────────────────────────────
@router.get("/projects/{project_id}/models", tags=["models"])
async def list_models(project_id: str, ctx: OrgContext = Depends(require(Perm.READ, "projects:read"))) -> dict[str, Any]:
    pid = _id("prj", project_id, "project")
    async with tenant_tx(org_id=ctx.org_id) as conn:
        await _project_or_404(conn, ctx.org_id, pid)
        rows = (await conn.execute(text("""
            SELECT id, project_id, name, task, decision_description, created_at FROM core.models
            WHERE org_id = :o AND project_id = :p AND archived_at IS NULL ORDER BY created_at DESC
        """), {"o": ctx.org_id, "p": pid})).all()
    return {"data": [_model(r).model_dump(mode="json") for r in rows]}


@router.post("/projects/{project_id}/models", status_code=201, response_model=ModelOut, tags=["models"])
async def create_model(project_id: str, body: ModelIn,
                       ctx: OrgContext = Depends(require(Perm.WRITE, "models:write"))) -> ModelOut:
    pid = _id("prj", project_id, "project")
    async with tenant_tx(org_id=ctx.org_id) as conn:
        await _project_or_404(conn, ctx.org_id, pid)
        row = (await conn.execute(text("""
            INSERT INTO core.models (id, org_id, project_id, name, task, decision_description, created_by)
            VALUES (:id, :o, :p, :n, :t, :d, :u) RETURNING id, project_id, name, task, decision_description, created_at
        """), {"id": uuid7(), "o": ctx.org_id, "p": pid, "n": body.name, "t": body.task, "d": body.decision_description,
               "u": ctx.principal.user_id})).one()
    return _model(row)


async def _model_or_404(conn: Any, org_id: uuid.UUID, model_id: uuid.UUID) -> Any:
    row = (await conn.execute(text("SELECT id, project_id, task FROM core.models WHERE id = :id AND org_id = :o "
                                   "AND archived_at IS NULL"), {"id": model_id, "o": org_id})).first()
    if row is None:
        raise Problem(404, "resource.not_found", "Unknown model.")
    return row


@router.get("/models/{model_id}/versions", tags=["models"])
async def list_versions(model_id: str, ctx: OrgContext = Depends(require(Perm.READ, "projects:read"))) -> dict[str, Any]:
    mid = _id("mdl", model_id, "model")
    async with tenant_tx(org_id=ctx.org_id) as conn:
        await _model_or_404(conn, ctx.org_id, mid)
        rows = (await conn.execute(text(f"SELECT {VERSION_COLS} FROM core.model_versions WHERE model_id = :m "
                                        "ORDER BY version DESC"), {"m": mid})).all()
    return {"data": [_version(r).model_dump(mode="json") for r in rows]}


VERSION_INSERT = f"""
    INSERT INTO core.model_versions (id, org_id, model_id, version, source, format, status, storage_key, sha256,
                                     size_bytes, feature_schema, training_dataset_id, created_by)
    VALUES (:id, :o, :m, (SELECT COALESCE(MAX(version), 0) + 1 FROM core.model_versions WHERE model_id = :m),
            :src, :fmt, :st, :k, :sha, :sz, CAST(:fs AS jsonb), :td, :u)
    RETURNING {VERSION_COLS}
"""


@router.post("/models/{model_id}/versions", status_code=201, tags=["models"])
async def create_version(model_id: str, body: VersionIn,
                         ctx: OrgContext = Depends(require(Perm.WRITE, "models:write"))) -> Response:
    mid = _id("mdl", model_id, "model")
    vid = uuid7()
    params = {"id": vid, "o": ctx.org_id, "m": mid, "u": ctx.principal.user_id, "k": None, "sha": None, "fs": None,
              "td": None, "fmt": None, "sz": None}
    async with tenant_tx(org_id=ctx.org_id) as conn:
        model = await _model_or_404(conn, ctx.org_id, mid)

        if body.source == "upload":
            if not (body.format and body.size_bytes and body.sha256 and body.feature_schema):
                raise Problem(422, "validation.failed", "Uploads need format, size_bytes, sha256 and feature_schema.")
            if body.size_bytes > get_settings().max_upload_bytes:
                raise Problem(413, "upload.too_large", "The model file is too large.")
            key = f"org/{ctx.org_id}/models/{vid}/artifact.{MODEL_FORMATS[body.format]}"
            row = (await conn.execute(text(VERSION_INSERT), {
                **params, "src": "upload", "fmt": body.format, "st": "pending_upload", "k": key,
                "sha": bytes.fromhex(body.sha256), "sz": body.size_bytes,
                "fs": json.dumps([f.model_dump() for f in body.feature_schema])})).one()
            up = get_storage().presign_put(key, "application/octet-stream", max_bytes=body.size_bytes)
            created = VersionCreated(version=_version(row), upload=UploadOut(url=up.url, method=up.method,
                                                                             headers=up.headers, expires_in=up.expires_in))
            return Response(content=created.model_dump_json(), status_code=201, media_type="application/json")

        if body.source == "predictions_only":
            if not body.feature_schema:
                raise Problem(422, "validation.failed", "Prediction-only versions need a feature_schema.")
            row = (await conn.execute(text(VERSION_INSERT), {
                **params, "src": "predictions_only", "st": "ready",
                "fs": json.dumps([f.model_dump() for f in body.feature_schema])})).one()
            return Response(content=VersionCreated(version=_version(row)).model_dump_json(), status_code=201,
                            media_type="application/json")

        # train
        if not (body.dataset_id and body.target_column):
            raise Problem(422, "validation.failed", "Training needs dataset_id and target_column.")
        did = _id("dst", body.dataset_id, "dataset")
        ds = await _dataset_or_404(conn, ctx.org_id, did)
        if ds.status != "ready":
            raise Problem(409, "run.not_ready", "The dataset is not profiled yet.")
        columns = {c["name"] for c in (ds.schema or [])}
        if body.target_column not in columns:
            raise Problem(422, "model.feature_mismatch", f"Column {body.target_column!r} is not in the dataset.")
        features = body.feature_columns or [c for c in columns if c != body.target_column]
        features = sorted(set(features) - set(body.excluded_columns or []) - {body.target_column})
        unknown = sorted(set(features) - columns)
        if unknown:
            raise Problem(422, "model.feature_mismatch", f"Unknown feature columns: {unknown[:5]}")
        row = (await conn.execute(text(VERSION_INSERT), {**params, "src": "train", "fmt": "trustara_pipeline",
                                                          "st": "training", "td": did})).one()
    spec = {"target": body.target_column, "features": features, "algorithm": body.algorithm,
            "test_size": body.test_size, "seed": 42, "task": model.task}
    job_id = await enqueue(ctx.org_id, "model.train", {"model_version_id": str(vid), "dataset_id": str(did), "spec": spec},
                           user_id=ctx.principal.user_id, ref=("model_version", vid))
    job = _job(await get_job(ctx.org_id, job_id))
    return Response(content=VersionCreated(version=_version(row), job=job).model_dump_json(), status_code=202,
                    media_type="application/json", headers={"Location": f"/v1/jobs/{job.id}"})


async def _version_or_404(conn: Any, org_id: uuid.UUID, version_id: uuid.UUID) -> Any:
    row = (await conn.execute(text(f"SELECT {VERSION_COLS} FROM core.model_versions WHERE id = :id AND org_id = :o"),
                              {"id": version_id, "o": org_id})).first()
    if row is None:
        raise Problem(404, "resource.not_found", "Unknown model version.")
    return row


@router.get("/model-versions/{version_id}", response_model=VersionOut, tags=["models"])
async def get_version(version_id: str, ctx: OrgContext = Depends(require(Perm.READ, "projects:read"))) -> VersionOut:
    async with tenant_tx(org_id=ctx.org_id) as conn:
        return _version(await _version_or_404(conn, ctx.org_id, _id("mdv", version_id, "model version")))


@router.post("/model-versions/{version_id}:complete", status_code=202, tags=["models"])
async def complete_version(version_id: str, ctx: OrgContext = Depends(require(Perm.WRITE, "models:write"))) -> Response:
    vid = _id("mdv", version_id, "model version")
    async with tenant_tx(org_id=ctx.org_id) as conn:
        mv = await _version_or_404(conn, ctx.org_id, vid)
        if mv.source != "upload" or mv.status not in ("pending_upload", "failed"):
            raise Problem(409, "resource.conflict", "This version is not waiting for an upload.")
        declared = mv.size_bytes
    storage = get_storage()
    if not storage.exists(mv.storage_key):
        raise Problem(422, "validation.failed", "The model file has not been uploaded yet.")
    if declared and storage.size(mv.storage_key) != int(declared):
        raise Problem(422, "validation.failed", "The uploaded file's size does not match the declared size.")
    async with tenant_tx(org_id=ctx.org_id) as conn:
        await conn.execute(text("UPDATE core.model_versions SET status = 'validating', error = NULL WHERE id = :id"),
                           {"id": vid})
    job_id = await enqueue(ctx.org_id, "model.validate", {"model_version_id": str(vid)},
                           user_id=ctx.principal.user_id, ref=("model_version", vid))
    return _accepted(await get_job(ctx.org_id, job_id))


# ── Jobs ───────────────────────────────────────────────────────────
@router.get("/jobs/{job_id}", response_model=JobOut, tags=["jobs"])
async def read_job(job_id: str, ctx: OrgContext = Depends(require(Perm.READ, "projects:read"))) -> JobOut:
    row = await get_job(ctx.org_id, _id("job", job_id, "job"))
    if row is None:
        raise Problem(404, "resource.not_found", "Unknown job.")
    return _job(row)


@router.post("/jobs/{job_id}:cancel", status_code=202, response_model=JobOut, tags=["jobs"])
async def cancel_job(job_id: str, ctx: OrgContext = Depends(require(Perm.WRITE, "projects:write"))) -> JobOut:
    jid = _id("job", job_id, "job")
    if await get_job(ctx.org_id, jid) is None:
        raise Problem(404, "resource.not_found", "Unknown job.")
    return _job(await request_cancel(ctx.org_id, jid))
