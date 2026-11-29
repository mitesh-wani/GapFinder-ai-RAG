"""
GapFinder AI — FastAPI application entry point.
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.db import create_pool, close_pool
from app.core.logging import setup_logging
from app.services.pipeline import recover_stuck_jobs


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown logic."""
    setup_logging()
    if settings.database_url:
        try:
            await create_pool()
            # Recover jobs stuck in 'processing' from a previous crash
            await recover_stuck_jobs()
        except Exception as e:
            print(f"\n[WARNING] Could not connect to database: {e}\nCheck your DATABASE_URL in .env\n")
    else:
        print("\n[NOTICE] DATABASE_URL is not set in .env. API calls requiring DB will fail until it is added.\n")
    yield
    await close_pool()


app = FastAPI(
    title="GapFinder AI",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS — allow the React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins.split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API routes
from app.api.routes_subjects import router as subjects_router
from app.api.routes_files import router as files_router
from app.api.routes_process import router as process_router
from app.api.routes_quiz import router as quiz_router
from app.api.routes_gap import router as gap_router
from app.api.routes_ask import router as ask_router
from app.api.routes_dashboard import router as dashboard_router
from app.api.routes_classes import router as classes_router

app.include_router(subjects_router)
app.include_router(files_router)
app.include_router(process_router)
app.include_router(quiz_router)
app.include_router(gap_router)
app.include_router(ask_router)
app.include_router(dashboard_router)
app.include_router(classes_router)


@app.get("/")
async def root():
    """Root info — confirms API is up."""
    return {
        "name": "GapFinder AI API",
        "status": "running",
        "health": "/health",
        "docs": "/docs",
    }


@app.get("/health")
async def health():
    """Liveness check — no auth required."""
    return {"status": "ok", "version": "0.1.0"}
