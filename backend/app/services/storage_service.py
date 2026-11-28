"""Storage service supporting Supabase Storage and local disk persistence.

Raw customer audio is stored only temporarily for transcription unless RETAIN_RAW_AUDIO=true.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

from supabase import create_client

from app.config.settings import get_settings

logger = logging.getLogger(__name__)


class StorageError(RuntimeError):
    """Raised when storing, reading, or deleting a file fails."""


class StorageService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.local_root = Path(self.settings.local_storage_dir)
        self.audio_dir = self.local_root / "audio"
        self.reports_dir = self.local_root / "reports"
        self.audio_dir.mkdir(parents=True, exist_ok=True)
        self.reports_dir.mkdir(parents=True, exist_ok=True)

        self._supabase = None
        if self.settings.supabase_configured:
            try:
                self._supabase = create_client(
                    self.settings.supabase_url,
                    self.settings.supabase_service_role_key,
                )
            except Exception as exc:
                logger.warning("Supabase Storage client initialization failed: %s", exc)

    # ---------------- Audio (temporary working copy) ----------------
    def save_audio(self, meeting_id: str, filename: str, data: bytes) -> Path:
        """Save audio bytes locally for reliable transcription (and retry if needed)."""
        safe_name = Path(filename).name
        target = self.audio_dir / f"{meeting_id}_{safe_name}"
        try:
            target.write_bytes(data)
            return target
        except Exception as exc:
            raise StorageError(f"Failed to persist audio recording: {exc}") from exc

    def resolve_local_audio(self, storage_path: Optional[str]) -> Optional[Path]:
        if not storage_path:
            return None
        p = Path(storage_path)
        if p.exists() and p.is_file():
            return p
        candidate = self.audio_dir / p.name
        if candidate.exists() and candidate.is_file():
            return candidate
        return None

    def delete_audio(self, storage_path: Optional[str]) -> None:
        """Privacy cleanup: remove raw audio after successful transcription when retention is disabled."""
        p = self.resolve_local_audio(storage_path)
        if p and p.exists():
            try:
                p.unlink()
            except Exception as exc:
                logger.warning("Could not remove temporary audio file %s: %s", p.name, exc)

    # ---------------- PDF Reports ----------------
    def save_report_pdf(self, meeting_id: str, report_id_hint: str, pdf_bytes: bytes) -> str:
        """Persist PDF report using unique meeting_id path so different meetings never overwrite each other."""
        rel_path = f"reports/{meeting_id}/{meeting_id}_{report_id_hint}.pdf"
        local_path = self.reports_dir / f"{meeting_id}_{report_id_hint}.pdf"
        try:
            local_path.write_bytes(pdf_bytes)
        except Exception as exc:
            raise StorageError(f"Failed to write PDF locally: {exc}") from exc

        if self._supabase is not None:
            try:
                bucket = self._supabase.storage.from_(self.settings.storage_bucket)
                bucket.upload(
                    path=rel_path,
                    file=pdf_bytes,
                    file_options={"content-type": "application/pdf", "upsert": "true"},
                )
                return f"supabase://{rel_path}"
            except Exception as exc:
                logger.warning("Supabase Storage upload failed (keeping local copy): %s", exc)
                return str(local_path)

        return str(local_path)

    def load_report_pdf(self, storage_path: str) -> bytes:
        """Read PDF bytes from Supabase Storage or local disk."""
        if storage_path.startswith("supabase://") and self._supabase is not None:
            rel_path = storage_path.replace("supabase://", "", 1)
            try:
                return self._supabase.storage.from_(self.settings.storage_bucket).download(rel_path)
            except Exception as exc:
                # Fallback to local cache if present
                fallback_name = rel_path.replace("reports/", "").replace("/", "_")
                fallback_file = self.reports_dir / fallback_name
                if fallback_file.exists():
                    return fallback_file.read_bytes()
                raise StorageError(f"Failed to download report from Supabase Storage: {exc}") from exc

        local_path = Path(storage_path)
        if not local_path.exists():
            raise StorageError("PDF report file could not be found in storage.")
        return local_path.read_bytes()

    def delete_report_pdf(self, storage_path: str) -> None:
        if storage_path.startswith("supabase://") and self._supabase is not None:
            rel_path = storage_path.replace("supabase://", "", 1)
            try:
                self._supabase.storage.from_(self.settings.storage_bucket).remove([rel_path])
            except Exception as exc:
                logger.warning("Supabase Storage delete failed: %s", exc)
            return

        local_path = Path(storage_path)
        if local_path.exists():
            try:
                local_path.unlink()
            except Exception as exc:
                logger.warning("Failed to delete local PDF file: %s", exc)
