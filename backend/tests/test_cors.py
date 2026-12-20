"""
CORS regression tests.

The original defect: the allowlist held only localhost/127.0.0.1, so opening
the dev server at the machine's LAN address (which `next dev` prints as
"Network:") failed every preflighted request. Form-encoded logins still
appeared to work because they are CORS-safelisted and never preflighted,
which made the failure look random rather than systematic.
"""

import importlib
import os
import sys

import pytest
from fastapi.testclient import TestClient



def _client(environment: str) -> TestClient:
    """Build the app fresh so the CORS middleware re-reads the environment."""
    # Only the modules that read the CORS environment at import time are
    # rebuilt; the DB layer stays imported (it would refuse to start in
    # "production" without a database, which is correct but not under test).
    previous = os.environ.get("ENVIRONMENT")
    os.environ["ENVIRONMENT"] = environment
    os.environ.setdefault("SECRET_KEY", "test-secret-for-cors")
    try:
        for name in ("app.main", "app.middleware.cors"):
            sys.modules.pop(name, None)
        module = importlib.import_module("app.main")
    finally:
        if previous is None:
            os.environ.pop("ENVIRONMENT", None)
        else:
            os.environ["ENVIRONMENT"] = previous
    return TestClient(module.app)


def _preflight(client: TestClient, origin: str):
    return client.options(
        "/api/auth/register",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )


LAN_ORIGINS = [
    "http://192.168.2.201:3000",
    "http://10.0.5.22:3000",
    "http://172.20.16.1:3000",
]

LOCAL_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]

FOREIGN_ORIGINS = [
    "https://evil.example.com",
    "http://myapp.attacker.io",
    "http://localhost.attacker.io",
    "http://192.168.2.201.attacker.io",
]


@pytest.mark.parametrize("origin", LOCAL_ORIGINS + LAN_ORIGINS)
def test_dev_allows_localhost_and_private_lan(origin):
    r = _preflight(_client("development"), origin)
    assert r.status_code == 200, f"{origin} was blocked: {r.text}"
    assert r.headers.get("access-control-allow-origin") == origin


@pytest.mark.parametrize("origin", FOREIGN_ORIGINS)
def test_dev_still_blocks_foreign_origins(origin):
    """The dev regex must be anchored — a lookalike host must not slip through."""
    r = _preflight(_client("development"), origin)
    assert r.status_code == 400, f"{origin} was wrongly allowed"


@pytest.mark.parametrize("origin", LAN_ORIGINS)
def test_production_blocks_private_lan(origin):
    r = _preflight(_client("production"), origin)
    assert r.status_code == 400, f"{origin} must not be allowed in production"


def test_production_allows_configured_origin():
    os.environ["ALLOWED_ORIGINS"] = "https://trustara.example.com"
    try:
        client = _client("production")
        r = _preflight(client, "https://trustara.example.com")
        assert r.status_code == 200
        assert r.headers.get("access-control-allow-origin") == "https://trustara.example.com"
    finally:
        os.environ.pop("ALLOWED_ORIGINS", None)


def test_json_endpoints_are_preflighted_at_all():
    """
    Guards the asymmetry that hid the bug: JSON requests are preflighted,
    form-encoded ones are not. If registration ever stops accepting JSON this
    test should be revisited rather than deleted.
    """
    client = _client("development")
    r = _preflight(client, "http://localhost:3000")
    allowed = r.headers.get("access-control-allow-headers", "")
    assert "content-type" in allowed.lower() or allowed == "*"
