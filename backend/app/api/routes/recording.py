"""Audio recording upload endpoint (requires authenticated agent & customer consent)."""

from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status

from app.api.deps import enrich_meeting, get_required_agent
from app.config.settings import get_settings
from app.database.supabase import get_db_repository
from app.schemas.auth import AgentUser
from app.schemas.meeting import MeetingResponse
from app.services.storage_service import StorageError, StorageService
from app.utils.audio import (
    AudioValidationError,
    detect_audio_duration_seconds,
    normalize_mime_type,
    safe_audio_filename,
    validate_audio_bytes,
)

router = APIRouter(prefix="/api/meetings", tags=["Recording"])


@router.post("/{meeting_id}/recording", response_model=MeetingResponse)
async def upload_meeting_recording(
    meeting_id: str,
    file: UploadFile = File(..., description="Recorded customer conversation audio file"),
    duration_seconds: Optional[int] = Form(default=None),
    consent_confirmed: Optional[bool] = Form(default=None),
    agent: AgentUser = Depends(get_required_agent),
):
    settings = get_settings()
    db = get_db_repository()
    meeting = db.get_meeting(meeting_id, agent_id=agent.id)
    if not meeting:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Meeting not found.")

    effective_consent = bool(consent_confirmed) if consent_confirmed is not None else bool(meeting.get("consent_confirmed"))
    if not effective_consent:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit customer consent is required before uploading or processing a recording.",
        )

    try:
        mime_type = normalize_mime_type(file.content_type, file.filename)
    except AudioValidationError as exc:
        raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail=str(exc)) from exc

    db.update_meeting(
        meeting_id,
        {
            "processing_status": "uploading_audio",
            "consent_confirmed": True,
            "failed_stage": None,
            "error_message": None,
        },
    )

    try:
        audio_bytes = await file.read()
        validate_audio_bytes(audio_bytes, settings.max_audio_upload_bytes)
    except AudioValidationError as exc:
        db.update_meeting(
            meeting_id,
            {
                "recording_status": "failed",
                "processing_status": "failed",
                "failed_stage": "uploading_audio",
                "error_message": str(exc),
            },
        )
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    storage = StorageService()
    filename = safe_audio_filename(meeting_id, file.filename, mime_type)
    try:
        saved_path = storage.save_audio(meeting_id, filename, audio_bytes)
    except StorageError as exc:
        db.update_meeting(
            meeting_id,
            {
                "recording_status": "failed",
                "processing_status": "failed",
                "failed_stage": "uploading_audio",
                "error_message": str(exc),
            },
        )
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc

    detected = detect_audio_duration_seconds(saved_path)
    final_duration = (
        int(round(detected))
        if detected and detected > 0
        else int(duration_seconds or meeting.get("duration_seconds") or 0)
    )

    updated = db.update_meeting(
        meeting_id,
        {
            "consent_confirmed": True,
            "recording_status": "uploaded",
            "processing_status": "pending",
            "audio_storage_path": str(saved_path),
            "audio_mime_type": mime_type,
            "audio_filename": filename,
            "duration_seconds": final_duration,
            "failed_stage": None,
            "error_message": None,
        },
    )
    return enrich_meeting(db, updated or meeting)
