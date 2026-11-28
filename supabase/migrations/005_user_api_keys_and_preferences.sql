-- ============================================================================
-- InsureVoice — Migration 005: Per-User Encrypted API Keys & Theme Preferences
-- Stores encrypted Sarvam AI and Google Gemini credentials per authenticated
-- user (NEVER plain-text) plus persisted Light/Dark theme preference.
-- ============================================================================

CREATE TABLE IF NOT EXISTS public.user_api_keys (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id TEXT NOT NULL,
    provider TEXT NOT NULL CHECK (provider IN ('sarvam', 'gemini')),
    encrypted_api_key TEXT NOT NULL,
    masked_key TEXT NOT NULL,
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
    CONSTRAINT uq_user_provider_api_key UNIQUE (user_id, provider)
);

CREATE INDEX IF NOT EXISTS idx_user_api_keys_user ON public.user_api_keys (user_id);

CREATE TABLE IF NOT EXISTS public.user_preferences (
    user_id TEXT PRIMARY KEY,
    theme TEXT NOT NULL DEFAULT 'light' CHECK (theme IN ('light', 'dark')),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
