-- 000005_role_factory.sql
-- Role specifications and versions (Build Bible §13, §14).

CREATE TABLE roles.role_specs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id uuid NOT NULL REFERENCES org.organisations(id) ON DELETE RESTRICT,
    role_key text NOT NULL,
    display_name text NOT NULL,
    category text NOT NULL CHECK (category IN ('EXECUTIVE', 'MANAGER', 'SPECIALIST', 'REVIEWER', 'SERVICE')),
    description text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    version integer NOT NULL DEFAULT 1,
    UNIQUE (organisation_id, role_key)
);

CREATE TABLE roles.role_versions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id uuid NOT NULL REFERENCES org.organisations(id) ON DELETE RESTRICT,
    role_spec_id uuid NOT NULL REFERENCES roles.role_specs(id) ON DELETE RESTRICT,
    role_version integer NOT NULL,
    status text NOT NULL CHECK (status IN ('DRAFT', 'ACTIVE', 'RETIRED')),
    specification jsonb NOT NULL,
    schema_version text NOT NULL,
    specification_hash text NOT NULL,
    supersedes_id uuid NULL REFERENCES roles.role_versions(id) ON DELETE RESTRICT,
    created_by_actor_type text NOT NULL,
    created_by_actor_id uuid NULL,
    effective_from timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (role_spec_id, role_version)
);
