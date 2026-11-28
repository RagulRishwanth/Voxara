-- ============================================================================
-- InsureVoice — Migration 003: Structured Insurance Product Intelligence
-- Relational database source of truth (NO RAG, NO vector database).
-- Preserves all existing customer, meeting, transcript, intelligence, and report data.
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ----------------------------------------------------------------------------
-- 1. Insurers
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.insurers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL UNIQUE,
    official_website TEXT NOT NULL,
    allowed_domains TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'inactive')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 2. Insurance Products
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.insurance_products (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    insurer_id UUID NOT NULL REFERENCES public.insurers(id) ON DELETE CASCADE,
    product_name TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'Family Floater Health Insurance',
    product_type TEXT NOT NULL DEFAULT 'Retail Family Floater',
    current_version_id UUID NULL,
    status TEXT NOT NULL DEFAULT 'active'
        CHECK (status IN ('active', 'withdrawn', 'discontinued', 'pending_review')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_insurer_product_name UNIQUE (insurer_id, product_name)
);

CREATE INDEX IF NOT EXISTS idx_insurance_products_insurer ON public.insurance_products (insurer_id);
CREATE INDEX IF NOT EXISTS idx_insurance_products_category ON public.insurance_products (category);
CREATE INDEX IF NOT EXISTS idx_insurance_products_status ON public.insurance_products (status);

-- ----------------------------------------------------------------------------
-- 3. Product Versions
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.product_versions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    product_id UUID NOT NULL REFERENCES public.insurance_products(id) ON DELETE CASCADE,
    uin TEXT NULL,
    variant TEXT NULL,
    version TEXT NOT NULL DEFAULT '1.0',
    effective_from DATE NULL,
    effective_to DATE NULL,
    approval_status TEXT NOT NULL DEFAULT 'pending_review'
        CHECK (approval_status IN ('pending_review', 'approved', 'rejected', 'superseded')),
    verified_at TIMESTAMPTZ NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_product_versions_product ON public.product_versions (product_id);
CREATE INDEX IF NOT EXISTS idx_product_versions_uin ON public.product_versions (uin);
CREATE INDEX IF NOT EXISTS idx_product_versions_approval ON public.product_versions (approval_status);

-- ----------------------------------------------------------------------------
-- 4. Product Documents (Original Official PDFs)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.product_documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    product_version_id UUID NOT NULL REFERENCES public.product_versions(id) ON DELETE CASCADE,
    document_name TEXT NOT NULL,
    document_type TEXT NOT NULL DEFAULT 'brochure'
        CHECK (document_type IN ('brochure', 'prospectus', 'policy_wording', 'cis', 'premium_table', 'benefit_illustration', 'other')),
    source_url TEXT NULL,
    local_storage_path TEXT NOT NULL,
    checksum TEXT NOT NULL,
    retrieved_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    page_count INTEGER NOT NULL DEFAULT 0,
    extraction_status TEXT NOT NULL DEFAULT 'uploaded'
        CHECK (extraction_status IN ('uploaded', 'extracting', 'extracted', 'failed')),
    extraction_error TEXT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_product_version_checksum UNIQUE (product_version_id, checksum)
);

CREATE INDEX IF NOT EXISTS idx_product_documents_version ON public.product_documents (product_version_id);
CREATE INDEX IF NOT EXISTS idx_product_documents_checksum ON public.product_documents (checksum);

-- ----------------------------------------------------------------------------
-- 5. Product Benefits (Source-Traceable)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.product_benefits (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    product_version_id UUID NOT NULL REFERENCES public.product_versions(id) ON DELETE CASCADE,
    benefit_name TEXT NOT NULL,
    description TEXT NULL,
    conditions TEXT NULL,
    limits TEXT NULL,
    source_document_id UUID NULL REFERENCES public.product_documents(id) ON DELETE SET NULL,
    source_page INTEGER NULL,
    supporting_text TEXT NULL,
    extracted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    verification_status TEXT NOT NULL DEFAULT 'pending_review'
        CHECK (verification_status IN ('pending_review', 'verified', 'edited', 'rejected'))
);

CREATE INDEX IF NOT EXISTS idx_product_benefits_version ON public.product_benefits (product_version_id);

-- ----------------------------------------------------------------------------
-- 6. Product Eligibility
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.product_eligibility (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    product_version_id UUID NOT NULL REFERENCES public.product_versions(id) ON DELETE CASCADE,
    eligibility_type TEXT NOT NULL,
    value TEXT NULL,
    conditions TEXT NULL,
    source_document_id UUID NULL REFERENCES public.product_documents(id) ON DELETE SET NULL,
    source_page INTEGER NULL,
    supporting_text TEXT NULL,
    extracted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    verification_status TEXT NOT NULL DEFAULT 'pending_review'
        CHECK (verification_status IN ('pending_review', 'verified', 'edited', 'rejected'))
);

CREATE INDEX IF NOT EXISTS idx_product_eligibility_version ON public.product_eligibility (product_version_id);

-- ----------------------------------------------------------------------------
-- 7. Product Waiting Periods
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.product_waiting_periods (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    product_version_id UUID NOT NULL REFERENCES public.product_versions(id) ON DELETE CASCADE,
    waiting_period_type TEXT NOT NULL,
    duration TEXT NULL,
    applicable_conditions TEXT NULL,
    source_document_id UUID NULL REFERENCES public.product_documents(id) ON DELETE SET NULL,
    source_page INTEGER NULL,
    supporting_text TEXT NULL,
    extracted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    verification_status TEXT NOT NULL DEFAULT 'pending_review'
        CHECK (verification_status IN ('pending_review', 'verified', 'edited', 'rejected'))
);

CREATE INDEX IF NOT EXISTS idx_product_waiting_periods_version ON public.product_waiting_periods (product_version_id);

-- ----------------------------------------------------------------------------
-- 8. Product Exclusions & Limitations
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.product_exclusions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    product_version_id UUID NOT NULL REFERENCES public.product_versions(id) ON DELETE CASCADE,
    exclusion_name TEXT NOT NULL,
    description TEXT NULL,
    source_document_id UUID NULL REFERENCES public.product_documents(id) ON DELETE SET NULL,
    source_page INTEGER NULL,
    supporting_text TEXT NULL,
    extracted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    verification_status TEXT NOT NULL DEFAULT 'pending_review'
        CHECK (verification_status IN ('pending_review', 'verified', 'edited', 'rejected'))
);

CREATE INDEX IF NOT EXISTS idx_product_exclusions_version ON public.product_exclusions (product_version_id);

-- ----------------------------------------------------------------------------
-- 9. Product Premium Rules (Official Only — Never Fabricated)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.product_premium_rules (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    product_version_id UUID NOT NULL REFERENCES public.product_versions(id) ON DELETE CASCADE,
    pricing_basis TEXT NULL,
    age_band TEXT NULL,
    family_composition TEXT NULL,
    sum_insured TEXT NULL,
    policy_duration TEXT NULL,
    premium_amount NUMERIC NULL,
    currency TEXT NOT NULL DEFAULT 'INR',
    applicable_conditions TEXT NULL,
    source_document_id UUID NULL REFERENCES public.product_documents(id) ON DELETE SET NULL,
    source_page INTEGER NULL,
    supporting_text TEXT NULL,
    quote_required BOOLEAN NOT NULL DEFAULT TRUE,
    extracted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    verification_status TEXT NOT NULL DEFAULT 'pending_review'
        CHECK (verification_status IN ('pending_review', 'verified', 'edited', 'rejected'))
);

CREATE INDEX IF NOT EXISTS idx_product_premium_rules_version ON public.product_premium_rules (product_version_id);

-- ----------------------------------------------------------------------------
-- 10. Product Aliases (Deterministic Matching)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.product_aliases (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    product_id UUID NOT NULL REFERENCES public.insurance_products(id) ON DELETE CASCADE,
    alias TEXT NOT NULL,
    alias_type TEXT NOT NULL DEFAULT 'alias'
        CHECK (alias_type IN ('exact', 'alias', 'short_name', 'variant', 'uin', 'tamil_transliteration')),
    CONSTRAINT uq_product_alias UNIQUE (product_id, alias)
);

CREATE INDEX IF NOT EXISTS idx_product_aliases_lower ON public.product_aliases (LOWER(alias));

-- ----------------------------------------------------------------------------
-- 11. Product Extraction Reviews (Audit Trail)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.product_extraction_reviews (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    product_version_id UUID NOT NULL REFERENCES public.product_versions(id) ON DELETE CASCADE,
    review_status TEXT NOT NULL
        CHECK (review_status IN ('pending_review', 'approved', 'rejected', 'edited')),
    reviewer TEXT NOT NULL,
    reviewed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    notes TEXT NULL
);

CREATE INDEX IF NOT EXISTS idx_product_reviews_version ON public.product_extraction_reviews (product_version_id);

-- ----------------------------------------------------------------------------
-- 12. Meeting-Specific Product Mentions
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.meeting_product_mentions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    meeting_id UUID NOT NULL REFERENCES public.meetings(id) ON DELETE CASCADE,
    product_id UUID NOT NULL REFERENCES public.insurance_products(id) ON DELETE CASCADE,
    product_version_id UUID NULL REFERENCES public.product_versions(id) ON DELETE SET NULL,
    mention_count INTEGER NOT NULL DEFAULT 1,
    identification_status TEXT NOT NULL DEFAULT 'exact'
        CHECK (identification_status IN ('exact', 'alias', 'ambiguous', 'unverified')),
    customer_interest TEXT NOT NULL DEFAULT 'Not Enough Evidence'
        CHECK (customer_interest IN (
            'Positive Interest',
            'Conditional Interest',
            'Negative Reaction',
            'Neutral',
            'Undecided',
            'Not Enough Evidence'
        )),
    supporting_evidence TEXT NULL,
    recommended_follow_up TEXT NULL,
    premium_guidance TEXT NOT NULL DEFAULT 'Official personalised quotation required.',
    analysis_status TEXT NOT NULL DEFAULT 'completed',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_meeting_product_mention UNIQUE (meeting_id, product_id)
);

CREATE INDEX IF NOT EXISTS idx_meeting_product_mentions_meeting ON public.meeting_product_mentions (meeting_id);

-- ----------------------------------------------------------------------------
-- 13. Meeting-Specific Feature Reactions
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.meeting_feature_reactions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    meeting_id UUID NOT NULL REFERENCES public.meetings(id) ON DELETE CASCADE,
    product_id UUID NOT NULL REFERENCES public.insurance_products(id) ON DELETE CASCADE,
    feature_name TEXT NOT NULL,
    reaction TEXT NOT NULL DEFAULT 'Not Discussed'
        CHECK (reaction IN ('Positive', 'Negative', 'Neutral', 'Question / Clarification', 'Not Discussed')),
    evidence TEXT NULL,
    speaker_attribution TEXT NOT NULL DEFAULT 'unknown'
        CHECK (speaker_attribution IN ('customer', 'agent', 'unknown')),
    attribution_confidence TEXT NOT NULL DEFAULT 'low'
        CHECK (attribution_confidence IN ('high', 'medium', 'low')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_meeting_feature_reactions_meeting ON public.meeting_feature_reactions (meeting_id);

-- ----------------------------------------------------------------------------
-- 14. Meeting-Specific Product Objections
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.meeting_product_objections (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    meeting_id UUID NOT NULL REFERENCES public.meetings(id) ON DELETE CASCADE,
    product_id UUID NOT NULL REFERENCES public.insurance_products(id) ON DELETE CASCADE,
    objection_type TEXT NOT NULL,
    description TEXT NOT NULL,
    evidence TEXT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_meeting_product_objections_meeting ON public.meeting_product_objections (meeting_id);
