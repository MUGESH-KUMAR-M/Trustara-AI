"""
Typed application configuration (M1-03).

Every environment variable the backend reads is declared here, with its
default and meaning; `.env.example` documents the same set. Code should use
`get_settings()` instead of calling `os.getenv` directly.

Startup fails fast in production when a required setting is missing.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=None,          # the process environment is the source of truth
        extra="ignore",
        case_sensitive=True,
    )

    # ── Runtime ─────────────────────────────────────────────────────────
    ENVIRONMENT: Literal["development", "test", "staging", "production"] = Field(
        "development", description="development | test | staging | production"
    )
    LOG_LEVEL: str = Field("INFO", description="Root log level")
    LOG_FORMAT: Literal["json", "console"] = Field(
        "json", description="json in deployed environments, console for local reading"
    )

    # ── Security ────────────────────────────────────────────────────────
    SECRET_KEY: str = Field("", description="Server secret (derives CSRF tokens). Required (>= 32 chars) when deployed")
    ALLOWED_ORIGINS: str = Field("", description="Comma-separated browser origins allowed by CORS")
    TRUSTED_PROXY_HOPS: int = Field(
        0, ge=0, description="Reverse proxies in front of the API; 0 = ignore X-Forwarded-For"
    )

    APP_MASTER_KEY: str = Field(
        "", description="base64 of 32 random bytes; encrypts TOTP secrets. Required in staging/production"
    )
    SESSION_COOKIE_SECURE: bool = Field(
        True, description="Secure + __Host- session cookies; false only for plain-http dev on a non-localhost host"
    )
    REQUIRE_EMAIL_VERIFICATION: bool = Field(True, description="Block login until the email is verified")

    # ── Email ───────────────────────────────────────────────────────────
    PUBLIC_APP_URL: str = Field("http://localhost:3000", description="Frontend base URL used in emailed links")
    MAIL_BACKEND: Literal["console", "smtp"] = Field("console", description="console logs emails; smtp sends them")
    MAIL_FROM: str = Field("Trustara <no-reply@localhost>", description="From header for outgoing email")
    SMTP_HOST: str = Field("", description="SMTP server (MAIL_BACKEND=smtp)")
    SMTP_PORT: int = Field(587, description="SMTP port; 587 uses STARTTLS")
    SMTP_USERNAME: str = Field("", description="SMTP username")
    SMTP_PASSWORD: str = Field("", description="SMTP password")

    # ── Database ────────────────────────────────────────────────────────
    DATABASE_URL: str = Field("", description="postgresql+asyncpg://user:pass@host:port/db")
    POSTGRES_USER: str = Field("", description="Used to build the URL when DATABASE_URL is unset")
    POSTGRES_PASSWORD: str = Field("", description="Used to build the URL when DATABASE_URL is unset")
    POSTGRES_HOST: str = Field("localhost", description="Used to build the URL when DATABASE_URL is unset")
    POSTGRES_PORT: int = Field(5432, description="Used to build the URL when DATABASE_URL is unset")
    POSTGRES_DB: str = Field("trustai_db", description="Used to build the URL when DATABASE_URL is unset")

    # ── Queue / cache ───────────────────────────────────────────────────
    REDIS_URL: str = Field("redis://localhost:6379/0", description="Celery broker and rate-limit store")

    # ── Uploads and compute ─────────────────────────────────────────────
    MAX_UPLOAD_MB: int = Field(200, gt=0, description="Largest accepted upload in MB")
    CPU_WORKER_THREADS: int = Field(4, gt=0, description="Concurrent CPU-bound jobs in the API process")

    # ── Object storage ──────────────────────────────────────────────────
    STORAGE_BACKEND: Literal["local", "s3"] = Field("local", description="local disk (dev) or s3 (AWS S3 / MinIO)")
    STORAGE_LOCAL_DIR: str = Field("outputs/objects", description="Root directory for STORAGE_BACKEND=local")
    PUBLIC_API_URL: str = Field("http://localhost:8000", description="API base URL browsers use (local presigned links)")
    S3_REGION: str = Field("ap-south-1", description="S3 region")
    S3_PUBLIC_ENDPOINT_URL: str | None = Field(
        None, description="Endpoint browsers reach for presigned URLs (MinIO: http://localhost:9000)"
    )
    USE_CLOUD_STORAGE: bool = Field(False, description="Legacy /api uploads: store datasets in S3 (removed in M3-08)")
    S3_BUCKET_NAME: str = Field("trustai-datasets", description="Bucket for datasets")
    S3_ENDPOINT_URL: str | None = Field(None, description="Custom endpoint (MinIO); unset for AWS")
    AWS_ACCESS_KEY_ID: str | None = Field(None, description="Leave unset to use the instance role")
    AWS_SECRET_ACCESS_KEY: str | None = Field(None, description="Leave unset to use the instance role")

    # ── Optional local LLM ──────────────────────────────────────────────
    OLLAMA_BASE_URL: str | None = Field(None, description="Ollama server; unset = config.yaml value")
    OLLAMA_MODEL: str | None = Field(None, description="Ollama model name")
    OLLAMA_TIMEOUT: int | None = Field(None, description="Ollama request timeout in seconds")

    @property
    def is_deployed(self) -> bool:
        return self.ENVIRONMENT in ("staging", "production")

    @property
    def master_key_bytes(self) -> bytes | None:
        """The decoded 32-byte master key, or None if unset/invalid."""
        import base64
        import binascii

        try:
            raw = base64.b64decode(self.APP_MASTER_KEY.strip(), validate=True)
        except (binascii.Error, ValueError):
            return None
        return raw if len(raw) == 32 else None

    @property
    def max_upload_bytes(self) -> int:
        return self.MAX_UPLOAD_MB * 1024 * 1024

    @property
    def database_url(self) -> str:
        """Resolved async SQLAlchemy URL ('' when nothing is configured)."""
        url = self.DATABASE_URL.strip()
        if not url and self.POSTGRES_USER:
            from urllib.parse import quote

            auth = quote(self.POSTGRES_USER, safe="")
            if self.POSTGRES_PASSWORD:
                auth += ":" + quote(self.POSTGRES_PASSWORD, safe="")
            url = f"postgresql+asyncpg://{auth}@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        if url.startswith("postgresql://"):
            url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
        return url

    @model_validator(mode="after")
    def _required_when_deployed(self) -> "Settings":
        if not self.is_deployed:
            return self
        problems = []
        if len(self.SECRET_KEY.strip()) < 32:
            problems.append("SECRET_KEY must be set to at least 32 characters")
        if not self.database_url:
            problems.append("DATABASE_URL (or POSTGRES_USER/POSTGRES_PASSWORD/...) must be set")
        if not self.ALLOWED_ORIGINS.strip():
            problems.append("ALLOWED_ORIGINS must list the frontend origin(s)")
        if not self.master_key_bytes:
            problems.append("APP_MASTER_KEY must be base64 of 32 random bytes")
        if self.MAIL_BACKEND == "smtp" and not self.SMTP_HOST:
            problems.append("SMTP_HOST is required when MAIL_BACKEND=smtp")
        if problems:
            raise ValueError(
                f"Invalid configuration for ENVIRONMENT={self.ENVIRONMENT}: " + "; ".join(problems)
                + ". See .env.example."
            )
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


def reload_settings() -> Settings:
    """Re-read the environment (tests that change env vars at runtime)."""
    get_settings.cache_clear()
    return get_settings()
