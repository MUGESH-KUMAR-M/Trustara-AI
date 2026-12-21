"""
FastAPI Backend for TrustAI Platform
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pathlib import Path

from app.config import get_settings
from app.core.logging import RequestIdMiddleware, configure_logging, current_request_id, get_logger

settings = get_settings()          # fails fast on invalid production configuration
configure_logging(settings.LOG_LEVEL, settings.LOG_FORMAT)

from app.api.legacy.routes import data, eda, models, audit, trust, temporal, fairness, projects  # noqa: E402
from app.middleware.cors import setup_cors, is_allowed_origin  # noqa: E402
from app.db.db_manager import db_manager  # noqa: E402
from app.api.v1 import router as v1_router  # noqa: E402
from app.core.problems import Problem, problem_handler, validation_problem  # noqa: E402
from fastapi.exceptions import RequestValidationError  # noqa: E402
from fastapi.exception_handlers import request_validation_exception_handler  # noqa: E402
from app.core.concurrency import shutdown_executor  # noqa: E402

logger = get_logger(__name__)


def _resolve_stored_path(file_path: str) -> Path | None:
    """
    Turn a stored file_path into a real filesystem path.

    Paths are stored with a scheme prefix ("local://…", "s3://…"). Passing
    the raw value to Path() never resolves, so a naive existence check
    reports every local dataset as missing and deletes the row.
    Returns None for locations we cannot check cheaply (S3).
    """
    if not file_path:
        return None
    if file_path.startswith("local://"):
        return Path(file_path[len("local://"):])
    if file_path.startswith(("s3://", "core://")):
        return None          # remote: never purge on a local existence check
    return Path(file_path)   # legacy rows stored a bare path


async def _purge_stale_datasets() -> None:
    """
    Drop dataset rows whose backing file is genuinely gone, repairing state
    after a pod restart or an emptyDir -> PVC migration. ON DELETE CASCADE
    removes the related EDA/model rows.
    """
    rows = await db_manager.fetch_all("SELECT file_id, file_path FROM datasets")
    removed = 0
    skipped_remote = 0

    for row in rows:
        file_id, file_path = row[0], row[1]
        resolved = _resolve_stored_path(file_path)

        if resolved is None:
            skipped_remote += 1
            continue
        if resolved.exists():
            continue

        await db_manager.execute_query(
            "DELETE FROM datasets WHERE file_id = :fid", {"fid": file_id}
        )
        logger.info("stale_dataset_removed", file_id=file_id, file_path=file_path)
        removed += 1

    logger.info("stale_dataset_check", checked=len(rows), removed=removed, skipped_remote=skipped_remote)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown, replacing the deprecated on_event hooks."""
    logger.info("startup", environment=settings.ENVIRONMENT)

    if await db_manager.check_connection():
        logger.info("database_connected")
        if await db_manager.init_db():
            logger.info("database_schema_initialized")
        else:
            logger.warning("database_schema_init_skipped")
        try:
            await _purge_stale_datasets()
        except Exception:
            logger.exception("stale_dataset_cleanup_failed")
    else:
        logger.error("database_unreachable", hint="ensure PostgreSQL is running and DATABASE_URL is set")

    yield

    shutdown_executor(wait=True)
    await db_manager.close()
    logger.info("shutdown_complete")


# Initialize FastAPI app
app = FastAPI(
    title="TrustAI Platform API",
    description="End-to-End Trustworthy AI with Complete Innovation Suite",
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# Configure CORS (reads origins from cors.py + ALLOWED_ORIGINS env var)
setup_cors(app)

# M0-06: reject oversized bodies from the declared Content-Length before any
# byte is read or spooled. The upload route re-checks while streaming, for
# clients that omit or misreport the header.
_MAX_BODY_BYTES = settings.max_upload_bytes + 1024 * 1024  # + multipart overhead


@app.middleware("http")
async def limit_request_body(request: Request, call_next):
    declared = request.headers.get("content-length")
    if declared is not None:
        try:
            too_big = int(declared) > _MAX_BODY_BYTES
        except ValueError:
            return JSONResponse(status_code=400, content={"detail": "Invalid Content-Length"})
        if too_big:
            return JSONResponse(
                status_code=413,
                content={"detail": f"Request body exceeds {_MAX_BODY_BYTES // (1024 * 1024)}MB limit"},
            )
    return await call_next(request)

# Error handlers (M0-04).
#
# CORS headers on error responses are added by CORSMiddleware itself for
# allowed origins; these handlers must never reflect an arbitrary Origin
# header (that turned every error response into a CORS bypass).
#
# Unhandled exceptions are logged with a stack trace and a request id, and the
# client receives only a generic message - exception text can leak SQL,
# file paths and internal hostnames.
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    if exc.status_code >= 500:
        # Many legacy routes raise HTTPException(500, f"...{e}"). Log the
        # detail server-side and send the client a generic message only.
        request_id = current_request_id() or ""
        logger.error("http_5xx", status_code=exc.status_code, detail=str(exc.detail))
        headers = dict(getattr(exc, "headers", None) or {})
        headers["X-Request-ID"] = request_id
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": "Internal server error", "request_id": request_id},
            headers=headers,
        )
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
        headers=getattr(exc, "headers", None) or None,
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    request_id = current_request_id() or ""
    logger.exception("unhandled_error", exc_type=type(exc).__name__)
    headers = {"X-Request-ID": request_id}
    origin = request.headers.get("origin", "")
    if is_allowed_origin(origin):
        headers.update({
            "Access-Control-Allow-Origin": origin,
            "Access-Control-Allow-Credentials": "true",
            "Vary": "Origin",
        })
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error", "request_id": request_id},
        headers=headers,
    )


app.add_exception_handler(Problem, problem_handler)


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    # /v1 speaks RFC 9457; the legacy /api keeps FastAPI's default shape.
    if request.url.path.startswith("/v1/"):
        return validation_problem(request, exc)
    return await request_validation_exception_handler(request, exc)


app.include_router(v1_router, prefix="/v1")

# Legacy routers (deprecated; removed in M3-08)
app.include_router(projects.router, prefix="/api/projects", tags=["Project Management"])
app.include_router(data.router, prefix="/api/data", tags=["Data Management"])
app.include_router(eda.router, prefix="/api/eda", tags=["Exploratory Data Analysis"])
app.include_router(models.router, prefix="/api/models", tags=["Model Training & Prediction"])
app.include_router(audit.router, prefix="/api/audit", tags=["Audit & Compliance"])
app.include_router(trust.router, prefix="/api/trust", tags=["Trust Monitoring"])
app.include_router(temporal.router, prefix="/api/temporal", tags=["Temporal Explainer"])
app.include_router(fairness.router, prefix="/api/fairness", tags=["Fairness Engineering"])


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "TrustAI Platform API v2.0",
        "status": "running",
        "innovations": [
            "Continuous Trust Score",
            "Automated Data Quality",
            "Natural Language Data Science",
            "Temporal Explainer (NEW)",
            "Fairness-Aware Feature Engineering (NEW)"
        ],
        "documentation": "/docs"
    }


@app.get("/health")
async def health_check():
    """
    Readiness probe. Reports the real database state rather than a constant,
    so a pod with an unreachable database is not routed traffic.
    """
    db_ok = await db_manager.check_connection()
    return JSONResponse(
        status_code=200 if db_ok else 503,
        content={
            "status": "healthy" if db_ok else "degraded",
            "service": "TrustAI Platform Backend",
            "version": app.version,
            "database": "up" if db_ok else "down",
        },
    )



# Outermost user middleware: every log line and response carries the id.
app.add_middleware(RequestIdMiddleware)
