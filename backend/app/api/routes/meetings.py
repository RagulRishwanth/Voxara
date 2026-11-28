"""Meeting CRUD, processing trigger, and real-time status endpoints (strictly agent-scoped)."""

import re
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse

from app.api.deps import build_processing_steps, enrich_meeting, get_required_agent
from app.database.supabase import get_db_repository
from app.schemas.auth import AgentUser
from app.schemas.meeting import (
    MeetingCreate,
    MeetingDetailResponse,
    MeetingResponse,
    MeetingStatusResponse,
    MeetingUpdate,
    ProcessMeetingRequest,
)
from app.services.pipeline_service import PipelineService
from app.services.storage_service import StorageService
from app.utils.validation import format_meeting_number, validate_language_code

router = APIRouter(prefix="/api/meetings", tags=["Meetings"])


@router.post("", response_model=MeetingResponse, status_code=status.HTTP_201_CREATED)
def create_meeting(payload: MeetingCreate, agent: AgentUser = Depends(get_required_agent)):
    db = get_db_repository()
    customer = db.get_customer(payload.customer_id, agent_id=agent.id)
    if not customer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")

    data = payload.model_dump()
    data["language"] = validate_language_code(data.get("language", "ta-IN"))
    meeting = db.create_meeting(data, agent_id=agent.id)
    return enrich_meeting(db, meeting)


@router.get("", response_model=List[MeetingResponse])
def list_meetings(
    customer_id: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    agent: AgentUser = Depends(get_required_agent),
):
    db = get_db_repository()
    rows = db.list_meetings(customer_id=customer_id, limit=limit, agent_id=agent.id)
    return [enrich_meeting(db, m) for m in rows]


@router.get("/{meeting_id}", response_model=MeetingDetailResponse)
def get_meeting_detail(meeting_id: str, agent: AgentUser = Depends(get_required_agent)):
    db = get_db_repository()
    meeting = db.get_meeting(meeting_id, agent_id=agent.id)
    if not meeting:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Meeting not found.")

    customer = db.get_customer(meeting["customer_id"], agent_id=agent.id) or {}
    transcript = db.get_transcript(meeting_id)
    intelligence = db.get_intelligence(meeting_id)
    reports = db.list_reports(meeting_id=meeting_id, agent_id=agent.id)
    followups = db.list_followups(meeting_id=meeting_id, agent_id=agent.id)

    enriched_meeting = enrich_meeting(db, meeting)
    mnum = int(meeting.get("meeting_number") or 1)
    enriched_reports = [
        {
            **r,
            "customer_name": customer.get("name"),
            "meeting_number": int(r.get("meeting_number") or mnum),
            "meeting_number_display": format_meeting_number(int(r.get("meeting_number") or mnum)),
            "meeting_title": meeting.get("title"),
            "meeting_date": meeting.get("meeting_date"),
            "insurance_type": enriched_meeting.get("insurance_type"),
            "buying_intent": enriched_meeting.get("buying_intent"),
            "approval_status": r.get("approval_status") or enriched_meeting.get("approval_status") or "pending_advisor_review",
            "privacy_mode": r.get("privacy_mode") or "internal",
            "report_type": r.get("report_type") or "agent",
        }
        for r in reports
    ]

    return MeetingDetailResponse(
        meeting=MeetingResponse(**enriched_meeting),
        customer=customer,
        transcript=transcript,
        intelligence=intelligence,
        reports=enriched_reports,
        followups=followups,
    )


@router.put("/{meeting_id}", response_model=MeetingResponse)
def update_meeting(
    meeting_id: str,
    payload: MeetingUpdate,
    agent: AgentUser = Depends(get_required_agent),
):
    db = get_db_repository()
    if not db.get_meeting(meeting_id, agent_id=agent.id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Meeting not found.")
    updates = payload.model_dump(exclude_none=True)
    if "language" in updates:
        updates["language"] = validate_language_code(updates["language"])
    updated = db.update_meeting(meeting_id, updates)
    return enrich_meeting(db, updated)


@router.delete("/{meeting_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_meeting(meeting_id: str, agent: AgentUser = Depends(get_required_agent)):
    db = get_db_repository()
    meeting = db.get_meeting(meeting_id, agent_id=agent.id)
    if not meeting:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Meeting not found.")

    storage = StorageService()
    if meeting.get("audio_storage_path"):
        storage.delete_audio(meeting["audio_storage_path"])
    for rep in db.list_reports(meeting_id=meeting_id, agent_id=agent.id):
        storage.delete_report_pdf(rep["storage_path"])

    db.delete_meeting(meeting_id)
    return None


@router.post("/{meeting_id}/process", response_model=MeetingStatusResponse, status_code=status.HTTP_202_ACCEPTED)
def process_meeting(
    meeting_id: str,
    background_tasks: BackgroundTasks,
    payload: Optional[ProcessMeetingRequest] = None,
    agent: AgentUser = Depends(get_required_agent),
):
    db = get_db_repository()
    meeting = db.get_meeting(meeting_id, agent_id=agent.id)
    if not meeting:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Meeting not found.")

    if not meeting.get("consent_confirmed"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit customer consent must be confirmed before processing this recording.",
        )

    req = payload or ProcessMeetingRequest()
    existing_transcript = db.get_transcript(meeting_id)
    has_audio = bool(meeting.get("audio_storage_path"))

    if not has_audio and not existing_transcript:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No audio recording or transcript found for this meeting. Upload a recording first.",
        )

    initial_stage = "transcribing" if (req.force_retranscribe or not existing_transcript) else "analyzing"
    updated = db.update_meeting(
        meeting_id,
        {
            "processing_status": initial_stage,
            "failed_stage": None,
            "error_message": None,
        },
    )

    agent_details = {
        "agent_name": agent.full_name,
        "agency_name": agent.agency_name,
        "agent_phone": agent.phone,
        "agent_email": agent.email,
    }

    pipeline = PipelineService()
    background_tasks.add_task(
        pipeline.run_meeting_pipeline,
        meeting_id=meeting_id,
        use_edited_transcript=req.use_edited_transcript,
        auto_generate_report=req.auto_generate_report,
        force_retranscribe=req.force_retranscribe,
        agent_details=agent_details,
    )

    return _build_status_response(db, updated or meeting)


@router.get("/{meeting_id}/audio")
def download_meeting_audio(meeting_id: str, agent: AgentUser = Depends(get_required_agent)):
    """Download the retained audio file for a meeting owned by the authenticated agent."""
    db = get_db_repository()
    meeting = db.get_meeting(meeting_id, agent_id=agent.id)
    if not meeting:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Meeting not found.")

    audio_path = StorageService().resolve_local_audio(meeting.get("audio_storage_path"))
    if not audio_path or not audio_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Audio recording is no longer available on disk for this meeting.",
        )

    customer = db.get_customer(meeting["customer_id"], agent_id=agent.id) or {}
    raw_customer = re.sub(r"[^A-Za-z0-9]+", "_", str(customer.get("name") or "Meeting")).strip("_") or "Meeting"
    mnum = format_meeting_number(int(meeting.get("meeting_number") or 1))
    ext = Path(meeting.get("audio_filename") or audio_path.name).suffix or ".webm"
    download_name = f"{raw_customer}_Meeting_{mnum}{ext}"
    media_type = meeting.get("audio_mime_type") or "application/octet-stream"

    return FileResponse(
        path=str(audio_path),
        media_type=media_type,
        filename=download_name,
    )


@router.get("/{meeting_id}/status", response_model=MeetingStatusResponse)
def get_meeting_status(meeting_id: str, agent: AgentUser = Depends(get_required_agent)):
    db = get_db_repository()
    meeting = db.get_meeting(meeting_id, agent_id=agent.id)
    if not meeting:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Meeting not found.")
    return _build_status_response(db, meeting)


def _build_status_response(db, meeting: dict) -> MeetingStatusResponse:
    mid = meeting["id"]
    has_audio = bool(meeting.get("audio_storage_path") or meeting.get("audio_filename"))
    has_transcript = db.get_transcript(mid) is not None
    has_intelligence = db.get_intelligence(mid) is not None
    reports = db.list_reports(meeting_id=mid)
    has_report = len(reports) > 0

    steps = build_processing_steps(
        processing_status=meeting.get("processing_status", "pending"),
        failed_stage=meeting.get("failed_stage"),
        has_audio=has_audio,
        has_transcript=has_transcript,
        has_intelligence=has_intelligence,
        has_report=has_report,
    )

    mnum = int(meeting.get("meeting_number") or 1)
    return MeetingStatusResponse(
        meeting_id=mid,
        meeting_number=mnum,
        meeting_number_display=format_meeting_number(mnum),
        recording_status=meeting.get("recording_status", "ready"),
        processing_status=meeting.get("processing_status", "pending"),
        failed_stage=meeting.get("failed_stage"),
        error_message=meeting.get("error_message"),
        has_audio=has_audio,
        has_transcript=has_transcript,
        has_intelligence=has_intelligence,
        has_report=has_report,
        latest_report_id=reports[0]["id"] if reports else None,
        steps=steps,
        updated_at=meeting.get("updated_at", ""),
    )
