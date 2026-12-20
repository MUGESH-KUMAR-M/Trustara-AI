"""M1-03 typed config and M1-04 request ids."""

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings


class TestSettings:

    def test_production_without_required_settings_fails_fast(self):
        with pytest.raises(ValidationError) as exc:
            Settings(ENVIRONMENT="production", SECRET_KEY="", DATABASE_URL="", ALLOWED_ORIGINS="")
        msg = str(exc.value)
        assert "SECRET_KEY" in msg and "DATABASE_URL" in msg and "ALLOWED_ORIGINS" in msg

    def test_short_secret_rejected_in_production(self):
        with pytest.raises(ValidationError):
            Settings(ENVIRONMENT="production", SECRET_KEY="short", DATABASE_URL="postgresql://x/y",
                     ALLOWED_ORIGINS="https://app.example")

    def test_valid_production_settings(self):
        import base64
        s = Settings(ENVIRONMENT="production", SECRET_KEY="k" * 40, DATABASE_URL="postgresql://u@h/db",
                     ALLOWED_ORIGINS="https://app.example", APP_MASTER_KEY=base64.b64encode(b"m" * 32).decode())
        assert s.database_url == "postgresql+asyncpg://u@h/db"

    def test_master_key_must_be_32_bytes(self):
        import base64
        with pytest.raises(ValidationError) as exc:
            Settings(ENVIRONMENT="production", SECRET_KEY="k" * 40, DATABASE_URL="postgresql://u@h/db",
                     ALLOWED_ORIGINS="https://app.example", APP_MASTER_KEY=base64.b64encode(b"short").decode())
        assert "APP_MASTER_KEY" in str(exc.value)

    def test_url_built_from_postgres_parts_is_quoted(self):
        s = Settings(ENVIRONMENT="development", DATABASE_URL="", POSTGRES_USER="u", POSTGRES_PASSWORD="p@ss:w/rd",
                     POSTGRES_HOST="db", POSTGRES_PORT=5432, POSTGRES_DB="d")
        assert s.database_url == "postgresql+asyncpg://u:p%40ss%3Aw%2Frd@db:5432/d"

    def test_development_needs_nothing(self):
        Settings(ENVIRONMENT="development", SECRET_KEY="", DATABASE_URL="")


class TestRequestId:

    @pytest.fixture
    def client(self):
        from app.main import app
        return TestClient(app, raise_server_exceptions=False)

    def test_valid_incoming_id_is_echoed(self, client):
        r = client.get("/", headers={"X-Request-ID": "abc12345-trace"})
        assert r.headers["x-request-id"] == "abc12345-trace"

    def test_missing_id_is_generated(self, client):
        r = client.get("/")
        assert len(r.headers["x-request-id"]) == 32

    def test_malformed_id_is_replaced(self, client):
        r = client.get("/", headers={"X-Request-ID": "bad id\r\ninjected"})
        assert r.headers["x-request-id"] != "bad id\r\ninjected"
        assert len(r.headers["x-request-id"]) == 32

    def test_500_body_and_header_share_the_id(self, client):
        from app.main import app

        def explode():
            raise RuntimeError("secret detail")

        app.add_api_route("/__test__/explode-rid", explode, methods=["GET"])
        r = client.get("/__test__/explode-rid", headers={"X-Request-ID": "trace-0001"})
        assert r.status_code == 500
        assert r.json()["request_id"] == "trace-0001"
        assert r.headers["x-request-id"] == "trace-0001"
        assert "secret detail" not in r.text


def test_env_example_documents_every_setting():
    from pathlib import Path

    example = (Path(__file__).resolve().parents[2] / ".env.example").read_text(encoding="utf-8")
    missing = [name for name in Settings.model_fields if f"{name}=" not in example]
    assert not missing, f".env.example does not document: {missing}"


def test_dev_outbox_is_never_mounted_when_deployed():
    import base64
    import importlib
    import sys

    from app import config

    env = {"ENVIRONMENT": "production", "SECRET_KEY": "k" * 40, "DATABASE_URL": "postgresql://u@h/db",
           "ALLOWED_ORIGINS": "https://app.example", "APP_MASTER_KEY": base64.b64encode(b"m" * 32).decode()}
    import os
    saved = {k: os.environ.get(k) for k in env}
    os.environ.update(env)
    try:
        config.get_settings.cache_clear()
        sys.modules.pop("app.api.v1", None)
        v1 = importlib.import_module("app.api.v1")
        paths = {getattr(r, "path", "") for r in v1.router.routes}
        assert "/dev/outbox" not in paths
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        config.get_settings.cache_clear()
        sys.modules.pop("app.api.v1", None)
        importlib.import_module("app.api.v1")
