export type BuyingIntentLevel = "low" | "medium" | "high";
export type PriorityLevel = "low" | "medium" | "high";
export type EvidenceClassification =
  | "explicitly_stated"
  | "contextually_inferred"
  | "requires_confirmation";
export type ApprovalStatus =
  | "ai_generated"
  | "pending_advisor_review"
  | "advisor_reviewed"
  | "approved"
  | "finalised";
export type PrivacyMode = "internal" | "shareable";

export interface AgentUser {
  id: string;
  email: string;
  full_name: string;
  agency_name?: string | null;
  phone?: string | null;
  auth_mode: "supabase" | "dev";
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: AgentUser;
  message?: string | null;
}

export interface Customer {
  id: string;
  agent_id?: string | null;
  name: string;
  phone?: string | null;
  email?: string | null;
  age?: number | null;
  location?: string | null;
  family_size?: number | null;
  notes?: string | null;
  last_meeting_number?: number;
  created_at: string;
  updated_at: string;
  meetings_count: number;
  reports_count: number;
  first_meeting_date?: string | null;
  last_meeting_date?: string | null;
  latest_intent?: BuyingIntentLevel | null;
}

export interface CustomerCreatePayload {
  name: string;
  phone?: string | null;
  email?: string | null;
  age?: number | null;
  location?: string | null;
  family_size?: number | null;
  notes?: string | null;
}

export interface CustomerProfileDetail extends Customer {
  meetings: Meeting[];
  reports: ReportItem[];
  followups: FollowUpItem[];
}

export interface Meeting {
  id: string;
  agent_id?: string | null;
  customer_id: string;
  customer_name?: string | null;
  meeting_number: number;
  meeting_number_display: string;
  title: string;
  meeting_date: string;
  duration_seconds: number;
  language: string;
  recording_status: string;
  processing_status: string;
  failed_stage?: string | null;
  error_message?: string | null;
  consent_confirmed: boolean;
  consent_confirmed_at?: string | null;
  audio_filename?: string | null;
  audio_mime_type?: string | null;
  has_audio: boolean;
  audio_downloadable?: boolean;
  insurance_type?: string | null;
  buying_intent?: BuyingIntentLevel | null;
  approval_status?: ApprovalStatus | null;
  has_report: boolean;
  report_status?: string | null;
  latest_report_id?: string | null;
  latest_report_filename?: string | null;
  created_at: string;
  updated_at: string;
}

export interface ProcessingStepStatus {
  key: string;
  label: string;
  status: "pending" | "in_progress" | "completed" | "failed";
}

export interface MeetingStatusResponse {
  meeting_id: string;
  meeting_number: number;
  meeting_number_display: string;
  recording_status: string;
  processing_status: string;
  failed_stage?: string | null;
  error_message?: string | null;
  has_audio: boolean;
  has_transcript: boolean;
  has_intelligence: boolean;
  has_report: boolean;
  latest_report_id?: string | null;
  steps: ProcessingStepStatus[];
  updated_at: string;
}

export interface DiarizedSegment {
  speaker: string;
  text: string;
  start_time_seconds?: number | null;
  end_time_seconds?: number | null;
}

export interface TranscriptRecord {
  id: string;
  meeting_id: string;
  original_transcript: string;
  edited_transcript?: string | null;
  normalized_transcript?: string | null;
  analysis_transcript_source?: "original" | "edited" | "normalized" | string;
  language_code: string;
  provider: string;
  transcription_mode: string;
  diarized_segments?: DiarizedSegment[] | null;
  created_at: string;
  updated_at: string;
}

export interface InsightEvidence {
  field: string;
  classification?: EvidenceClassification;
  statement_type?: string;
  quote?: string | null;
  needs_agent_confirmation?: boolean;
}

export interface CustomerIntelligence {
  customer_profile: {
    name: string | null;
    age: number | null;
    family_size: number | null;
    location: string | null;
  };
  insurance_requirements: {
    insurance_type: string | null;
    coverage_requirement: string | null;
    annual_budget_inr: number | null;
    preferred_policy_features: string[];
    waiting_period_preference: string | null;
  };
  customer_preferences: string[];
  customer_concerns: string[];
  objections: string[];
  buying_intent: {
    level: BuyingIntentLevel;
    reason: string | null;
  };
  missing_information: string[];
  meeting_summary: string | null;
  recommended_next_action: {
    action: string | null;
    reason: string | null;
    priority: PriorityLevel;
    suggested_follow_up_timeline?: string | null;
  };
  whatsapp_follow_up: {
    message: string | null;
  };
  key_discussion_points?: string[];
  unresolved_questions?: string[];
  evidence?: InsightEvidence[];
  requires_agent_confirmation?: string[];
}

export interface IntelligenceRecord {
  id: string;
  meeting_id: string;
  structured_json: CustomerIntelligence;
  agent_approved: boolean;
  approval_status: ApprovalStatus;
  approved_at?: string | null;
  model_used?: string | null;
  created_at: string;
  updated_at: string;
}

export interface FollowUpItem {
  id: string;
  meeting_id: string;
  customer_id: string;
  customer_name?: string | null;
  meeting_number?: number | null;
  meeting_title?: string | null;
  message: string;
  status: "pending" | "sent" | "completed" | "dismissed";
  scheduled_at?: string | null;
  created_at: string;
  updated_at: string;
}

export type ReportType = "agent" | "customer";

export interface ReportItem {
  id: string;
  meeting_id: string;
  customer_id: string;
  customer_name?: string | null;
  meeting_number: number;
  meeting_number_display: string;
  meeting_title?: string | null;
  meeting_date?: string | null;
  insurance_type?: string | null;
  buying_intent?: BuyingIntentLevel | null;
  approval_status: ApprovalStatus;
  privacy_mode: PrivacyMode;
  report_type?: ReportType;
  filename: string;
  storage_path: string;
  status: string;
  file_size_bytes?: number | null;
  generated_at: string;
}

export interface DualReportResponse {
  agent_report?: ReportItem | null;
  customer_report?: ReportItem | null;
  errors: Record<string, string>;
}

export interface MeetingDetailResponse {
  meeting: Meeting;
  customer: Partial<Customer>;
  transcript?: TranscriptRecord | null;
  intelligence?: IntelligenceRecord | null;
  reports: ReportItem[];
  followups: FollowUpItem[];
}

export interface WeeklyActivityPoint {
  date: string;
  label: string;
  count: number;
}

export interface DashboardSummary {
  total_customers: number;
  total_meetings: number;
  pending_followups: number;
  high_intent_leads: number;
  completed_meetings: number;
  recent_meetings: Meeting[];
  pending_followup_items?: FollowUpItem[];
  weekly_activity?: WeeklyActivityPoint[];
  database_mode: string;
  ai_status: {
    sarvam_configured: boolean;
    gemini_configured: boolean;
    supabase_configured: boolean;
  };
}

// ---------------- Structured Product Intelligence Types ----------------
export type ProductStatus = "active" | "withdrawn" | "discontinued" | "pending_review";
export type VersionApprovalStatus = "pending_review" | "approved" | "rejected" | "superseded";
export type VerificationStatus = "pending_review" | "verified" | "edited" | "rejected";
export type FamilyEligibilityStatus =
  | "eligible"
  | "not_eligible"
  | "not_specified"
  | "requires_insurer_confirmation";
export type PremiumRateType =
  | "actual_rate"
  | "illustrative_premium"
  | "discount_rule"
  | "calculation_rule"
  | "not_available";
export type PremiumStatus = "actual_rates_available" | "illustrative_only" | "quotation_required";
export type DocumentType =
  | "brochure"
  | "prospectus"
  | "policy_wording"
  | "cis"
  | "premium_table"
  | "benefit_illustration"
  | "other";

export interface ProductDashboardStats {
  total_products: number;
  total_variants: number;
  total_benefits: number;
  pending_verification: number;
  verified_products: number;
  total_documents: number;
  pricing_records_available: number;
  products_requiring_quotation: number;
}

export interface Insurer {
  id: string;
  name: string;
  official_website: string;
  allowed_domains: string[];
  status: string;
  products_count: number;
  created_at: string;
  updated_at: string;
}

export interface CashlessReimbursementInfo {
  cashless_hospitalisation_available?: boolean | null;
  network_hospital_requirement?: string | null;
  reimbursement_available?: boolean | null;
  claim_notification_requirements?: string | null;
  pre_authorisation_requirements?: string | null;
  cashless_only_benefits: string[];
  cashless_and_reimbursement_benefits: string[];
  stated_claim_processing_commitment?: string | null;
  exceptions_and_conditions?: string | null;
  source_page?: number | null;
  supporting_text?: string | null;
}

export interface ProductSummary {
  id: string;
  insurer_id: string;
  insurer_name?: string | null;
  product_name: string;
  short_description?: string | null;
  detailed_description?: string | null;
  product_purpose?: string | null;
  intended_customer_segment?: string | null;
  problem_addressed?: string | null;
  key_differentiators?: string | null;
  sum_insured_range?: string | null;
  premium_status: PremiumStatus;
  category: string;
  product_type: string;
  current_version_id?: string | null;
  status: ProductStatus;
  uin?: string | null;
  variant?: string | null;
  version?: string | null;
  approval_status?: VersionApprovalStatus | null;
  documents_count: number;
  benefits_count: number;
  variants_count: number;
  variant_names: string[];
  aliases: string[];
  created_at: string;
  updated_at: string;
}

export interface ProductVersion {
  id: string;
  product_id: string;
  uin?: string | null;
  variant?: string | null;
  version: string;
  effective_from?: string | null;
  effective_to?: string | null;
  approval_status: VersionApprovalStatus;
  verified_at?: string | null;
  cashless_info?: CashlessReimbursementInfo | null;
  exclusions_complete_in_doc: boolean;
  missing_information_notes: string[];
  created_at: string;
  updated_at: string;
  documents_count: number;
  benefits_count: number;
  variants_count: number;
}

export interface ProductDocument {
  id: string;
  product_version_id: string;
  product_id?: string | null;
  product_name?: string | null;
  insurer_name?: string | null;
  uin?: string | null;
  document_name: string;
  document_type: DocumentType;
  source_url?: string | null;
  local_storage_path: string;
  checksum: string;
  retrieved_at: string;
  page_count: number;
  extraction_status: string;
  extraction_error?: string | null;
  is_duplicate?: boolean;
  created_at: string;
}

export interface ProductVariant {
  id?: string;
  variant_name: string;
  sum_insured_options?: string | null;
  included_benefits?: string | null;
  differences_from_others?: string | null;
  waiting_periods_summary?: string | null;
  co_payment?: string | null;
  deductible?: string | null;
  room_category?: string | null;
  optional_benefits?: string | null;
  restrictions?: string | null;
  source_document_id?: string | null;
  source_document_name?: string | null;
  source_page?: number | null;
  supporting_text?: string | null;
  extracted_at?: string | null;
  verification_status: string;
}

export interface ProductFamilyCombination {
  id?: string;
  combination_code: string;
  combination_label: string;
  adults_count: number;
  children_count: number;
  eligibility_status: FamilyEligibilityStatus;
  applicable_variants?: string | null;
  conditions?: string | null;
  source_document_id?: string | null;
  source_document_name?: string | null;
  source_page?: number | null;
  supporting_text?: string | null;
  extracted_at?: string | null;
  verification_status: string;
}

export interface ProductSuitability {
  id?: string;
  customer_profile: string;
  relevance_reason: string;
  relevant_features?: string | null;
  restrictions?: string | null;
  basis_type: "brochure_supported" | "ai_recommendation";
  source_document_id?: string | null;
  source_document_name?: string | null;
  source_page?: number | null;
  supporting_text?: string | null;
  extracted_at?: string | null;
  verification_status: string;
}

export interface ProductBenefit {
  id?: string;
  benefit_name: string;
  plain_language_explanation?: string | null;
  description?: string | null;
  coverage_amount?: string | null;
  covered_up_to_si?: boolean | null;
  sub_limit?: string | null;
  applicable_variant?: string | null;
  conditions?: string | null;
  limits?: string | null;
  waiting_period?: string | null;
  is_base_benefit: boolean;
  source_document_id?: string | null;
  source_document_name?: string | null;
  source_page?: number | null;
  supporting_text?: string | null;
  extracted_at?: string | null;
  verification_status: string;
}

export interface ProductEligibility {
  id?: string;
  eligibility_type: string;
  value?: string | null;
  conditions?: string | null;
  source_document_id?: string | null;
  source_document_name?: string | null;
  source_page?: number | null;
  supporting_text?: string | null;
  extracted_at?: string | null;
  verification_status: string;
}

export interface ProductWaitingPeriod {
  id?: string;
  waiting_period_type: string;
  duration?: string | null;
  applicable_benefit?: string | null;
  applicable_variant?: string | null;
  applicable_conditions?: string | null;
  exceptions?: string | null;
  source_document_id?: string | null;
  source_document_name?: string | null;
  source_page?: number | null;
  supporting_text?: string | null;
  extracted_at?: string | null;
  verification_status: string;
}

export interface ProductExclusion {
  id?: string;
  exclusion_type: string;
  exclusion_name: string;
  plain_language_explanation?: string | null;
  description?: string | null;
  refers_to_policy_wording: boolean;
  source_document_id?: string | null;
  source_document_name?: string | null;
  source_page?: number | null;
  supporting_text?: string | null;
  extracted_at?: string | null;
  verification_status: string;
}

export interface ProductAddon {
  id?: string;
  addon_name: string;
  description?: string | null;
  benefit_provided?: string | null;
  conditions?: string | null;
  applicable_variants?: string | null;
  included_automatically: boolean;
  is_optional: boolean;
  additional_premium_required: boolean;
  addon_uin?: string | null;
  source_document_id?: string | null;
  source_document_name?: string | null;
  source_page?: number | null;
  supporting_text?: string | null;
  extracted_at?: string | null;
  verification_status: string;
}

export interface ProductFinancialLimit {
  id?: string;
  limit_type: string;
  limit_name: string;
  numeric_amount?: number | null;
  currency: string;
  unit?: string | null;
  percentage?: number | null;
  applicable_variant?: string | null;
  conditions?: string | null;
  source_document_id?: string | null;
  source_document_name?: string | null;
  source_page?: number | null;
  supporting_text?: string | null;
  extracted_at?: string | null;
  verification_status: string;
}

export interface ProductPremiumRate {
  id?: string;
  rate_type: PremiumRateType;
  premium_amount?: number | null;
  currency: string;
  premium_frequency?: string | null;
  policy_tenure?: string | null;
  age_band?: string | null;
  insured_composition?: string | null;
  sum_insured?: string | null;
  variant?: string | null;
  geographical_zone?: string | null;
  addons_included?: string | null;
  deductible?: string | null;
  co_payment?: string | null;
  discounts_applied?: string | null;
  taxes_info?: string | null;
  applicable_conditions?: string | null;
  quote_required: boolean;
  source_document_id?: string | null;
  source_document_name?: string | null;
  source_page?: number | null;
  supporting_text?: string | null;
  extracted_at?: string | null;
  verification_status: string;
}

export interface ProductDiscount {
  id?: string;
  discount_name: string;
  discount_type?: string | null;
  discount_percentage?: number | null;
  conditions?: string | null;
  policy_year?: string | null;
  applicable_variant?: string | null;
  source_document_id?: string | null;
  source_document_name?: string | null;
  source_page?: number | null;
  supporting_text?: string | null;
  extracted_at?: string | null;
  verification_status: string;
}

export interface ProductAlias {
  id?: string;
  product_id?: string;
  alias: string;
  alias_type: string;
}

export interface ProductReview {
  id: string;
  product_version_id: string;
  review_status: string;
  reviewer: string;
  reviewed_at: string;
  notes?: string | null;
}

export interface CompleteProductRecord {
  product: ProductSummary;
  insurer: Insurer;
  active_version?: ProductVersion | null;
  versions: ProductVersion[];
  documents: ProductDocument[];
  variants: ProductVariant[];
  family_combinations: ProductFamilyCombination[];
  suitability_profiles: ProductSuitability[];
  benefits: ProductBenefit[];
  eligibility: ProductEligibility[];
  waiting_periods: ProductWaitingPeriod[];
  exclusions: ProductExclusion[];
  addons: ProductAddon[];
  financial_limits: ProductFinancialLimit[];
  premium_rates: ProductPremiumRate[];
  premium_rules: ProductPremiumRate[];
  discounts: ProductDiscount[];
  aliases: ProductAlias[];
  reviews: ProductReview[];
}

export interface ProductScenarioAssessment {
  product_id: string;
  product_name: string;
  category: string;
  uin?: string | null;
  approval_status?: string | null;
  combination_code: string;
  combination_status: FamilyEligibilityStatus;
  combination_evidence?: string | null;
  age_eligibility_assessment: string;
  matching_variants: string[];
  premium_status: PremiumStatus;
  matched_actual_premium?: number | null;
  matched_illustrative_premium?: number | null;
  premium_message: string;
  missing_for_quotation: string[];
}

export interface QuotationCheckResponse {
  combination_code: string;
  assessments: ProductScenarioAssessment[];
}

export interface MatchedProductCandidate {
  product_id: string;
  product_version_id?: string | null;
  product_name: string;
  insurer_name: string;
  uin?: string | null;
  variant?: string | null;
  version?: string | null;
  approval_status?: string | null;
  identification_status: string;
  matched_terms: string[];
  mention_count: number;
  uncertainty_note?: string | null;
  is_approved_for_analysis: boolean;
}

export interface ProductMatchResponse {
  matched_products: MatchedProductCandidate[];
  ambiguous_matches: MatchedProductCandidate[];
  unapproved_matches: MatchedProductCandidate[];
}

export interface MeetingFeatureReaction {
  id?: string;
  feature_name: string;
  reaction: string;
  evidence?: string | null;
  speaker_attribution: string;
  attribution_confidence: string;
}

export interface MeetingProductObjection {
  id?: string;
  objection_type: string;
  description: string;
  evidence?: string | null;
}

export interface MeetingProductMention {
  product_id: string;
  product_version_id?: string | null;
  product_name: string;
  variant_discussed?: string | null;
  uin?: string | null;
  version?: string | null;
  mention_count: number;
  identification_status: string;
  customer_interest: string;
  supporting_evidence?: string | null;
  agent_explained_features: string[];
  customer_asked_about: string[];
  compared_with_other_products: boolean;
  needs_clarification: string[];
  feature_reactions: MeetingFeatureReaction[];
  objections: MeetingProductObjection[];
  recommended_advisor_follow_up?: string | null;
  premium_guidance: string;
  analysis_status: string;
}

export interface MeetingProductAnalysisResponse {
  meeting_id: string;
  has_products_identified: boolean;
  message?: string | null;
  mentions: MeetingProductMention[];
  official_product_records: CompleteProductRecord[];
}

// ---------------- User Settings: Theme Preferences & Per-User API Keys ----------------
export type ThemeMode = "light" | "dark";
export type ApiProvider = "sarvam" | "gemini";
export type CustomProviderRole = "voice" | "llm";
export type ApiConnectionStatus =
  | "not_configured"
  | "saved_unverified"
  | "connected"
  | "invalid_api_key"
  | "authentication_failed"
  | "provider_unavailable"
  | "connection_error";

export interface UserPreferences {
  theme: ThemeMode;
  updated_at?: string | null;
}

export interface ProviderApiKeyStatus {
  provider: ApiProvider;
  configured: boolean;
  masked_key?: string | null;
  connection_status: ApiConnectionStatus;
  status_message?: string | null;
  last_verified_at?: string | null;
  updated_at?: string | null;
  model_name?: string | null;
}

export interface CustomProviderStatus {
  role: CustomProviderRole;
  configured: boolean;
  is_active: boolean;
  provider_name?: string | null;
  base_url?: string | null;
  model_name?: string | null;
  masked_key?: string | null;
  connection_status: ApiConnectionStatus;
  status_message?: string | null;
  last_verified_at?: string | null;
  updated_at?: string | null;
}

export interface CustomProviderTestResponse {
  role: CustomProviderRole;
  provider_name?: string | null;
  ok: boolean;
  connection_status: ApiConnectionStatus;
  message: string;
  masked_key?: string | null;
  last_verified_at?: string | null;
  model_name?: string | null;
}

export interface ApiKeysListResponse {
  sarvam: ProviderApiKeyStatus;
  gemini: ProviderApiKeyStatus;
  custom_voice: CustomProviderStatus;
  custom_llm: CustomProviderStatus;
  environment: string;
}

export interface ApiKeyTestResponse {
  provider: ApiProvider;
  ok: boolean;
  connection_status: ApiConnectionStatus;
  message: string;
  masked_key?: string | null;
  last_verified_at?: string | null;
  model_name?: string | null;
}
