-- ============================================================================
-- InsureVoice — Migration 006: Per-User Custom Voice (STT) & LLM Providers
-- Allows users who prefer providers other than default Sarvam AI / Google Gemini
-- to store encrypted custom provider credentials and toggle them active.
-- ============================================================================

CREATE TABLE IF NOT EXISTS public.user_custom_providers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('voice', 'llm')),
    provider_name TEXT NOT NULL,
    base_url TEXT NULL,
    model_name TEXT NULL,
    encrypted_api_key TEXT NOT NULL,
    masked_key TEXT NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    connection_status TEXT NOT NULL DEFAULT 'saved_unverified'
        CHECK (connection_status IN (
            'not_configured',
            'saved_unverified',
            'connected',
            'invalid_api_key',
            'authentication_failed',
            'provider_unavailable',
            'connection_error'
        )),
    status_message TEXT NULL,
    last_verified_at TIMESTAMPTZ NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_user_custom_provider_role UNIQUE (user_id, role)
);

CREATE INDEX IF NOT EXISTS idx_ucp_user ON public.user_custom_providers (user_id);
