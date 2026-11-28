"""End-to-end background processing pipeline for InsureVoice meetings.

Updates real database processing status at each genuine stage:
1. uploading_audio (completed when audio upload endpoint finishes)
2. transcribing (Sarvam AI Saaras v4)
3. analyzing (Gemini API)
4. extracting_requirements (Pydantic schema validation)
5. generating_insights (DB persistence & follow-up draft)
6. preparing_report (ReportLab PDF generation & storage)
7. completed (or failed with exact failed_stage & error_message)
"""

from __future__ import annotations

import logging
from typing import Optional

from app.config.settings import get_settings
from app.database.supabase import get_db_repository
from app.services.gemini_service import GeminiIntelligenceError
from app.services.intelligence_service import IntelligenceService
from app.services.pdf_service import PDFGenerationError, PDFService
from app.services.sarvam_service import SarvamTranscriptionError
from app.services.storage_service import StorageService
from app.services.transcription_service import TranscriptionService

logger = logging.getLogger(__name__)


class PipelineService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.db = get_db_repository()
        self.transcription_service = TranscriptionService()
        self.intelligence_service = IntelligenceService()
        self.pdf_service = PDFService()
        self.storage = StorageService()

    def run_meeting_pipeline(
        self,
        meeting_id: str,
        use_edited_transcript: bool = False,
        auto_generate_report: bool = True,
        force_retranscribe: bool = False,
        agent_details: Optional[dict] = None,
    ) -> None:
        """Execute real end-to-end processing in background; preserves audio on failure for retry."""
        current_stage = "transcribing"
        try:
            meeting = self.db.get_meeting(meeting_id)
            if not meeting:
                logger.error("Pipeline aborted: meeting %s not found.", meeting_id)
                return

            existing_transcript = self.db.get_transcript(meeting_id)

            # Step 2: Sarvam AI Transcription (skip only if already transcribed and not forcing re-transcribe)
            if force_retranscribe or not existing_transcript:
                current_stage = "transcribing"
                self.db.update_meeting(
                    meeting_id,
                    {
                        "processing_status": "transcribing",
                        "failed_stage": None,
                        "error_message": None,
                    },
                )
                self.transcription_service.transcribe_meeting(meeting_id)

            # Steps 3, 4, 5: Gemini Analysis -> Validation -> Saving Insights
            current_stage = "analyzing"
            self.intelligence_service.analyze_meeting(
                meeting_id=meeting_id,
                use_edited_transcript=use_edited_transcript,
            )

            # Step 6: Prepare Dual PDF Reports (Agent + Customer) from the same single Gemini analysis
            if auto_generate_report:
                current_stage = "preparing_report"
                self.db.update_meeting(meeting_id, {"processing_status": "preparing_report"})
                dual = self.pdf_service.generate_both_reports(
                    meeting_id=meeting_id,
                    agent_details=agent_details,
                )
                if dual["errors"]:
                    failed_parts = "; ".join(f"{k}: {v}" for k, v in dual["errors"].items())
                    saved_parts = [
                        k for k in ("agent", "customer") if dual.get(f"{k}_report") is not None
                    ]
                    preserved_note = (
                        f" (Preserved: {', '.join(saved_parts)} report)" if saved_parts else ""
                    )
                    raise PDFGenerationError(
                        f"Dual PDF generation partially or fully failed — {failed_parts}{preserved_note}"
                    )

            # Mark completed
            self.db.update_meeting(
                meeting_id,
                {
                    "processing_status": "completed",
                    "failed_stage": None,
                    "error_message": None,
                },
            )

            # Privacy-first cleanup: delete temporary raw audio once pipeline succeeds unless retention enabled
            if not self.settings.retain_raw_audio:
                refreshed = self.db.get_meeting(meeting_id)
                if refreshed and refreshed.get("audio_storage_path"):
                    self.storage.delete_audio(refreshed["audio_storage_path"])
                    self.db.update_meeting(meeting_id, {"audio_storage_path": None})

        except SarvamTranscriptionError as exc:
            logger.error("Pipeline failed at %s for meeting %s: %s", current_stage, meeting_id, exc)
            self.db.update_meeting(
                meeting_id,
                {
                    "processing_status": "failed",
                    "failed_stage": "transcribing",
                    "error_message": str(exc),
                },
            )
        except GeminiIntelligenceError as exc:
            logger.error("Pipeline failed at %s for meeting %s: %s", current_stage, meeting_id, exc)
            self.db.update_meeting(
                meeting_id,
                {
                    "processing_status": "failed",
                    "failed_stage": "analyzing",
                    "error_message": str(exc),
                },
            )
        except PDFGenerationError as exc:
            logger.error("Pipeline failed at preparing_report for meeting %s: %s", meeting_id, exc)
            self.db.update_meeting(
                meeting_id,
                {
                    "processing_status": "failed",
                    "failed_stage": "preparing_report",
                    "error_message": str(exc),
                },
            )
        except Exception as exc:
            logger.exception("Unexpected pipeline failure at %s for meeting %s", current_stage, meeting_id)
            self.db.update_meeting(
                meeting_id,
                {
                    "processing_status": "failed",
                    "failed_stage": current_stage,
                    "error_message": f"Processing failed during {current_stage}: {exc}",
                },
            )
