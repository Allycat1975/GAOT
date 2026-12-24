-- 000004_governance.sql
-- Company constitutions (Build Bible §12).

CREATE TABLE governance.constitutions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id uuid NOT NULL REFERENCES org.organisations(id) ON DELETE RESTRICT,
    version integer NOT NULL,
    status text NOT NULL CHECK (status IN ('DRAFT', 'ACTIVE', 'RETIRED')),
    purpose text NOT NULL,
    document jsonb NOT NULL,
    document_hash text NOT NULL,
    supersedes_id uuid NULL REFERENCES governance.constitutions(id) ON DELETE RESTRICT,
    created_by_actor_type text NOT NULL,
    created_by_actor_id uuid NULL,
    effective_from timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (organisation_id, version)
);
