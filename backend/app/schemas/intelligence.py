"""Structured Gemini Intelligence Pydantic schemas with evidence-based classifications and approval states."""

from typing import List, Literal, Optional
from pydantic import BaseModel, Field, field_validator

from app.schemas.product_intelligence import MeetingProductMentionAnalysis


BuyingIntentLevel = Literal["low", "medium", "high"]
PriorityLevel = Literal["low", "medium", "high"]
EvidenceClassification = Literal["explicitly_stated", "contextually_inferred", "requires_confirmation"]
ApprovalStatus = Literal[
    "ai_generated",
    "pending_advisor_review",
    "advisor_reviewed",
    "approved",
    "finalised",
]


class InsightEvidence(BaseModel):
    """Links an extracted insight back to explicit transcript evidence."""

    field: str = Field(..., description="Dot-path of the extracted field, e.g. insurance_requirements.annual_budget_inr")
    classification: EvidenceClassification = "explicitly_stated"
    quote: Optional[str] = Field(default=None, description="Short verbatim excerpt from the transcript")
    needs_agent_confirmation: bool = False

    @field_validator("classification", mode="before")
    @classmethod
    def normalize_classification(cls, v):
        if isinstance(v, str):
            low = v.strip().lower().replace(" ", "_")
            if low in ("explicitly_stated", "explicit", "high"):
                return "explicitly_stated"
            if low in ("contextually_inferred", "inferred", "medium"):
                return "contextually_inferred"
            if low in ("requires_confirmation", "low", "uncertain"):
                return "requires_confirmation"
        return "explicitly_stated"


class CustomerProfileIntel(BaseModel):
    name: Optional[str] = None
    age: Optional[int] = Field(default=None, ge=0, le=120)
    family_size: Optional[int] = Field(default=None, ge=1, le=50)
    location: Optional[str] = None


class InsuranceRequirementsIntel(BaseModel):
    insurance_type: Optional[str] = None
    coverage_requirement: Optional[str] = None
    annual_budget_inr: Optional[float] = Field(default=None, ge=0)
    preferred_policy_features: List[str] = Field(default_factory=list)
    waiting_period_preference: Optional[str] = None

    @field_validator("annual_budget_inr", mode="before")
    @classmethod
    def coerce_budget_number(cls, v):
        if v is None or v == "":
            return None
        if isinstance(v, (int, float)):
            return float(v)
        if isinstance(v, str):
            cleaned = v.replace(",", "").replace("₹", "").replace("INR", "").replace("Rs.", "").replace("Rs", "").strip()
            try:
                return float(cleaned)
            except ValueError:
                return None
        return None


class BuyingIntentIntel(BaseModel):
    level: BuyingIntentLevel = "low"
    reason: Optional[str] = None

    @field_validator("level", mode="before")
    @classmethod
    def normalize_level(cls, v):
        if isinstance(v, str):
            low = v.strip().lower()
            if low in ("low", "medium", "high"):
                return low
        return "low"


class RecommendedNextActionIntel(BaseModel):
    action: Optional[str] = None
    reason: Optional[str] = None
    priority: PriorityLevel = "medium"
    suggested_follow_up_timeline: Optional[str] = None

    @field_validator("priority", mode="before")
    @classmethod
    def normalize_priority(cls, v):
        if isinstance(v, str):
            low = v.strip().lower()
            if low in ("low", "medium", "high"):
                return low
        return "medium"


class WhatsAppFollowUpIntel(BaseModel):
    message: Optional[str] = None


class CustomerIntelligenceSchema(BaseModel):
    """Validated Gemini structured intelligence output."""

    customer_profile: CustomerProfileIntel = Field(default_factory=CustomerProfileIntel)
    insurance_requirements: InsuranceRequirementsIntel = Field(default_factory=InsuranceRequirementsIntel)
    customer_preferences: List[str] = Field(default_factory=list)
    customer_concerns: List[str] = Field(default_factory=list)
    objections: List[str] = Field(default_factory=list)
    buying_intent: BuyingIntentIntel = Field(default_factory=BuyingIntentIntel)
    missing_information: List[str] = Field(default_factory=list)
    meeting_summary: Optional[str] = None
    recommended_next_action: RecommendedNextActionIntel = Field(default_factory=RecommendedNextActionIntel)
    whatsapp_follow_up: WhatsAppFollowUpIntel = Field(default_factory=WhatsAppFollowUpIntel)

    # Extended evidence & verification metadata
    key_discussion_points: List[str] = Field(default_factory=list)
    unresolved_questions: List[str] = Field(default_factory=list)
    evidence: List[InsightEvidence] = Field(default_factory=list)
    requires_agent_confirmation: List[str] = Field(default_factory=list)

    # Structured meeting-specific product discussion & reaction analysis (populated only when approved products match)
    product_analysis: List[MeetingProductMentionAnalysis] = Field(default_factory=list)


class IntelligenceRecordResponse(BaseModel):
    id: str
    meeting_id: str
    structured_json: CustomerIntelligenceSchema
    agent_approved: bool = False
    approval_status: ApprovalStatus = "pending_advisor_review"
    approved_at: Optional[str] = None
    model_used: Optional[str] = None
    created_at: str
    updated_at: str


class IntelligenceUpdateRequest(BaseModel):
    structured_json: CustomerIntelligenceSchema
    agent_approved: Optional[bool] = None
    approval_status: Optional[ApprovalStatus] = None
