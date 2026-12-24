-- 000024_run_status_breadth.sql
-- Let mycelium.runs record the outcome the PRD's run/fail actually produces.
--
-- 000015 constrained runs.status to five values whose only terminal members
-- were FAILED and CANCELLED. The PRD's run/fail has five *outcomes* - FAILED,
-- TIMEOUT, BLOCKED, REFUSED, CANCELLED - so three of them could not be stored
-- and every one of them was written as FAILED, with the real outcome surviving
-- only inside an audit payload. A run that timed out was then
-- indistinguishable from one that failed, and "how many runs timed out" was
-- unanswerable from canonical state.
--
-- This file widens the domain. It removes no value, so every row the old
-- constraint accepted the new one accepts too; the replacement is a strict
-- superset and no existing row can be invalidated by the validating ADD
-- CONSTRAINT. A data migration is unnecessary because the three new values
-- were unstorable: a row holding one of them cannot exist to be rewritten.
--
-- work_units needed no change: 000015 already admits BLOCKED, ESCALATED and
-- CANCELLED, which are the states the escalation and fail paths write. The
-- precondition is asserted below rather than assumed, so if a future edit to
-- 000015 drops one of them this migration fails loudly instead of leaving a
-- service that cannot record an escalation.

-- Constraint names are the ones PostgreSQL generated for 000015's inline
-- CHECKs, confirmed against pg_constraint (runs_status_check on the column,
-- runs_check on the table-level completion rule).
ALTER TABLE mycelium.runs DROP CONSTRAINT IF EXISTS runs_status_check;

-- Superset of ('QUEUED','RUNNING','SUCCEEDED','FAILED','CANCELLED').
ALTER TABLE mycelium.runs
    ADD CONSTRAINT runs_status_check CHECK (
        status IN ('QUEUED', 'RUNNING', 'SUCCEEDED', 'FAILED', 'TIMEOUT', 'BLOCKED', 'REFUSED', 'CANCELLED')
    );

-- The completion rule has to widen with the status domain, or a TIMEOUT /
-- BLOCKED / REFUSED row could not carry completed_at: the old equivalence
-- demanded completed_at IS NULL for exactly the rows this migration makes
-- storable. Terminal means "the run will not proceed", which is what the
-- receipt and lease-expiry paths rely on.
ALTER TABLE mycelium.runs DROP CONSTRAINT IF EXISTS runs_check;

ALTER TABLE mycelium.runs
    ADD CONSTRAINT runs_check CHECK (
        (status IN ('SUCCEEDED', 'FAILED', 'TIMEOUT', 'BLOCKED', 'REFUSED', 'CANCELLED')) = (completed_at IS NOT NULL)
    );

-- Precondition for the escalation and fail paths, asserted not assumed.
DO $$
DECLARE
    missing text;
BEGIN
    SELECT string_agg(v, ', ') INTO missing
    FROM unnest(ARRAY['BLOCKED', 'ESCALATED', 'CANCELLED']) AS v
    WHERE NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'mycelium.work_units'::regclass
          AND conname = 'work_units_status_check'
          AND pg_get_constraintdef(oid) LIKE '%''' || v || '''%'
    );

    IF missing IS NOT NULL THEN
        RAISE EXCEPTION 'mycelium.work_units.status is missing required values: %', missing;
    END IF;
END;
$$;

-- The runner (packages/database/src/migrate.ts) already wraps each file in a
-- single transaction, so this file does not open its own.
