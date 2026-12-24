-- 000026_idempotency_actor_scope.sql
-- Two-phase, actor-scoped command idempotency (PRD §4).
--
-- 000023 recorded the receipt *after* the effect, scoped to
-- (organisation_id, idempotency_key). Two concurrent callers holding one key
-- both passed the lookup and both executed (a double `budget/reserve`), and one
-- actor's receipt was reachable under another actor's key. This migration gives
-- the table what the claim-before-effect pattern needs:
--
--   * actor_type/actor_id in the primary key, so two actors' identical keys are
--     independent rows and a lookup can only find the caller's own record;
--   * state/claimed_at, so a key is held from *before* the effect until the
--     receipt is written and a concurrent duplicate is refused while in flight;
--   * claimed_at also bounds the lease after which a dead claim may be taken
--     over, so one crashed request cannot hold a key for the whole window.
--
-- Rows written before this migration have no actor. They are kept (they still
-- carry a receipt) but can never match an actor-scoped lookup, so a key that
-- was in flight across the deploy is executed once more rather than replayed to
-- a guessed actor. They age out of the 24h retention window as before.

ALTER TABLE mycelium.command_idempotency
    ADD COLUMN IF NOT EXISTS actor_type text,
    ADD COLUMN IF NOT EXISTS actor_id text,
    ADD COLUMN IF NOT EXISTS state text NOT NULL DEFAULT 'COMPLETED',
    ADD COLUMN IF NOT EXISTS claimed_at timestamptz NOT NULL DEFAULT now(),
    ADD COLUMN IF NOT EXISTS completed_at timestamptz;

UPDATE mycelium.command_idempotency
   SET actor_type = 'LEGACY',
       actor_id = ''
 WHERE actor_type IS NULL
    OR actor_id IS NULL;

UPDATE mycelium.command_idempotency
   SET completed_at = created_at
 WHERE state = 'COMPLETED'
   AND completed_at IS NULL;

ALTER TABLE mycelium.command_idempotency
    ALTER COLUMN actor_type SET NOT NULL,
    ALTER COLUMN actor_id SET NOT NULL,
    -- A claim carries no receipt yet; only a completed row does.
    ALTER COLUMN receipt DROP NOT NULL;

-- The scope is not a tenant-wide key any more: it is one actor's key.
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'mycelium.command_idempotency'::regclass
          AND conname = 'command_idempotency_pkey'
    ) THEN
        ALTER TABLE mycelium.command_idempotency DROP CONSTRAINT command_idempotency_pkey;
    END IF;

    ALTER TABLE mycelium.command_idempotency
        ADD CONSTRAINT command_idempotency_pkey
        PRIMARY KEY (organisation_id, actor_type, actor_id, idempotency_key);

    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'mycelium.command_idempotency'::regclass
          AND conname = 'command_idempotency_state_shape'
    ) THEN
        ALTER TABLE mycelium.command_idempotency
            ADD CONSTRAINT command_idempotency_state_shape CHECK (
                (state = 'COMPLETED' AND receipt IS NOT NULL AND completed_at IS NOT NULL)
                OR (state = 'IN_PROGRESS' AND receipt IS NULL AND completed_at IS NULL)
            );
    END IF;
END;
$$;
