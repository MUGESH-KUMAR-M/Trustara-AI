# TrustAI Platform - Backend Dockerfile (FastAPI)
# Multi-stage build for smaller final image

# ── Stage 1: Build / dependency install ──────────────────────────
FROM python:3.11-slim AS builder

WORKDIR /app

# System build deps
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python deps into a prefix so we can copy cleanly
# Build context: repository root (docker-compose.yml) so the engine package is available
COPY backend/requirements.txt backend/requirements.txt
COPY engine engine
RUN pip install --no-cache-dir --prefix=/install -r backend/requirements.txt ./engine

# ── Stage 2: Runtime image ────────────────────────────────────────
FROM python:3.11-slim AS runtime

WORKDIR /app

# Only runtime system deps (libgomp1 required by LightGBM for OpenMP)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Copy installed packages from builder
COPY --from=builder /install /usr/local

# Copy application source
COPY backend/ .

# Create required runtime directories
RUN mkdir -p data/raw data/processed data/sample \
    outputs/audit_logs outputs/trust_logs \
    models/saved models/temporal

# Non-root user for security
RUN useradd -m -u 1000 trustai && chown -R trustai:trustai /app
USER trustai

# FastAPI port
EXPOSE 8000

# Health check against FastAPI root endpoint
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:8000/ || exit 1

# Start FastAPI with uvicorn
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]