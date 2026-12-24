-- 000007_agents.sql
-- Agent instances and runs (Build Bible §15, §21).

CREATE TABLE agents.instances (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id uuid NOT NULL REFERENCES org.organisations(id) ON DELETE RESTRICT,
    role_version_id uuid NOT NULL REFERENCES roles.role_versions(id) ON DELETE RESTRICT,
    display_name text NOT NULL,
    manager_agent_id uuid NULL REFERENCES agents.instances(id) ON DELETE RESTRICT,
    department_id uuid NULL REFERENCES org.departments(id) ON DELETE RESTRICT,
    project_id uuid NULL REFERENCES work.projects(id) ON DELETE RESTRICT,
    employment_type text NOT NULL CHECK (employment_type IN ('PERMANENT', 'PROJECT', 'TEMPORARY')),
    status text NOT NULL CHECK (status IN ('AVAILABLE', 'WORKING', 'WAITING', 'NEEDS_HUMAN', 'PAUSED', 'ERROR', 'RETIRED')),
    autonomy_level text NOT NULL CHECK (autonomy_level IN ('GUIDED', 'ASSISTED', 'AUTONOMOUS')),
    runtime_profile_key text NOT NULL,
    current_task_id uuid NULL REFERENCES work.tasks(id) ON DELETE RESTRICT,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    retired_at timestamptz,
    version integer NOT NULL DEFAULT 1
);

CREATE TABLE agents.runs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id uuid NOT NULL REFERENCES org.organisations(id) ON DELETE RESTRICT,
    agent_instance_id uuid NOT NULL REFERENCES agents.instances(id) ON DELETE RESTRICT,
    role_version_id uuid NOT NULL REFERENCES roles.role_versions(id) ON DELETE RESTRICT,
    project_id uuid NULL REFERENCES work.projects(id) ON DELETE RESTRICT,
    task_id uuid NULL REFERENCES work.tasks(id) ON DELETE RESTRICT,
    workflow_run_id uuid NULL REFERENCES work.workflow_runs(id) ON DELETE RESTRICT,
    runtime_provider text NOT NULL,
    runtime_model text NOT NULL,
    status text NOT NULL CHECK (status IN ('QUEUED', 'RUNNING', 'WAITING_TOOL', 'WAITING_APPROVAL', 'COMPLETED', 'FAILED', 'CANCELLED')),
    context_snapshot_id text NOT NULL,
    input_artifact_id uuid NULL,
    output_artifact_id uuid NULL,
    started_at timestamptz,
    completed_at timestamptz,
    failure_code text,
    created_at timestamptz NOT NULL DEFAULT now()
);
