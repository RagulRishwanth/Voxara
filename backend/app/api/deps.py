"""FastAPI dependency helpers (auth, enrichment, status calculation)."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import Header, HTTPException, Query, status

from app.models.meeting import PIPELINE_STAGES, STAGE_ORDER
from app.schemas.auth import AgentUser
from app.schemas.meeting import ProcessingStepStatus
from app.services.auth_service import AuthService
from app.services.storage_service import StorageService
from app.utils.validation import format_meeting_number


def _extract_token(authorization: Optional[str], query_token: Optional[str] = None) -> Optional[str]:
    if authorization:
        parts = authorization.split(" ", 1)
        token = parts[1].strip() if len(parts) == 2 and parts[0].lower() == "bearer" else authorization.strip()
        if token:
            return token
    if query_token and query_token.strip():
        return query_token.strip()
    return None


def get_optional_agent(authorization: Optional[str] = Header(default=None)) -> Optional[AgentUser]:
    token = _extract_token(authorization)
    if not token:
        return None
    return AuthService().get_current_user(token)


def get_required_agent(
    authorization: Optional[str] = Header(default=None),
    token: Optional[str] = Query(default=None, include_in_schema=False),
) -> AgentUser:
    raw = _extract_token(authorization, token)
    if not raw:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please sign in to your advisor profile.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user = AuthService().get_current_user(raw)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Your session is invalid or expired. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def build_processing_steps(
    processing_status: str,
    failed_stage: Optional[str],
    has_audio: bool,
    has_transcript: bool,
    has_intelligence: bool,
    has_report: bool,
) -> List[ProcessingStepStatus]:
    """Compute real step-by-step progress strictly from genuine backend pipeline state."""
    steps: List[ProcessingStepStatus] = []

    if processing_status == "completed":
        return [ProcessingStepStatus(key=k, label=lbl, status="completed") for k, lbl in PIPELINE_STAGES]

    if processing_status == "failed":
        fail_idx = STAGE_ORDER.get(failed_stage or "", 1)
        for idx, (key, label) in enumerate(PIPELINE_STAGES):
            if idx < fail_idx:
                st = "completed"
            elif idx == fail_idx:
                st = "failed"
            else:
                st = "pending"
            steps.append(ProcessingStepStatus(key=key, label=label, status=st))  # type: ignore[arg-type]
        return steps

    if processing_status == "pending":
        for idx, (key, label) in enumerate(PIPELINE_STAGES):
            if key == "uploading_audio" and has_audio:
                st = "completed"
            elif key == "transcribing" and has_transcript:
                st = "completed"
            elif key in ("analyzing", "extracting_requirements", "generating_insights") and has_intelligence:
                st = "completed"
            elif key == "preparing_report" and has_report:
                st = "completed"
            else:
                st = "pending"
            steps.append(ProcessingStepStatus(key=key, label=label, status=st))  # type: ignore[arg-type]
        return steps

    active_idx = STAGE_ORDER.get(processing_status, 0)
    for idx, (key, label) in enumerate(PIPELINE_STAGES):
        if idx < active_idx:
            st = "completed"
        elif idx == active_idx:
            st = "in_progress"
        else:
            st = "pending"
        steps.append(ProcessingStepStatus(key=key, label=label, status=st))  # type: ignore[arg-type]
    return steps


def enrich_meeting(db, meeting: Dict[str, Any]) -> Dict[str, Any]:
    customer = db.get_customer(meeting["customer_id"])
    intel = db.get_intelligence(meeting["id"])
    reports = db.list_reports(meeting_id=meeting["id"])
    structured = (intel or {}).get("structured_json") or {}
    ins_type = (structured.get("insurance_requirements") or {}).get("insurance_type")
    intent = (structured.get("buying_intent") or {}).get("level")
    meeting_num = int(meeting.get("meeting_number") or 1)
    latest_rep = reports[0] if reports else None

    audio_path = StorageService().resolve_local_audio(meeting.get("audio_storage_path"))

    return {
        **meeting,
        "customer_name": (customer or {}).get("name"),
        "meeting_number": meeting_num,
        "meeting_number_display": format_meeting_number(meeting_num),
        "has_audio": bool(meeting.get("audio_storage_path") or meeting.get("audio_filename")),
        "audio_downloadable": audio_path is not None,
        "insurance_type": ins_type,
        "buying_intent": intent,
        "approval_status": (intel or {}).get("approval_status"),
        "has_report": latest_rep is not None,
        "report_status": (latest_rep or {}).get("status"),
        "latest_report_id": (latest_rep or {}).get("id"),
        "latest_report_filename": (latest_rep or {}).get("filename"),
    }
