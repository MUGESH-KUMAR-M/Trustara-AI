"""/v1/healthz (process up) and /v1/readyz (dependencies reachable)."""

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.config import get_settings
from app.db.db_manager import engine

router = APIRouter(tags=["system"])


@router.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/readyz")
async def readyz() -> JSONResponse:
    checks: dict[str, str] = {}
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        checks["database"] = "up"
    except Exception:
        checks["database"] = "down"
    try:
        import redis.asyncio as aioredis

        client = aioredis.from_url(get_settings().REDIS_URL, socket_timeout=1, socket_connect_timeout=1)
        await client.ping()
        await client.aclose()
        checks["redis"] = "up"
    except Exception:
        checks["redis"] = "down"
    ready = checks["database"] == "up"            # Redis is degraded-mode, not fatal (rate limits fall back)
    return JSONResponse(status_code=200 if ready else 503, content={"ready": ready, "checks": checks})
