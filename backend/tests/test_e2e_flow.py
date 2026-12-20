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
import uuid
from pathlib import Path

import pytest


pytestmark = pytest.mark.skipif(
    not os.getenv("DATABASE_URL"), reason="needs a live PostgreSQL (set DATABASE_URL)"
)

GERMAN = Path(__file__).resolve().parents[1] / "data" / "german_credit.csv"
PASSWORD = "E2e-test-password-123"


def _login(client, email):
    """Register, verify (console outbox) and sign in on a fresh cookie jar.
    Returns a client whose requests carry the session cookie + CSRF header."""
    import re

    from fastapi.testclient import TestClient
    from app.auth.mailer import console_outbox

    c = TestClient(client.app, base_url="https://testserver")
    c.portal = client.portal
    r = c.post("/v1/auth/register", json={"email": email, "password": PASSWORD, "full_name": "E2E"})
    assert r.status_code == 202, r.text
    token = next(re.search(r"verify-email\?token=([\w-]+)", m.body).group(1)
                 for m in reversed(console_outbox()) if m.to == email)
    assert c.post("/v1/auth/verify-email", json={"token": token}).status_code == 204
    r = c.post("/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    c.headers["X-CSRF-Token"] = r.json()["csrf_token"]
    return c


@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient
    from app.main import app

    with TestClient(app, base_url="https://testserver") as c:
        yield c


def test_full_user_journey_and_isolation(client):
    user = _login(client, f"e2e-{uuid.uuid4().hex[:8]}@example.com")

    r = user.post("/api/projects/", params={"name": "E2E"})
    assert r.status_code == 200, r.text
    pid = str(r.json().get("id") or r.json().get("project_id"))

    with GERMAN.open("rb") as f:
        r = user.post("/api/data/upload", data={"project_id": pid},
                        files={"file": ("german_credit.csv", f, "text/csv")})
    assert r.status_code == 200, r.text
    fid = r.json()["file_id"]

    for path in (f"/api/data/health/{fid}", f"/api/data/summary/{fid}", f"/api/data/columns/{fid}",
                 f"/api/eda/analyze/{fid}", f"/api/eda/patterns/{fid}"):
        assert user.get(path).status_code == 200, path

    r = user.post("/api/models/train", json={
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
    r = user.post("/api/models/predict", json={"model_id": mid, "features": row})
    assert r.status_code == 200, r.text

    r = user.get(f"/api/temporal/evolution/{mid}")
    assert r.status_code == 200, r.text

    r = user.get(f"/api/fairness/fairness-report/{fid}",
                   params={"target": "class", "sensitive_attr": "age"})
    assert r.status_code == 200, r.text

    r = user.post("/api/trust/calculate", json={"project_id": pid, "file_id": fid, "model_id": mid})
    assert r.status_code == 200, r.text
    assert user.get(f"/api/audit/report/{pid}").status_code == 200

    # A second user can reach none of the first user's resources.
    other = _login(client, f"e2e-other-{uuid.uuid4().hex[:8]}@example.com")
    assert other.get(f"/api/data/health/{fid}").status_code in (403, 404)
    assert other.get(f"/api/models/model/{mid}").status_code in (403, 404)
    assert other.get(f"/api/audit/report/{pid}").status_code in (403, 404)
