"""
FastAPI Backend for TrustAI Platform
"""

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
import sys
from pathlib import Path

# Add parent directory to path
sys.path.append(str(Path(__file__).parent.parent))

from api.routes import data, eda, models, audit, trust, temporal, fairness, auth, projects, visualizations
from api.middleware.cors import setup_cors
from database.db_manager import db_manager

# Initialize FastAPI app
app = FastAPI(
    title="TrustAI Platform API",
    description="End-to-End Trustworthy AI with Complete Innovation Suite",
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Configure CORS (reads origins from cors.py + ALLOWED_ORIGINS env var)
setup_cors(app)

# Ensure CORS headers are present even on error responses (401, 403, 500, etc.)
# FastAPI raises HTTPException BEFORE CORSMiddleware can add headers,
# so we must manually inject the header here.
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    origin = request.headers.get("origin", "")
    headers = {"Access-Control-Allow-Origin": origin} if origin else {}
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
        headers=headers,
    )

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    origin = request.headers.get("origin", "")
    headers = {"Access-Control-Allow-Origin": origin} if origin else {}
    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error", "detail": str(exc)},
        headers=headers,
    )


# Include routers
app.include_router(auth.router, prefix="/api/auth", tags=["Authentication"])
app.include_router(projects.router, prefix="/api/projects", tags=["Project Management"])
app.include_router(data.router, prefix="/api/data", tags=["Data Management"])
app.include_router(eda.router, prefix="/api/eda", tags=["Exploratory Data Analysis"])
app.include_router(models.router, prefix="/api/models", tags=["Model Training & Prediction"])
app.include_router(audit.router, prefix="/api/audit", tags=["Audit & Compliance"])
app.include_router(trust.router, prefix="/api/trust", tags=["Trust Monitoring"])
app.include_router(temporal.router, prefix="/api/temporal", tags=["Temporal Explainer"])
app.include_router(fairness.router, prefix="/api/fairness", tags=["Fairness Engineering"])
app.include_router(visualizations.router, prefix="/api/visualizations", tags=["Dynamic Visualizations"])


@app.on_event("startup")
async def startup_event():
    """
    Initialize database on startup and purge stale dataset records.
    """
    print("=" * 60)
    print("🚀 Starting TrustAI Platform Backend")
    print("=" * 60)

    # Check database connection
    if db_manager.check_connection():
        print("✓ Database connection successful")
        # Initialize database schema
        if db_manager.init_db():
            print("✓ Database schema initialized")
        else:
            print("⚠️  Database schema initialization skipped (may already exist)")

        # ── Purge stale dataset records whose files no longer exist on disk ──
        # Repairs state after pod restarts / emptyDir → PVC migrations.
        # ON DELETE CASCADE removes related EDA/model rows automatically.
        try:
            rows = await db_manager.fetch_all("SELECT file_id, file_path FROM datasets")
            removed = 0
            for row in rows:
                file_id, file_path = row[0], row[1]
                if file_path and not Path(file_path).exists():
                    await db_manager.execute_query(
                        "DELETE FROM datasets WHERE file_id = :fid",
                        {"fid": file_id},
                    )
                    print(f"  🗑  Removed stale dataset record: {file_id} ({file_path})")
                    removed += 1
            if removed:
                print(f"✓ Purged {removed} stale dataset record(s)")
            else:
                print("✓ No stale datasets found")
        except Exception as e:
            print(f"⚠️  Stale-dataset cleanup failed (non-fatal): {e}")
    else:
        print("⚠️  WARNING: Database not accessible. Some features may not work.")
        print("   Please ensure PostgreSQL is running and DATABASE_URL is configured.")

    print("=" * 60)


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
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "TrustAI Platform Backend",
        "version": "1.0.0"
    }


@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Global exception handler"""
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "detail": str(exc)
        }
    )


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )