-- 000009_memory.sql
-- Memory records, documents, document versions (Build Bible §26–§28).

CREATE TABLE memory.records (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id uuid NOT NULL REFERENCES org.organisations(id) ON DELETE RESTRICT,
    project_id uuid NULL REFERENCES work.projects(id) ON DELETE RESTRICT,
    type text NOT NULL CHECK (type IN ('SEMANTIC', 'EPISODIC', 'DECISION', 'PROCEDURAL', 'RELATIONSHIP')),
    title text,
    content text NOT NULL,
    embedding vector(1536),
    source_ref jsonb,
    confidence double precision,
    sensitivity text NOT NULL CHECK (sensitivity IN ('PUBLIC', 'INTERNAL', 'CONFIDENTIAL', 'RESTRICTED')),
    valid_from timestamptz,
    valid_until timestamptz,
    created_by_actor_type text NOT NULL,
    created_by_actor_id uuid NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE memory.documents (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id uuid NOT NULL REFERENCES org.organisations(id) ON DELETE RESTRICT,
    project_id uuid NULL REFERENCES work.projects(id) ON DELETE RESTRICT,
    title text NOT NULL,
    classification text NOT NULL CHECK (classification IN ('PUBLIC', 'INTERNAL', 'CONFIDENTIAL', 'RESTRICTED')),
    current_version_id uuid NOT NULL,
    created_by_actor_type text NOT NULL,
    created_by_actor_id uuid NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE memory.document_versions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id uuid NOT NULL REFERENCES org.organisations(id) ON DELETE RESTRICT,
    document_id uuid NOT NULL REFERENCES memory.documents(id) ON DELETE RESTRICT,
    version integer NOT NULL,
    object_storage_key text NOT NULL,
    content_hash text NOT NULL,
    mime_type text NOT NULL,
    file_size bigint NOT NULL,
    extracted_text_key text,
    created_by_actor_type text NOT NULL,
    created_by_actor_id uuid NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (document_id, version)
);
