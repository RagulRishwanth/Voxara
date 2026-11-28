"""Supabase PostgreSQL repository with automatic Local SQLite fallback."""

from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

from supabase import Client, create_client

from app.config.settings import get_settings
from app.database.local_db import LocalSQLiteRepository
from app.utils.validation import utc_now_iso

logger = logging.getLogger(__name__)


class DatabaseError(RuntimeError):
    """Raised when a database operation fails."""


class SupabaseRepository:
    """Repository backed by Supabase PostgreSQL via supabase-py."""

    def __init__(self, url: str, service_role_key: str):
        self.client: Client = create_client(url, service_role_key)

    # ---------------- Customers ----------------
    def create_customer(self, payload: Dict[str, Any], agent_id: Optional[str] = None) -> Dict[str, Any]:
        record = {
            "agent_id": agent_id,
            "name": payload["name"],
            "phone": payload.get("phone"),
            "email": payload.get("email"),
            "age": payload.get("age"),
            "location": payload.get("location"),
            "family_size": payload.get("family_size"),
            "notes": payload.get("notes"),
        }
        try:
            res = self.client.table("customers").insert(record).execute()
            return res.data[0]
        except Exception as exc:
            raise DatabaseError(f"Failed to create customer in Supabase: {exc}") from exc

    def list_customers(self, search: Optional[str] = None, agent_id: Optional[str] = None) -> List[Dict[str, Any]]:
        try:
            query = self.client.table("customers").select("*").order("updated_at", desc=True)
            if agent_id is not None:
                query = query.eq("agent_id", agent_id)
            if search and search.strip():
                q = search.strip()
                query = query.or_(f"name.ilike.%{q}%,phone.ilike.%{q}%,email.ilike.%{q}%,location.ilike.%{q}%")
            res = query.execute()
            return res.data or []
        except Exception as exc:
            raise DatabaseError(f"Failed to list customers from Supabase: {exc}") from exc

    def get_customer(self, customer_id: str, agent_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        try:
            query = self.client.table("customers").select("*").eq("id", customer_id)
            if agent_id is not None:
                query = query.eq("agent_id", agent_id)
            res = query.limit(1).execute()
            return res.data[0] if res.data else None
        except Exception as exc:
            raise DatabaseError(f"Failed to fetch customer from Supabase: {exc}") from exc

    def update_customer(
        self, customer_id: str, updates: Dict[str, Any], agent_id: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        allowed = {"name", "phone", "email", "age", "location", "family_size", "notes"}
        fields = {k: v for k, v in updates.items() if k in allowed}
        fields["updated_at"] = utc_now_iso()
        try:
            query = self.client.table("customers").update(fields).eq("id", customer_id)
            if agent_id is not None:
                query = query.eq("agent_id", agent_id)
            res = query.execute()
            return res.data[0] if res.data else None
        except Exception as exc:
            raise DatabaseError(f"Failed to update customer in Supabase: {exc}") from exc

    def delete_customer(self, customer_id: str, agent_id: Optional[str] = None) -> bool:
        try:
            query = self.client.table("customers").delete().eq("id", customer_id)
            if agent_id is not None:
                query = query.eq("agent_id", agent_id)
            res = query.execute()
            return bool(res.data)
        except Exception as exc:
            raise DatabaseError(f"Failed to delete customer in Supabase: {exc}") from exc

    # ---------------- Meetings ----------------
    def _allocate_meeting_number(self, customer_id: str) -> int:
        try:
            rpc_res = self.client.rpc("allocate_customer_meeting_number", {"p_customer_id": customer_id}).execute()
            if rpc_res.data is not None:
                return int(rpc_res.data)
        except Exception:
            pass

        # Fallback if RPC migration 002 hasn't been applied yet
        cust = self.get_customer(customer_id) or {}
        existing = self.list_meetings(customer_id=customer_id, limit=500)
        max_existing = max([int(m.get("meeting_number") or 0) for m in existing], default=0)
        next_num = max(int(cust.get("last_meeting_number") or 0), max_existing) + 1
        try:
            self.client.table("customers").update({"last_meeting_number": next_num}).eq("id", customer_id).execute()
        except Exception:
            pass
        return next_num

    def create_meeting(self, payload: Dict[str, Any], agent_id: Optional[str] = None) -> Dict[str, Any]:
        now = utc_now_iso()
        consent = bool(payload.get("consent_confirmed", False))
        meeting_number = self._allocate_meeting_number(payload["customer_id"])
        record = {
            "agent_id": agent_id,
            "customer_id": payload["customer_id"],
            "meeting_number": meeting_number,
            "title": payload["title"],
            "meeting_date": payload.get("meeting_date") or now,
            "duration_seconds": int(payload.get("duration_seconds", 0)),
            "language": payload.get("language", "ta-IN"),
            "recording_status": "ready",
            "processing_status": "pending",
            "consent_confirmed": consent,
            "consent_confirmed_at": now if consent else None,
        }
        try:
            res = self.client.table("meetings").insert(record).execute()
            return res.data[0]
        except Exception as exc:
            raise DatabaseError(f"Failed to create meeting in Supabase: {exc}") from exc

    def list_meetings(
        self, customer_id: Optional[str] = None, limit: int = 100, agent_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        try:
            query = self.client.table("meetings").select("*").order("meeting_date", desc=True).limit(limit)
            if agent_id is not None:
                query = query.eq("agent_id", agent_id)
            if customer_id:
                query = query.eq("customer_id", customer_id)
            res = query.execute()
            return res.data or []
        except Exception as exc:
            raise DatabaseError(f"Failed to list meetings from Supabase: {exc}") from exc

    def get_meeting(self, meeting_id: str, agent_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        try:
            query = self.client.table("meetings").select("*").eq("id", meeting_id)
            if agent_id is not None:
                query = query.eq("agent_id", agent_id)
            res = query.limit(1).execute()
            return res.data[0] if res.data else None
        except Exception as exc:
            raise DatabaseError(f"Failed to fetch meeting from Supabase: {exc}") from exc

    def update_meeting(self, meeting_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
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
        if fields.get("consent_confirmed") and "consent_confirmed_at" not in fields:
            fields["consent_confirmed_at"] = utc_now_iso()
        fields["updated_at"] = utc_now_iso()
        try:
            res = self.client.table("meetings").update(fields).eq("id", meeting_id).execute()
            return res.data[0] if res.data else None
        except Exception as exc:
            raise DatabaseError(f"Failed to update meeting in Supabase: {exc}") from exc

    def delete_meeting(self, meeting_id: str) -> bool:
        try:
            res = self.client.table("meetings").delete().eq("id", meeting_id).execute()
            return bool(res.data)
        except Exception as exc:
            raise DatabaseError(f"Failed to delete meeting in Supabase: {exc}") from exc

    # ---------------- Transcripts ----------------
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
        from app.utils.validation import normalize_transcript_text

        record = {
            "meeting_id": meeting_id,
            "original_transcript": original_transcript,
            "normalized_transcript": normalized_transcript or normalize_transcript_text(original_transcript),
            "language_code": language_code,
            "provider": provider,
            "transcription_mode": transcription_mode,
            "diarized_segments": diarized_segments,
            "updated_at": utc_now_iso(),
        }
        try:
            res = self.client.table("transcripts").upsert(record, on_conflict="meeting_id").execute()
            return res.data[0]
        except Exception as exc:
            raise DatabaseError(f"Failed to save transcript in Supabase: {exc}") from exc

    def get_transcript(self, meeting_id: str) -> Optional[Dict[str, Any]]:
        try:
            res = self.client.table("transcripts").select("*").eq("meeting_id", meeting_id).limit(1).execute()
            return res.data[0] if res.data else None
        except Exception as exc:
            raise DatabaseError(f"Failed to fetch transcript from Supabase: {exc}") from exc

    def update_edited_transcript(self, meeting_id: str, edited_transcript: str) -> Optional[Dict[str, Any]]:
        from app.utils.validation import normalize_transcript_text

        try:
            res = (
                self.client.table("transcripts")
                .update(
                    {
                        "edited_transcript": edited_transcript,
                        "normalized_transcript": normalize_transcript_text(edited_transcript),
                        "updated_at": utc_now_iso(),
                    }
                )
                .eq("meeting_id", meeting_id)
                .execute()
            )
            return res.data[0] if res.data else None
        except Exception as exc:
            raise DatabaseError(f"Failed to update transcript in Supabase: {exc}") from exc

    def set_transcript_analysis_source(self, meeting_id: str, source: str) -> None:
        try:
            self.client.table("transcripts").update(
                {"analysis_transcript_source": source, "updated_at": utc_now_iso()}
            ).eq("meeting_id", meeting_id).execute()
        except Exception:
            pass

    # ---------------- Intelligence ----------------
    def upsert_intelligence(
        self,
        meeting_id: str,
        structured_json: Dict[str, Any],
        model_used: Optional[str] = None,
        agent_approved: bool = False,
        approval_status: Optional[str] = None,
    ) -> Dict[str, Any]:
        now = utc_now_iso()
        eff_status = approval_status or ("approved" if agent_approved else "pending_advisor_review")
        eff_approved = eff_status in ("approved", "finalised")
        record: Dict[str, Any] = {
            "meeting_id": meeting_id,
            "structured_json": structured_json,
            "agent_approved": eff_approved,
            "approval_status": eff_status,
            "updated_at": now,
        }
        if model_used:
            record["model_used"] = model_used
        if eff_approved:
            record["approved_at"] = now
        try:
            res = self.client.table("meeting_intelligence").upsert(record, on_conflict="meeting_id").execute()
            return res.data[0]
        except Exception as exc:
            raise DatabaseError(f"Failed to save meeting intelligence in Supabase: {exc}") from exc

    def get_intelligence(self, meeting_id: str) -> Optional[Dict[str, Any]]:
        try:
            res = self.client.table("meeting_intelligence").select("*").eq("meeting_id", meeting_id).limit(1).execute()
            return res.data[0] if res.data else None
        except Exception as exc:
            raise DatabaseError(f"Failed to fetch meeting intelligence from Supabase: {exc}") from exc

    def list_all_intelligence(self, agent_id: Optional[str] = None) -> List[Dict[str, Any]]:
        try:
            if agent_id is not None:
                meetings = self.list_meetings(limit=500, agent_id=agent_id)
                mids = [m["id"] for m in meetings]
                if not mids:
                    return []
                res = self.client.table("meeting_intelligence").select("*").in_("meeting_id", mids).execute()
                return res.data or []
            res = self.client.table("meeting_intelligence").select("*").execute()
            return res.data or []
        except Exception as exc:
            raise DatabaseError(f"Failed to list intelligence from Supabase: {exc}") from exc

    # ---------------- Follow-ups ----------------
    def create_followup(
        self,
        meeting_id: str,
        customer_id: str,
        message: str,
        status: str = "pending",
        scheduled_at: Optional[str] = None,
    ) -> Dict[str, Any]:
        record = {
            "meeting_id": meeting_id,
            "customer_id": customer_id,
            "message": message,
            "status": status,
            "scheduled_at": scheduled_at,
        }
        try:
            res = self.client.table("followups").insert(record).execute()
            return res.data[0]
        except Exception as exc:
            raise DatabaseError(f"Failed to create follow-up in Supabase: {exc}") from exc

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
        try:
            query = self.client.table("followups").select("*").order("created_at", desc=True)
            if agent_id is not None:
                meetings = self.list_meetings(limit=500, agent_id=agent_id)
                mids = [m["id"] for m in meetings]
                if not mids:
                    return []
                query = query.in_("meeting_id", mids)
            if customer_id:
                query = query.eq("customer_id", customer_id)
            if meeting_id:
                query = query.eq("meeting_id", meeting_id)
            if status:
                query = query.eq("status", status)
            res = query.execute()
            return res.data or []
        except Exception as exc:
            raise DatabaseError(f"Failed to list follow-ups from Supabase: {exc}") from exc

    def get_followup(self, followup_id: str, agent_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        try:
            res = self.client.table("followups").select("*").eq("id", followup_id).limit(1).execute()
            if not res.data:
                return None
            row = res.data[0]
            if agent_id is not None and not self.get_meeting(row["meeting_id"], agent_id=agent_id):
                return None
            return row
        except Exception as exc:
            raise DatabaseError(f"Failed to fetch follow-up from Supabase: {exc}") from exc

    def update_followup(self, followup_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        allowed = {"message", "status", "scheduled_at"}
        fields = {k: v for k, v in updates.items() if k in allowed and v is not None}
        fields["updated_at"] = utc_now_iso()
        try:
            res = self.client.table("followups").update(fields).eq("id", followup_id).execute()
            return res.data[0] if res.data else None
        except Exception as exc:
            raise DatabaseError(f"Failed to update follow-up in Supabase: {exc}") from exc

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
        eff_type = "customer" if report_type == "customer" else "agent"
        record = {
            "meeting_id": meeting_id,
            "customer_id": customer_id,
            "meeting_number": meeting_number,
            "approval_status": approval_status,
            "privacy_mode": privacy_mode,
            "report_type": eff_type,
            "filename": filename,
            "storage_path": storage_path,
            "status": status,
            "file_size_bytes": file_size_bytes,
            "generated_at": utc_now_iso(),
        }
        try:
            existing = [
                r for r in self.list_reports(meeting_id=meeting_id)
                if (r.get("report_type") or "agent") == eff_type
            ]
            if existing:
                res = self.client.table("reports").update(record).eq("id", existing[0]["id"]).execute()
                return res.data[0]
            res = self.client.table("reports").insert(record).execute()
            return res.data[0]
        except Exception as exc:
            raise DatabaseError(f"Failed to save report metadata in Supabase: {exc}") from exc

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
        try:
            query = self.client.table("reports").select("*").order("generated_at", desc=True)
            if agent_id is not None:
                meetings = self.list_meetings(limit=500, agent_id=agent_id)
                mids = [m["id"] for m in meetings]
                if not mids:
                    return []
                query = query.in_("meeting_id", mids)
            if customer_id:
                query = query.eq("customer_id", customer_id)
            if meeting_id:
                query = query.eq("meeting_id", meeting_id)
            res = query.execute()
            return res.data or []
        except Exception as exc:
            raise DatabaseError(f"Failed to list reports from Supabase: {exc}") from exc

    def get_report(self, report_id: str, agent_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        try:
            res = self.client.table("reports").select("*").eq("id", report_id).limit(1).execute()
            if not res.data:
                return None
            row = res.data[0]
            if agent_id is not None and not self.get_meeting(row["meeting_id"], agent_id=agent_id):
                return None
            return row
        except Exception as exc:
            raise DatabaseError(f"Failed to fetch report from Supabase: {exc}") from exc

    def delete_report(self, report_id: str) -> bool:
        try:
            res = self.client.table("reports").delete().eq("id", report_id).execute()
            return bool(res.data)
        except Exception as exc:
            raise DatabaseError(f"Failed to delete report in Supabase: {exc}") from exc


@lru_cache
def get_db_repository() -> SupabaseRepository | LocalSQLiteRepository:
    settings = get_settings()
    if settings.supabase_configured:
        logger.info("Database backend: Supabase PostgreSQL (%s)", settings.supabase_url)
        return SupabaseRepository(settings.supabase_url, settings.supabase_service_role_key)

    db_path = Path(settings.local_data_dir) / "insurevoice.db"
    logger.info("Database backend: Local SQLite (%s) — configure SUPABASE_URL to switch to Supabase", db_path)
    return LocalSQLiteRepository(db_path)


def get_database_mode() -> str:
    return "supabase" if get_settings().supabase_configured else "sqlite_local"
