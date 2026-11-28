"""Voxara FastAPI Application Entrypoint."""

from __future__ import annotations

import json
import logging
import sqlite3
from pathlib import Path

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
from app.config.settings import PROJECT_ROOT, get_settings
from app.database.product_db import get_product_db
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


def _seed_product_catalog_if_empty() -> None:
    """Idempotently load pre-verified Niva Bupa product records on fresh local SQLite installs."""
    seed_path = PROJECT_ROOT / "data" / "seed_products.json"
    if not seed_path.exists():
        return
    try:
        pdb = get_product_db()
        db_path = Path(settings.local_data_dir) / "insurevoice.db"
        conn = sqlite3.connect(str(db_path))
        conn.row_factory = sqlite3.Row
        try:
            # Repair any mismatched insurer_id from a prior seed if insurers.id was pre-created
            existing_ins = conn.execute(
                "SELECT id FROM insurers WHERE LOWER(name) LIKE '%niva bupa%' LIMIT 1"
            ).fetchone()
            if existing_ins:
                conn.execute(
                    "UPDATE insurance_products SET insurer_id = ? WHERE insurer_id NOT IN (SELECT id FROM insurers)",
                    (existing_ins["id"],),
                )
                conn.commit()

            if pdb.list_products():
                return

            payload = json.loads(seed_path.read_text(encoding="utf-8"))
            conn.execute("PRAGMA foreign_keys = OFF;")

            # Map seeded insurer IDs to existing insurer rows matched by name (avoids UNIQUE(name) mismatch)
            insurer_id_map: dict[str, str] = {}
            for ins in payload.get("insurers", []):
                old_id = ins["id"]
                row = conn.execute(
                    "SELECT id FROM insurers WHERE LOWER(name) = LOWER(?)", (ins["name"],)
                ).fetchone()
                if row:
                    insurer_id_map[old_id] = row["id"]
                else:
                    cols = list(ins.keys())
                    conn.execute(
                        f"INSERT OR IGNORE INTO insurers ({', '.join(cols)}) VALUES ({', '.join('?' for _ in cols)})",
                        [ins.get(c) for c in cols],
                    )
                    insurer_id_map[old_id] = old_id

            for table, rows in payload.items():
                if table == "insurers" or not rows:
                    continue
                cols = list(rows[0].keys())
                placeholders = ", ".join("?" for _ in cols)
                col_sql = ", ".join(cols)
                sql = f"INSERT OR IGNORE INTO {table} ({col_sql}) VALUES ({placeholders})"
                remapped = []
                for r in rows:
                    vals = []
                    for c in cols:
                        v = r.get(c)
                        if c == "insurer_id" and v in insurer_id_map:
                            v = insurer_id_map[v]
                        vals.append(v)
                    remapped.append(vals)
                conn.executemany(sql, remapped)
            conn.commit()
            logger.info("Seeded %d official product records from %s", len(payload.get("insurance_products", [])), seed_path.name)
        finally:
            conn.close()
    except Exception as exc:
        logger.warning("Skipping product catalog auto-seed: %s", exc)


_seed_product_catalog_if_empty()
