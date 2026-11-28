-- ============================================================================
-- InsureVoice — Migration 002: Customer-Wise Automatic Meeting Numbering,
-- Report Approval States, Transcript Integrity, and Privacy Modes
-- Safe to run multiple times (idempotent). Does NOT delete existing data.
-- ============================================================================

-- 1. Track permanent historical meeting sequence per customer (never reuses deleted numbers)
ALTER TABLE public.customers
    ADD COLUMN IF NOT EXISTS last_meeting_number INTEGER NOT NULL DEFAULT 0;

-- 2. Add customer-scoped meeting_number to meetings
ALTER TABLE public.meetings
    ADD COLUMN IF NOT EXISTS meeting_number INTEGER;

-- 3. Backfill meeting_number for any existing historical meetings per customer
WITH numbered AS (
    SELECT
        id,
        customer_id,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY meeting_date ASC, created_at ASC, id ASC
        ) AS seq_num
    FROM public.meetings
    WHERE meeting_number IS NULL OR meeting_number <= 0
),
existing_max AS (
    SELECT customer_id, COALESCE(MAX(meeting_number), 0) AS max_num
    FROM public.meetings
    WHERE meeting_number IS NOT NULL AND meeting_number > 0
    GROUP BY customer_id
)
UPDATE public.meetings m
SET meeting_number = COALESCE(em.max_num, 0) + n.seq_num
FROM numbered n
LEFT JOIN existing_max em ON em.customer_id = n.customer_id
WHERE m.id = n.id;

-- Sync customers.last_meeting_number with historical max
UPDATE public.customers c
SET last_meeting_number = GREATEST(
    COALESCE(c.last_meeting_number, 0),
    COALESCE((SELECT MAX(m.meeting_number) FROM public.meetings m WHERE m.customer_id = c.id), 0)
);

-- Enforce NOT NULL and unique (customer_id, meeting_number)
ALTER TABLE public.meetings
    ALTER COLUMN meeting_number SET NOT NULL;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'uq_meetings_customer_meeting_number'
    ) THEN
        ALTER TABLE public.meetings
            ADD CONSTRAINT uq_meetings_customer_meeting_number UNIQUE (customer_id, meeting_number);
    END IF;
END;
$$;

CREATE INDEX IF NOT EXISTS idx_meetings_customer_number
    ON public.meetings (customer_id, meeting_number DESC);

-- 4. Concurrency-safe RPC function to allocate next meeting number per customer
CREATE OR REPLACE FUNCTION public.allocate_customer_meeting_number(p_customer_id UUID)
RETURNS INTEGER AS $$
DECLARE
    v_next INTEGER;
BEGIN
    -- Lock the customer row to prevent duplicate numbers under concurrent requests
    UPDATE public.customers
    SET last_meeting_number = GREATEST(
            COALESCE(last_meeting_number, 0),
            COALESCE((SELECT MAX(meeting_number) FROM public.meetings WHERE customer_id = p_customer_id), 0)
        ) + 1
    WHERE id = p_customer_id
    RETURNING last_meeting_number INTO v_next;

    IF v_next IS NULL THEN
        RAISE EXCEPTION 'Customer % not found', p_customer_id;
    END IF;

    RETURN v_next;
END;
$$ LANGUAGE plpgsql;

-- 5. Transcript integrity columns (original + advisor-corrected + normalized + analysis source)
ALTER TABLE public.transcripts
    ADD COLUMN IF NOT EXISTS normalized_transcript TEXT NULL;

ALTER TABLE public.transcripts
    ADD COLUMN IF NOT EXISTS analysis_transcript_source TEXT NOT NULL DEFAULT 'original';

-- 6. Explicit per-meeting approval state on meeting_intelligence
ALTER TABLE public.meeting_intelligence
    ADD COLUMN IF NOT EXISTS approval_status TEXT NOT NULL DEFAULT 'pending_advisor_review';

UPDATE public.meeting_intelligence
SET approval_status = CASE WHEN agent_approved THEN 'approved' ELSE 'pending_advisor_review' END
WHERE approval_status IS NULL OR approval_status = '';

-- 7. Reports: associate meeting_number, approval_status, and privacy_mode
ALTER TABLE public.reports
    ADD COLUMN IF NOT EXISTS meeting_number INTEGER NULL;

ALTER TABLE public.reports
    ADD COLUMN IF NOT EXISTS approval_status TEXT NOT NULL DEFAULT 'pending_advisor_review';

ALTER TABLE public.reports
    ADD COLUMN IF NOT EXISTS privacy_mode TEXT NOT NULL DEFAULT 'internal';

-- Backfill meeting_number on existing reports
UPDATE public.reports r
SET meeting_number = m.meeting_number
FROM public.meetings m
WHERE r.meeting_id = m.id
  AND (r.meeting_number IS NULL OR r.meeting_number <= 0);
