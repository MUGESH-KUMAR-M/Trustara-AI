"""
CORS configuration.

Two modes:

* development — the exact allowlist *plus* a regex covering localhost and
  private LAN addresses on any port. Without this, opening the dev server
  at your machine's LAN address (http://192.168.x.x:3000, which is what
  `next dev` prints as "Network:") fails every preflighted request while
  form-encoded ones appear to work, because only the former are
  preflighted. That asymmetry is confusing to debug.

* production — the exact allowlist only. No regex, no guessing.
"""

import logging
import os
import re
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

logger = logging.getLogger(__name__)

# Always permitted: local development hosts.
_BASE_ORIGINS = [
    "http://localhost:3000",
    "http://localhost:3001",
    "http://127.0.0.1:3000",
    "http://localhost:30300",
    "http://localhost:30800",
    "http://127.0.0.1:30300",
    "http://127.0.0.1:30800",
]

# Deployment-specific origins. Prefer ALLOWED_ORIGINS in the k8s ConfigMap
# so changing an IP does not require an image rebuild; these remain as a
# fallback for the existing Azure deployment.
_DEPLOY_ORIGINS = [
    "http://57.152.49.7",        # Azure frontend LoadBalancer
    "http://20.62.184.96:8000",  # Azure backend LoadBalancer
]

# localhost, loopback, *.local, and the three RFC1918 private ranges,
# http or https, any port. Never enabled in production.
_DEV_ORIGIN_REGEX = (
    r"^https?://("
    r"localhost"
    r"|127(?:\.\d{1,3}){3}"
    r"|\[::1\]"
    r"|10(?:\.\d{1,3}){3}"
    r"|192\.168(?:\.\d{1,3}){2}"
    r"|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2}"
    r"|[A-Za-z0-9-]+\.local"
    r")(?::\d{1,5})?$"
)


def _is_production() -> bool:
    return os.getenv("ENVIRONMENT", "development").strip().lower() == "production"


def _build_origins() -> list[str]:
    origins = list(_BASE_ORIGINS) + list(_DEPLOY_ORIGINS)

    # Comma-separated list injected by the k8s ConfigMap / .env.
    # Entries are added to the base list, not replacing it.
    env_val = os.getenv("ALLOWED_ORIGINS", "").strip()
    if env_val:
        for o in env_val.split(","):
            o = o.strip().rstrip("/")
            if o and o not in origins:
                origins.append(o)

    return origins


def is_allowed_origin(origin: str) -> bool:
    """
    True if `origin` would be accepted by the CORS middleware.

    Used by the 500 handler: Starlette emits unhandled-exception responses
    from outside CORSMiddleware, so that handler must add the header itself -
    but only for origins the middleware would allow, never by reflection.
    """
    if not origin:
        return False
    origin = origin.rstrip("/")
    if origin in _build_origins():
        return True
    return (not _is_production()) and re.match(_DEV_ORIGIN_REGEX, origin) is not None


def setup_cors(app: FastAPI) -> None:
    """Attach CORSMiddleware to the FastAPI application."""
    origins = _build_origins()
    production = _is_production()
    origin_regex = None if production else _DEV_ORIGIN_REGEX

    if production:
        logger.info("[CORS] production — %d exact origin(s): %s", len(origins), origins)
        if not os.getenv("ALLOWED_ORIGINS", "").strip():
            logger.warning(
                "[CORS] ENVIRONMENT=production but ALLOWED_ORIGINS is unset; "
                "only the built-in origins will be accepted."
            )
    else:
        logger.info(
            "[CORS] development — %d exact origin(s) plus localhost/private-LAN on any port",
            len(origins),
        )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_origin_regex=origin_regex,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Content-Disposition", "X-Request-ID", "Retry-After", "RateLimit-Limit", "RateLimit-Remaining", "RateLimit-Reset"],
        max_age=600,
    )
