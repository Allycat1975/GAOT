-- 000014_rls.sql
-- Row-level security for tenant isolation (Build Bible §96; Spec 01 INV-002).

-- Helper to set the current organisation context for a session.
CREATE OR REPLACE FUNCTION set_organisation(org_id uuid) RETURNS void AS $$
BEGIN
    PERFORM set_config('app.current_organisation_id', org_id::text, false);
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION current_organisation_id() RETURNS uuid AS $$
BEGIN
    RETURN NULLIF(current_setting('app.current_organisation_id', true), '')::uuid;
END;
$$ LANGUAGE plpgsql;

-- Enable RLS on every tenant-scoped table.
ALTER TABLE org.memberships ENABLE ROW LEVEL SECURITY;
ALTER TABLE org.departments ENABLE ROW LEVEL SECURITY;
ALTER TABLE governance.constitutions ENABLE ROW LEVEL SECURITY;
ALTER TABLE roles.role_specs ENABLE ROW LEVEL SECURITY;
ALTER TABLE roles.role_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE work.projects ENABLE ROW LEVEL SECURITY;
ALTER TABLE work.goals ENABLE ROW LEVEL SECURITY;
ALTER TABLE work.milestones ENABLE ROW LEVEL SECURITY;
ALTER TABLE work.tasks ENABLE ROW LEVEL SECURITY;
ALTER TABLE work.workflow_definitions ENABLE ROW LEVEL SECURITY;
ALTER TABLE work.workflow_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE agents.instances ENABLE ROW LEVEL SECURITY;
ALTER TABLE agents.runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE tools.connections ENABLE ROW LEVEL SECURITY;
ALTER TABLE tools.actions ENABLE ROW LEVEL SECURITY;
ALTER TABLE tools.approval_requests ENABLE ROW LEVEL SECURITY;
ALTER TABLE memory.records ENABLE ROW LEVEL SECURITY;
ALTER TABLE memory.documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE memory.document_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE relationships.external_organisations ENABLE ROW LEVEL SECURITY;
ALTER TABLE relationships.contacts ENABLE ROW LEVEL SECURITY;
ALTER TABLE relationships.interactions ENABLE ROW LEVEL SECURITY;
ALTER TABLE finance.budgets ENABLE ROW LEVEL SECURITY;
ALTER TABLE events.domain_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE events.outbox ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit.events ENABLE ROW LEVEL SECURITY;

-- Create a policy for each tenant-scoped table that restricts rows to the
-- current organisation. The policy is applied to all roles.
DO $$
DECLARE
    t text;
BEGIN
    FOREACH t IN ARRAY ARRAY[
        'org.memberships',
        'org.departments',
        'governance.constitutions',
        'roles.role_specs',
        'roles.role_versions',
        'work.projects',
        'work.goals',
        'work.milestones',
        'work.tasks',
        'work.workflow_definitions',
        'work.workflow_runs',
        'agents.instances',
        'agents.runs',
        'tools.connections',
        'tools.actions',
        'tools.approval_requests',
        'memory.records',
        'memory.documents',
        'memory.document_versions',
        'relationships.external_organisations',
        'relationships.contacts',
        'relationships.interactions',
        'finance.budgets',
        'events.domain_events',
        'events.outbox',
        'audit.events'
    ] LOOP
        EXECUTE format(
            'CREATE POLICY tenant_isolation ON %s USING (organisation_id = current_organisation_id()) WITH CHECK (organisation_id = current_organisation_id())',
            t
        );
    END LOOP;
END;
$$;
