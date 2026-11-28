-- Migration 007: Dual PDF Reports (Agent Internal Report + Customer Consultation Summary)
-- Preserves all existing report rows (defaulting them to 'agent') and enables storing
-- both an 'agent' PDF and a 'customer' PDF against the same meeting_id without duplicating meetings.

ALTER TABLE public.reports
    ADD COLUMN IF NOT EXISTS report_type TEXT NOT NULL DEFAULT 'agent'
    CHECK (report_type IN ('agent', 'customer'));

CREATE INDEX IF NOT EXISTS idx_reports_meeting_type
    ON public.reports (meeting_id, report_type);
