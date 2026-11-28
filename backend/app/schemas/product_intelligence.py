"""Pydantic schemas for Comprehensive Structured Insurance Product Knowledge Database (Zero-RAG)."""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field, field_validator


ProductStatus = Literal["active", "withdrawn", "discontinued", "pending_review"]
VersionApprovalStatus = Literal["pending_review", "approved", "rejected", "superseded"]
DocumentType = Literal[
    "brochure",
    "prospectus",
    "policy_wording",
    "cis",
    "premium_table",
    "benefit_illustration",
    "other",
]
VerificationStatus = Literal["pending_review", "verified", "edited", "rejected"]
AliasType = Literal["exact", "alias", "short_name", "variant", "uin", "tamil_transliteration"]
IdentificationStatus = Literal["exact", "alias", "ambiguous", "unverified"]
FamilyEligibilityStatus = Literal["eligible", "not_eligible", "not_specified", "requires_insurer_confirmation"]
PremiumRateType = Literal["actual_rate", "illustrative_premium", "discount_rule", "calculation_rule", "not_available"]
PremiumStatus = Literal["actual_rates_available", "illustrative_only", "quotation_required"]
SuitabilityBasisType = Literal["brochure_supported", "ai_recommendation"]

ProductInterestLevel = Literal[
    "Positive Interest",
    "Conditional Interest",
    "Negative Reaction",
    "Neutral",
    "Undecided",
    "Not Enough Evidence",
]

FeatureReactionType = Literal[
    "Positive",
    "Negative",
    "Neutral",
    "Question / Clarification",
    "Not Discussed",
]

SpeakerAttribution = Literal["customer", "agent", "unknown"]


# ---------------- Insurers & Dashboard Stats ----------------
class InsurerResponse(BaseModel):
    id: str
    name: str
    official_website: str
    allowed_domains: List[str] = Field(default_factory=list)
    status: str = "active"
    products_count: int = 0
    created_at: str
    updated_at: str


class ProductDashboardStats(BaseModel):
    total_products: int = 0
    total_variants: int = 0
    total_benefits: int = 0
    pending_verification: int = 0
    verified_products: int = 0
    total_documents: int = 0
    pricing_records_available: int = 0
    products_requiring_quotation: int = 0


# ---------------- Cashless & Reimbursement Info ----------------
class CashlessReimbursementInfo(BaseModel):
    cashless_hospitalisation_available: Optional[bool] = None
    network_hospital_requirement: Optional[str] = None
    reimbursement_available: Optional[bool] = None
    claim_notification_requirements: Optional[str] = None
    pre_authorisation_requirements: Optional[str] = None
    cashless_only_benefits: List[str] = Field(default_factory=list)
    cashless_and_reimbursement_benefits: List[str] = Field(default_factory=list)
    stated_claim_processing_commitment: Optional[str] = None
    exceptions_and_conditions: Optional[str] = None
    source_page: Optional[int] = None
    supporting_text: Optional[str] = None


# ---------------- Source-Traceable Fact Items ----------------
class ProductVariantItem(BaseModel):
    id: Optional[str] = None
    product_version_id: Optional[str] = None
    variant_name: str
    sum_insured_options: Optional[str] = None
    included_benefits: Optional[str] = None
    differences_from_others: Optional[str] = None
    waiting_periods_summary: Optional[str] = None
    co_payment: Optional[str] = None
    deductible: Optional[str] = None
    room_category: Optional[str] = None
    optional_benefits: Optional[str] = None
    restrictions: Optional[str] = None
    source_document_id: Optional[str] = None
    source_document_name: Optional[str] = None
    source_page: Optional[int] = None
    supporting_text: Optional[str] = None
    extracted_at: Optional[str] = None
    verification_status: VerificationStatus = "pending_review"


class ProductFamilyCombinationItem(BaseModel):
    id: Optional[str] = None
    product_version_id: Optional[str] = None
    combination_code: str
    combination_label: str
    adults_count: int = 1
    children_count: int = 0
    eligibility_status: FamilyEligibilityStatus = "not_specified"
    applicable_variants: Optional[str] = None
    conditions: Optional[str] = None
    source_document_id: Optional[str] = None
    source_document_name: Optional[str] = None
    source_page: Optional[int] = None
    supporting_text: Optional[str] = None
    extracted_at: Optional[str] = None
    verification_status: VerificationStatus = "pending_review"

    @field_validator("eligibility_status", mode="before")
    @classmethod
    def normalize_elig(cls, v):
        if isinstance(v, str):
            low = v.strip().lower().replace(" ", "_")
            if low in ("eligible", "not_eligible", "not_specified", "requires_insurer_confirmation"):
                return low
            if "not_specified" in low:
                return "not_specified"
            if "not_elig" in low or "inelig" in low:
                return "not_eligible"
            if "confirm" in low:
                return "requires_insurer_confirmation"
            if "elig" in low or "yes" == low:
                return "eligible"
        return "not_specified"


class ProductSuitabilityItem(BaseModel):
    id: Optional[str] = None
    product_version_id: Optional[str] = None
    customer_profile: str
    relevance_reason: str
    relevant_features: Optional[str] = None
    restrictions: Optional[str] = None
    basis_type: SuitabilityBasisType = "brochure_supported"
    source_document_id: Optional[str] = None
    source_document_name: Optional[str] = None
    source_page: Optional[int] = None
    supporting_text: Optional[str] = None
    extracted_at: Optional[str] = None
    verification_status: VerificationStatus = "pending_review"


class ProductBenefitItem(BaseModel):
    id: Optional[str] = None
    product_version_id: Optional[str] = None
    benefit_name: str
    plain_language_explanation: Optional[str] = None
    description: Optional[str] = None
    coverage_amount: Optional[str] = None
    covered_up_to_si: Optional[bool] = None
    sub_limit: Optional[str] = None
    applicable_variant: Optional[str] = None
    conditions: Optional[str] = None
    limits: Optional[str] = None
    waiting_period: Optional[str] = None
    is_base_benefit: bool = True
    source_document_id: Optional[str] = None
    source_document_name: Optional[str] = None
    source_page: Optional[int] = None
    supporting_text: Optional[str] = None
    extracted_at: Optional[str] = None
    verification_status: VerificationStatus = "pending_review"


class ProductEligibilityItem(BaseModel):
    id: Optional[str] = None
    product_version_id: Optional[str] = None
    eligibility_type: str
    value: Optional[str] = None
    conditions: Optional[str] = None
    source_document_id: Optional[str] = None
    source_document_name: Optional[str] = None
    source_page: Optional[int] = None
    supporting_text: Optional[str] = None
    extracted_at: Optional[str] = None
    verification_status: VerificationStatus = "pending_review"


class ProductWaitingPeriodItem(BaseModel):
    id: Optional[str] = None
    product_version_id: Optional[str] = None
    waiting_period_type: str
    duration: Optional[str] = None
    applicable_benefit: Optional[str] = None
    applicable_variant: Optional[str] = None
    applicable_conditions: Optional[str] = None
    exceptions: Optional[str] = None
    source_document_id: Optional[str] = None
    source_document_name: Optional[str] = None
    source_page: Optional[int] = None
    supporting_text: Optional[str] = None
    extracted_at: Optional[str] = None
    verification_status: VerificationStatus = "pending_review"


class ProductExclusionItem(BaseModel):
    id: Optional[str] = None
    product_version_id: Optional[str] = None
    exclusion_type: str = "standard"
    exclusion_name: str
    plain_language_explanation: Optional[str] = None
    description: Optional[str] = None
    refers_to_policy_wording: bool = False
    source_document_id: Optional[str] = None
    source_document_name: Optional[str] = None
    source_page: Optional[int] = None
    supporting_text: Optional[str] = None
    extracted_at: Optional[str] = None
    verification_status: VerificationStatus = "pending_review"


class ProductAddonItem(BaseModel):
    id: Optional[str] = None
    product_version_id: Optional[str] = None
    addon_name: str
    description: Optional[str] = None
    benefit_provided: Optional[str] = None
    conditions: Optional[str] = None
    applicable_variants: Optional[str] = None
    included_automatically: bool = False
    is_optional: bool = True
    additional_premium_required: bool = True
    addon_uin: Optional[str] = None
    source_document_id: Optional[str] = None
    source_document_name: Optional[str] = None
    source_page: Optional[int] = None
    supporting_text: Optional[str] = None
    extracted_at: Optional[str] = None
    verification_status: VerificationStatus = "pending_review"


class ProductFinancialLimitItem(BaseModel):
    id: Optional[str] = None
    product_version_id: Optional[str] = None
    limit_type: str
    limit_name: str
    numeric_amount: Optional[float] = None
    currency: str = "INR"
    unit: Optional[str] = None
    percentage: Optional[float] = None
    applicable_variant: Optional[str] = None
    conditions: Optional[str] = None
    source_document_id: Optional[str] = None
    source_document_name: Optional[str] = None
    source_page: Optional[int] = None
    supporting_text: Optional[str] = None
    extracted_at: Optional[str] = None
    verification_status: VerificationStatus = "pending_review"


class ProductPremiumRateItem(BaseModel):
    id: Optional[str] = None
    product_version_id: Optional[str] = None
    rate_type: PremiumRateType = "not_available"
    premium_amount: Optional[float] = None
    currency: str = "INR"
    premium_frequency: Optional[str] = None
    policy_tenure: Optional[str] = None
    age_band: Optional[str] = None
    insured_composition: Optional[str] = None
    sum_insured: Optional[str] = None
    variant: Optional[str] = None
    geographical_zone: Optional[str] = None
    addons_included: Optional[str] = None
    deductible: Optional[str] = None
    co_payment: Optional[str] = None
    discounts_applied: Optional[str] = None
    taxes_info: Optional[str] = None
    applicable_conditions: Optional[str] = None
    quote_required: bool = True
    source_document_id: Optional[str] = None
    source_document_name: Optional[str] = None
    source_page: Optional[int] = None
    supporting_text: Optional[str] = None
    extracted_at: Optional[str] = None
    verification_status: VerificationStatus = "pending_review"

    @field_validator("rate_type", mode="before")
    @classmethod
    def normalize_rate_type(cls, v):
        if isinstance(v, str):
            low = v.strip().lower().replace(" ", "_")
            if low in ("actual_rate", "illustrative_premium", "discount_rule", "calculation_rule", "not_available"):
                return low
            if "illustrat" in low or "example" in low or "sample" in low:
                return "illustrative_premium"
            if "actual" in low or "table" in low:
                return "actual_rate"
            if "discount" in low:
                return "discount_rule"
            if "rule" in low or "calc" in low:
                return "calculation_rule"
        return "not_available"


class ProductDiscountItem(BaseModel):
    id: Optional[str] = None
    product_version_id: Optional[str] = None
    discount_name: str
    discount_type: Optional[str] = None
    discount_percentage: Optional[float] = None
    conditions: Optional[str] = None
    policy_year: Optional[str] = None
    applicable_variant: Optional[str] = None
    source_document_id: Optional[str] = None
    source_document_name: Optional[str] = None
    source_page: Optional[int] = None
    supporting_text: Optional[str] = None
    extracted_at: Optional[str] = None
    verification_status: VerificationStatus = "pending_review"


class ProductAliasItem(BaseModel):
    id: Optional[str] = None
    product_id: Optional[str] = None
    alias: str
    alias_type: AliasType = "alias"


class ProductReviewItem(BaseModel):
    id: str
    product_version_id: str
    review_status: str
    reviewer: str
    reviewed_at: str
    notes: Optional[str] = None


class ProductDocumentResponse(BaseModel):
    id: str
    product_version_id: str
    product_id: Optional[str] = None
    product_name: Optional[str] = None
    insurer_name: Optional[str] = None
    uin: Optional[str] = None
    document_name: str
    document_type: DocumentType
    source_url: Optional[str] = None
    local_storage_path: str
    checksum: str
    retrieved_at: str
    page_count: int = 0
    extraction_status: str = "uploaded"
    extraction_error: Optional[str] = None
    is_duplicate: bool = False
    created_at: str


class ProductVersionResponse(BaseModel):
    id: str
    product_id: str
    uin: Optional[str] = None
    variant: Optional[str] = None
    version: str = "1.0"
    effective_from: Optional[str] = None
    effective_to: Optional[str] = None
    approval_status: VersionApprovalStatus = "pending_review"
    verified_at: Optional[str] = None
    cashless_info: Optional[CashlessReimbursementInfo] = None
    exclusions_complete_in_doc: bool = False
    missing_information_notes: List[str] = Field(default_factory=list)
    created_at: str
    updated_at: str
    documents_count: int = 0
    benefits_count: int = 0
    variants_count: int = 0


class ProductSummaryResponse(BaseModel):
    id: str
    insurer_id: str
    insurer_name: Optional[str] = None
    product_name: str
    short_description: Optional[str] = None
    detailed_description: Optional[str] = None
    product_purpose: Optional[str] = None
    intended_customer_segment: Optional[str] = None
    problem_addressed: Optional[str] = None
    key_differentiators: Optional[str] = None
    sum_insured_range: Optional[str] = None
    premium_status: PremiumStatus = "quotation_required"
    category: str
    product_type: str
    current_version_id: Optional[str] = None
    status: ProductStatus = "active"
    uin: Optional[str] = None
    variant: Optional[str] = None
    version: Optional[str] = None
    approval_status: Optional[VersionApprovalStatus] = None
    documents_count: int = 0
    benefits_count: int = 0
    variants_count: int = 0
    variant_names: List[str] = Field(default_factory=list)
    aliases: List[str] = Field(default_factory=list)
    created_at: str
    updated_at: str


class CompleteProductRecord(BaseModel):
    """Single assembled structured product object built strictly from relational tables."""

    product: ProductSummaryResponse
    insurer: InsurerResponse
    active_version: Optional[ProductVersionResponse] = None
    versions: List[ProductVersionResponse] = Field(default_factory=list)
    documents: List[ProductDocumentResponse] = Field(default_factory=list)
    variants: List[ProductVariantItem] = Field(default_factory=list)
    family_combinations: List[ProductFamilyCombinationItem] = Field(default_factory=list)
    suitability_profiles: List[ProductSuitabilityItem] = Field(default_factory=list)
    benefits: List[ProductBenefitItem] = Field(default_factory=list)
    eligibility: List[ProductEligibilityItem] = Field(default_factory=list)
    waiting_periods: List[ProductWaitingPeriodItem] = Field(default_factory=list)
    exclusions: List[ProductExclusionItem] = Field(default_factory=list)
    addons: List[ProductAddonItem] = Field(default_factory=list)
    financial_limits: List[ProductFinancialLimitItem] = Field(default_factory=list)
    premium_rates: List[ProductPremiumRateItem] = Field(default_factory=list)
    # Backwards-compatible alias for legacy clients
    premium_rules: List[ProductPremiumRateItem] = Field(default_factory=list)
    discounts: List[ProductDiscountItem] = Field(default_factory=list)
    aliases: List[ProductAliasItem] = Field(default_factory=list)
    reviews: List[ProductReviewItem] = Field(default_factory=list)


# ---------------- Request Payloads ----------------
class ProductCreateRequest(BaseModel):
    insurer_id: str
    product_name: str = Field(..., min_length=2, max_length=200)
    category: str = Field(default="Family Floater Health Insurance", max_length=120)
    product_type: str = Field(default="Retail Health Insurance", max_length=120)
    status: ProductStatus = "active"
    uin: Optional[str] = Field(default=None, max_length=60)
    variant: Optional[str] = Field(default=None, max_length=200)
    version: str = Field(default="1.0", max_length=60)
    effective_from: Optional[str] = None
    short_description: Optional[str] = None
    aliases: List[str] = Field(default_factory=list)


class ProductVersionEditRequest(BaseModel):
    uin: Optional[str] = None
    variant: Optional[str] = None
    version: Optional[str] = None
    effective_from: Optional[str] = None
    effective_to: Optional[str] = None
    product_status: Optional[ProductStatus] = None
    short_description: Optional[str] = None
    detailed_description: Optional[str] = None
    product_purpose: Optional[str] = None
    intended_customer_segment: Optional[str] = None
    problem_addressed: Optional[str] = None
    key_differentiators: Optional[str] = None
    sum_insured_range: Optional[str] = None
    premium_status: Optional[PremiumStatus] = None
    cashless_info: Optional[CashlessReimbursementInfo] = None
    aliases: Optional[List[ProductAliasItem]] = None
    variants: Optional[List[ProductVariantItem]] = None
    family_combinations: Optional[List[ProductFamilyCombinationItem]] = None
    suitability_profiles: Optional[List[ProductSuitabilityItem]] = None
    benefits: Optional[List[ProductBenefitItem]] = None
    eligibility: Optional[List[ProductEligibilityItem]] = None
    waiting_periods: Optional[List[ProductWaitingPeriodItem]] = None
    exclusions: Optional[List[ProductExclusionItem]] = None
    addons: Optional[List[ProductAddonItem]] = None
    financial_limits: Optional[List[ProductFinancialLimitItem]] = None
    premium_rates: Optional[List[ProductPremiumRateItem]] = None
    discounts: Optional[List[ProductDiscountItem]] = None
    notes: Optional[str] = None


class RecordVerificationRequest(BaseModel):
    table: Literal[
        "variants",
        "family_combinations",
        "suitability_profiles",
        "benefits",
        "eligibility",
        "waiting_periods",
        "exclusions",
        "addons",
        "financial_limits",
        "premium_rates",
        "discounts",
    ]
    record_id: str
    verification_status: VerificationStatus


class ProductApproveRequest(BaseModel):
    product_version_id: Optional[str] = None
    decision: Literal["approved", "rejected"] = "approved"
    notes: Optional[str] = None


class ProductMatchRequest(BaseModel):
    transcript: str = Field(..., min_length=1)
    include_unapproved: bool = False


class MatchedProductCandidate(BaseModel):
    product_id: str
    product_version_id: Optional[str] = None
    product_name: str
    insurer_name: str
    uin: Optional[str] = None
    variant: Optional[str] = None
    version: Optional[str] = None
    approval_status: Optional[str] = None
    identification_status: IdentificationStatus
    matched_terms: List[str] = Field(default_factory=list)
    mention_count: int = 1
    uncertainty_note: Optional[str] = None
    is_approved_for_analysis: bool = False


class ProductMatchResponse(BaseModel):
    matched_products: List[MatchedProductCandidate] = Field(default_factory=list)
    ambiguous_matches: List[MatchedProductCandidate] = Field(default_factory=list)
    unapproved_matches: List[MatchedProductCandidate] = Field(default_factory=list)


# ---------------- Quotation & Scenario Eligibility Check Schemas ----------------
class QuotationCheckRequest(BaseModel):
    product_id: Optional[str] = None
    variant: Optional[str] = None
    member_ages: List[int] = Field(default_factory=list)
    adults_count: int = Field(default=1, ge=0, le=10)
    children_count: int = Field(default=0, ge=0, le=10)
    category_need: Optional[str] = None  # e.g. "critical_illness", "personal_accident", "senior", "health"
    pin_code: Optional[str] = None
    rating_zone: Optional[str] = None
    sum_insured: Optional[str] = None
    policy_tenure: Optional[str] = "1 Year"
    optional_benefits: List[str] = Field(default_factory=list)
    addons: List[str] = Field(default_factory=list)
    co_payment: Optional[str] = None
    deductible: Optional[str] = None
    include_unapproved: bool = False


class ProductScenarioAssessment(BaseModel):
    product_id: str
    product_name: str
    category: str
    uin: Optional[str] = None
    approval_status: Optional[str] = None
    combination_code: str
    combination_status: FamilyEligibilityStatus
    combination_evidence: Optional[str] = None
    age_eligibility_assessment: str
    matching_variants: List[str] = Field(default_factory=list)
    premium_status: PremiumStatus
    matched_actual_premium: Optional[float] = None
    matched_illustrative_premium: Optional[float] = None
    premium_message: str
    missing_for_quotation: List[str] = Field(default_factory=list)


class QuotationCheckResponse(BaseModel):
    combination_code: str
    assessments: List[ProductScenarioAssessment] = Field(default_factory=list)


# ---------------- Comprehensive Gemini PDF Extraction Schema ----------------
class ExtractedBasicIdentity(BaseModel):
    insurer: Optional[str] = "Niva Bupa Health Insurance Company Limited"
    product_name: str
    uin: Optional[str] = None
    product_category: Optional[str] = None
    product_type: Optional[str] = None
    version: Optional[str] = "1.0"
    effective_date: Optional[str] = None
    product_status: Optional[str] = "active"
    short_description: Optional[str] = None
    detailed_description: Optional[str] = None
    product_purpose: Optional[str] = None
    intended_customer_segment: Optional[str] = None
    problem_addressed: Optional[str] = None
    key_differentiators: Optional[str] = None
    sum_insured_range: Optional[str] = None
    exclusions_complete_in_doc: bool = False
    missing_information_notes: List[str] = Field(default_factory=list)


class ComprehensiveProductExtraction(BaseModel):
    identity: ExtractedBasicIdentity
    suitability_profiles: List[ProductSuitabilityItem] = Field(default_factory=list)
    variants: List[ProductVariantItem] = Field(default_factory=list)
    eligibility: List[ProductEligibilityItem] = Field(default_factory=list)
    family_combinations: List[ProductFamilyCombinationItem] = Field(default_factory=list)
    benefits: List[ProductBenefitItem] = Field(default_factory=list)
    cashless_info: Optional[CashlessReimbursementInfo] = None
    waiting_periods: List[ProductWaitingPeriodItem] = Field(default_factory=list)
    exclusions: List[ProductExclusionItem] = Field(default_factory=list)
    addons: List[ProductAddonItem] = Field(default_factory=list)
    financial_limits: List[ProductFinancialLimitItem] = Field(default_factory=list)
    premium_rates: List[ProductPremiumRateItem] = Field(default_factory=list)
    discounts: List[ProductDiscountItem] = Field(default_factory=list)
    suggested_aliases: List[str] = Field(default_factory=list)


# ---------------- Meeting-Specific Product Analysis Schemas ----------------
class MeetingFeatureReactionItem(BaseModel):
    id: Optional[str] = None
    meeting_id: Optional[str] = None
    product_id: Optional[str] = None
    feature_name: str
    reaction: FeatureReactionType = "Not Discussed"
    evidence: Optional[str] = None
    speaker_attribution: SpeakerAttribution = "unknown"
    attribution_confidence: Literal["high", "medium", "low"] = "low"

    @field_validator("reaction", mode="before")
    @classmethod
    def normalize_reaction(cls, v):
        allowed = {"Positive", "Negative", "Neutral", "Question / Clarification", "Not Discussed"}
        if isinstance(v, str):
            for a in allowed:
                if v.strip().lower() == a.lower():
                    return a
            low = v.strip().lower()
            if "question" in low or "clarif" in low:
                return "Question / Clarification"
            if "pos" in low:
                return "Positive"
            if "neg" in low:
                return "Negative"
            if "neut" in low:
                return "Neutral"
        return "Not Discussed"

    @field_validator("speaker_attribution", mode="before")
    @classmethod
    def normalize_speaker(cls, v):
        if isinstance(v, str):
            low = v.strip().lower()
            if low in ("customer", "agent", "unknown"):
                return low
        return "unknown"


class MeetingProductObjectionItem(BaseModel):
    id: Optional[str] = None
    meeting_id: Optional[str] = None
    product_id: Optional[str] = None
    objection_type: str
    description: str
    evidence: Optional[str] = None


class MeetingProductMentionAnalysis(BaseModel):
    product_id: str
    product_version_id: Optional[str] = None
    product_name: str
    variant_discussed: Optional[str] = None
    uin: Optional[str] = None
    version: Optional[str] = None
    mention_count: int = 1
    identification_status: IdentificationStatus = "exact"
    customer_interest: ProductInterestLevel = "Not Enough Evidence"
    supporting_evidence: Optional[str] = None
    agent_explained_features: List[str] = Field(default_factory=list)
    customer_asked_about: List[str] = Field(default_factory=list)
    compared_with_other_products: bool = False
    needs_clarification: List[str] = Field(default_factory=list)
    feature_reactions: List[MeetingFeatureReactionItem] = Field(default_factory=list)
    objections: List[MeetingProductObjectionItem] = Field(default_factory=list)
    recommended_advisor_follow_up: Optional[str] = None
    premium_guidance: str = "Official personalised quotation required."
    analysis_status: str = "completed"

    @field_validator("customer_interest", mode="before")
    @classmethod
    def normalize_interest(cls, v):
        allowed = [
            "Positive Interest",
            "Conditional Interest",
            "Negative Reaction",
            "Neutral",
            "Undecided",
            "Not Enough Evidence",
        ]
        if isinstance(v, str):
            for a in allowed:
                if v.strip().lower() == a.lower():
                    return a
        return "Not Enough Evidence"


class MeetingProductAnalysisResponse(BaseModel):
    meeting_id: str
    has_products_identified: bool = False
    message: Optional[str] = None
    mentions: List[MeetingProductMentionAnalysis] = Field(default_factory=list)
    official_product_records: List[CompleteProductRecord] = Field(default_factory=list)
