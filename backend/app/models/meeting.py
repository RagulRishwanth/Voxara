"""Meeting domain model and processing pipeline stage definitions."""

from dataclasses import dataclass
from typing import List, Optional, Tuple


PIPELINE_STAGES: List[Tuple[str, str]] = [
    ("uploading_audio", "Uploading audio"),
    ("transcribing", "Transcribing conversation with Sarvam AI"),
    ("analyzing", "Analysing conversation with Gemini"),
    ("extracting_requirements", "Extracting customer requirements"),
    ("generating_insights", "Generating meeting insights"),
    ("preparing_report", "Preparing PDF report"),
]

STAGE_ORDER = {key: idx for idx, (key, _) in enumerate(PIPELINE_STAGES)}


@dataclass
class MeetingModel:
    id: str
    customer_id: str
    title: str
    meeting_date: str
    duration_seconds: int = 0
    language: str = "ta-IN"
    recording_status: str = "ready"
    processing_status: str = "pending"
    failed_stage: Optional[str] = None
    error_message: Optional[str] = None
    consent_confirmed: bool = False
    consent_confirmed_at: Optional[str] = None
    audio_storage_path: Optional[str] = None
    audio_mime_type: Optional[str] = None
    audio_filename: Optional[str] = None
    agent_id: Optional[str] = None
    created_at: str = ""
    updated_at: str = ""
