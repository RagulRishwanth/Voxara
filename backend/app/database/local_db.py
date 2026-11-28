"""Local SQLite persistence repository mirroring the Supabase PostgreSQL schema.

Includes safe, idempotent schema migrations and historical backfill for customer-wise
meeting numbering, transcript integrity fields, approval status, and privacy modes.
"""

from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.utils.validation import build_report_filename, normalize_transcript_text, utc_now_iso


class LocalSQLiteRepository:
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

    @staticmethod
    def _table_columns(conn: sqlite3.Connection, table: str) -> set[str]:
        rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
        return {r["name"] for r in rows}

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS dev_users (
                    id TEXT PRIMARY KEY,
                    email TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    full_name TEXT NOT NULL,
                    agency_name TEXT,
                    phone TEXT,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS customers (
                    id TEXT PRIMARY KEY,
                    agent_id TEXT,
                    name TEXT NOT NULL,
                    phone TEXT,
                    email TEXT,
                    age INTEGER,
                    location TEXT,
                    family_size INTEGER,
                    notes TEXT,
                    last_meeting_number INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_customers_name ON customers (name);
                CREATE INDEX IF NOT EXISTS idx_customers_phone ON customers (phone);

                CREATE TABLE IF NOT EXISTS meetings (
                    id TEXT PRIMARY KEY,
                    agent_id TEXT,
                    customer_id TEXT NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
                    meeting_number INTEGER NOT NULL DEFAULT 1,
                    title TEXT NOT NULL,
                    meeting_date TEXT NOT NULL,
                    duration_seconds INTEGER NOT NULL DEFAULT 0,
                    language TEXT NOT NULL DEFAULT 'ta-IN',
                    recording_status TEXT NOT NULL DEFAULT 'ready',
                    processing_status TEXT NOT NULL DEFAULT 'pending',
                    failed_stage TEXT,
                    error_message TEXT,
                    consent_confirmed INTEGER NOT NULL DEFAULT 0,
                    consent_confirmed_at TEXT,
                    audio_storage_path TEXT,
                    audio_mime_type TEXT,
                    audio_filename TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_meetings_customer ON meetings (customer_id);
                CREATE INDEX IF NOT EXISTS idx_meetings_date ON meetings (meeting_date);

                CREATE TABLE IF NOT EXISTS transcripts (
                    id TEXT PRIMARY KEY,
                    meeting_id TEXT UNIQUE NOT NULL REFERENCES meetings(id) ON DELETE CASCADE,
                    original_transcript TEXT NOT NULL,
                    edited_transcript TEXT,
                    normalized_transcript TEXT,
                    analysis_transcript_source TEXT NOT NULL DEFAULT 'original',
                    language_code TEXT NOT NULL DEFAULT 'ta-IN',
                    provider TEXT NOT NULL DEFAULT 'Sarvam Saaras v4',
                    transcription_mode TEXT NOT NULL DEFAULT 'codemix',
                    diarized_segments TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS meeting_intelligence (
                    id TEXT PRIMARY KEY,
                    meeting_id TEXT UNIQUE NOT NULL REFERENCES meetings(id) ON DELETE CASCADE,
                    structured_json TEXT NOT NULL,
                    agent_approved INTEGER NOT NULL DEFAULT 0,
                    approval_status TEXT NOT NULL DEFAULT 'pending_advisor_review',
                    approved_at TEXT,
                    model_used TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS followups (
                    id TEXT PRIMARY KEY,
                    meeting_id TEXT NOT NULL REFERENCES meetings(id) ON DELETE CASCADE,
                    customer_id TEXT NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
                    message TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    scheduled_at TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS reports (
                    id TEXT PRIMARY KEY,
                    meeting_id TEXT NOT NULL REFERENCES meetings(id) ON DELETE CASCADE,
                    customer_id TEXT NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
                    meeting_number INTEGER,
                    approval_status TEXT NOT NULL DEFAULT 'pending_advisor_review',
                    privacy_mode TEXT NOT NULL DEFAULT 'internal',
                    filename TEXT NOT NULL DEFAULT 'Customer_Meeting_01.pdf',
                    storage_path TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'ready',
                    file_size_bytes INTEGER,
                    generated_at TEXT NOT NULL
                );
                """
            )
            self._run_idempotent_migrations(conn)

    def _run_idempotent_migrations(self, conn: sqlite3.Connection) -> None:
        """Safely migrate existing SQLite databases without losing or resetting data."""
        cust_cols = self._table_columns(conn, "customers")
        if "last_meeting_number" not in cust_cols:
            conn.execute("ALTER TABLE customers ADD COLUMN last_meeting_number INTEGER NOT NULL DEFAULT 0")

        meet_cols = self._table_columns(conn, "meetings")
        added_meeting_number = False
        if "meeting_number" not in meet_cols:
            conn.execute("ALTER TABLE meetings ADD COLUMN meeting_number INTEGER")
            added_meeting_number = True

        trans_cols = self._table_columns(conn, "transcripts")
        if "normalized_transcript" not in trans_cols:
            conn.execute("ALTER TABLE transcripts ADD COLUMN normalized_transcript TEXT")
        if "analysis_transcript_source" not in trans_cols:
            conn.execute(
                "ALTER TABLE transcripts ADD COLUMN analysis_transcript_source TEXT NOT NULL DEFAULT 'original'"
            )

        intel_cols = self._table_columns(conn, "meeting_intelligence")
        if "approval_status" not in intel_cols:
            conn.execute(
                "ALTER TABLE meeting_intelligence ADD COLUMN approval_status TEXT NOT NULL DEFAULT 'pending_advisor_review'"
            )
            conn.execute(
                """
                UPDATE meeting_intelligence
                SET approval_status = CASE WHEN agent_approved = 1 THEN 'approved' ELSE 'pending_advisor_review' END
                """
            )

        rep_cols = self._table_columns(conn, "reports")
        if "meeting_number" not in rep_cols:
            conn.execute("ALTER TABLE reports ADD COLUMN meeting_number INTEGER")
        if "approval_status" not in rep_cols:
            conn.execute(
                "ALTER TABLE reports ADD COLUMN approval_status TEXT NOT NULL DEFAULT 'pending_advisor_review'"
            )
        if "privacy_mode" not in rep_cols:
            conn.execute("ALTER TABLE reports ADD COLUMN privacy_mode TEXT NOT NULL DEFAULT 'internal'")
        if "report_type" not in rep_cols:
            conn.execute("ALTER TABLE reports ADD COLUMN report_type TEXT NOT NULL DEFAULT 'agent'")

        # Backfill historical meeting numbers per customer (ordered by meeting_date, created_at, id)
        if added_meeting_number or conn.execute(
            "SELECT COUNT(*) FROM meetings WHERE meeting_number IS NULL OR meeting_number <= 0"
        ).fetchone()[0] > 0:
            customer_ids = [
                r["customer_id"]
                for r in conn.execute("SELECT DISTINCT customer_id FROM meetings").fetchall()
            ]
            for cid in customer_ids:
                max_row = conn.execute(
                    "SELECT COALESCE(MAX(meeting_number), 0) AS mx FROM meetings WHERE customer_id = ? AND meeting_number > 0",
                    (cid,),
                ).fetchone()
                next_num = int(max_row["mx"] or 0)
                missing_rows = conn.execute(
                    """
                    SELECT id FROM meetings
                    WHERE customer_id = ? AND (meeting_number IS NULL OR meeting_number <= 0)
                    ORDER BY meeting_date ASC, created_at ASC, id ASC
                    """,
                    (cid,),
                ).fetchall()
                for mrow in missing_rows:
                    next_num += 1
                    conn.execute("UPDATE meetings SET meeting_number = ? WHERE id = ?", (next_num, mrow["id"]))

        # Ensure unique index on (customer_id, meeting_number)
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_meetings_customer_meeting_number ON meetings (customer_id, meeting_number)"
        )

        # Keep customers.last_meeting_number >= max historical meeting_number (never shrinks on delete)
        conn.execute(
            """
            UPDATE customers
            SET last_meeting_number = MAX(
                COALESCE(last_meeting_number, 0),
                COALESCE((SELECT MAX(meeting_number) FROM meetings WHERE meetings.customer_id = customers.id), 0)
            )
            """
        )

        # Backfill normalized_transcript where missing
        missing_norm = conn.execute(
            "SELECT id, original_transcript FROM transcripts WHERE normalized_transcript IS NULL"
        ).fetchall()
        for trow in missing_norm:
            conn.execute(
                "UPDATE transcripts SET normalized_transcript = ? WHERE id = ?",
                (normalize_transcript_text(trow["original_transcript"]), trow["id"]),
            )

        # Backfill reports.meeting_number and customer-wise filename where missing or legacy
        legacy_reports = conn.execute(
            """
            SELECT r.id, r.filename, m.meeting_number, c.name AS customer_name
            FROM reports r
            JOIN meetings m ON m.id = r.meeting_id
            JOIN customers c ON c.id = r.customer_id
            WHERE r.meeting_number IS NULL OR r.meeting_number <= 0 OR r.filename = 'Final_Belief_Pitch_Deck.pdf'
            """
        ).fetchall()
        for rrow in legacy_reports:
            new_fname = build_report_filename(rrow["customer_name"], rrow["meeting_number"])
            conn.execute(
                "UPDATE reports SET meeting_number = ?, filename = ? WHERE id = ?",
                (rrow["meeting_number"], new_fname, rrow["id"]),
            )

    @staticmethod
    def _row_to_dict(row: Optional[sqlite3.Row]) -> Optional[Dict[str, Any]]:
        if row is None:
            return None
        return dict(row)

    # ---------------- Dev Users ----------------
    def get_dev_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM dev_users WHERE LOWER(email) = LOWER(?)", (email,)).fetchone()
            return self._row_to_dict(row)

    def get_dev_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM dev_users WHERE id = ?", (user_id,)).fetchone()
            return self._row_to_dict(row)

    def create_dev_user(
        self, email: str, password_hash: str, full_name: str, agency_name: Optional[str], phone: Optional[str]
    ) -> Dict[str, Any]:
        user_id = str(uuid.uuid4())
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO dev_users (id, email, password_hash, full_name, agency_name, phone, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (user_id, email.lower(), password_hash, full_name, agency_name, phone, now),
            )
        return self.get_dev_user_by_email(email)  # type: ignore[return-value]

    # ---------------- Customers ----------------
    def create_customer(self, payload: Dict[str, Any], agent_id: Optional[str] = None) -> Dict[str, Any]:
        cid = str(uuid.uuid4())
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO customers (
                    id, agent_id, name, phone, email, age, location, family_size, notes,
                    last_meeting_number, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
                """,
                (
                    cid,
                    agent_id,
                    payload["name"],
                    payload.get("phone"),
                    payload.get("email"),
                    payload.get("age"),
                    payload.get("location"),
                    payload.get("family_size"),
                    payload.get("notes"),
                    now,
                    now,
                ),
            )
        return self.get_customer(cid)  # type: ignore[return-value]

    def list_customers(self, search: Optional[str] = None, agent_id: Optional[str] = None) -> List[Dict[str, Any]]:
        clauses = []
        params: List[Any] = []
        if agent_id is not None:
            clauses.append("agent_id = ?")
            params.append(agent_id)
        if search and search.strip():
            q = f"%{search.strip().lower()}%"
            clauses.append(
                "(LOWER(name) LIKE ? OR LOWER(COALESCE(phone, '')) LIKE ? "
                "OR LOWER(COALESCE(email, '')) LIKE ? OR LOWER(COALESCE(location, '')) LIKE ?)"
            )
            params.extend([q, q, q, q])
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._lock, self._connect() as conn:
            rows = conn.execute(f"SELECT * FROM customers {where} ORDER BY updated_at DESC", params).fetchall()
            return [dict(r) for r in rows]

    def get_customer(self, customer_id: str, agent_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            if agent_id is not None:
                row = conn.execute(
                    "SELECT * FROM customers WHERE id = ? AND agent_id = ?", (customer_id, agent_id)
                ).fetchone()
            else:
                row = conn.execute("SELECT * FROM customers WHERE id = ?", (customer_id,)).fetchone()
            return self._row_to_dict(row)

    def update_customer(
        self, customer_id: str, updates: Dict[str, Any], agent_id: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        if not self.get_customer(customer_id, agent_id=agent_id):
            return None
        allowed = {"name", "phone", "email", "age", "location", "family_size", "notes"}
        fields = {k: v for k, v in updates.items() if k in allowed}
        fields["updated_at"] = utc_now_iso()
        set_clause = ", ".join(f"{k} = ?" for k in fields)
        values = list(fields.values()) + [customer_id]
        with self._lock, self._connect() as conn:
            if agent_id is not None:
                conn.execute(f"UPDATE customers SET {set_clause} WHERE id = ? AND agent_id = ?", values + [agent_id])
            else:
                conn.execute(f"UPDATE customers SET {set_clause} WHERE id = ?", values)
        return self.get_customer(customer_id, agent_id=agent_id)

    def delete_customer(self, customer_id: str, agent_id: Optional[str] = None) -> bool:
        with self._lock, self._connect() as conn:
            if agent_id is not None:
                cur = conn.execute("DELETE FROM customers WHERE id = ? AND agent_id = ?", (customer_id, agent_id))
            else:
                cur = conn.execute("DELETE FROM customers WHERE id = ?", (customer_id,))
            return cur.rowcount > 0

    # ---------------- Meetings ----------------
    def _normalize_meeting(self, row: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        if row is None:
            return None
        row["consent_confirmed"] = bool(row.get("consent_confirmed"))
        row["meeting_number"] = int(row.get("meeting_number") or 1)
        return row

    def create_meeting(self, payload: Dict[str, Any], agent_id: Optional[str] = None) -> Dict[str, Any]:
        """Atomically allocate the next permanent per-customer meeting_number and insert meeting."""
        mid = str(uuid.uuid4())
        now = utc_now_iso()
        consent = bool(payload.get("consent_confirmed", False))
        customer_id = payload["customer_id"]

        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                cust_row = conn.execute(
                    "SELECT last_meeting_number FROM customers WHERE id = ?", (customer_id,)
                ).fetchone()
                if not cust_row:
                    conn.rollback()
                    raise ValueError("Customer not found.")

                max_row = conn.execute(
                    "SELECT COALESCE(MAX(meeting_number), 0) AS mx FROM meetings WHERE customer_id = ?",
                    (customer_id,),
                ).fetchone()
                next_number = max(int(cust_row["last_meeting_number"] or 0), int(max_row["mx"] or 0)) + 1

                conn.execute(
                    "UPDATE customers SET last_meeting_number = ?, updated_at = ? WHERE id = ?",
                    (next_number, now, customer_id),
                )
                conn.execute(
                    """
                    INSERT INTO meetings (
                        id, agent_id, customer_id, meeting_number, title, meeting_date, duration_seconds,
                        language, recording_status, processing_status, consent_confirmed,
                        consent_confirmed_at, created_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'ready', 'pending', ?, ?, ?, ?)
                    """,
                    (
                        mid,
                        agent_id,
                        customer_id,
                        next_number,
                        payload["title"],
                        payload.get("meeting_date") or now,
                        int(payload.get("duration_seconds", 0)),
                        payload.get("language", "ta-IN"),
                        1 if consent else 0,
                        now if consent else None,
                        now,
                        now,
                    ),
                )
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()

        return self.get_meeting(mid)  # type: ignore[return-value]

    def list_meetings(
        self, customer_id: Optional[str] = None, limit: int = 100, agent_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        clauses = []
        params: List[Any] = []
        if agent_id is not None:
            clauses.append("agent_id = ?")
            params.append(agent_id)
        if customer_id:
            clauses.append("customer_id = ?")
            params.append(customer_id)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(limit)
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM meetings {where} ORDER BY meeting_date DESC, meeting_number DESC LIMIT ?",
                params,
            ).fetchall()
            return [self._normalize_meeting(dict(r)) for r in rows]  # type: ignore[misc]

    def get_meeting(self, meeting_id: str, agent_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            if agent_id is not None:
                row = conn.execute(
                    "SELECT * FROM meetings WHERE id = ? AND agent_id = ?", (meeting_id, agent_id)
                ).fetchone()
            else:
                row = conn.execute("SELECT * FROM meetings WHERE id = ?", (meeting_id,)).fetchone()
            return self._normalize_meeting(self._row_to_dict(row))

    def update_meeting(self, meeting_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if not self.get_meeting(meeting_id):
            return None
        # Note: meeting_number is deliberately excluded so it can NEVER be altered after assignment
        allowed = {
            "title",
            "meeting_date",
            "duration_seconds",
            "language",
            "recording_status",
            "processing_status",
            "failed_stage",
            "error_message",
            "consent_confirmed",
            "consent_confirmed_at",
            "audio_storage_path",
            "audio_mime_type",
            "audio_filename",
        }
        fields = {k: v for k, v in updates.items() if k in allowed}
        if "consent_confirmed" in fields:
            fields["consent_confirmed"] = 1 if fields["consent_confirmed"] else 0
            if fields["consent_confirmed"] and "consent_confirmed_at" not in fields:
                fields["consent_confirmed_at"] = utc_now_iso()
        fields["updated_at"] = utc_now_iso()
        set_clause = ", ".join(f"{k} = ?" for k in fields)
        values = list(fields.values()) + [meeting_id]
        with self._lock, self._connect() as conn:
            conn.execute(f"UPDATE meetings SET {set_clause} WHERE id = ?", values)
        return self.get_meeting(meeting_id)

    def delete_meeting(self, meeting_id: str) -> bool:
        """Delete meeting. If it was an empty/unrecorded draft (no audio, transcript, or report),
        roll back customers.last_meeting_number so abandoned sessions don't leave gaps;
        completed/real meetings never decrement last_meeting_number."""
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT customer_id, meeting_number, audio_storage_path, audio_filename, duration_seconds FROM meetings WHERE id = ?",
                (meeting_id,),
            ).fetchone()
            if not row:
                return False
            has_transcript = conn.execute(
                "SELECT 1 FROM transcripts WHERE meeting_id = ? LIMIT 1", (meeting_id,)
            ).fetchone() is not None
            has_report = conn.execute(
                "SELECT 1 FROM reports WHERE meeting_id = ? LIMIT 1", (meeting_id,)
            ).fetchone() is not None
            is_empty_draft = (
                not has_transcript
                and not has_report
                and not row["audio_storage_path"]
                and not row["audio_filename"]
                and int(row["duration_seconds"] or 0) == 0
            )
            cur = conn.execute("DELETE FROM meetings WHERE id = ?", (meeting_id,))
            if cur.rowcount > 0 and is_empty_draft:
                max_row = conn.execute(
                    "SELECT COALESCE(MAX(meeting_number), 0) AS m FROM meetings WHERE customer_id = ?",
                    (row["customer_id"],),
                ).fetchone()
                conn.execute(
                    "UPDATE customers SET last_meeting_number = ? WHERE id = ?",
                    (int(max_row["m"]), row["customer_id"]),
                )
            return cur.rowcount > 0

    # ---------------- Transcripts ----------------
    def _normalize_transcript(self, row: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        if row is None:
            return None
        seg = row.get("diarized_segments")
        if isinstance(seg, str):
            try:
                row["diarized_segments"] = json.loads(seg)
            except Exception:
                row["diarized_segments"] = None
        if not row.get("normalized_transcript") and row.get("original_transcript"):
            row["normalized_transcript"] = normalize_transcript_text(row["original_transcript"])
        if not row.get("analysis_transcript_source"):
            row["analysis_transcript_source"] = "original"
        return row

    def upsert_transcript(
        self,
        meeting_id: str,
        original_transcript: str,
        language_code: str,
        provider: str,
        transcription_mode: str = "codemix",
        diarized_segments: Optional[List[Dict[str, Any]]] = None,
        normalized_transcript: Optional[str] = None,
    ) -> Dict[str, Any]:
        now = utc_now_iso()
        existing = self.get_transcript(meeting_id)
        seg_json = json.dumps(diarized_segments, ensure_ascii=False) if diarized_segments is not None else None
        norm = normalized_transcript if normalized_transcript is not None else normalize_transcript_text(original_transcript)
        with self._lock, self._connect() as conn:
            if existing:
                conn.execute(
                    """
                    UPDATE transcripts
                    SET original_transcript = ?, normalized_transcript = ?, language_code = ?, provider = ?,
                        transcription_mode = ?, diarized_segments = ?, updated_at = ?
                    WHERE meeting_id = ?
                    """,
                    (original_transcript, norm, language_code, provider, transcription_mode, seg_json, now, meeting_id),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO transcripts (
                        id, meeting_id, original_transcript, edited_transcript, normalized_transcript,
                        analysis_transcript_source, language_code, provider, transcription_mode, diarized_segments,
                        created_at, updated_at
                    )
                    VALUES (?, ?, ?, NULL, ?, 'original', ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(uuid.uuid4()),
                        meeting_id,
                        original_transcript,
                        norm,
                        language_code,
                        provider,
                        transcription_mode,
                        seg_json,
                        now,
                        now,
                    ),
                )
        return self.get_transcript(meeting_id)  # type: ignore[return-value]

    def get_transcript(self, meeting_id: str) -> Optional[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM transcripts WHERE meeting_id = ?", (meeting_id,)).fetchone()
            return self._normalize_transcript(self._row_to_dict(row))

    def update_edited_transcript(self, meeting_id: str, edited_transcript: str) -> Optional[Dict[str, Any]]:
        if not self.get_transcript(meeting_id):
            return None
        now = utc_now_iso()
        norm = normalize_transcript_text(edited_transcript)
        with self._lock, self._connect() as conn:
            conn.execute(
                "UPDATE transcripts SET edited_transcript = ?, normalized_transcript = ?, updated_at = ? WHERE meeting_id = ?",
                (edited_transcript, norm, now, meeting_id),
            )
        return self.get_transcript(meeting_id)

    def set_transcript_analysis_source(self, meeting_id: str, source: str) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "UPDATE transcripts SET analysis_transcript_source = ?, updated_at = ? WHERE meeting_id = ?",
                (source, utc_now_iso(), meeting_id),
            )

    # ---------------- Intelligence ----------------
    def _normalize_intelligence(self, row: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        if row is None:
            return None
        if isinstance(row.get("structured_json"), str):
            row["structured_json"] = json.loads(row["structured_json"])
        row["agent_approved"] = bool(row.get("agent_approved"))
        if not row.get("approval_status"):
            row["approval_status"] = "approved" if row["agent_approved"] else "pending_advisor_review"
        return row

    def upsert_intelligence(
        self,
        meeting_id: str,
        structured_json: Dict[str, Any],
        model_used: Optional[str] = None,
        agent_approved: bool = False,
        approval_status: Optional[str] = None,
    ) -> Dict[str, Any]:
        now = utc_now_iso()
        existing = self.get_intelligence(meeting_id)
        serialized = json.dumps(structured_json, ensure_ascii=False)
        eff_status = approval_status or ("approved" if agent_approved else "pending_advisor_review")
        eff_approved = eff_status in ("approved", "finalised")
        approved_at = now if eff_approved else None
        with self._lock, self._connect() as conn:
            if existing:
                conn.execute(
                    """
                    UPDATE meeting_intelligence
                    SET structured_json = ?, agent_approved = ?, approval_status = ?,
                        approved_at = ?, model_used = COALESCE(?, model_used), updated_at = ?
                    WHERE meeting_id = ?
                    """,
                    (
                        serialized,
                        1 if eff_approved else 0,
                        eff_status,
                        approved_at or (existing.get("approved_at") if eff_approved else None),
                        model_used,
                        now,
                        meeting_id,
                    ),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO meeting_intelligence (
                        id, meeting_id, structured_json, agent_approved, approval_status,
                        approved_at, model_used, created_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(uuid.uuid4()),
                        meeting_id,
                        serialized,
                        1 if eff_approved else 0,
                        eff_status,
                        approved_at,
                        model_used,
                        now,
                        now,
                    ),
                )
        return self.get_intelligence(meeting_id)  # type: ignore[return-value]

    def get_intelligence(self, meeting_id: str) -> Optional[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM meeting_intelligence WHERE meeting_id = ?", (meeting_id,)).fetchone()
            return self._normalize_intelligence(self._row_to_dict(row))

    def list_all_intelligence(self, agent_id: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            if agent_id is not None:
                rows = conn.execute(
                    """
                    SELECT mi.* FROM meeting_intelligence mi
                    JOIN meetings m ON m.id = mi.meeting_id
                    WHERE m.agent_id = ?
                    """,
                    (agent_id,),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM meeting_intelligence").fetchall()
            return [self._normalize_intelligence(dict(r)) for r in rows]  # type: ignore[misc]

    # ---------------- Follow-ups ----------------
    def create_followup(
        self,
        meeting_id: str,
        customer_id: str,
        message: str,
        status: str = "pending",
        scheduled_at: Optional[str] = None,
    ) -> Dict[str, Any]:
        fid = str(uuid.uuid4())
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO followups (id, meeting_id, customer_id, message, status, scheduled_at, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (fid, meeting_id, customer_id, message, status, scheduled_at, now, now),
            )
            row = conn.execute("SELECT * FROM followups WHERE id = ?", (fid,)).fetchone()
            return dict(row)

    def upsert_meeting_followup(self, meeting_id: str, customer_id: str, message: str) -> Dict[str, Any]:
        existing = self.list_followups(meeting_id=meeting_id)
        if existing:
            return self.update_followup(existing[0]["id"], {"message": message})  # type: ignore[return-value]
        return self.create_followup(meeting_id=meeting_id, customer_id=customer_id, message=message)

    def list_followups(
        self,
        customer_id: Optional[str] = None,
        meeting_id: Optional[str] = None,
        status: Optional[str] = None,
        agent_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        clauses = []
        params: List[Any] = []
        if agent_id is not None:
            clauses.append("m.agent_id = ?")
            params.append(agent_id)
        if customer_id:
            clauses.append("f.customer_id = ?")
            params.append(customer_id)
        if meeting_id:
            clauses.append("f.meeting_id = ?")
            params.append(meeting_id)
        if status:
            clauses.append("f.status = ?")
            params.append(status)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                f"SELECT f.* FROM followups f JOIN meetings m ON m.id = f.meeting_id {where} ORDER BY f.created_at DESC",
                params,
            ).fetchall()
            return [dict(r) for r in rows]

    def get_followup(self, followup_id: str, agent_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            if agent_id is not None:
                row = conn.execute(
                    "SELECT f.* FROM followups f JOIN meetings m ON m.id = f.meeting_id WHERE f.id = ? AND m.agent_id = ?",
                    (followup_id, agent_id),
                ).fetchone()
            else:
                row = conn.execute("SELECT * FROM followups WHERE id = ?", (followup_id,)).fetchone()
            return self._row_to_dict(row)

    def update_followup(self, followup_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        allowed = {"message", "status", "scheduled_at"}
        fields = {k: v for k, v in updates.items() if k in allowed and v is not None}
        if not fields:
            with self._lock, self._connect() as conn:
                row = conn.execute("SELECT * FROM followups WHERE id = ?", (followup_id,)).fetchone()
                return self._row_to_dict(row)
        fields["updated_at"] = utc_now_iso()
        set_clause = ", ".join(f"{k} = ?" for k in fields)
        values = list(fields.values()) + [followup_id]
        with self._lock, self._connect() as conn:
            conn.execute(f"UPDATE followups SET {set_clause} WHERE id = ?", values)
            row = conn.execute("SELECT * FROM followups WHERE id = ?", (followup_id,)).fetchone()
            return self._row_to_dict(row)

    # ---------------- Reports ----------------
    def upsert_meeting_report(
        self,
        meeting_id: str,
        customer_id: str,
        meeting_number: int,
        filename: str,
        storage_path: str,
        approval_status: str = "pending_advisor_review",
        privacy_mode: str = "internal",
        file_size_bytes: Optional[int] = None,
        status: str = "ready",
        report_type: str = "agent",
    ) -> Dict[str, Any]:
        """Update the existing report for a (meeting_id, report_type) pair, or create if first time."""
        now = utc_now_iso()
        eff_type = "customer" if report_type == "customer" else "agent"
        with self._lock, self._connect() as conn:
            existing = conn.execute(
                """
                SELECT id FROM reports
                WHERE meeting_id = ? AND COALESCE(report_type, 'agent') = ?
                ORDER BY generated_at DESC LIMIT 1
                """,
                (meeting_id, eff_type),
            ).fetchone()
            if existing:
                rid = existing["id"]
                conn.execute(
                    """
                    UPDATE reports
                    SET meeting_number = ?, filename = ?, storage_path = ?, approval_status = ?,
                        privacy_mode = ?, report_type = ?, status = ?, file_size_bytes = ?, generated_at = ?
                    WHERE id = ?
                    """,
                    (
                        meeting_number,
                        filename,
                        storage_path,
                        approval_status,
                        privacy_mode,
                        eff_type,
                        status,
                        file_size_bytes,
                        now,
                        rid,
                    ),
                )
            else:
                rid = str(uuid.uuid4())
                conn.execute(
                    """
                    INSERT INTO reports (
                        id, meeting_id, customer_id, meeting_number, approval_status,
                        privacy_mode, report_type, filename, storage_path, status, file_size_bytes, generated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        rid,
                        meeting_id,
                        customer_id,
                        meeting_number,
                        approval_status,
                        privacy_mode,
                        eff_type,
                        filename,
                        storage_path,
                        status,
                        file_size_bytes,
                        now,
                    ),
                )
            row = conn.execute("SELECT * FROM reports WHERE id = ?", (rid,)).fetchone()
            return dict(row)

    def create_report(
        self,
        meeting_id: str,
        customer_id: str,
        filename: str,
        storage_path: str,
        file_size_bytes: Optional[int] = None,
        status: str = "ready",
        meeting_number: int = 1,
        approval_status: str = "pending_advisor_review",
        privacy_mode: str = "internal",
    ) -> Dict[str, Any]:
        return self.upsert_meeting_report(
            meeting_id=meeting_id,
            customer_id=customer_id,
            meeting_number=meeting_number,
            filename=filename,
            storage_path=storage_path,
            approval_status=approval_status,
            privacy_mode=privacy_mode,
            file_size_bytes=file_size_bytes,
            status=status,
        )

    def list_reports(
        self,
        customer_id: Optional[str] = None,
        meeting_id: Optional[str] = None,
        agent_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        clauses = []
        params: List[Any] = []
        if agent_id is not None:
            clauses.append("m.agent_id = ?")
            params.append(agent_id)
        if customer_id:
            clauses.append("r.customer_id = ?")
            params.append(customer_id)
        if meeting_id:
            clauses.append("r.meeting_id = ?")
            params.append(meeting_id)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                f"SELECT r.* FROM reports r JOIN meetings m ON m.id = r.meeting_id {where} ORDER BY r.generated_at DESC",
                params,
            ).fetchall()
            return [dict(r) for r in rows]

    def get_report(self, report_id: str, agent_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            if agent_id is not None:
                row = conn.execute(
                    "SELECT r.* FROM reports r JOIN meetings m ON m.id = r.meeting_id WHERE r.id = ? AND m.agent_id = ?",
                    (report_id, agent_id),
                ).fetchone()
            else:
                row = conn.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
            return self._row_to_dict(row)

    def delete_report(self, report_id: str) -> bool:
        with self._lock, self._connect() as conn:
            cur = conn.execute("DELETE FROM reports WHERE id = ?", (report_id,))
            return cur.rowcount > 0
