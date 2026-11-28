"""PDF Report generation, filtering, download, and deletion endpoints (strictly agent-scoped)."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from app.api.deps import enrich_meeting, get_required_agent
from app.database.supabase import get_db_repository
from app.schemas.auth import AgentUser
from app.schemas.meeting import DualReportResponse, GenerateReportRequest, ReportResponse
from app.services.pdf_service import PDFGenerationError, PDFService
from app.services.storage_service import StorageError, StorageService
from app.utils.validation import build_report_filename, format_meeting_number

router = APIRouter(prefix="/api", tags=["Reports"])


def _enrich_report(db, report: dict) -> dict:
    customer = db.get_customer(report["customer_id"]) or {}
    meeting = db.get_meeting(report["meeting_id"])
    enriched_m = enrich_meeting(db, meeting) if meeting else {}
    mnum = int(report.get("meeting_number") or enriched_m.get("meeting_number") or 1)
    rtype = report.get("report_type") or "agent"
    filename = report.get("filename") or build_report_filename(customer.get("name"), mnum, report_type=rtype)
    return {
        **report,
        "customer_name": customer.get("name"),
        "meeting_number": mnum,
        "meeting_number_display": format_meeting_number(mnum),
        "meeting_title": enriched_m.get("title"),
        "meeting_date": enriched_m.get("meeting_date"),
        "insurance_type": enriched_m.get("insurance_type"),
        "buying_intent": enriched_m.get("buying_intent"),
        "approval_status": report.get("approval_status") or enriched_m.get("approval_status") or "pending_advisor_review",
        "privacy_mode": report.get("privacy_mode") or ("shareable" if rtype == "customer" else "internal"),
        "report_type": rtype,
        "filename": filename,
    }


@router.post("/meetings/{meeting_id}/generate-report", response_model=ReportResponse, status_code=status.HTTP_201_CREATED)
def generate_meeting_report(
    meeting_id: str,
    payload: Optional[GenerateReportRequest] = None,
    agent: AgentUser = Depends(get_required_agent),
):
    db = get_db_repository()
    meeting = db.get_meeting(meeting_id, agent_id=agent.id)
    if not meeting:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Meeting not found.")

    req = payload or GenerateReportRequest()
    intel = db.get_intelligence(meeting_id)
    if not intel:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot generate PDF report before meeting intelligence is extracted.",
        )

    if req.require_approval and not intel.get("agent_approved"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please review and approve the extracted insights before generating the final report.",
        )

    agent_details = {
        "agent_name": req.agent_name or agent.full_name,
        "agency_name": req.agency_name or agent.agency_name,
        "agent_phone": req.agent_phone or agent.phone,
        "agent_email": req.agent_email or agent.email,
    }

    try:
        report = PDFService().generate_and_store_report(
            meeting_id=meeting_id,
            agent_details=agent_details,
            privacy_mode=req.privacy_mode,
            report_type=req.report_type,
        )
    except PDFGenerationError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc

    return _enrich_report(db, report)


@router.post("/meetings/{meeting_id}/generate-dual-reports", response_model=DualReportResponse, status_code=status.HTTP_201_CREATED)
def generate_dual_meeting_reports(
    meeting_id: str,
    payload: Optional[GenerateReportRequest] = None,
    agent: AgentUser = Depends(get_required_agent),
):
    """Generate BOTH Agent Report and Customer Report from existing stored meeting intelligence (zero LLM calls)."""
    db = get_db_repository()
    meeting = db.get_meeting(meeting_id, agent_id=agent.id)
    if not meeting:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Meeting not found.")

    req = payload or GenerateReportRequest()
    intel = db.get_intelligence(meeting_id)
    if not intel:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot generate PDF reports before meeting intelligence is extracted.",
        )

    if req.require_approval and not intel.get("agent_approved"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please review and approve the extracted insights before generating the final reports.",
        )

    agent_details = {
        "agent_name": req.agent_name or agent.full_name,
        "agency_name": req.agency_name or agent.agency_name,
        "agent_phone": req.agent_phone or agent.phone,
        "agent_email": req.agent_email or agent.email,
    }

    dual = PDFService().generate_both_reports(
        meeting_id=meeting_id,
        agent_details=agent_details,
        agent_privacy_mode=req.privacy_mode,
        customer_privacy_mode="shareable",
    )
    return DualReportResponse(
        agent_report=ReportResponse(**_enrich_report(db, dual["agent_report"])) if dual["agent_report"] else None,
        customer_report=ReportResponse(**_enrich_report(db, dual["customer_report"])) if dual["customer_report"] else None,
        errors=dual["errors"],
    )


@router.get("/reports", response_model=List[ReportResponse])
def list_reports(
    customer_id: Optional[str] = Query(default=None),
    meeting_id: Optional[str] = Query(default=None),
    meeting_number: Optional[int] = Query(default=None, ge=1),
    buying_intent: Optional[str] = Query(default=None),
    approval_status: Optional[str] = Query(default=None),
    report_type: Optional[str] = Query(default=None),
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    agent: AgentUser = Depends(get_required_agent),
):
    db = get_db_repository()
    rows = db.list_reports(customer_id=customer_id, meeting_id=meeting_id, agent_id=agent.id)
    enriched = [_enrich_report(db, r) for r in rows]

    if meeting_number is not None:
        enriched = [r for r in enriched if r["meeting_number"] == meeting_number]
    if buying_intent and buying_intent.strip():
        bi = buying_intent.strip().lower()
        enriched = [r for r in enriched if (r.get("buying_intent") or "").lower() == bi]
    if approval_status and approval_status.strip():
        ap = approval_status.strip().lower()
        enriched = [r for r in enriched if (r.get("approval_status") or "").lower() == ap]
    if report_type and report_type.strip():
        rt = report_type.strip().lower()
        enriched = [r for r in enriched if (r.get("report_type") or "agent").lower() == rt]
    if date_from and date_from.strip():
        enriched = [r for r in enriched if (r.get("meeting_date") or r["generated_at"])[:10] >= date_from.strip()[:10]]
    if date_to and date_to.strip():
        enriched = [r for r in enriched if (r.get("meeting_date") or r["generated_at"])[:10] <= date_to.strip()[:10]]

    return enriched


@router.get("/reports/{report_id}/download")
def download_report(
    report_id: str,
    inline: bool = Query(default=False),
    agent: AgentUser = Depends(get_required_agent),
):
    db = get_db_repository()
    report = db.get_report(report_id, agent_id=agent.id)
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")

    enriched = _enrich_report(db, report)
    try:
        pdf_bytes = StorageService().load_report_pdf(report["storage_path"])
    except StorageError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    disposition = "inline" if inline else "attachment"
    filename = enriched["filename"]
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'{disposition}; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )


@router.delete("/reports/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_report(report_id: str, agent: AgentUser = Depends(get_required_agent)):
    db = get_db_repository()
    report = db.get_report(report_id, agent_id=agent.id)
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")

    StorageService().delete_report_pdf(report["storage_path"])
    db.delete_report(report_id)
    return None
