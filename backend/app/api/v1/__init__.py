"""The /v1 API (docs/04). Mounted by app.main under the /v1 prefix."""

from fastapi import APIRouter

from app.api.v1 import auth, orgs, resources, system
from app.config import get_settings

router = APIRouter()
router.include_router(system.router)
router.include_router(auth.router)
router.include_router(auth.me_router)
router.include_router(orgs.router)
router.include_router(orgs.keys_router)
router.include_router(resources.router)

_settings = get_settings()
if _settings.STORAGE_BACKEND == "local":
    from app.api.v1 import storage

    router.include_router(storage.router)
if _settings.ENVIRONMENT in ("development", "test") and _settings.MAIL_BACKEND == "console":
    from app.api.v1 import dev

    router.include_router(dev.router)
