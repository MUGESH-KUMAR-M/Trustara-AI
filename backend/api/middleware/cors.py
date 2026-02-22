"""
CORS middleware configuration
"""

import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware


def setup_cors(app: FastAPI):
    """Configure CORS for Next.js frontend"""

    origins = [
        "http://localhost:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3000",
        "http://localhost:30300",
        "http://localhost:30800",
        "http://127.0.0.1:30300",
        "http://127.0.0.1:30800",
        # Azure public IPs
        "http://57.152.49.7",       # Azure frontend
        "http://20.62.184.96:8000", # Azure backend
    ]

    # ALLOWED_ORIGINS env var: comma-separated extra origins
    extra = os.getenv("ALLOWED_ORIGINS", "")
    for o in extra.split(","):
        o = o.strip()
        if o and o not in origins:
            origins.append(o)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["*"]
    )