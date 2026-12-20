"""
End-to-end regression test of the user journey the frontend drives:
register -> login -> project -> upload -> health/EDA -> train -> predict ->
fairness -> temporal -> trust -> audit, plus cross-user isolation.

Needs a real PostgreSQL. Runs only when DATABASE_URL is set, e.g.:

    DATABASE_URL=postgresql+asyncpg://trustai@localhost:5433/trustai_test pytest tests/test_e2e_flow.py

Regressions it pins down:
* upload failed with 500 because pyarrow >= 20 needs NumPy 2 (numpy is pinned < 2)
* training with enable_temporal=True silently tracked nothing (called a
  method that does not exist) and still reported success
"""

import csv
import os
import sys
import uuid
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).parent.parent))

pytestmark = pytest.mark.skipif(
    not os.getenv("DATABASE_URL"), reason="needs a live PostgreSQL (set DATABASE_URL)"
)

GERMAN = Path(__file__).resolve().parents[1] / "data" / "german_credit.csv"
PASSWORD = "E2e-test-password-123"


def _login(client, email):
    r = client.post("/api/auth/register", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    r = client.post("/api/auth/login", data={"username": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient
    from api.main import app

    with TestClient(app) as c:
        yield c


def test_full_user_journey_and_isolation(client):
    h = _login(client, f"e2e-{uuid.uuid4().hex[:8]}@example.com")

    r = client.post("/api/projects/", params={"name": "E2E"}, headers=h)
    assert r.status_code == 200, r.text
    pid = str(r.json().get("id") or r.json().get("project_id"))

    with GERMAN.open("rb") as f:
        r = client.post("/api/data/upload", headers=h, data={"project_id": pid},
                        files={"file": ("german_credit.csv", f, "text/csv")})
    assert r.status_code == 200, r.text
    fid = r.json()["file_id"]

    for path in (f"/api/data/health/{fid}", f"/api/data/summary/{fid}", f"/api/data/columns/{fid}",
                 f"/api/eda/analyze/{fid}", f"/api/eda/patterns/{fid}"):
        assert client.get(path, headers=h).status_code == 200, path

    r = client.post("/api/models/train", headers=h, json={
        "file_id": fid, "target_column": "class", "test_size": 0.25, "enable_temporal": True,
    })
    assert r.status_code == 200, r.text
    body = r.json()
    mid = body["model_id"]
    assert body["temporal_tracking"]["error"] is None
    assert body["temporal_tracking"]["checkpoints_tracked"] == 5

    with GERMAN.open() as f:
        row = next(csv.DictReader(f))
    row.pop("class")
    r = client.post("/api/models/predict", headers=h, json={"model_id": mid, "features": row})
    assert r.status_code == 200, r.text

    r = client.get(f"/api/temporal/evolution/{mid}", headers=h)
    assert r.status_code == 200, r.text

    r = client.get(f"/api/fairness/fairness-report/{fid}", headers=h,
                   params={"target": "class", "sensitive_attr": "age"})
    assert r.status_code == 200, r.text

    r = client.post("/api/trust/calculate", headers=h, json={"project_id": pid, "file_id": fid, "model_id": mid})
    assert r.status_code == 200, r.text
    assert client.get(f"/api/audit/report/{pid}", headers=h).status_code == 200

    # A second user can reach none of the first user's resources.
    other = _login(client, f"e2e-other-{uuid.uuid4().hex[:8]}@example.com")
    assert client.get(f"/api/data/health/{fid}", headers=other).status_code in (403, 404)
    assert client.get(f"/api/models/model/{mid}", headers=other).status_code in (403, 404)
    assert client.get(f"/api/audit/report/{pid}", headers=other).status_code in (403, 404)
