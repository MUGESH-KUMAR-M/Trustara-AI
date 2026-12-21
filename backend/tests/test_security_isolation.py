"""
Security regression tests: multi-tenant isolation.

These cover the IDOR class of bug where a service accepted a user_id
argument but never used it in the SQL, letting any authenticated user
read any other user's dataset or model by guessing an 8-char id.
"""

from pathlib import Path

import pytest


from app.services.project_service import is_valid_project_id


class _FakeDB:
    """Records the SQL/params a service issues, returns nothing."""

    def __init__(self):
        self.calls = []

    async def fetch_one(self, query, params=None):
        self.calls.append((" ".join(query.split()), params or {}))
        return None

    async def fetch_all(self, query, params=None):
        self.calls.append((" ".join(query.split()), params or {}))
        return []


@pytest.mark.asyncio
async def test_get_data_scopes_query_to_owner():
    from app.services.data_service import DataService

    svc = DataService()
    svc.db = _FakeDB()

    assert await svc.get_data("deadbeef", user_id=7) is None

    sql, params = svc.db.calls[0]
    assert "JOIN projects" in sql, "dataset lookup must join projects to reach the owner"
    assert "p.user_id = :user_id" in sql, "dataset lookup must filter by owner"
    assert params["user_id"] == 7
    assert params["file_id"] == "deadbeef"


@pytest.mark.asyncio
async def test_get_model_info_scopes_query_to_owner():
    from app.services.model_service import ModelService

    svc = ModelService()
    svc.db = _FakeDB()

    assert await svc.get_model_info("cafe1234", user_id=7) is None

    sql, params = svc.db.calls[0]
    assert "JOIN projects" in sql
    assert "p.user_id = :user_id" in sql
    assert params["user_id"] == 7


@pytest.mark.asyncio
async def test_list_models_by_project_still_filters_by_owner():
    from app.services.model_service import ModelService

    svc = ModelService()
    svc.db = _FakeDB()

    await svc.list_models(user_id=7, project_id="someone-elses-project")

    sql, params = svc.db.calls[0]
    assert "p.user_id = :user_id" in sql
    assert params["user_id"] == 7

    # Without a user_id the project branch must refuse rather than list freely.
    svc.db = _FakeDB()
    assert await svc.list_models(user_id=None, project_id="someone-elses-project") == []
    assert svc.db.calls == []


@pytest.mark.asyncio
async def test_get_model_denies_non_owner_before_loading():
    """The ownership check runs before any model file is loaded."""
    from app.services.model_service import ModelService

    svc = ModelService()
    svc.db = _FakeDB()          # ownership lookup returns None -> denied

    assert await svc.get_model("cafe1234", user_id=999) is None


@pytest.mark.parametrize(
    "value",
    ["../../etc/passwd", "a/b", "..", "", None, "x" * 65, "with space", "semi;colon"],
)
def test_unsafe_project_ids_rejected(value):
    assert not is_valid_project_id(value)


@pytest.mark.parametrize("value", ["default_1", "abc-123", "proj_42", "a"])
def test_safe_project_ids_accepted(value):
    assert is_valid_project_id(value)


def test_audit_filenames_cannot_escape_directory():
    from app.services.legacy.trust_auditor import _safe_filename_component

    for hostile in ["../../etc/passwd", "..", "a/b/c", r"..\..\win"]:
        safe = _safe_filename_component(hostile)
        assert "/" not in safe and "\\" not in safe
        assert safe not in ("", ".", "..")


@pytest.mark.asyncio
async def test_health_report_cache_is_owner_scoped():
    """
    Regression: /api/data/report/{id} consulted the cached health report
    before checking ownership, so any authenticated user could download
    another tenant's report for a file whose health check had already run.
    """
    from app.services.data_service import DataService

    svc = DataService()
    svc.db = _FakeDB()

    assert await svc.get_health_report("deadbeef", user_id=7) is None

    sql, params = svc.db.calls[0]
    assert "JOIN datasets" in sql and "JOIN projects" in sql
    assert "p.user_id = :user_id" in sql
    assert params["user_id"] == 7


def test_schema_has_columns_the_insert_requires():
    """
    Regression: the cleaning-metadata columns lived only in an unapplied
    migration, so a database built from the baseline schema alone rejected every
    upload. Keep the schema and the INSERT in sync.
    """
    root = Path(__file__).parent.parent
    schema = (root / "alembic" / "versions" / "0000_legacy.sql").read_text(encoding="utf-8")
    service = (root / "app" / "services" / "data_service.py").read_text(encoding="utf-8")

    insert_block = service.split("INSERT INTO datasets (")[1].split(")")[0]
    columns = [c.strip() for c in insert_block.replace("\n", " ").split(",") if c.strip()]

    missing = [c for c in columns if c not in schema]
    assert not missing, f"columns used by the INSERT but absent from the baseline schema: {missing}"


@pytest.mark.parametrize(
    "stored,expected_suffix",
    [
        ("local://outputs/datasets/p/x.parquet", "x.parquet"),
        ("outputs/legacy.parquet", "legacy.parquet"),
    ],
)
def test_stored_paths_resolve_to_a_real_filesystem_path(stored, expected_suffix):
    """
    Regression: the startup purge called Path() on the raw stored value.
    "local://…" never resolves, so every locally-stored dataset row was
    deleted on every restart even though the file was present.
    """
    from app.main import _resolve_stored_path

    resolved = _resolve_stored_path(stored)
    assert resolved is not None
    assert resolved.name == expected_suffix
    assert "local://" not in str(resolved)


def test_remote_paths_are_never_purged_by_a_local_check():
    from app.main import _resolve_stored_path

    assert _resolve_stored_path("s3://bucket/proj/x.parquet") is None
    assert _resolve_stored_path("") is None
    assert _resolve_stored_path(None) is None


def test_existing_local_file_is_not_treated_as_stale(tmp_path):
    from app.main import _resolve_stored_path

    real = tmp_path / "kept.parquet"
    real.write_bytes(b"x")

    resolved = _resolve_stored_path(f"local://{real.as_posix()}")
    assert resolved is not None and resolved.exists(), "live file must survive the purge"


def test_no_per_process_state_left():
    """M3-08: state kept in one process's memory breaks with more than one replica."""
    import re
    from pathlib import Path

    app_dir = Path(__file__).resolve().parents[1] / "app"
    pattern = re.compile(r"\b(self\.auditors|trust_monitors|temporal_explainers|model_cache)\b")
    offenders = [f"{p.relative_to(app_dir)}:{i}" for p in app_dir.rglob("*.py")
                 for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1) if pattern.search(line)]
    assert not offenders, f"per-process state found: {offenders}"
