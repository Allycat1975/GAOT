-- 000003_organisation.sql
-- Organisations and departments (Build Bible §9, §11).

CREATE TABLE org.organisations (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name text NOT NULL,
    slug citext NOT NULL UNIQUE,
    status text NOT NULL CHECK (status IN ('ACTIVE', 'PAUSED', 'SUSPENDED', 'ARCHIVED')),
    default_autonomy_level text NOT NULL CHECK (default_autonomy_level IN ('GUIDED', 'ASSISTED', 'AUTONOMOUS')),
    active_constitution_version_id uuid NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    version integer NOT NULL DEFAULT 1
);

CREATE TABLE org.departments (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id uuid NOT NULL REFERENCES org.organisations(id) ON DELETE RESTRICT,
    parent_department_id uuid NULL REFERENCES org.departments(id) ON DELETE RESTRICT,
    code text NOT NULL,
    name text NOT NULL,
    purpose text,
    status text NOT NULL CHECK (status IN ('ACTIVE', 'INACTIVE')),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    version integer NOT NULL DEFAULT 1,
    UNIQUE (organisation_id, code)
);

CREATE TABLE org.memberships (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id uuid NOT NULL REFERENCES org.organisations(id) ON DELETE RESTRICT,
    user_id uuid NOT NULL REFERENCES identity.users(id) ON DELETE RESTRICT,
    role text NOT NULL CHECK (role IN ('OWNER', 'ADMIN', 'EXECUTIVE', 'MEMBER', 'OBSERVER', 'DEVELOPER')),
    status text NOT NULL CHECK (status IN ('ACTIVE', 'INVITED', 'DISABLED')),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    version integer NOT NULL DEFAULT 1,
    UNIQUE (organisation_id, user_id)
);
