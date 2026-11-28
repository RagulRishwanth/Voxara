"""Customer CRUD and profile detail endpoints (strictly scoped to the signed-in agent)."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import enrich_meeting, get_required_agent
from app.database.supabase import get_db_repository
from app.schemas.auth import AgentUser
from app.schemas.customer import CustomerCreate, CustomerResponse, CustomerUpdate

router = APIRouter(prefix="/api/customers", tags=["Customers"])


def _enrich_customer(db, customer: dict, agent_id: str) -> dict:
    meetings = db.list_meetings(customer_id=customer["id"], limit=200, agent_id=agent_id)
    reports = db.list_reports(customer_id=customer["id"], agent_id=agent_id)
    latest_intent = None
    for m in meetings:
        intel = db.get_intelligence(m["id"])
        if intel and intel.get("structured_json"):
            lvl = (intel["structured_json"].get("buying_intent") or {}).get("level")
            if lvl:
                latest_intent = lvl
                break
    meeting_dates = sorted([m["meeting_date"] for m in meetings if m.get("meeting_date")])
    return {
        **customer,
        "last_meeting_number": int(customer.get("last_meeting_number") or 0),
        "meetings_count": len(meetings),
        "reports_count": len(reports),
        "first_meeting_date": meeting_dates[0] if meeting_dates else None,
        "last_meeting_date": meeting_dates[-1] if meeting_dates else None,
        "latest_intent": latest_intent,
    }


@router.post("", response_model=CustomerResponse, status_code=status.HTTP_201_CREATED)
def create_customer(payload: CustomerCreate, agent: AgentUser = Depends(get_required_agent)):
    db = get_db_repository()
    created = db.create_customer(payload.model_dump(), agent_id=agent.id)
    return _enrich_customer(db, created, agent.id)


@router.get("", response_model=List[CustomerResponse])
def list_customers(
    search: Optional[str] = Query(default=None, description="Search by name, phone, email, or location"),
    agent: AgentUser = Depends(get_required_agent),
):
    db = get_db_repository()
    rows = db.list_customers(search=search, agent_id=agent.id)
    return [_enrich_customer(db, r, agent.id) for r in rows]


@router.get("/{customer_id}")
def get_customer_profile(customer_id: str, agent: AgentUser = Depends(get_required_agent)):
    db = get_db_repository()
    customer = db.get_customer(customer_id, agent_id=agent.id)
    if not customer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")

    meetings = [
        enrich_meeting(db, m)
        for m in db.list_meetings(customer_id=customer_id, limit=100, agent_id=agent.id)
    ]
    reports = db.list_reports(customer_id=customer_id, agent_id=agent.id)
    followups = db.list_followups(customer_id=customer_id, agent_id=agent.id)

    from app.utils.validation import format_meeting_number

    enriched_reports = []
    meeting_map = {m["id"]: m for m in meetings}
    for r in reports:
        m = meeting_map.get(r["meeting_id"]) or {}
        mnum = int(r.get("meeting_number") or m.get("meeting_number") or 1)
        enriched_reports.append(
            {
                **r,
                "customer_name": customer["name"],
                "meeting_number": mnum,
                "meeting_number_display": format_meeting_number(mnum),
                "meeting_title": m.get("title"),
                "meeting_date": m.get("meeting_date"),
                "insurance_type": m.get("insurance_type"),
                "buying_intent": m.get("buying_intent"),
                "approval_status": r.get("approval_status") or m.get("approval_status") or "pending_advisor_review",
                "privacy_mode": r.get("privacy_mode") or "internal",
                "report_type": r.get("report_type") or "agent",
            }
        )

    return {
        **_enrich_customer(db, customer, agent.id),
        "meetings": meetings,
        "reports": enriched_reports,
        "followups": followups,
    }


@router.put("/{customer_id}", response_model=CustomerResponse)
def update_customer(
    customer_id: str,
    payload: CustomerUpdate,
    agent: AgentUser = Depends(get_required_agent),
):
    db = get_db_repository()
    updates = payload.model_dump(exclude_unset=True)
    updated = db.update_customer(customer_id, updates, agent_id=agent.id)
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")
    return _enrich_customer(db, updated, agent.id)


@router.delete("/{customer_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_customer(customer_id: str, agent: AgentUser = Depends(get_required_agent)):
    db = get_db_repository()
    deleted = db.delete_customer(customer_id, agent_id=agent.id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")
    return None
