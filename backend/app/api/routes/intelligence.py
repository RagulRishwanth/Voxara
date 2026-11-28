"""Meeting Intelligence retrieval and agent review/edit endpoints (strictly agent-scoped)."""

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_required_agent
from app.database.supabase import get_db_repository
from app.schemas.auth import AgentUser
from app.schemas.intelligence import IntelligenceRecordResponse, IntelligenceUpdateRequest

router = APIRouter(prefix="/api/meetings", tags=["Intelligence"])


@router.get("/{meeting_id}/intelligence", response_model=IntelligenceRecordResponse)
def get_meeting_intelligence(meeting_id: str, agent: AgentUser = Depends(get_required_agent)):
    db = get_db_repository()
    if not db.get_meeting(meeting_id, agent_id=agent.id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Meeting not found.")

    intel = db.get_intelligence(meeting_id)
    if not intel:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="AI intelligence has not been generated for this meeting yet.",
        )
    return intel


@router.put("/{meeting_id}/intelligence", response_model=IntelligenceRecordResponse)
def update_meeting_intelligence(
    meeting_id: str,
    payload: IntelligenceUpdateRequest,
    agent: AgentUser = Depends(get_required_agent),
):
    db = get_db_repository()
    meeting = db.get_meeting(meeting_id, agent_id=agent.id)
    if not meeting:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Meeting not found.")

    existing = db.get_intelligence(meeting_id)

    # Determine explicit approval status (never silently mark as approved unless requested)
    if payload.approval_status is not None:
        eff_status = payload.approval_status
        eff_approved = eff_status in ("approved", "finalised")
    elif payload.agent_approved is True:
        eff_status = "approved"
        eff_approved = True
    elif payload.agent_approved is False:
        eff_status = "advisor_reviewed"
        eff_approved = False
    else:
        prev = (existing or {}).get("approval_status") or "pending_advisor_review"
        eff_status = prev if prev in ("approved", "finalised") else "advisor_reviewed"
        eff_approved = eff_status in ("approved", "finalised")

    structured_dict = payload.structured_json.model_dump(mode="json")

    saved = db.upsert_intelligence(
        meeting_id=meeting_id,
        structured_json=structured_dict,
        model_used=(existing or {}).get("model_used"),
        agent_approved=eff_approved,
        approval_status=eff_status,
    )

    wa_msg = (structured_dict.get("whatsapp_follow_up") or {}).get("message")
    if wa_msg:
        db.upsert_meeting_followup(
            meeting_id=meeting_id,
            customer_id=meeting["customer_id"],
            message=wa_msg,
        )

    return saved
