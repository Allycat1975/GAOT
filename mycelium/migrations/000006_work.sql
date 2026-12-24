-- 000006_work.sql
-- Projects, goals, milestones, tasks, dependencies, workflows (Build Bible §16–§20).

CREATE TABLE work.projects (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id uuid NOT NULL REFERENCES org.organisations(id) ON DELETE RESTRICT,
    code text NOT NULL,
    name text NOT NULL,
    objective text NOT NULL,
    description text,
    executive_sponsor_agent_id uuid NULL,
    lead_agent_id uuid NULL,
    status text NOT NULL CHECK (status IN ('DRAFT', 'PLANNING', 'ACTIVE', 'BLOCKED', 'PAUSED', 'REVIEW', 'COMPLETED', 'CANCELLED', 'ARCHIVED')),
    priority text NOT NULL CHECK (priority IN ('LOW', 'NORMAL', 'HIGH', 'CRITICAL')),
    risk_level text NOT NULL CHECK (risk_level IN ('LOW', 'MODERATE', 'HIGH', 'CRITICAL')),
    budget_id uuid NULL,
    start_at timestamptz,
    target_at timestamptz,
    success_criteria jsonb NOT NULL DEFAULT '[]'::jsonb,
    created_by_actor_type text NOT NULL,
    created_by_actor_id uuid NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    version integer NOT NULL DEFAULT 1,
    UNIQUE (organisation_id, code)
);

CREATE TABLE work.goals (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id uuid NOT NULL REFERENCES org.organisations(id) ON DELETE RESTRICT,
    project_id uuid NULL REFERENCES work.projects(id) ON DELETE RESTRICT,
    parent_goal_id uuid NULL REFERENCES work.goals(id) ON DELETE RESTRICT,
    scope text NOT NULL CHECK (scope IN ('ORGANISATION', 'DEPARTMENT', 'PROJECT', 'TEAM')),
    title text NOT NULL,
    description text NOT NULL,
    status text NOT NULL CHECK (status IN ('PLANNED', 'ACTIVE', 'ACHIEVED', 'FAILED', 'CANCELLED')),
    owner_actor_type text NOT NULL,
    owner_actor_id uuid NOT NULL,
    success_measures jsonb NOT NULL DEFAULT '[]'::jsonb,
    target_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE work.milestones (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id uuid NOT NULL REFERENCES org.organisations(id) ON DELETE RESTRICT,
    project_id uuid NOT NULL REFERENCES work.projects(id) ON DELETE RESTRICT,
    goal_id uuid NULL REFERENCES work.goals(id) ON DELETE RESTRICT,
    title text NOT NULL,
    status text NOT NULL CHECK (status IN ('PLANNED', 'ACTIVE', 'COMPLETE', 'MISSED', 'CANCELLED')),
    target_at timestamptz,
    completed_at timestamptz
);

CREATE TABLE work.tasks (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id uuid NOT NULL REFERENCES org.organisations(id) ON DELETE RESTRICT,
    project_id uuid NULL REFERENCES work.projects(id) ON DELETE RESTRICT,
    goal_id uuid NULL REFERENCES work.goals(id) ON DELETE RESTRICT,
    milestone_id uuid NULL REFERENCES work.milestones(id) ON DELETE RESTRICT,
    parent_task_id uuid NULL REFERENCES work.tasks(id) ON DELETE RESTRICT,
    title text NOT NULL,
    description text NOT NULL,
    requested_by_actor_type text NOT NULL,
    requested_by_actor_id uuid NOT NULL,
    assigned_to_actor_type text,
    assigned_to_actor_id uuid,
    status text NOT NULL CHECK (status IN ('BACKLOG', 'READY', 'ASSIGNED', 'RUNNING', 'WAITING', 'WAITING_APPROVAL', 'BLOCKED', 'REVIEW', 'COMPLETED', 'FAILED', 'CANCELLED')),
    priority text NOT NULL CHECK (priority IN ('LOW', 'NORMAL', 'HIGH', 'CRITICAL')),
    risk_level text NOT NULL CHECK (risk_level IN ('LOW', 'MODERATE', 'HIGH', 'CRITICAL')),
    expected_output jsonb,
    output_artifact_id uuid NULL,
    due_at timestamptz,
    started_at timestamptz,
    completed_at timestamptz,
    failure_reason text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    version integer NOT NULL DEFAULT 1
);

CREATE TABLE work.task_dependencies (
    predecessor_task_id uuid NOT NULL REFERENCES work.tasks(id) ON DELETE RESTRICT,
    successor_task_id uuid NOT NULL REFERENCES work.tasks(id) ON DELETE RESTRICT,
    dependency_type text NOT NULL CHECK (dependency_type IN ('BLOCKS', 'REQUIRES_OUTPUT', 'REQUIRES_APPROVAL')),
    PRIMARY KEY (predecessor_task_id, successor_task_id),
    CHECK (predecessor_task_id <> successor_task_id)
);

CREATE TABLE work.workflow_definitions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id uuid NOT NULL REFERENCES org.organisations(id) ON DELETE RESTRICT,
    name text NOT NULL,
    version integer NOT NULL,
    input_schema_ref text NOT NULL,
    output_schema_ref text,
    status text NOT NULL CHECK (status IN ('DRAFT', 'ACTIVE', 'RETIRED')),
    steps jsonb NOT NULL DEFAULT '[]'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (organisation_id, name, version)
);

CREATE TABLE work.workflow_runs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id uuid NOT NULL REFERENCES org.organisations(id) ON DELETE RESTRICT,
    workflow_definition_id uuid NOT NULL REFERENCES work.workflow_definitions(id) ON DELETE RESTRICT,
    workflow_version integer NOT NULL,
    project_id uuid NULL REFERENCES work.projects(id) ON DELETE RESTRICT,
    task_id uuid NULL REFERENCES work.tasks(id) ON DELETE RESTRICT,
    status text NOT NULL CHECK (status IN ('PENDING', 'RUNNING', 'WAITING', 'PAUSED', 'COMPLETED', 'FAILED', 'CANCELLED')),
    temporal_workflow_id text,
    started_at timestamptz,
    completed_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now()
);
