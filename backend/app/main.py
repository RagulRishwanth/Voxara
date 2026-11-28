"""Voxara FastAPI Application Entrypoint."""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import (
    auth,
    customers,
    dashboard,
    intelligence,
    meetings,
    product_intelligence,
    recording,
    reports,
    settings as settings_routes,
    transcription,
)
from app.config.settings import get_settings
from app.database.supabase import DatabaseError, get_database_mode

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("insurevoice")

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "AI-Powered Voice Sales Assistant for Indian Insurance Agents. "
        "Record customer meetings, transcribe Tamil/English code-mixed speech with Sarvam AI (Saaras v4), "
        "extract structured customer intelligence with Google Gemini, and generate BELIEF — FINAL BELIEF PITCH DECK PDF reports."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(DatabaseError)
async def database_error_handler(request: Request, exc: DatabaseError):
    logger.error("Database error on %s: %s", request.url.path, exc)
    return JSONResponse(
        status_code=503,
        content={"detail": "Database service error. Please verify your database connection and retry."},
    )


@app.get("/api/health", tags=["System"])
def health_check():
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
        "database_mode": get_database_mode(),
        "sarvam_configured": bool(settings.sarvam_api_key.strip()),
        "gemini_configured": bool(settings.gemini_api_key.strip() and settings.gemini_model.strip()),
        "supabase_configured": settings.supabase_configured,
    }


# Register modular API routers
app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(customers.router)
app.include_router(meetings.router)
app.include_router(recording.router)
app.include_router(transcription.router)
app.include_router(intelligence.router)
app.include_router(reports.router)
app.include_router(product_intelligence.router)
app.include_router(settings_routes.router)
