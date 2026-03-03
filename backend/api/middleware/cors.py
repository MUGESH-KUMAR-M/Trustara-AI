"""
CORS middleware configuration
"""

import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Base origins always permitted (local dev + well-known prod IPs).
# In production, prefer setting ALLOWED_ORIGINS in the k8s ConfigMap so
# no image rebuild is needed when IPs change.
_BASE_ORIGINS = [
    "http://localhost:3000",
    "http://localhost:3001",
    "http://127.0.0.1:3000",
    "http://localhost:30300",
    "http://localhost:30800",
    "http://127.0.0.1:30300",
    "http://127.0.0.1:30800",
    # Azure public IPs (kept as fallback; primary source is ALLOWED_ORIGINS env var)
    "http://57.152.49.7",        # Azure frontend LoadBalancer
    "http://20.62.184.96:8000",  # Azure backend LoadBalancer
]


def _build_origins() -> list[str]:
    origins = list(_BASE_ORIGINS)

    # ALLOWED_ORIGINS env var: comma-separated list injected by k8s ConfigMap.
    # Entries here are *added to* the base list, not replacing it.
    env_val = os.getenv("ALLOWED_ORIGINS", "").strip()
    if env_val:
        for o in env_val.split(","):
            o = o.strip()
            if o and o not in origins:
                origins.append(o)

    print(f"[CORS] Allowed origins ({len(origins)}): {origins}")
    return origins


def setup_cors(app: FastAPI) -> None:
    """Attach CORSMiddleware to the FastAPI application."""
    origins = _build_origins()

    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["*"],
    )