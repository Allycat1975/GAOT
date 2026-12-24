-- 000013_audit.sql
-- Audit events (Build Bible §32).
-- Audit events are append-only and may not be edited or deleted through
-- ordinary application APIs.

CREATE TABLE audit.events (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id uuid NOT NULL REFERENCES org.organisations(id) ON DELETE RESTRICT,
    actor_type text NOT NULL,
    actor_id uuid NOT NULL,
    action text NOT NULL,
    resource_type text NOT NULL,
    resource_id uuid NOT NULL,
    request_id uuid,
    workflow_run_id uuid,
    agent_run_id uuid,
    metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX audit_events_org_idx ON audit.events (organisation_id, created_at);
