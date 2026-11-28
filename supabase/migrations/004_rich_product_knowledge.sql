-- ============================================================================
-- InsureVoice — Migration 004: Comprehensive Structured Product Knowledge Base
-- Extends Product Intelligence with variants, family combinations, add-ons,
-- financial limits, premium rates, discounts, suitability profiles, and
-- cashless/reimbursement metadata. NO RAG / NO vector DB.
-- Preserves all existing customers, meetings, transcripts, analyses & reports.
-- ============================================================================

-- 1. Extend insurance_products with rich customer-facing summary & positioning fields
ALTER TABLE public.insurance_products
    ADD COLUMN IF NOT EXISTS short_description TEXT NULL,
    ADD COLUMN IF NOT EXISTS detailed_description TEXT NULL,
    ADD COLUMN IF NOT EXISTS product_purpose TEXT NULL,
    ADD COLUMN IF NOT EXISTS intended_customer_segment TEXT NULL,
    ADD COLUMN IF NOT EXISTS problem_addressed TEXT NULL,
    ADD COLUMN IF NOT EXISTS key_differentiators TEXT NULL,
    ADD COLUMN IF NOT EXISTS sum_insured_range TEXT NULL,
    ADD COLUMN IF NOT EXISTS premium_status TEXT NOT NULL DEFAULT 'quotation_required';

-- 2. Extend product_versions with cashless, reimbursement, claims & document completeness flags
ALTER TABLE public.product_versions
    ADD COLUMN IF NOT EXISTS cashless_info JSONB NULL,
    ADD COLUMN IF NOT EXISTS exclusions_complete_in_doc BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS missing_information_notes JSONB NULL;

-- 3. Extend product_benefits with plain-language explanation, limits, variant & base/optional flag
ALTER TABLE public.product_benefits
    ADD COLUMN IF NOT EXISTS plain_language_explanation TEXT NULL,
    ADD COLUMN IF NOT EXISTS coverage_amount TEXT NULL,
    ADD COLUMN IF NOT EXISTS covered_up_to_si BOOLEAN NULL,
    ADD COLUMN IF NOT EXISTS sub_limit TEXT NULL,
    ADD COLUMN IF NOT EXISTS applicable_variant TEXT NULL,
    ADD COLUMN IF NOT EXISTS waiting_period TEXT NULL,
    ADD COLUMN IF NOT EXISTS is_base_benefit BOOLEAN NOT NULL DEFAULT TRUE;

-- 4. Extend product_waiting_periods with applicable_benefit, applicable_variant & exceptions
ALTER TABLE public.product_waiting_periods
    ADD COLUMN IF NOT EXISTS applicable_benefit TEXT NULL,
    ADD COLUMN IF NOT EXISTS applicable_variant TEXT NULL,
    ADD COLUMN IF NOT EXISTS exceptions TEXT NULL;

-- 5. Extend product_exclusions with exclusion_type, plain_language & policy_wording reference
ALTER TABLE public.product_exclusions
    ADD COLUMN IF NOT EXISTS exclusion_type TEXT NOT NULL DEFAULT 'standard',
    ADD COLUMN IF NOT EXISTS plain_language_explanation TEXT NULL,
    ADD COLUMN IF NOT EXISTS refers_to_policy_wording BOOLEAN NOT NULL DEFAULT FALSE;

-- 6. Product Variants (kept separate under parent product)
CREATE TABLE IF NOT EXISTS public.product_variants (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    product_version_id UUID NOT NULL REFERENCES public.product_versions(id) ON DELETE CASCADE,
    variant_name TEXT NOT NULL,
    sum_insured_options TEXT NULL,
    included_benefits TEXT NULL,
    differences_from_others TEXT NULL,
    waiting_periods_summary TEXT NULL,
    co_payment TEXT NULL,
    deductible TEXT NULL,
    room_category TEXT NULL,
    optional_benefits TEXT NULL,
    restrictions TEXT NULL,
    source_document_id UUID NULL REFERENCES public.product_documents(id) ON DELETE SET NULL,
    source_page INTEGER NULL,
    supporting_text TEXT NULL,
    extracted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    verification_status TEXT NOT NULL DEFAULT 'pending_review'
        CHECK (verification_status IN ('pending_review', 'verified', 'edited', 'rejected'))
);
CREATE INDEX IF NOT EXISTS idx_pvar_version ON public.product_variants (product_version_id);

-- 7. Structured Family Combinations (1A, 2A, 1A+1C, 2A+2C, 2A+3C, etc.)
CREATE TABLE IF NOT EXISTS public.product_family_combinations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    product_version_id UUID NOT NULL REFERENCES public.product_versions(id) ON DELETE CASCADE,
    combination_code TEXT NOT NULL,
    combination_label TEXT NOT NULL,
    adults_count INTEGER NOT NULL DEFAULT 1,
    children_count INTEGER NOT NULL DEFAULT 0,
    eligibility_status TEXT NOT NULL DEFAULT 'not_specified'
        CHECK (eligibility_status IN ('eligible', 'not_eligible', 'not_specified', 'requires_insurer_confirmation')),
    applicable_variants TEXT NULL,
    conditions TEXT NULL,
    source_document_id UUID NULL REFERENCES public.product_documents(id) ON DELETE SET NULL,
    source_page INTEGER NULL,
    supporting_text TEXT NULL,
    extracted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    verification_status TEXT NOT NULL DEFAULT 'pending_review'
        CHECK (verification_status IN ('pending_review', 'verified', 'edited', 'rejected')),
    CONSTRAINT uq_version_family_combo UNIQUE (product_version_id, combination_code)
);
CREATE INDEX IF NOT EXISTS idx_pfc_version ON public.product_family_combinations (product_version_id);

-- 8. Optional Benefits & Add-ons (distinct from base benefits)
CREATE TABLE IF NOT EXISTS public.product_addons (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    product_version_id UUID NOT NULL REFERENCES public.product_versions(id) ON DELETE CASCADE,
    addon_name TEXT NOT NULL,
    description TEXT NULL,
    benefit_provided TEXT NULL,
    conditions TEXT NULL,
    applicable_variants TEXT NULL,
    included_automatically BOOLEAN NOT NULL DEFAULT FALSE,
    is_optional BOOLEAN NOT NULL DEFAULT TRUE,
    additional_premium_required BOOLEAN NOT NULL DEFAULT TRUE,
    addon_uin TEXT NULL,
    source_document_id UUID NULL REFERENCES public.product_documents(id) ON DELETE SET NULL,
    source_page INTEGER NULL,
    supporting_text TEXT NULL,
    extracted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    verification_status TEXT NOT NULL DEFAULT 'pending_review'
        CHECK (verification_status IN ('pending_review', 'verified', 'edited', 'rejected'))
);
CREATE INDEX IF NOT EXISTS idx_paddon_version ON public.product_addons (product_version_id);

-- 9. Financial Limits & Restrictions (numeric values + units + conditions)
CREATE TABLE IF NOT EXISTS public.product_financial_limits (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    product_version_id UUID NOT NULL REFERENCES public.product_versions(id) ON DELETE CASCADE,
    limit_type TEXT NOT NULL,
    limit_name TEXT NOT NULL,
    numeric_amount NUMERIC NULL,
    currency TEXT NOT NULL DEFAULT 'INR',
    unit TEXT NULL,
    percentage NUMERIC NULL,
    applicable_variant TEXT NULL,
    conditions TEXT NULL,
    source_document_id UUID NULL REFERENCES public.product_documents(id) ON DELETE SET NULL,
    source_page INTEGER NULL,
    supporting_text TEXT NULL,
    extracted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    verification_status TEXT NOT NULL DEFAULT 'pending_review'
        CHECK (verification_status IN ('pending_review', 'verified', 'edited', 'rejected'))
);
CREATE INDEX IF NOT EXISTS idx_pfl_version ON public.product_financial_limits (product_version_id);

-- 10. Official Premium Rates & Illustrations (quotation-engine ready)
CREATE TABLE IF NOT EXISTS public.product_premium_rates (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    product_version_id UUID NOT NULL REFERENCES public.product_versions(id) ON DELETE CASCADE,
    rate_type TEXT NOT NULL DEFAULT 'not_available'
        CHECK (rate_type IN ('actual_rate', 'illustrative_premium', 'discount_rule', 'calculation_rule', 'not_available')),
    premium_amount NUMERIC NULL,
    currency TEXT NOT NULL DEFAULT 'INR',
    premium_frequency TEXT NULL,
    policy_tenure TEXT NULL,
    age_band TEXT NULL,
    insured_composition TEXT NULL,
    sum_insured TEXT NULL,
    variant TEXT NULL,
    geographical_zone TEXT NULL,
    addons_included TEXT NULL,
    deductible TEXT NULL,
    co_payment TEXT NULL,
    discounts_applied TEXT NULL,
    taxes_info TEXT NULL,
    applicable_conditions TEXT NULL,
    quote_required BOOLEAN NOT NULL DEFAULT TRUE,
    source_document_id UUID NULL REFERENCES public.product_documents(id) ON DELETE SET NULL,
    source_page INTEGER NULL,
    supporting_text TEXT NULL,
    extracted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    verification_status TEXT NOT NULL DEFAULT 'pending_review'
        CHECK (verification_status IN ('pending_review', 'verified', 'edited', 'rejected'))
);
CREATE INDEX IF NOT EXISTS idx_pprate_version ON public.product_premium_rates (product_version_id);

-- 11. Discounts & Renewal Benefits
CREATE TABLE IF NOT EXISTS public.product_discounts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    product_version_id UUID NOT NULL REFERENCES public.product_versions(id) ON DELETE CASCADE,
    discount_name TEXT NOT NULL,
    discount_type TEXT NULL,
    discount_percentage NUMERIC NULL,
    conditions TEXT NULL,
    policy_year TEXT NULL,
    applicable_variant TEXT NULL,
    source_document_id UUID NULL REFERENCES public.product_documents(id) ON DELETE SET NULL,
    source_page INTEGER NULL,
    supporting_text TEXT NULL,
    extracted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    verification_status TEXT NOT NULL DEFAULT 'pending_review'
        CHECK (verification_status IN ('pending_review', 'verified', 'edited', 'rejected'))
);
CREATE INDEX IF NOT EXISTS idx_pdisc_version ON public.product_discounts (product_version_id);

-- 12. Suitability & Customer Profiles
CREATE TABLE IF NOT EXISTS public.product_suitability_profiles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    product_version_id UUID NOT NULL REFERENCES public.product_versions(id) ON DELETE CASCADE,
    customer_profile TEXT NOT NULL,
    relevance_reason TEXT NOT NULL,
    relevant_features TEXT NULL,
    restrictions TEXT NULL,
    basis_type TEXT NOT NULL DEFAULT 'brochure_supported'
        CHECK (basis_type IN ('brochure_supported', 'ai_recommendation')),
    source_document_id UUID NULL REFERENCES public.product_documents(id) ON DELETE SET NULL,
    source_page INTEGER NULL,
    supporting_text TEXT NULL,
    extracted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    verification_status TEXT NOT NULL DEFAULT 'pending_review'
        CHECK (verification_status IN ('pending_review', 'verified', 'edited', 'rejected'))
);
CREATE INDEX IF NOT EXISTS idx_psuit_version ON public.product_suitability_profiles (product_version_id);
