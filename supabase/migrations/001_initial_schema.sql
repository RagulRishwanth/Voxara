-- ============================================================================
-- InsureVoice — Supabase PostgreSQL Initial Schema Migration
-- Run this SQL in your Supabase SQL Editor or via Supabase CLI migrations.
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ----------------------------------------------------------------------------
-- 1. Customers
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.customers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    agent_id UUID NULL, -- Maps to auth.users(id) when Supabase Auth is active
    name TEXT NOT NULL,
    phone TEXT NULL,
    email TEXT NULL,
    age INTEGER NULL CHECK (age IS NULL OR (age >= 0 AND age <= 120)),
    location TEXT NULL,
    family_size INTEGER NULL CHECK (family_size IS NULL OR (family_size >= 1 AND family_size <= 50)),
    notes TEXT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_customers_name ON public.customers (LOWER(name));
CREATE INDEX IF NOT EXISTS idx_customers_phone ON public.customers (phone);
CREATE INDEX IF NOT EXISTS idx_customers_agent_id ON public.customers (agent_id);
CREATE INDEX IF NOT EXISTS idx_customers_created_at ON public.customers (created_at DESC);

-- ----------------------------------------------------------------------------
-- 2. Meetings
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.meetings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    agent_id UUID NULL,
    customer_id UUID NOT NULL REFERENCES public.customers(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    meeting_date TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    duration_seconds INTEGER NOT NULL DEFAULT 0 CHECK (duration_seconds >= 0),
    language TEXT NOT NULL DEFAULT 'ta-IN',
    recording_status TEXT NOT NULL DEFAULT 'ready'
        CHECK (recording_status IN ('ready', 'recording', 'paused', 'uploaded', 'failed', 'cancelled')),
    processing_status TEXT NOT NULL DEFAULT 'pending'
        CHECK (processing_status IN (
            'pending',
            'uploading_audio',
            'transcribing',
            'analyzing',
            'extracting_requirements',
            'generating_insights',
            'preparing_report',
            'completed',
            'failed'
        )),
    failed_stage TEXT NULL,
    error_message TEXT NULL,
    consent_confirmed BOOLEAN NOT NULL DEFAULT FALSE,
    consent_confirmed_at TIMESTAMPTZ NULL,
    audio_storage_path TEXT NULL,
    audio_mime_type TEXT NULL,
    audio_filename TEXT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_meetings_customer_id ON public.meetings (customer_id);
CREATE INDEX IF NOT EXISTS idx_meetings_agent_id ON public.meetings (agent_id);
CREATE INDEX IF NOT EXISTS idx_meetings_date ON public.meetings (meeting_date DESC);
CREATE INDEX IF NOT EXISTS idx_meetings_processing_status ON public.meetings (processing_status);

-- ----------------------------------------------------------------------------
-- 3. Transcripts
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.transcripts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    meeting_id UUID NOT NULL UNIQUE REFERENCES public.meetings(id) ON DELETE CASCADE,
    original_transcript TEXT NOT NULL,
    edited_transcript TEXT NULL,
    language_code TEXT NOT NULL DEFAULT 'ta-IN',
    provider TEXT NOT NULL DEFAULT 'Sarvam Saaras v4',
    transcription_mode TEXT NOT NULL DEFAULT 'codemix',
    diarized_segments JSONB NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_transcripts_meeting_id ON public.transcripts (meeting_id);

-- ----------------------------------------------------------------------------
-- 4. Meeting Intelligence
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.meeting_intelligence (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    meeting_id UUID NOT NULL UNIQUE REFERENCES public.meetings(id) ON DELETE CASCADE,
    structured_json JSONB NOT NULL,
    agent_approved BOOLEAN NOT NULL DEFAULT FALSE,
    approved_at TIMESTAMPTZ NULL,
    model_used TEXT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_meeting_intelligence_meeting_id ON public.meeting_intelligence (meeting_id);
CREATE INDEX IF NOT EXISTS idx_meeting_intelligence_buying_intent
    ON public.meeting_intelligence ((structured_json->'buying_intent'->>'level'));

-- ----------------------------------------------------------------------------
-- 5. Follow-ups
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.followups (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    meeting_id UUID NOT NULL REFERENCES public.meetings(id) ON DELETE CASCADE,
    customer_id UUID NOT NULL REFERENCES public.customers(id) ON DELETE CASCADE,
    message TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'sent', 'completed', 'dismissed')),
    scheduled_at TIMESTAMPTZ NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_followups_customer_id ON public.followups (customer_id);
CREATE INDEX IF NOT EXISTS idx_followups_meeting_id ON public.followups (meeting_id);
CREATE INDEX IF NOT EXISTS idx_followups_status ON public.followups (status);

-- ----------------------------------------------------------------------------
-- 6. Reports (PDF Metadata)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.reports (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    meeting_id UUID NOT NULL REFERENCES public.meetings(id) ON DELETE CASCADE,
    customer_id UUID NOT NULL REFERENCES public.customers(id) ON DELETE CASCADE,
    filename TEXT NOT NULL DEFAULT 'Final_Belief_Pitch_Deck.pdf',
    storage_path TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'ready'
        CHECK (status IN ('generating', 'ready', 'failed')),
    file_size_bytes BIGINT NULL,
    generated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_reports_meeting_id ON public.reports (meeting_id);
CREATE INDEX IF NOT EXISTS idx_reports_customer_id ON public.reports (customer_id);
CREATE INDEX IF NOT EXISTS idx_reports_generated_at ON public.reports (generated_at DESC);

-- ----------------------------------------------------------------------------
-- Updated-At Trigger Helper
-- ----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DO $$
DECLARE
    tbl TEXT;
BEGIN
    FOREACH tbl IN ARRAY ARRAY['customers', 'meetings', 'transcripts', 'meeting_intelligence', 'followups']
    LOOP
        EXECUTE format('DROP TRIGGER IF EXISTS trg_%I_updated_at ON public.%I;', tbl, tbl);
        EXECUTE format(
            'CREATE TRIGGER trg_%I_updated_at BEFORE UPDATE ON public.%I FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();',
            tbl, tbl
        );
    END LOOP;
END;
$$;

-- ----------------------------------------------------------------------------
-- Row Level Security (RLS)
-- Enabled for authenticated Supabase users. Backend service-role bypasses RLS
-- and enforces agent_id filtering in application layer.
-- ----------------------------------------------------------------------------
ALTER TABLE public.customers ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.meetings ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.transcripts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.meeting_intelligence ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.followups ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.reports ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS customers_agent_policy ON public.customers;
CREATE POLICY customers_agent_policy ON public.customers
    FOR ALL USING (auth.uid() = agent_id)
    WITH CHECK (auth.uid() = agent_id);

DROP POLICY IF EXISTS meetings_agent_policy ON public.meetings;
CREATE POLICY meetings_agent_policy ON public.meetings
    FOR ALL USING (auth.uid() = agent_id)
    WITH CHECK (auth.uid() = agent_id);

DROP POLICY IF EXISTS transcripts_agent_policy ON public.transcripts;
CREATE POLICY transcripts_agent_policy ON public.transcripts
    FOR ALL USING (
        EXISTS (
            SELECT 1 FROM public.meetings m
            WHERE m.id = transcripts.meeting_id
              AND m.agent_id = auth.uid()
        )
    );

DROP POLICY IF EXISTS intelligence_agent_policy ON public.meeting_intelligence;
CREATE POLICY intelligence_agent_policy ON public.meeting_intelligence
    FOR ALL USING (
        EXISTS (
            SELECT 1 FROM public.meetings m
            WHERE m.id = meeting_intelligence.meeting_id
              AND m.agent_id = auth.uid()
        )
    );

DROP POLICY IF EXISTS followups_agent_policy ON public.followups;
CREATE POLICY followups_agent_policy ON public.followups
    FOR ALL USING (
        EXISTS (
            SELECT 1 FROM public.meetings m
            WHERE m.id = followups.meeting_id
              AND m.agent_id = auth.uid()
        )
    );

DROP POLICY IF EXISTS reports_agent_policy ON public.reports;
CREATE POLICY reports_agent_policy ON public.reports
    FOR ALL USING (
        EXISTS (
            SELECT 1 FROM public.meetings m
            WHERE m.id = reports.meeting_id
              AND m.agent_id = auth.uid()
        )
    );

-- ----------------------------------------------------------------------------
-- Private Storage Bucket for PDF Reports (and temporary audio when enabled)
-- ----------------------------------------------------------------------------
INSERT INTO storage.buckets (id, name, public)
VALUES ('insurevoice-assets', 'insurevoice-assets', FALSE)
ON CONFLICT (id) DO NOTHING;
