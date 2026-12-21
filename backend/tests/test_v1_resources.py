"""
M3-06/07: projects, datasets (presign → PUT → complete → profile job),
models (train / upload / predictions-only), jobs and cancellation — with a
real Celery worker consuming from Redis.

Needs PostgreSQL and Redis: runs when DATABASE_URL and REDIS_URL are set.
"""

import hashlib
import os
import re
import time
import uuid
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(not (os.getenv("DATABASE_URL") and os.getenv("REDIS_URL")),
                                reason="needs PostgreSQL and Redis (DATABASE_URL, REDIS_URL)")

PASSWORD = "correct-horse-battery-1"
GERMAN = Path(__file__).resolve().parents[1] / "data" / "german_credit.csv"


@pytest.fixture(scope="module")
def stack(tmp_path_factory):
    """App client + an in-process Celery worker + local storage in a temp dir."""
    from celery.contrib.testing.worker import start_worker
    from fastapi.testclient import TestClient
    from sqlalchemy.ext.asyncio import create_async_engine
    from sqlalchemy.pool import NullPool

    import app.api.v1.resources as resources
    import app.api.v1.storage as storage_route
    import app.workers.tasks as tasks
    from app.db.db_manager import DATABASE_URL
    from app.db.tx import current_engine, use_engine
    from app.main import app
    from app.storage import LocalStorage
    from app.workers.celery_app import celery_app

    backend = LocalStorage(str(tmp_path_factory.mktemp("objects")), "https://testserver", b"s" * 32)
    import app.storage as storage_pkg

    originals = (resources.get_storage, storage_route.get_storage, tasks.get_storage, storage_pkg.get_storage)
    for mod in (resources, storage_route, tasks, storage_pkg):
        mod.get_storage = lambda: backend
    previous = current_engine()
    use_engine(create_async_engine(DATABASE_URL, poolclass=NullPool))      # API + worker thread share it safely
    celery_app.control.purge()
    with TestClient(app, base_url="https://testserver") as client, \
            start_worker(celery_app, pool="solo", perform_ping_check=False, queues=["heavy", "light"],
                         shutdown_timeout=30):
        yield client, backend
    use_engine(previous)
    resources.get_storage, storage_route.get_storage, tasks.get_storage, storage_pkg.get_storage = originals


@pytest.fixture(autouse=True)
def _fresh_limits(stack):
    from app.core import ratelimit
    stack[0].portal.call(ratelimit.reset)
    yield


def _client(stack):
    from fastapi.testclient import TestClient
    client, _ = stack
    c = TestClient(client.app, base_url="https://testserver")
    c.portal = client.portal
    return c


def signup(stack):
    from app.auth.mailer import console_outbox

    c = _client(stack)
    email = f"r-{uuid.uuid4().hex[:10]}@example.com"
    c.post("/v1/auth/register", json={"email": email, "password": PASSWORD, "full_name": "R"})
    token = next(re.search(r"verify-email\?token=([\w-]+)", m.body).group(1) for m in reversed(console_outbox())
                 if m.to == email)
    c.post("/v1/auth/verify-email", json={"token": token})
    me = c.post("/v1/auth/login", json={"email": email, "password": PASSWORD}).json()
    c.headers["X-CSRF-Token"] = me["csrf_token"]
    c.headers["Trustara-Org"] = me["memberships"][0]["org_id"]
    return c


def wait_job(c, job_id, timeout=120):
    deadline = time.time() + timeout
    while time.time() < deadline:
        job = c.get(f"/v1/jobs/{job_id}").json()
        if job["status"] in ("succeeded", "failed", "cancelled"):
            return job
        time.sleep(0.3)
    raise AssertionError(f"job {job_id} did not finish: {job}")


def upload_dataset(c, project_id, data: bytes, filename="german.csv", sha=None):
    r = c.post(f"/v1/projects/{project_id}/datasets", json={
        "filename": filename, "content_type": "text/csv", "size_bytes": len(data),
        "sha256": sha or hashlib.sha256(data).hexdigest(), "role": "training"})
    assert r.status_code == 201, r.text
    body = r.json()
    put = c.put(body["upload"]["url"].replace("https://testserver", ""), content=data, headers=body["upload"]["headers"])
    assert put.status_code == 200, put.text
    done = c.post(f"/v1/datasets/{body['dataset']['id']}:complete")
    assert done.status_code == 202, done.text
    assert done.headers["location"] == f"/v1/jobs/{done.json()['id']}"
    return body["dataset"]["id"], done.json()["id"]


def test_dataset_upload_profile_flow(stack):
    c = signup(stack)
    project = c.post("/v1/projects", json={"name": "Credit"}).json()
    assert project["id"].startswith("prj_")
    assert c.post("/v1/projects", json={"name": "credit"}).status_code == 409        # case-insensitive unique

    data = GERMAN.read_bytes()
    dataset_id, job_id = upload_dataset(c, project["id"], data)
    job = wait_job(c, job_id)
    assert job["status"] == "succeeded", job
    assert job["ref"] == {"type": "dataset", "id": dataset_id} and job["progress"] == 100

    ds = c.get(f"/v1/datasets/{dataset_id}").json()
    assert ds["status"] == "ready" and ds["rows"] == 1000 and ds["columns"] == 21
    assert {"name", "dtype", "semantic_type"} <= set(ds["schema"][0])
    profile = c.get(f"/v1/datasets/{dataset_id}/profile").json()
    assert profile["rows"] == 1000 and len(profile["fingerprint"]) == 64
    assert profile["health_score"] is not None and "health" in profile
    assert [d["id"] for d in c.get(f"/v1/projects/{project['id']}/datasets").json()["data"]] == [dataset_id]


def test_hash_mismatch_fails_the_job_not_the_api(stack):
    c = signup(stack)
    project = c.post("/v1/projects", json={"name": "Hash"}).json()
    dataset_id, job_id = upload_dataset(c, project["id"], b"a,b\n1,2\n", filename="x.csv", sha="0" * 64)
    job = wait_job(c, job_id)
    assert job["status"] == "failed" and job["error"]["code"] == "validation.failed"
    assert c.get(f"/v1/datasets/{dataset_id}").json()["status"] == "failed"
    assert c.get(f"/v1/datasets/{dataset_id}/profile").status_code == 409


def test_complete_before_upload_and_size_limits(stack):
    c = signup(stack)
    project = c.post("/v1/projects", json={"name": "Limits"}).json()
    r = c.post(f"/v1/projects/{project['id']}/datasets", json={
        "filename": "x.csv", "content_type": "text/csv", "size_bytes": 10, "sha256": "a" * 64})
    assert c.post(f"/v1/datasets/{r.json()['dataset']['id']}:complete").status_code == 422
    huge = c.post(f"/v1/projects/{project['id']}/datasets", json={
        "filename": "x.csv", "content_type": "text/csv", "size_bytes": 10 ** 12, "sha256": "a" * 64})
    assert huge.status_code == 413 and huge.json()["code"] == "upload.too_large"
    wrong_ext = c.post(f"/v1/projects/{project['id']}/datasets", json={
        "filename": "x.exe", "content_type": "text/csv", "size_bytes": 10, "sha256": "a" * 64})
    assert wrong_ext.status_code == 422


def test_train_a_model_version(stack):
    c = signup(stack)
    project = c.post("/v1/projects", json={"name": "Train"}).json()
    dataset_id, job_id = upload_dataset(c, project["id"], GERMAN.read_bytes())
    assert wait_job(c, job_id)["status"] == "succeeded"
    model = c.post(f"/v1/projects/{project['id']}/models", json={
        "name": "Loan approval", "task": "binary_classification", "decision_description": "personal loan approval"}).json()
    r = c.post(f"/v1/models/{model['id']}/versions", json={
        "source": "train", "dataset_id": dataset_id, "target_column": "class", "excluded_columns": ["personal_status"],
        "algorithm": "logistic"})
    assert r.status_code == 202, r.text
    job = wait_job(c, r.json()["job"]["id"])
    assert job["status"] == "succeeded", job
    version = c.get(f"/v1/model-versions/{r.json()['version']['id']}").json()
    assert version["status"] == "ready" and version["format"] == "trustara_pipeline" and version["version"] == 1
    assert 0.5 < version["metrics"]["metrics"]["accuracy"] <= 1
    assert "personal_status" not in [f["name"] for f in version["feature_schema"]]
    bad = c.post(f"/v1/models/{model['id']}/versions", json={"source": "train", "dataset_id": dataset_id,
                                                              "target_column": "nope"})
    assert bad.status_code == 422 and bad.json()["code"] == "model.feature_mismatch"


def test_upload_xgboost_model_and_reject_garbage(stack):
    import numpy as np
    import pandas as pd
    from xgboost import XGBClassifier

    c = signup(stack)
    project = c.post("/v1/projects", json={"name": "BYO"}).json()
    model = c.post(f"/v1/projects/{project['id']}/models", json={"name": "BYO", "task": "binary_classification"}).json()
    X = pd.DataFrame(np.random.default_rng(0).normal(size=(200, 3)), columns=["a", "b", "c"])
    clf = XGBClassifier(n_estimators=5, n_jobs=1).fit(X, (X["a"] > 0).astype(int))
    buf = bytearray(clf.get_booster().save_raw("json"))

    def upload(payload: bytes):
        r = c.post(f"/v1/models/{model['id']}/versions", json={
            "source": "upload", "format": "xgboost_json", "size_bytes": len(payload),
            "sha256": hashlib.sha256(payload).hexdigest(), "feature_schema": [{"name": n} for n in "abc"]})
        assert r.status_code == 201, r.text
        vid = r.json()["version"]["id"]
        c.put(r.json()["upload"]["url"].replace("https://testserver", ""), content=payload)
        done = c.post(f"/v1/model-versions/{vid}:complete")
        assert done.status_code == 202, done.text
        return vid, wait_job(c, done.json()["id"])

    vid, job = upload(bytes(buf))
    assert job["status"] == "succeeded", job
    assert c.get(f"/v1/model-versions/{vid}").json()["status"] == "ready"
    vid2, job2 = upload(b"not a model at all")
    assert job2["status"] == "failed" and job2["error"]["code"] == "model.unsupported_format"
    assert c.get(f"/v1/model-versions/{vid2}").json()["status"] == "failed"
    versions = c.get(f"/v1/models/{model['id']}/versions").json()["data"]
    assert [v["version"] for v in versions] == [2, 1]

    po = c.post(f"/v1/models/{model['id']}/versions", json={"source": "predictions_only",
                                                            "feature_schema": [{"name": "a"}]})
    assert po.status_code == 201 and po.json()["version"]["status"] == "ready" and po.json()["version"]["format"] is None


def test_tenant_isolation_across_resources(stack):
    a = signup(stack)
    b = signup(stack)
    project = a.post("/v1/projects", json={"name": "Private"}).json()
    dataset_id, job_id = upload_dataset(a, project["id"], b"x,y\n1,2\n3,4\n", filename="p.csv")
    wait_job(a, job_id)
    for path in (f"/v1/projects/{project['id']}", f"/v1/datasets/{dataset_id}", f"/v1/datasets/{dataset_id}/profile",
                 f"/v1/jobs/{job_id}", f"/v1/projects/{project['id']}/datasets"):
        assert b.get(path).status_code == 404, path
    # B naming A's org in the header is refused
    b.headers["Trustara-Org"] = a.headers["Trustara-Org"]
    assert b.get(f"/v1/projects/{project['id']}").json()["code"] == "org.forbidden"


def test_viewer_cannot_write_and_api_keys_follow_scopes(stack):
    owner = signup(stack)
    secret = owner.post("/v1/api-keys", json={"name": "ci", "scopes": ["projects:read"]}).json()["secret"]
    bot = _client(stack)
    bot.headers["Authorization"] = f"Bearer {secret}"
    assert bot.get("/v1/projects").status_code == 200
    assert bot.post("/v1/projects", json={"name": "nope"}).json()["code"] == "org.role_insufficient"


def test_delete_dataset_removes_the_object(stack):
    c = signup(stack)
    _, backend = stack
    project = c.post("/v1/projects", json={"name": "Del"}).json()
    dataset_id, job_id = upload_dataset(c, project["id"], b"x\n1\n", filename="d.csv")
    wait_job(c, job_id)
    from app.core.ids import decode
    org = decode("org", c.headers["Trustara-Org"])
    key = f"org/{org}/datasets/{decode('dst', dataset_id)}/source.csv"
    assert backend.exists(key)
    assert c.delete(f"/v1/datasets/{dataset_id}").status_code == 204
    assert not backend.exists(key) and c.get(f"/v1/datasets/{dataset_id}").status_code == 404


def test_job_cancellation_before_and_during_execution(stack):
    import asyncio

    from app.jobs import JobCancelled, execute, request_cancel
    from app.core.ids import decode

    c = signup(stack)
    org = decode("org", c.headers["Trustara-Org"])

    async def make_job():
        from sqlalchemy import text
        from app.core.ids import uuid7
        from app.db.tx import tenant_tx
        jid = uuid7()
        async with tenant_tx(org_id=org) as conn:
            await conn.execute(text("INSERT INTO core.jobs (id, org_id, kind) VALUES (:i, :o, 'test')"), {"i": jid, "o": org})
        return jid

    # cancelled while queued: never runs
    jid = asyncio.run(make_job())
    asyncio.run(request_cancel(org, jid))
    ran = []
    assert execute(str(jid), str(org), lambda ctx: ran.append(1)) == "skipped" and not ran
    assert c.get(f"/v1/jobs/job_{jid.hex}").json()["status"] == "cancelled"

    # cancelled while running: the handler stops at its next check
    jid2 = asyncio.run(make_job())

    def handler(ctx):
        asyncio.run(request_cancel(org, jid2))
        for _ in range(50):
            ctx._last_check = 0.0
            ctx.check_cancelled()
            time.sleep(0.01)
        return {"finished": True}

    assert execute(str(jid2), str(org), handler) == "cancelled"
    job = c.get(f"/v1/jobs/job_{jid2.hex}").json()
    assert job["status"] == "cancelled" and job["result"] is None
    assert JobCancelled


def test_bridge_makes_v1_uploads_usable_by_legacy_pages(stack):
    """M3-08 bridge: /v1 projects and uploads appear in the legacy /api, read via core://."""
    c = signup(stack)
    project = c.post("/v1/projects", json={"name": "Bridge"}).json()
    assert project["legacy_project_id"].startswith("prj-")
    assert any(p["project_id"] == project["legacy_project_id"] for p in c.get("/api/projects/").json())

    dataset_id, job_id = upload_dataset(c, project["id"], GERMAN.read_bytes())
    assert wait_job(c, job_id)["status"] == "succeeded"
    legacy_id = c.get(f"/v1/datasets/{dataset_id}").json()["legacy_file_id"]
    assert legacy_id
    health = c.get(f"/api/data/health/{legacy_id}")
    assert health.status_code == 200 and health.json()["overall_score"] == 100
    cols = c.get(f"/api/data/columns/{legacy_id}").json()["columns"]
    assert len(cols) == 21
    # another user still cannot reach it through the legacy API
    other = signup(stack)
    assert other.get(f"/api/data/health/{legacy_id}").status_code in (403, 404)
