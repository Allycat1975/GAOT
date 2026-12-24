-- 000010_relationships.sql
-- External organisations, contacts, interactions (Build Bible §29–§31).

CREATE TABLE relationships.external_organisations (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id uuid NOT NULL REFERENCES org.organisations(id) ON DELETE RESTRICT,
    legal_name text NOT NULL,
    trading_name text,
    website text,
    category text,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE relationships.contacts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id uuid NOT NULL REFERENCES org.organisations(id) ON DELETE RESTRICT,
    first_name text,
    last_name text,
    job_title text,
    external_organisation_id uuid NULL REFERENCES relationships.external_organisations(id) ON DELETE RESTRICT,
    email text,
    phone text,
    source text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE relationships.interactions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id uuid NOT NULL REFERENCES org.organisations(id) ON DELETE RESTRICT,
    project_id uuid NULL REFERENCES work.projects(id) ON DELETE RESTRICT,
    contact_id uuid NULL REFERENCES relationships.contacts(id) ON DELETE RESTRICT,
    external_organisation_id uuid NULL REFERENCES relationships.external_organisations(id) ON DELETE RESTRICT,
    type text NOT NULL CHECK (type IN ('EMAIL', 'CALL', 'MEETING', 'MESSAGE', 'DOCUMENT', 'OTHER')),
    direction text NOT NULL CHECK (direction IN ('INBOUND', 'OUTBOUND', 'INTERNAL')),
    occurred_at timestamptz NOT NULL,
    summary text NOT NULL,
    actor_type text NOT NULL,
    actor_id uuid NOT NULL,
    source_artifact_id uuid NULL
);
