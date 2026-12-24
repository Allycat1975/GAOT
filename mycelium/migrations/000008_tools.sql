-- 000008_tools.sql
-- Capabilities, tool connections, tool actions, approval requests (Build Bible §22–§24).

CREATE TABLE tools.capabilities (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    key text NOT NULL UNIQUE,
    name text NOT NULL,
    description text NOT NULL,
    category text NOT NULL CHECK (category IN ('READ', 'WRITE_INTERNAL', 'EXTERNAL_ACTION', 'FINANCIAL', 'ADMINISTRATIVE')),
    risk_class text NOT NULL CHECK (risk_class IN ('R0', 'R1', 'R2', 'R3')),
    input_schema_ref text NOT NULL,
    output_schema_ref text NOT NULL,
    enabled boolean NOT NULL DEFAULT true
);

CREATE TABLE tools.connections (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id uuid NOT NULL REFERENCES org.organisations(id) ON DELETE RESTRICT,
    provider text NOT NULL,
    display_name text NOT NULL,
    supported_capability_keys text[] NOT NULL DEFAULT '{}',
    credential_reference text NOT NULL,
    status text NOT NULL CHECK (status IN ('ACTIVE', 'EXPIRED', 'REVOKED', 'ERROR')),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE tools.actions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id uuid NOT NULL REFERENCES org.organisations(id) ON DELETE RESTRICT,
    requested_by_actor_type text NOT NULL,
    requested_by_actor_id uuid NOT NULL,
    agent_run_id uuid NULL REFERENCES agents.runs(id) ON DELETE RESTRICT,
    task_id uuid NULL REFERENCES work.tasks(id) ON DELETE RESTRICT,
    project_id uuid NULL REFERENCES work.projects(id) ON DELETE RESTRICT,
    capability_key text NOT NULL,
    input jsonb NOT NULL,
    reason text NOT NULL,
    authority_manifest_hash text,
    idempotency_key text NOT NULL,
    status text NOT NULL CHECK (status IN ('REQUESTED', 'EVALUATING', 'DENIED', 'AWAITING_APPROVAL', 'AUTHORISED', 'EXECUTING', 'SUCCEEDED', 'FAILED', 'UNKNOWN', 'CANCELLED', 'EXPIRED')),
    connection_id uuid NULL REFERENCES tools.connections(id) ON DELETE RESTRICT,
    output jsonb,
    external_reference text,
    error jsonb,
    requested_at timestamptz NOT NULL DEFAULT now(),
    started_at timestamptz,
    completed_at timestamptz,
    UNIQUE (organisation_id, idempotency_key)
);

CREATE TABLE tools.approval_requests (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id uuid NOT NULL REFERENCES org.organisations(id) ON DELETE RESTRICT,
    action_request_id uuid NOT NULL REFERENCES tools.actions(id) ON DELETE RESTRICT,
    requested_by_actor_type text NOT NULL,
    requested_by_actor_id uuid NOT NULL,
    required_approver_type text NOT NULL CHECK (required_approver_type IN ('OWNER', 'ADMIN', 'EXECUTIVE', 'SPECIFIC_ACTOR')),
    required_approver_id uuid,
    risk_class text NOT NULL CHECK (risk_class IN ('R0', 'R1', 'R2', 'R3')),
    title text NOT NULL,
    summary text NOT NULL,
    consequence text,
    payload_snapshot_id text NOT NULL,
    status text NOT NULL CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED', 'EXPIRED', 'CANCELLED')),
    expires_at timestamptz,
    resolved_by_actor_type text,
    resolved_by_actor_id uuid,
    resolved_at timestamptz,
    rejection_reason text,
    created_at timestamptz NOT NULL DEFAULT now()
);
