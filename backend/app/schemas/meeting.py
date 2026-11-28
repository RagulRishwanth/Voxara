"""Meeting, Transcript, Processing Status, Follow-up, Report, and Dashboard schemas."""

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

from app.schemas.intelligence import ApprovalStatus


RecordingStatus = Literal["ready", "recording", "paused", "uploaded", "failed", "cancelled"]
ProcessingStatus = Literal[
    "pending",
    "uploading_audio",
    "transcribing",
    "analyzing",
    "extracting_requirements",
    "generating_insights",
    "preparing_report",
    "completed",
    "failed",
]
PrivacyMode = Literal["internal", "shareable"]
ReportType = Literal["agent", "customer"]


class MeetingCreate(BaseModel):
    customer_id: str = Field(..., min_length=1)
    title: str = Field(..., min_length=1, max_length=250)
    language: str = Field(default="ta-IN", max_length=20)
    consent_confirmed: bool = False
    meeting_date: Optional[str] = None


class MeetingUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=250)
    language: Optional[str] = Field(default=None, max_length=20)
    consent_confirmed: Optional[bool] = None
    duration_seconds: Optional[int] = Field(default=None, ge=0)
    recording_status: Optional[RecordingStatus] = None


class MeetingResponse(BaseModel):
    id: str
    agent_id: Optional[str] = None
    customer_id: str
    customer_name: Optional[str] = None
    meeting_number: int = 1
    meeting_number_display: str = "01"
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
    audio_filename: Optional[str] = None
    audio_mime_type: Optional[str] = None
    has_audio: bool = False
    audio_downloadable: bool = False
    insurance_type: Optional[str] = None
    buying_intent: Optional[str] = None
    approval_status: Optional[str] = None
    has_report: bool = False
    report_status: Optional[str] = None
    latest_report_id: Optional[str] = None
    latest_report_filename: Optional[str] = None
    created_at: str
    updated_at: str


class ProcessingStepStatus(BaseModel):
    key: str
    label: str
    status: Literal["pending", "in_progress", "completed", "failed"]


class MeetingStatusResponse(BaseModel):
    meeting_id: str
    meeting_number: int = 1
    meeting_number_display: str = "01"
    recording_status: str
    processing_status: str
    failed_stage: Optional[str] = None
    error_message: Optional[str] = None
    has_audio: bool = False
    has_transcript: bool = False
    has_intelligence: bool = False
    has_report: bool = False
    latest_report_id: Optional[str] = None
    steps: List[ProcessingStepStatus]
    updated_at: str


class TranscriptResponse(BaseModel):
    id: str
    meeting_id: str
    original_transcript: str
    edited_transcript: Optional[str] = None
    normalized_transcript: Optional[str] = None
    analysis_transcript_source: str = "original"
    language_code: str = "ta-IN"
    provider: str = "Sarvam Saaras v4"
    transcription_mode: str = "codemix"
    diarized_segments: Optional[List[Dict[str, Any]]] = None
    created_at: str
    updated_at: str


class TranscriptUpdateRequest(BaseModel):
    edited_transcript: str = Field(..., min_length=1)
    reanalyze: bool = False


class ProcessMeetingRequest(BaseModel):
    use_edited_transcript: bool = False
    auto_generate_report: bool = True
    force_retranscribe: bool = False


class FollowUpCreate(BaseModel):
    meeting_id: str
    customer_id: str
    message: str = Field(..., min_length=1)
    status: Literal["pending", "sent", "completed", "dismissed"] = "pending"
    scheduled_at: Optional[str] = None


class FollowUpUpdate(BaseModel):
    message: Optional[str] = None
    status: Optional[Literal["pending", "sent", "completed", "dismissed"]] = None
    scheduled_at: Optional[str] = None


class FollowUpResponse(BaseModel):
    id: str
    meeting_id: str
    customer_id: str
    customer_name: Optional[str] = None
    meeting_number: Optional[int] = None
    meeting_title: Optional[str] = None
    message: str
    status: str
    scheduled_at: Optional[str] = None
    created_at: str
    updated_at: str


class ReportResponse(BaseModel):
    id: str
    meeting_id: str
    customer_id: str
    customer_name: Optional[str] = None
    meeting_number: int = 1
    meeting_number_display: str = "01"
    meeting_title: Optional[str] = None
    meeting_date: Optional[str] = None
    insurance_type: Optional[str] = None
    buying_intent: Optional[str] = None
    approval_status: ApprovalStatus = "pending_advisor_review"
    privacy_mode: PrivacyMode = "internal"
    report_type: ReportType = "agent"
    filename: str
    storage_path: str
    status: str = "ready"
    file_size_bytes: Optional[int] = None
    generated_at: str


class GenerateReportRequest(BaseModel):
    agent_name: Optional[str] = None
    agent_phone: Optional[str] = None
    agent_email: Optional[str] = None
    agency_name: Optional[str] = None
    privacy_mode: PrivacyMode = "internal"
    report_type: ReportType = "agent"
    require_approval: bool = False


class DualReportResponse(BaseModel):
    agent_report: Optional[ReportResponse] = None
    customer_report: Optional[ReportResponse] = None
    errors: Dict[str, str] = Field(default_factory=dict)


class MeetingDetailResponse(BaseModel):
    meeting: MeetingResponse
    customer: Dict[str, Any]
    transcript: Optional[TranscriptResponse] = None
    intelligence: Optional[Dict[str, Any]] = None
    reports: List[ReportResponse] = Field(default_factory=list)
    followups: List[FollowUpResponse] = Field(default_factory=list)


class WeeklyActivityPoint(BaseModel):
    date: str
    label: str
    count: int


class DashboardSummaryResponse(BaseModel):
    total_customers: int
    total_meetings: int
    pending_followups: int
    high_intent_leads: int
    completed_meetings: int
    recent_meetings: List[MeetingResponse]
    pending_followup_items: List[FollowUpResponse] = Field(default_factory=list)
    weekly_activity: List[WeeklyActivityPoint] = Field(default_factory=list)
    database_mode: str
    ai_status: Dict[str, bool]
