-- 000023_harness_contract.sql
-- Make the GAOT harness contract expressible in canonical state: an exclusive
-- lease on a work unit, a recordable stop, a two-party escalation, many
-- artefacts per run, budget reservations, and command idempotency.
--
-- Additive only (PRD §2). No column is dropped and no status is removed. The
-- single constraint change relaxes evidence uniqueness from per-tenant to
-- per-run, so that the same artefact content may legitimately appear in two
-- runs; it tightens nothing.

-- work_units: lease (PRD §3.1). The previous holder of an expired lease is
-- recorded in mycelium.run_receipts (kind = 'LEASE_EXPIRED'), so takeover is
-- auditable rather than silent.
--
-- leased_by_agent_id is deliberately not a foreign key to agents.instances: the
-- lease is a claim held by an executing agent, and the column is written from
-- requestedBy.id, so a HUMAN or SYSTEM caller would land a non-agent id in an
-- agent column. The store therefore refuses a non-AGENT claim
-- (claim requires an AGENT actor) and only an AGENT can hold the lease;
-- run/fail is the one command a non-agent operator may issue, and it needs no
-- lease to do so. Keeping this a plain uuid (rather than a FK) also lets a lease
-- be released to NULL when the run it authorised stops.
ALTER TABLE mycelium.work_units
    ADD COLUMN IF NOT EXISTS leased_by_agent_id uuid NULL,
    ADD COLUMN IF NOT EXISTS lease_expires_at timestamptz NULL,
    ADD COLUMN IF NOT EXISTS lease_token uuid NULL;

-- escalations (PRD §3.3 / §3.4). Answering is a two-party act: the asking actor
-- may never answer its own escalation, which the service refuses and this table
-- makes visible (asked_by_* and answered_by_* are recorded separately).
--
-- question is measured after trim, per the repo's non-empty convention
-- (000015 intents.text, 000019 source_reference): a whitespace-only question is
-- not a question, and the PRD's own "required, non-empty" wording says so.
CREATE TABLE IF NOT EXISTS mycelium.escalations (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id uuid NOT NULL REFERENCES org.organisations(id) ON DELETE RESTRICT,
    work_unit_id uuid NOT NULL,
    run_id uuid NOT NULL,
    question text NOT NULL CHECK (length(trim(question)) BETWEEN 1 AND 4000),
    status text NOT NULL CHECK (status IN ('PENDING', 'ANSWERED', 'CLOSED')),
    asked_by_actor_type text NOT NULL,
    asked_by_actor_id uuid NOT NULL,
    answer text,
    answered_by_actor_type text,
    answered_by_actor_id uuid,
    asked_at timestamptz NOT NULL DEFAULT now(),
    answered_at timestamptz
);

-- per-run receipts: licence / budget / timeout / rollback / lease expiry
-- (PRD §3.2). status is unconstrained on purpose: the receipt records what the
-- harness observed, and a closed enum here would refuse a true observation.
CREATE TABLE IF NOT EXISTS mycelium.run_receipts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id uuid NOT NULL REFERENCES org.organisations(id) ON DELETE RESTRICT,
    run_id uuid NOT NULL,
    work_unit_id uuid NOT NULL,
    kind text NOT NULL CHECK (kind IN ('LICENCE', 'BUDGET', 'TIMEOUT', 'ROLLBACK', 'LEASE_EXPIRED')),
    status text NOT NULL,
    payload jsonb NOT NULL DEFAULT '{}'::jsonb,
    recorded_at timestamptz NOT NULL DEFAULT now()
);

-- evidence: per-run uniqueness (PRD §3.5 / §6).
--
-- kind and run_id were created by 000015 (kind NOT NULL, run_id nullable), so
-- both ALTERs below are no-ops on a schema that ran 000015. They are kept with
-- IF NOT EXISTS so this file states the preconditions it relies on instead of
-- assuming them.
ALTER TABLE mycelium.evidence ADD COLUMN IF NOT EXISTS kind text NULL;
ALTER TABLE mycelium.evidence ADD COLUMN IF NOT EXISTS run_id uuid NULL;

-- The name is the one PostgreSQL generated for the inline UNIQUE
-- (organisation_id, content_hash) in 000015, confirmed against pg_constraint.
-- Dropping it also drops the backing index. Nothing depends on it: the only
-- foreign keys into evidence reference the primary key (mycelium.memory_records
-- .evidence_id), not this constraint, so no cascading dependency is orphaned.
ALTER TABLE mycelium.evidence
    DROP CONSTRAINT IF EXISTS evidence_organisation_id_content_hash_key;

-- Many artefacts per run, at most one per (run, kind, content_hash). Evidence
-- rows with a NULL run_id predate this contract; in a btree unique index NULLs
-- are distinct, so those rows keep their historical duplicate tolerance rather
-- than blocking the relaxed index.
CREATE UNIQUE INDEX IF NOT EXISTS evidence_run_kind_content_uq
    ON mycelium.evidence (organisation_id, run_id, kind, content_hash);

-- budget reservations (PRD §3.6). Expiry is a recorded status, never a delete,
-- so spend stays legible after the window closes.
CREATE TABLE IF NOT EXISTS mycelium.budget_reservations (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id uuid NOT NULL REFERENCES org.organisations(id) ON DELETE RESTRICT,
    work_unit_id uuid NOT NULL,
    window_seconds integer NOT NULL,
    units bigint NOT NULL CHECK (units >= 0),
    status text NOT NULL CHECK (status IN ('ACTIVE', 'SETTLED', 'EXPIRED')),
    expires_at timestamptz NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

-- command idempotency (PRD §4). The primary key is the idempotency scope: one
-- key per tenant, holding the original receipt so a replay returns the first
-- receipt instead of repeating the effect. payload_hash is stored so that the
-- same key with a different request is refused (409 idempotency_key_reuse)
-- rather than answered with a receipt for someone else's request.
CREATE TABLE IF NOT EXISTS mycelium.command_idempotency (
    organisation_id uuid NOT NULL REFERENCES org.organisations(id) ON DELETE RESTRICT,
    idempotency_key text NOT NULL,
    command_type text NOT NULL,
    payload_hash text NOT NULL,
    receipt jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (organisation_id, idempotency_key)
);

-- Read paths this migration must not leave unindexed: pending escalations for
-- /v1/health, receipts for one run, and the reserved+used sum for one unit's
-- budget window.
CREATE INDEX IF NOT EXISTS mycelium_escalations_org_status_idx
    ON mycelium.escalations (organisation_id, status, asked_at DESC);
CREATE INDEX IF NOT EXISTS mycelium_run_receipts_run_idx
    ON mycelium.run_receipts (run_id, recorded_at DESC);
CREATE INDEX IF NOT EXISTS mycelium_budget_reservations_window_idx
    ON mycelium.budget_reservations (organisation_id, work_unit_id, status);

-- Tenant isolation for the new tables, following 000022 exactly: every new
-- table carries organisation_id, so the standard predicate applies. work_units
-- already has tenant_isolation from 000022 and its new lease columns inherit it.
DO $$
DECLARE
    t text;
BEGIN
    FOREACH t IN ARRAY ARRAY[
        'mycelium.escalations',
        'mycelium.run_receipts',
        'mycelium.budget_reservations',
        'mycelium.command_idempotency'
    ] LOOP
        EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY', t);
        IF NOT EXISTS (
            SELECT 1 FROM pg_policies
            WHERE schemaname = split_part(t, '.', 1)
              AND tablename = split_part(t, '.', 2)
              AND policyname = 'tenant_isolation'
        ) THEN
            EXECUTE format(
                'CREATE POLICY tenant_isolation ON %s USING (organisation_id = current_organisation_id()) WITH CHECK (organisation_id = current_organisation_id())',
                t
            );
        END IF;
    END LOOP;
END;
$$;
