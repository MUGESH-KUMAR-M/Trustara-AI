"""
Regression tests for milestone M0 (docs/07-implementation-plan.md).

Each test pins down one honesty or safety fix so it cannot silently regress.
"""

import io
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


os.environ.setdefault("SECRET_KEY", "test-secret-key-for-m0-regression-tests")

from app.main import app  # noqa: E402
from app.api.legacy.dependencies import get_current_active_user  # noqa: E402
from trustara_engine.trust.score import TrustCalculator  # noqa: E402


# ── M0-09: no default scores, no masking ─────────────────────────────────

class TestEvidenceAwareTrustScore:

    def test_missing_dimensions_are_excluded_not_defaulted(self):
        result = TrustCalculator().calculate_overall_score(
            data_quality_score=90,
            model_performance_score=None,
            explainability_score=None,
            fairness_score=None,
            user_confidence_score=None,
        )
        # Only data quality has evidence, so the score is exactly that value,
        # not a blend with invented 70s (old behaviour gave ~74.5).
        assert result["overall_score"] == 90
        assert set(result["breakdown"]) == {"data_quality"}
        assert set(result["missing_dimensions"]) == {
            "model_performance", "explainability", "fairness", "user_confidence"
        }
        assert result["coverage"] == pytest.approx(0.25)
        assert any("No evidence" in w for w in result["warnings"])

    def test_no_evidence_at_all_gives_no_score(self):
        result = TrustCalculator().calculate_overall_score(None, None, None, None, None)
        assert result["overall_score"] is None
        assert result["grade"] == "No evidence"

    def test_severe_fairness_failure_cannot_be_averaged_into_good(self):
        # The demo's COMPAS case: strong everywhere except fairness.
        result = TrustCalculator().calculate_overall_score(
            data_quality_score=95,
            model_performance_score=90,
            explainability_score=90,
            fairness_score=20,
            user_confidence_score=90,
        )
        assert result["overall_score"] > 60          # the average still looks fine...
        assert result["grade"] == "Fair"             # ...but the grade is capped
        assert result["blocking_dimensions"] == ["fairness"]

    def test_regression_marks_fairness_not_applicable(self):
        result = TrustCalculator().calculate_overall_score(80, 80, 80, None, 80, is_regression=True)
        assert result["not_applicable"] == ["fairness"]
        assert "fairness" not in result["missing_dimensions"]
        assert result["coverage"] == pytest.approx(1.0)


# ── M0-04: generic 500s, no Origin reflection ────────────────────────────

def _boom():
    raise RuntimeError("password=hunter2 at db.internal:5432")


def _boom_http():
    from fastapi import HTTPException
    raise HTTPException(500, "Error: relation users at db.internal:5432 does not exist")


app.add_api_route("/__test__/boom", _boom, methods=["GET"])
app.add_api_route("/__test__/boom-http", _boom_http, methods=["GET"])


class TestSafeErrors:

    def test_500_hides_exception_text(self):
        client = TestClient(app, raise_server_exceptions=False)
        r = client.get("/__test__/boom")
        assert r.status_code == 500
        assert "hunter2" not in r.text and "db.internal" not in r.text
        assert r.json()["detail"] == "Internal server error"
        assert r.json()["request_id"]

    def test_http_500_detail_is_not_sent_to_client(self):
        # Legacy routes raise HTTPException(500, f"...{e}"); the text must not leak.
        client = TestClient(app, raise_server_exceptions=False)
        r = client.get("/__test__/boom-http")
        assert r.status_code == 500
        assert "db.internal" not in r.text
        assert r.json()["detail"] == "Internal server error"
        assert r.headers["x-request-id"] == r.json()["request_id"]

    def test_500_does_not_reflect_foreign_origin(self):
        client = TestClient(app, raise_server_exceptions=False)
        r = client.get("/__test__/boom", headers={"Origin": "https://evil.example"})
        assert r.status_code == 500
        assert "access-control-allow-origin" not in {k.lower() for k in r.headers}

    def test_fake_visualization_endpoints_are_gone(self):
        client = TestClient(app, raise_server_exceptions=False)
        app.dependency_overrides[get_current_active_user] = lambda: {"id": 1, "email": "t@x", "is_active": True}
        try:
            r = client.get("/api/visualizations/trust-radar/any-project")
            assert r.status_code == 404
        finally:
            app.dependency_overrides.pop(get_current_active_user, None)


# ── M0-06: upload size enforced before reading into memory ───────────────

def _find_endpoint(application, module, path, method):
    """Find the endpoint serving `path` in `module`, also inside routers that
    FastAPI nests via include_router (newer FastAPI keeps them un-flattened)."""
    def walk(routes):
        for route in routes:
            inner = getattr(route, "original_router", None)
            if inner is not None:
                found = walk(inner.routes)
                if found:
                    return found
            elif (getattr(route, "path", None) == path
                  and method in getattr(route, "methods", set())
                  and getattr(route.endpoint, "__module__", "") == module):
                return route.endpoint
        return None

    endpoint = walk(application.routes)
    assert endpoint is not None, f"route {method} {path} in {module} not mounted"
    return endpoint

class TestUploadLimit:

    def test_oversized_upload_rejected_with_413(self, monkeypatch):
        # Patch through the mounted endpoint's own globals: other test modules
        # re-import api.* to rebuild the app, so `import app.api.legacy.routes.data` here
        # may not be the module object that serves this app's route.
        endpoint = _find_endpoint(app, "app.api.legacy.routes.data", "/upload", "POST")
        monkeypatch.setitem(endpoint.__globals__, "MAX_UPLOAD_BYTES", 1024)
        app.dependency_overrides[get_current_active_user] = lambda: {"id": 1, "email": "t@x", "is_active": True}
        try:
            client = TestClient(app, raise_server_exceptions=False)
            payload = b"a,b\n" + b"1,2\n" * 1000          # ~4 KB > 1 KB limit
            r = client.post(
                "/api/data/upload",
                files={"file": ("big.csv", io.BytesIO(payload), "text/csv")},
                data={"project_id": "default"},
            )
            assert r.status_code == 413
        finally:
            app.dependency_overrides.pop(get_current_active_user, None)

    def test_declared_content_length_over_limit_rejected_before_read(self):
        client = TestClient(app, raise_server_exceptions=False)
        r = client.post(
            "/api/data/upload",
            content=b"x",
            headers={"Content-Length": str(10 * 1024 ** 3), "Content-Type": "multipart/form-data; boundary=b"},
        )
        assert r.status_code == 413


# ── M0-07: HTML reports are escaped ──────────────────────────────────────

class TestHtmlEscaping:

    def test_audit_html_escapes_user_controlled_values(self, tmp_path):
        from app.services.legacy.trust_auditor import TrustAuditor

        auditor = TrustAuditor("<script>alert(1)</script>", audit_dir=str(tmp_path))
        report = {
            "project_name": "<script>alert(1)</script>",
            "session_id": "s",
            "report_generated": "now",
            "summary": {k: 0 for k in ["total_actions", "data_transformations", "models_trained",
                                       "predictions_made", "bias_checks", "drift_checks"]},
            "compliance": {"status": "CHECKS_COMPLETE", "compliance_score": 1.0, "logged": True},
            "timeline": [{"timestamp": "t", "description": "<img src=x onerror=alert(2)>"}],
            "model_versions": [],
        }
        path = auditor._generate_html_report(report)
        html = Path(path).read_text(encoding="utf-8", errors="replace")
        assert "<script>alert(1)</script>" not in html
        assert "<img src=x" not in html
        assert "&lt;script&gt;" in html
        assert "background: #d4edda" in html          # CSS colour bug fixed

    def test_quality_report_html_escapes_values(self):
        from app.services.legacy.report_generator import ReportGenerator

        html = ReportGenerator().generate_data_quality_report({
            "overall_score": "<b>90</b>",
            "schema": {"total_rows": 10, "total_columns": 2},
            "missing_values": {"total_missing": 0},
            "duplicates": {"count": 0},
        }, output_format="html")
        assert "<b>90</b>" not in html and "&lt;b&gt;90&lt;/b&gt;" in html


# ── Upload parsing: real category values are not turned into missing ─────

class TestUploadMissingValueParsing:

    def test_lowercase_none_is_a_category_not_missing(self):
        endpoint = _find_endpoint(app, "app.api.legacy.routes.data", "/upload", "POST")
        captured = {}

        async def fake_store(df, filename, project_id, user_id, file_type="csv"):
            captured["df"] = df
            return "deadbeef"

        app.dependency_overrides[get_current_active_user] = lambda: {"id": 1, "email": "t@x", "is_active": True}
        service = endpoint.__globals__["data_service"]
        original = service.store_data
        service.store_data = fake_store
        try:
            client = TestClient(app, raise_server_exceptions=False)
            payload = b"other_parties,amount\nnone,1\nguarantor,2\nnone,?\n"
            client.post("/api/data/upload", files={"file": ("x.csv", io.BytesIO(payload), "text/csv")},
                        data={"project_id": "default"})
        finally:
            service.store_data = original
            app.dependency_overrides.pop(get_current_active_user, None)

        df = captured["df"]
        assert df["other_parties"].isna().sum() == 0
        assert (df["other_parties"] == "none").sum() == 2
        assert df["amount"].isna().sum() == 1          # "?" is still a placeholder


# ── Drift endpoint contract matches what the drift modal renders ─────────

def test_drift_response_has_summary_and_per_column_statistics(monkeypatch):
    import numpy as np
    import pandas as pd

    endpoint = _find_endpoint(app, "app.api.legacy.routes.data", "/drift/{file_id}/{baseline_id}", "GET")
    rng = np.random.default_rng(0)
    frames = {
        "base": pd.DataFrame({"a": rng.normal(0, 1, 500), "b": rng.normal(0, 1, 500)}),
        "cur": pd.DataFrame({"a": rng.normal(3, 1, 500), "b": rng.normal(0, 1, 500)}),
    }

    async def fake_get_data(file_id, user_id=None):
        return frames[file_id]

    service = endpoint.__globals__["data_service"]
    monkeypatch.setattr(service, "get_data", fake_get_data)
    app.dependency_overrides[get_current_active_user] = lambda: {"id": 1, "email": "t@x", "is_active": True}
    try:
        r = TestClient(app).get("/api/data/drift/cur/base")
    finally:
        app.dependency_overrides.pop(get_current_active_user, None)

    body = r.json()
    assert r.status_code == 200
    assert body["drift_detected"] is True
    assert body["drifted_columns"] == ["a"]
    assert 0.5 < body["features"]["a"] <= 1.0 and body["features"]["b"] < 0.2
