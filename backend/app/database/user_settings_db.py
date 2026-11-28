"""Relational SQLite repository for Per-User Encrypted API Keys & User Theme Preferences.

Uses the existing `backend/data/insurevoice.db` database with strict `user_id` scoping and
`UNIQUE (user_id, provider)` constraints. NEVER stores plain-text API keys.
"""

from __future__ import annotations

import sqlite3
import threading
import uuid
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.config.settings import get_settings
from app.utils.validation import utc_now_iso


class UserSettingsRepository:
    def __init__(self, db_path: Path):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS user_api_keys (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    provider TEXT NOT NULL CHECK (provider IN ('sarvam', 'gemini')),
                    encrypted_api_key TEXT NOT NULL,
                    masked_key TEXT NOT NULL,
                    connection_status TEXT NOT NULL DEFAULT 'saved_unverified',
                    status_message TEXT,
                    last_verified_at TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE (user_id, provider)
                );
                CREATE INDEX IF NOT EXISTS idx_uak_user ON user_api_keys (user_id);

                CREATE TABLE IF NOT EXISTS user_preferences (
                    user_id TEXT PRIMARY KEY,
                    theme TEXT NOT NULL DEFAULT 'light' CHECK (theme IN ('light', 'dark')),
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS user_custom_providers (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    role TEXT NOT NULL CHECK (role IN ('voice', 'llm')),
                    provider_name TEXT NOT NULL,
                    base_url TEXT,
                    model_name TEXT,
                    encrypted_api_key TEXT NOT NULL,
                    masked_key TEXT NOT NULL,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    connection_status TEXT NOT NULL DEFAULT 'saved_unverified',
                    status_message TEXT,
                    last_verified_at TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE (user_id, role)
                );
                CREATE INDEX IF NOT EXISTS idx_ucp_user ON user_custom_providers (user_id);
                """
            )

    # ---------------- Theme & User Preferences ----------------
    def get_preferences(self, user_id: str) -> Dict[str, Any]:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT user_id, theme, updated_at FROM user_preferences WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            if not row:
                return {"user_id": user_id, "theme": "light", "updated_at": None}
            return dict(row)

    def upsert_preferences(self, user_id: str, theme: str) -> Dict[str, Any]:
        clean_theme = "dark" if theme == "dark" else "light"
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO user_preferences (user_id, theme, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    theme = excluded.theme,
                    updated_at = excluded.updated_at
                """,
                (user_id, clean_theme, now),
            )
            row = conn.execute(
                "SELECT user_id, theme, updated_at FROM user_preferences WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            return dict(row)

    # ---------------- Per-User Encrypted API Keys ----------------
    def get_api_key_row(self, user_id: str, provider: str) -> Optional[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM user_api_keys WHERE user_id = ? AND provider = ?",
                (user_id, provider),
            ).fetchone()
            return dict(row) if row else None

    def list_api_key_rows(self, user_id: str) -> List[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM user_api_keys WHERE user_id = ? ORDER BY provider ASC",
                (user_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def upsert_api_key(
        self,
        user_id: str,
        provider: str,
        encrypted_api_key: str,
        masked_key: str,
        connection_status: str = "saved_unverified",
        status_message: Optional[str] = None,
    ) -> Dict[str, Any]:
        now = utc_now_iso()
        kid = str(uuid.uuid4())
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO user_api_keys (
                    id, user_id, provider, encrypted_api_key, masked_key,
                    connection_status, status_message, last_verified_at, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, NULL, ?, ?)
                ON CONFLICT(user_id, provider) DO UPDATE SET
                    encrypted_api_key = excluded.encrypted_api_key,
                    masked_key = excluded.masked_key,
                    connection_status = excluded.connection_status,
                    status_message = excluded.status_message,
                    last_verified_at = NULL,
                    updated_at = excluded.updated_at
                """,
                (kid, user_id, provider, encrypted_api_key, masked_key, connection_status, status_message, now, now),
            )
            row = conn.execute(
                "SELECT * FROM user_api_keys WHERE user_id = ? AND provider = ?",
                (user_id, provider),
            ).fetchone()
            return dict(row)

    def update_connection_status(
        self,
        user_id: str,
        provider: str,
        connection_status: str,
        status_message: Optional[str] = None,
        verified: bool = False,
    ) -> Optional[Dict[str, Any]]:
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            existing = conn.execute(
                "SELECT last_verified_at FROM user_api_keys WHERE user_id = ? AND provider = ?",
                (user_id, provider),
            ).fetchone()
            if not existing:
                return None
            last_ver = now if verified else existing["last_verified_at"]
            conn.execute(
                """
                UPDATE user_api_keys
                SET connection_status = ?, status_message = ?, last_verified_at = ?, updated_at = ?
                WHERE user_id = ? AND provider = ?
                """,
                (connection_status, status_message, last_ver, now, user_id, provider),
            )
            row = conn.execute(
                "SELECT * FROM user_api_keys WHERE user_id = ? AND provider = ?",
                (user_id, provider),
            ).fetchone()
            return dict(row) if row else None

    def delete_api_key(self, user_id: str, provider: str) -> bool:
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM user_api_keys WHERE user_id = ? AND provider = ?",
                (user_id, provider),
            )
            return cur.rowcount > 0

    # ---------------- Per-User Custom Voice / LLM Providers ----------------
    def get_custom_provider_row(self, user_id: str, role: str) -> Optional[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM user_custom_providers WHERE user_id = ? AND role = ?",
                (user_id, role),
            ).fetchone()
            if not row:
                return None
            d = dict(row)
            d["is_active"] = bool(d.get("is_active"))
            return d

    def list_custom_provider_rows(self, user_id: str) -> List[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM user_custom_providers WHERE user_id = ? ORDER BY role ASC",
                (user_id,),
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["is_active"] = bool(d.get("is_active"))
                out.append(d)
            return out

    def upsert_custom_provider(
        self,
        user_id: str,
        role: str,
        provider_name: str,
        base_url: Optional[str],
        model_name: Optional[str],
        encrypted_api_key: str,
        masked_key: str,
        is_active: bool = True,
        connection_status: str = "saved_unverified",
        status_message: Optional[str] = None,
    ) -> Dict[str, Any]:
        now = utc_now_iso()
        cid = str(uuid.uuid4())
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO user_custom_providers (
                    id, user_id, role, provider_name, base_url, model_name,
                    encrypted_api_key, masked_key, is_active, connection_status,
                    status_message, last_verified_at, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, ?)
                ON CONFLICT(user_id, role) DO UPDATE SET
                    provider_name = excluded.provider_name,
                    base_url = excluded.base_url,
                    model_name = excluded.model_name,
                    encrypted_api_key = excluded.encrypted_api_key,
                    masked_key = excluded.masked_key,
                    is_active = excluded.is_active,
                    connection_status = excluded.connection_status,
                    status_message = excluded.status_message,
                    last_verified_at = NULL,
                    updated_at = excluded.updated_at
                """,
                (
                    cid,
                    user_id,
                    role,
                    provider_name,
                    base_url,
                    model_name,
                    encrypted_api_key,
                    masked_key,
                    1 if is_active else 0,
                    connection_status,
                    status_message,
                    now,
                    now,
                ),
            )
        return self.get_custom_provider_row(user_id, role)  # type: ignore[return-value]

    def set_custom_provider_active(self, user_id: str, role: str, is_active: bool) -> Optional[Dict[str, Any]]:
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                "UPDATE user_custom_providers SET is_active = ?, updated_at = ? WHERE user_id = ? AND role = ?",
                (1 if is_active else 0, now, user_id, role),
            )
            if cur.rowcount == 0:
                return None
        return self.get_custom_provider_row(user_id, role)

    def update_custom_provider_status(
        self,
        user_id: str,
        role: str,
        connection_status: str,
        status_message: Optional[str] = None,
        verified: bool = False,
    ) -> Optional[Dict[str, Any]]:
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            existing = conn.execute(
                "SELECT last_verified_at FROM user_custom_providers WHERE user_id = ? AND role = ?",
                (user_id, role),
            ).fetchone()
            if not existing:
                return None
            last_ver = now if verified else existing["last_verified_at"]
            conn.execute(
                """
                UPDATE user_custom_providers
                SET connection_status = ?, status_message = ?, last_verified_at = ?, updated_at = ?
                WHERE user_id = ? AND role = ?
                """,
                (connection_status, status_message, last_ver, now, user_id, role),
            )
        return self.get_custom_provider_row(user_id, role)

    def delete_custom_provider(self, user_id: str, role: str) -> bool:
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM user_custom_providers WHERE user_id = ? AND role = ?",
                (user_id, role),
            )
            return cur.rowcount > 0


@lru_cache
def get_user_settings_db() -> UserSettingsRepository:
    settings = get_settings()
    db_path = Path(settings.local_data_dir) / "insurevoice.db"
    return UserSettingsRepository(db_path)
