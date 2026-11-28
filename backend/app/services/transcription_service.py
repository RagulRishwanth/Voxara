"""Transcription orchestration service."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from app.config.settings import get_settings
from app.database.supabase import get_db_repository
from app.services.api_key_service import ApiKeyService, MissingUserApiKeyError
from app.services.custom_provider_service import CustomProviderError, transcribe_with_custom_voice_provider
from app.services.sarvam_service import SarvamService, SarvamTranscriptionError
from app.services.storage_service import StorageService


class TranscriptionService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.db = get_db_repository()
        self.sarvam = SarvamService()
        self.storage = StorageService()
        self.api_keys = ApiKeyService()

    def transcribe_meeting(self, meeting_id: str) -> Dict[str, Any]:
        meeting = self.db.get_meeting(meeting_id)
        if not meeting:
            raise SarvamTranscriptionError("Meeting not found.")

        if not meeting.get("consent_confirmed"):
            raise SarvamTranscriptionError("Customer recording consent has not been confirmed.")

        audio_path = self.storage.resolve_local_audio(meeting.get("audio_storage_path"))
        if not audio_path:
            raise SarvamTranscriptionError(
                "No uploaded audio file found for this meeting. Please upload or record audio first."
            )

        # Check if the user has activated a custom Voice (STT) provider; otherwise use default Sarvam AI
        custom_voice = self.api_keys.resolve_active_custom_provider(meeting.get("agent_id"), "voice")
        if custom_voice:
            try:
                result = transcribe_with_custom_voice_provider(
                    provider_name=custom_voice["provider_name"],
                    api_key=custom_voice["api_key"],
                    base_url=custom_voice.get("base_url"),
                    model_name=custom_voice.get("model_name"),
                    audio_path=Path(audio_path),
                    mime_type=meeting.get("audio_mime_type") or "audio/aac",
                    language_code=meeting.get("language") or "ta-IN",
                    duration_seconds=meeting.get("duration_seconds") or None,
                )
            except CustomProviderError as exc:
                raise SarvamTranscriptionError(str(exc)) from exc
        else:
            try:
                user_sarvam_key = self.api_keys.resolve_key_for_user(
                    user_id=meeting.get("agent_id"),
                    provider="sarvam",
                )
            except MissingUserApiKeyError as exc:
                raise SarvamTranscriptionError(str(exc)) from exc

            result = self.sarvam.transcribe(
                audio_path=Path(audio_path),
                mime_type=meeting.get("audio_mime_type") or "audio/aac",
                language_code=meeting.get("language") or "ta-IN",
                known_duration_seconds=meeting.get("duration_seconds") or None,
                api_key=user_sarvam_key,
            )

        # Update duration if detected accurately and not already set
        if result.duration_seconds and not meeting.get("duration_seconds"):
            self.db.update_meeting(meeting_id, {"duration_seconds": int(round(result.duration_seconds))})

        transcript_row = self.db.upsert_transcript(
            meeting_id=meeting_id,
            original_transcript=result.transcript,
            language_code=result.language_code,
            provider=result.provider,
            transcription_mode=result.mode,
            diarized_segments=result.diarized_segments,
        )
        return transcript_row
