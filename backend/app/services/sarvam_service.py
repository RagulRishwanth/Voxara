"""Sarvam AI Speech-to-Text service (Saaras v4).

Supports:
1. Synchronous endpoint (`https://api.sarvam.ai/speech-to-text`) — preserves the exact
   tested InsureVoice integration for short clips (<= 28 seconds).
2. Official Sarvam Batch API (`sarvamai` SDK `speech_to_text_job`) — handles long
   customer meetings up to 2 hours without silently truncating audio.
"""

from __future__ import annotations

import json
import logging
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests
from sarvamai import SarvamAI

from app.config.settings import get_settings
from app.utils.audio import detect_audio_duration_seconds, get_audio_format_info
from app.utils.validation import validate_language_code

logger = logging.getLogger(__name__)

INSURANCE_KEYTERMS: List[str] = [
    "family health insurance",
    "health insurance",
    "term insurance",
    "life insurance",
    "motor insurance",
    "premium",
    "waiting period",
    "sum insured",
    "claim settlement",
    "cashless hospitalization",
    "pre-existing disease",
    "no claim bonus",
    "copay",
    "deductible",
    "policy",
    "insurance",
    "rider",
    "floater plan",
    "maternity cover",
]


class SarvamTranscriptionError(RuntimeError):
    """Raised when Sarvam AI speech-to-text fails."""


@dataclass
class SarvamTranscriptionResult:
    transcript: str
    language_code: str
    provider: str
    mode: str
    workflow: str  # "sync" or "batch"
    duration_seconds: Optional[float] = None
    diarized_segments: Optional[List[Dict[str, Any]]] = None


class SarvamService:
    SYNC_ENDPOINT = "https://api.sarvam.ai/speech-to-text"
    MODEL = "saaras:v4"
    DEFAULT_MODE = "codemix"

    def __init__(self) -> None:
        self.settings = get_settings()

    def _require_api_key(self, override_api_key: Optional[str] = None) -> str:
        key = (override_api_key or "").strip()
        if not key:
            raise SarvamTranscriptionError(
                "Sarvam AI API key is not configured for your account. "
                "Please open Settings → API Configuration to add your Sarvam API key and retry."
            )
        return key

    def transcribe(
        self,
        audio_path: Path,
        mime_type: str,
        language_code: str = "ta-IN",
        known_duration_seconds: Optional[float] = None,
        mode: str = DEFAULT_MODE,
        api_key: Optional[str] = None,
    ) -> SarvamTranscriptionResult:
        """
        Transcribe an audio recording using the appropriate Sarvam Saaras v4 workflow.
        - Recordings clearly <= sync_transcription_max_seconds (default 28s) use the
          fast synchronous endpoint (with automatic fallback to Batch if Sarvam rejects
          due to duration).
        - Longer recordings (> 28s) or large browser recordings use the official Sarvam
          Batch API so meetings are never truncated.
        """
        resolved_key = self._require_api_key(api_key)
        if not audio_path.exists():
            raise SarvamTranscriptionError("Audio recording file not found for transcription.")

        lang = validate_language_code(language_code)
        detected_duration = detect_audio_duration_seconds(audio_path)
        effective_duration = detected_duration or known_duration_seconds

        max_sync = self.settings.sync_transcription_max_seconds
        use_batch = False
        if effective_duration is not None and effective_duration > max_sync:
            use_batch = True
        elif effective_duration is None and audio_path.stat().st_size > 450_000:
            # Streaming WebM/Opus without header duration above ~450KB is likely > 28s
            use_batch = True

        if use_batch:
            logger.info(
                "Routing meeting audio (%ss, %d bytes) to Sarvam Saaras v4 Batch API",
                effective_duration,
                audio_path.stat().st_size,
            )
            return self._transcribe_batch(
                api_key=resolved_key,
                audio_path=audio_path,
                mime_type=mime_type,
                language_code=lang,
                mode=mode,
                duration_seconds=effective_duration,
            )

        try:
            return self._transcribe_sync(
                api_key=resolved_key,
                audio_path=audio_path,
                mime_type=mime_type,
                language_code=lang,
                mode=mode,
                duration_seconds=effective_duration,
            )
        except SarvamTranscriptionError as exc:
            err_lower = str(exc).lower()
            # If the sync endpoint rejects due to duration (>30s) or codec handling, seamlessly use Batch API
            if any(token in err_lower for token in ("duration", "30 second", "too long", "exceed", "batch")):
                logger.info("Sync endpoint reported duration limit; switching to Sarvam Batch API.")
                return self._transcribe_batch(
                    api_key=resolved_key,
                    audio_path=audio_path,
                    mime_type=mime_type,
                    language_code=lang,
                    mode=mode,
                    duration_seconds=effective_duration,
                )
            raise

    def _transcribe_sync(
        self,
        api_key: str,
        audio_path: Path,
        mime_type: str,
        language_code: str,
        mode: str,
        duration_seconds: Optional[float],
    ) -> SarvamTranscriptionResult:
        """Preserves the exact tested synchronous Sarvam Saaras v4 integration."""
        _, _, sync_mime = get_audio_format_info(mime_type)

        headers = {
            "api-subscription-key": api_key,
        }
        data = {
            "model": self.MODEL,
            "mode": mode,
            "language_code": language_code,
            "keyterms": json.dumps(INSURANCE_KEYTERMS),
        }

        try:
            with open(audio_path, "rb") as audio_file:
                files = {
                    "file": (
                        audio_path.name,
                        audio_file,
                        sync_mime,
                    )
                }
                response = requests.post(
                    self.SYNC_ENDPOINT,
                    headers=headers,
                    data=data,
                    files=files,
                    timeout=120,
                )
        except requests.Timeout as exc:
            raise SarvamTranscriptionError("Sarvam AI transcription timed out. Please retry.") from exc
        except requests.RequestException as exc:
            raise SarvamTranscriptionError(f"Network error contacting Sarvam AI: {exc}") from exc

        if response.status_code != 200:
            raise SarvamTranscriptionError(
                f"Sarvam API error ({response.status_code}): {response.text[:500]}"
            )

        try:
            result = response.json()
        except ValueError as exc:
            raise SarvamTranscriptionError("Sarvam AI returned an invalid JSON response.") from exc

        transcript = (result.get("transcript") or "").strip()
        if not transcript:
            raise SarvamTranscriptionError(
                "Sarvam AI returned an empty transcript. Ensure speech was clearly audible in the recording."
            )

        return SarvamTranscriptionResult(
            transcript=transcript,
            language_code=result.get("language_code") or language_code,
            provider="Sarvam Saaras v4",
            mode=mode,
            workflow="sync",
            duration_seconds=duration_seconds,
            diarized_segments=None,
        )

    def _transcribe_batch(
        self,
        api_key: str,
        audio_path: Path,
        mime_type: str,
        language_code: str,
        mode: str,
        duration_seconds: Optional[float],
    ) -> SarvamTranscriptionResult:
        """Official Sarvam AI asynchronous Batch Speech-to-Text workflow for long meetings."""
        _, batch_codec, _ = get_audio_format_info(mime_type)

        try:
            client = SarvamAI(api_subscription_key=api_key)
            job = client.speech_to_text_job.create_job(
                model=self.MODEL,
                mode=mode,
                language_code=language_code,
                with_diarization=True,
                with_timestamps=True,
                num_speakers=2,
                input_audio_codec=batch_codec,
                keyterms=INSURANCE_KEYTERMS,
            )
            job.upload_files(file_paths=[str(audio_path)])
            job.start()
            job.wait_until_complete(poll_interval=3, timeout=900)

            with tempfile.TemporaryDirectory(prefix="sarvam_batch_") as tmp_dir:
                job.download_outputs(output_dir=tmp_dir)
                out_files = sorted(Path(tmp_dir).glob("*.json"))
                if not out_files:
                    raise SarvamTranscriptionError("Sarvam batch job completed but produced no transcript JSON output.")
                payload = json.loads(out_files[0].read_text(encoding="utf-8"))
        except SarvamTranscriptionError:
            raise
        except Exception as exc:
            raise SarvamTranscriptionError(f"Sarvam Batch transcription failed: {exc}") from exc

        transcript = (payload.get("transcript") or "").strip()
        diarized_segments: Optional[List[Dict[str, Any]]] = None

        diarized = payload.get("diarized_transcript")
        if isinstance(diarized, dict) and isinstance(diarized.get("entries"), list):
            entries = diarized["entries"]
            parsed_segments = []
            for entry in entries:
                seg_text = (entry.get("transcript") or "").strip()
                if not seg_text:
                    continue
                parsed_segments.append(
                    {
                        "speaker": entry.get("speaker_id") or "Speaker",
                        "text": seg_text,
                        "start_time_seconds": entry.get("start_time_seconds"),
                        "end_time_seconds": entry.get("end_time_seconds"),
                    }
                )
            if parsed_segments:
                diarized_segments = parsed_segments
                if not transcript:
                    transcript = "\n".join(f"{s['speaker']}: {s['text']}" for s in parsed_segments)

        if not transcript:
            raise SarvamTranscriptionError(
                "Sarvam Batch API returned an empty transcript. Ensure speech was clearly audible."
            )

        return SarvamTranscriptionResult(
            transcript=transcript,
            language_code=payload.get("language_code") or language_code,
            provider="Sarvam Saaras v4 (Batch)",
            mode=mode,
            workflow="batch",
            duration_seconds=duration_seconds,
            diarized_segments=diarized_segments,
        )
