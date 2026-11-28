"""Transcript retrieval and agent-correction endpoints (strictly agent-scoped)."""

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status

from app.api.deps import get_required_agent
from app.database.supabase import get_db_repository
from app.schemas.auth import AgentUser
from app.schemas.meeting import TranscriptResponse, TranscriptUpdateRequest
from app.services.pipeline_service import PipelineService

router = APIRouter(prefix="/api/meetings", tags=["Transcription"])


@router.get("/{meeting_id}/transcript", response_model=TranscriptResponse)
def get_meeting_transcript(meeting_id: str, agent: AgentUser = Depends(get_required_agent)):
    db = get_db_repository()
    if not db.get_meeting(meeting_id, agent_id=agent.id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Meeting not found.")

    transcript = db.get_transcript(meeting_id)
    if not transcript:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transcript not available yet for this meeting.",
        )
    return transcript


@router.put("/{meeting_id}/transcript", response_model=TranscriptResponse)
def update_meeting_transcript(
    meeting_id: str,
    payload: TranscriptUpdateRequest,
    background_tasks: BackgroundTasks,
    agent: AgentUser = Depends(get_required_agent),
):
    db = get_db_repository()
    if not db.get_meeting(meeting_id, agent_id=agent.id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Meeting not found.")

    updated = db.update_edited_transcript(meeting_id, payload.edited_transcript.strip())
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Original transcript does not exist yet.",
        )

    if payload.reanalyze:
        db.update_meeting(meeting_id, {"processing_status": "analyzing", "failed_stage": None, "error_message": None})
        pipeline = PipelineService()
        background_tasks.add_task(
            pipeline.run_meeting_pipeline,
            meeting_id=meeting_id,
            use_edited_transcript=True,
            auto_generate_report=False,
            force_retranscribe=False,
        )

    return updated
