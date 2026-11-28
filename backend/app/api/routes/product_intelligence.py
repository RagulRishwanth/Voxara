"""Product Intelligence REST API endpoints (strictly authenticated, zero-RAG relational source of truth)."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status

from app.api.deps import get_required_agent
from app.database.product_db import get_product_db
from app.database.supabase import get_db_repository
from app.schemas.auth import AgentUser
from app.schemas.product_intelligence import (
    CompleteProductRecord,
    InsurerResponse,
    MeetingProductAnalysisResponse,
    ProductApproveRequest,
    ProductCreateRequest,
    ProductDashboardStats,
    ProductDocumentResponse,
    ProductMatchRequest,
    ProductMatchResponse,
    ProductSummaryResponse,
    ProductVersionEditRequest,
    ProductVersionResponse,
    QuotationCheckRequest,
    QuotationCheckResponse,
    RecordVerificationRequest,
)
from app.services.product_document_service import DocumentIngestionError, ProductDocumentService
from app.services.product_extraction_service import ProductExtractionError, ProductExtractionService
from app.services.product_intelligence_service import ProductIntelligenceError, ProductIntelligenceService
from app.services.product_matching_service import ProductMatchingService

router = APIRouter(tags=["Product Intelligence"])


@router.get("/api/product-intelligence/dashboard-stats", response_model=ProductDashboardStats)
def get_product_dashboard_stats(agent: AgentUser = Depends(get_required_agent)):
    return ProductIntelligenceService().get_dashboard_stats()


@router.get("/api/product-intelligence/insurers", response_model=List[InsurerResponse])
def list_insurers(agent: AgentUser = Depends(get_required_agent)):
    return get_product_db().list_insurers()


@router.get("/api/product-intelligence/products", response_model=List[ProductSummaryResponse])
def list_products(
    insurer_id: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    product_status: Optional[str] = Query(default=None, alias="status"),
    approval_status: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    agent: AgentUser = Depends(get_required_agent),
):
    return get_product_db().list_products(
        insurer_id=insurer_id,
        category=category,
        status=product_status,
        approval_status=approval_status,
        search=search,
    )


@router.post(
    "/api/product-intelligence/products",
    response_model=ProductSummaryResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_product(payload: ProductCreateRequest, agent: AgentUser = Depends(get_required_agent)):
    db = get_product_db()
    if not db.get_insurer(payload.insurer_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Insurer not found.")
    existing = db.get_product_by_name(payload.insurer_id, payload.product_name)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Product '{payload.product_name}' already exists for this insurer.",
        )
    return db.create_product(
        insurer_id=payload.insurer_id,
        product_name=payload.product_name,
        category=payload.category,
        product_type=payload.product_type,
        status=payload.status,
        uin=payload.uin,
        variant=payload.variant,
        version=payload.version,
        effective_from=payload.effective_from,
        short_description=payload.short_description,
        aliases=payload.aliases,
    )


@router.get("/api/product-intelligence/products/{product_id}", response_model=CompleteProductRecord)
def get_product_detail(
    product_id: str,
    version_id: Optional[str] = Query(default=None),
    agent: AgentUser = Depends(get_required_agent),
):
    try:
        return ProductIntelligenceService().get_complete_record(
            product_id=product_id, version_id=version_id, require_approved=False
        )
    except ProductIntelligenceError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post(
    "/api/product-intelligence/products/{product_id}/versions",
    response_model=ProductVersionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_product_version(
    product_id: str,
    version: str = Form(...),
    uin: Optional[str] = Form(default=None),
    variant: Optional[str] = Form(default=None),
    effective_from: Optional[str] = Form(default=None),
    agent: AgentUser = Depends(get_required_agent),
):
    db = get_product_db()
    if not db.get_product_summary(product_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")
    return db.create_product_version(
        product_id=product_id,
        uin=uin,
        variant=variant,
        version=version,
        effective_from=effective_from,
        set_as_current=False,
    )


@router.put("/api/product-intelligence/versions/{version_id}", response_model=CompleteProductRecord)
def edit_product_version(
    version_id: str,
    payload: ProductVersionEditRequest,
    agent: AgentUser = Depends(get_required_agent),
):
    try:
        return ProductIntelligenceService().edit_version(
            version_id=version_id,
            payload=payload,
            reviewer=f"{agent.full_name} ({agent.email})",
        )
    except ProductIntelligenceError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/api/product-intelligence/records/verify")
def verify_individual_record(
    payload: RecordVerificationRequest,
    agent: AgentUser = Depends(get_required_agent),
):
    """Approve, edit, or reject an individual extracted fact record (benefit, variant, family combo, etc.)."""
    try:
        return ProductIntelligenceService().verify_single_record(
            payload=payload,
            reviewer=f"{agent.full_name} ({agent.email})",
        )
    except ProductIntelligenceError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/api/product-intelligence/quotation-check", response_model=QuotationCheckResponse)
def check_quotation_and_eligibility(
    payload: QuotationCheckRequest,
    agent: AgentUser = Depends(get_required_agent),
):
    """Evaluate structured product eligibility, family composition, variants & quotation requirements."""
    return ProductIntelligenceService().check_quotation_and_eligibility(payload)


@router.post(
    "/api/product-intelligence/documents/ingest",
    response_model=ProductDocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def ingest_product_document(
    product_version_id: str = Form(...),
    document_type: str = Form(default="brochure"),
    document_name: Optional[str] = Form(default=None),
    source_url: Optional[str] = Form(default=None),
    file: Optional[UploadFile] = File(default=None),
    agent: AgentUser = Depends(get_required_agent),
):
    service = ProductDocumentService()
    try:
        if file is not None:
            pdf_bytes = await file.read()
            return service.ingest_uploaded_pdf(
                product_version_id=product_version_id,
                pdf_bytes=pdf_bytes,
                filename=document_name or file.filename or "official_document.pdf",
                document_type=document_type,
                source_url=source_url,
            )
        if source_url and source_url.strip():
            return service.ingest_from_url(
                product_version_id=product_version_id,
                source_url=source_url.strip(),
                document_type=document_type,
                document_name=document_name,
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide either an official insurer PDF URL (source_url) or upload a PDF file.",
        )
    except DocumentIngestionError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/api/product-intelligence/documents", response_model=List[ProductDocumentResponse])
def list_product_documents(
    product_id: Optional[str] = Query(default=None),
    product_version_id: Optional[str] = Query(default=None),
    agent: AgentUser = Depends(get_required_agent),
):
    return get_product_db().list_documents(product_id=product_id, product_version_id=product_version_id)


@router.get("/api/product-intelligence/documents/{document_id}/download")
def download_product_document(
    document_id: str,
    inline: bool = Query(default=True),
    agent: AgentUser = Depends(get_required_agent),
):
    try:
        pdf_bytes, doc = ProductDocumentService().load_document_bytes(document_id)
    except DocumentIngestionError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    disposition = "inline" if inline else "attachment"
    filename = ProductDocumentService.sanitize_filename(doc["document_name"])
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'{disposition}; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )


@router.post("/api/product-intelligence/documents/{document_id}/extract")
def extract_product_document(document_id: str, agent: AgentUser = Depends(get_required_agent)):
    try:
        return ProductExtractionService().extract_document(document_id, user_id=agent.id)
    except ProductExtractionError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


@router.post("/api/product-intelligence/products/{product_id}/approve", response_model=CompleteProductRecord)
def approve_or_reject_product(
    product_id: str,
    payload: ProductApproveRequest,
    agent: AgentUser = Depends(get_required_agent),
):
    try:
        return ProductIntelligenceService().review_and_approve(
            product_id=product_id,
            payload=payload,
            reviewer=f"{agent.full_name} ({agent.email})",
        )
    except ProductIntelligenceError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get(
    "/api/product-intelligence/products/{product_id}/complete-record",
    response_model=CompleteProductRecord,
)
def get_complete_product_record(
    product_id: str,
    version_id: Optional[str] = Query(default=None),
    require_approved: bool = Query(default=True),
    agent: AgentUser = Depends(get_required_agent),
):
    try:
        return ProductIntelligenceService().get_complete_record(
            product_id=product_id,
            version_id=version_id,
            require_approved=require_approved,
        )
    except ProductIntelligenceError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/api/product-intelligence/products/match", response_model=ProductMatchResponse)
def match_products_in_transcript(
    payload: ProductMatchRequest,
    agent: AgentUser = Depends(get_required_agent),
):
    return ProductMatchingService().match_transcript(
        transcript=payload.transcript,
        include_unapproved=payload.include_unapproved,
    )


@router.get("/api/meetings/{meeting_id}/product-analysis", response_model=MeetingProductAnalysisResponse)
def get_meeting_product_analysis(
    meeting_id: str,
    agent: AgentUser = Depends(get_required_agent),
):
    core_db = get_db_repository()
    if not core_db.get_meeting(meeting_id, agent_id=agent.id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Meeting not found.")

    pdb = get_product_db()
    mentions = pdb.get_meeting_product_analysis(meeting_id)
    if not mentions:
        return MeetingProductAnalysisResponse(
            meeting_id=meeting_id,
            has_products_identified=False,
            message="No specific insurance product was identified in this meeting.",
            mentions=[],
            official_product_records=[],
        )

    official_records = []
    seen_pids = set()
    for m in mentions:
        pid = m["product_id"]
        if pid in seen_pids:
            continue
        seen_pids.add(pid)
        rec = pdb.assemble_complete_product_record(
            pid,
            version_id=m.get("product_version_id"),
            require_approved=False,
        )
        if rec:
            official_records.append(rec)

    return MeetingProductAnalysisResponse(
        meeting_id=meeting_id,
        has_products_identified=True,
        mentions=mentions,
        official_product_records=official_records,
    )
