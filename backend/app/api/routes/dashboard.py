"""Dashboard & Follow-up summary endpoints (scoped strictly to the signed-in agent)."""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import enrich_meeting, get_required_agent
from app.config.settings import get_settings
from app.database.supabase import get_database_mode, get_db_repository
from app.schemas.auth import AgentUser
from app.schemas.meeting import (
    DashboardSummaryResponse,
    FollowUpResponse,
    FollowUpUpdate,
    WeeklyActivityPoint,
)
from app.services.api_key_service import ApiKeyService

router = APIRouter(prefix="/api", tags=["Dashboard & Follow-ups"])


@router.get("/dashboard", response_model=DashboardSummaryResponse)
def get_dashboard_summary(agent: AgentUser = Depends(get_required_agent)):
    settings = get_settings()
    db = get_db_repository()

    customers = db.list_customers(agent_id=agent.id)
    meetings = db.list_meetings(limit=500, agent_id=agent.id)
    pending_followups = db.list_followups(status="pending", agent_id=agent.id)
    all_intel = db.list_all_intelligence(agent_id=agent.id)

    customer_map = {c["id"]: c for c in customers}
    meeting_map = {m["id"]: m for m in meetings}

    high_intent_count = 0
    for row in all_intel:
        structured = row.get("structured_json") or {}
        if ((structured.get("buying_intent") or {}).get("level") or "").lower() == "high":
            high_intent_count += 1

    completed_count = sum(1 for m in meetings if m.get("processing_status") == "completed")
    recent_meetings = [enrich_meeting(db, m) for m in meetings[:30]]

    # Enrich pending follow-ups with customer name & meeting number
    enriched_followups = []
    for f in pending_followups[:10]:
        cust = customer_map.get(f["customer_id"]) or {}
        mtg = meeting_map.get(f["meeting_id"]) or {}
        enriched_followups.append(
            FollowUpResponse(
                **f,
                customer_name=cust.get("name"),
                meeting_number=int(mtg.get("meeting_number") or 1) if mtg else None,
                meeting_title=mtg.get("title"),
            )
        )

    # Real 7-day weekly meeting activity derived from actual meeting dates
    today = datetime.now(timezone.utc).date()
    day_counts: dict[str, int] = {}
    for offset in range(6, -1, -1):
        d = today - timedelta(days=offset)
        day_counts[d.isoformat()] = 0

    for m in meetings:
        raw_dt = m.get("meeting_date") or m.get("created_at")
        if not raw_dt:
            continue
        try:
            d_str = datetime.fromisoformat(str(raw_dt).replace("Z", "+00:00")).date().isoformat()
            if d_str in day_counts:
                day_counts[d_str] += 1
        except Exception:
            pass

    weekly_activity = [
        WeeklyActivityPoint(
            date=d_iso,
            label=datetime.fromisoformat(d_iso).strftime("%a"),
            count=cnt,
        )
        for d_iso, cnt in day_counts.items()
    ]

    user_keys = ApiKeyService().get_user_keys_status(agent.id)

    return DashboardSummaryResponse(
        total_customers=len(customers),
        total_meetings=len(meetings),
        pending_followups=len(pending_followups),
        high_intent_leads=high_intent_count,
        completed_meetings=completed_count,
        recent_meetings=recent_meetings,
        pending_followup_items=enriched_followups,
        weekly_activity=weekly_activity,
        database_mode=get_database_mode(),
        ai_status={
            "sarvam_configured": user_keys.sarvam.configured or (user_keys.custom_voice.configured and user_keys.custom_voice.is_active),
            "gemini_configured": user_keys.gemini.configured or (user_keys.custom_llm.configured and user_keys.custom_llm.is_active),
            "supabase_configured": settings.supabase_configured,
        },
    )


@router.put("/followups/{followup_id}", response_model=FollowUpResponse)
def update_followup(
    followup_id: str,
    payload: FollowUpUpdate,
    agent: AgentUser = Depends(get_required_agent),
):
    db = get_db_repository()
    existing = db.get_followup(followup_id, agent_id=agent.id)
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Follow-up not found.")
    updated = db.update_followup(followup_id, payload.model_dump(exclude_none=True))
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Follow-up not found.")
    return updated
