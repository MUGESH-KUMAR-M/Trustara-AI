"""
Legacy bridge (M3-08, until M4–M7 replace the legacy analysis pages).

* Every core project has a mirror row in public.projects (core.projects.legacy_id).
* Every dataset profiled through /v1 is registered in public.datasets with
  file_path ``core://<storage key>``, so the legacy /api analysis endpoints
  read the same object from storage. Nothing is copied.

Remove this module together with the legacy /api.
"""

from __future__ import annotations

import json
import secrets
import uuid
from typing import Any

import pandas as pd
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

CORE_SCHEME = "core://"


async def ensure_legacy_project(conn: AsyncConnection, project_id: uuid.UUID, user_id: int | None) -> str | None:
    """Return the legacy project_id mirroring this core project, creating it if needed."""
    row = (await conn.execute(text("SELECT legacy_id, name, description, created_by FROM core.projects WHERE id = :id"),
                              {"id": project_id})).first()
    if row is None:
        return None
    if row.legacy_id:
        return str(row.legacy_id)
    owner = user_id or row.created_by
    if owner is None:
        return None
    legacy_id = f"prj-{project_id.hex[:16]}"
    await conn.execute(text("""
        INSERT INTO public.projects (project_id, user_id, name, description) VALUES (:p, :u, :n, :d)
        ON CONFLICT (project_id) DO NOTHING
    """), {"p": legacy_id, "u": owner, "n": row.name, "d": row.description})
    await conn.execute(text("UPDATE core.projects SET legacy_id = :l WHERE id = :id"), {"l": legacy_id, "id": project_id})
    return legacy_id


async def register_legacy_dataset(conn: AsyncConnection, dataset_id: uuid.UUID, df: pd.DataFrame) -> str | None:
    """Mirror a profiled core dataset into public.datasets; returns the legacy file_id."""
    ds = (await conn.execute(text("""
        SELECT d.project_id, d.filename, d.storage_key, d.size_bytes, d.legacy_file_id, d.created_by
        FROM core.datasets d WHERE d.id = :id
    """), {"id": dataset_id})).first()
    if ds is None or ds.storage_key is None:
        return None
    if ds.legacy_file_id:
        return str(ds.legacy_file_id)
    legacy_project = await ensure_legacy_project(conn, ds.project_id, ds.created_by)
    if legacy_project is None:
        return None
    file_id = secrets.token_hex(4)
    preview: list[dict[str, Any]] = json.loads(df.head(5).to_json(orient="records", date_format="iso"))
    await conn.execute(text("""
        INSERT INTO public.datasets (file_id, project_id, filename, file_path, rows, columns, size_bytes,
                                     column_names, dtypes, preview)
        VALUES (:f, :p, :fn, :path, :r, :c, :sz, CAST(:cn AS jsonb), CAST(:dt AS jsonb), CAST(:pv AS jsonb))
    """), {"f": file_id, "p": legacy_project, "fn": ds.filename, "path": CORE_SCHEME + ds.storage_key,
           "r": int(len(df)), "c": int(df.shape[1]), "sz": int(ds.size_bytes or 0),
           "cn": json.dumps([str(c) for c in df.columns]), "dt": json.dumps({str(c): str(t) for c, t in df.dtypes.items()}),
           "pv": json.dumps(preview, default=str)})
    await conn.execute(text("UPDATE core.datasets SET legacy_file_id = :f WHERE id = :id"), {"f": file_id, "id": dataset_id})
    return file_id
