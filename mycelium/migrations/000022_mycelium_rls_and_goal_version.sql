-- 000022_mycelium_rls_and_goal_version.sql
-- Close the raw-SQL tenant-isolation gap for canonical Mycelium tables and
-- add a monotonic version to work.goals for optimistic concurrency.

ALTER TABLE work.goals ADD COLUMN version integer NOT NULL DEFAULT 1;

DO $$
DECLARE
    t text;
BEGIN
    FOREACH t IN ARRAY ARRAY[
        'mycelium.intents',
        'mycelium.execution_plans',
        'mycelium.work_units',
        'mycelium.runs',
        'mycelium.critic_reviews',
        'mycelium.evidence',
        'mycelium.guardian_decisions',
        'mycelium.memory_records',
        'mycelium.actor_role_assignments',
        'mycelium.cost_ledger_entries'
    ] LOOP
        EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY', t);
        IF NOT EXISTS (
            SELECT 1 FROM pg_policies
            WHERE schemaname = split_part(t, '.', 1)
              AND tablename = split_part(t, '.', 2)
              AND policyname = 'tenant_isolation'
        ) THEN
            EXECUTE format(
                'CREATE POLICY tenant_isolation ON %s USING (organisation_id = current_organisation_id()) WITH CHECK (organisation_id = current_organisation_id())',
                t
            );
        END IF;
    END LOOP;
END;
$$;

-- Dependency edges do not duplicate tenant_id; both endpoints must be in the
-- current tenant. This prevents cross-tenant graph edges through raw SQL.
ALTER TABLE mycelium.work_unit_dependencies ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON mycelium.work_unit_dependencies
USING (
    EXISTS (SELECT 1 FROM mycelium.work_units w WHERE w.id = predecessor_work_unit_id AND w.organisation_id = current_organisation_id())
    AND EXISTS (SELECT 1 FROM mycelium.work_units w WHERE w.id = successor_work_unit_id AND w.organisation_id = current_organisation_id())
)
WITH CHECK (
    EXISTS (SELECT 1 FROM mycelium.work_units w WHERE w.id = predecessor_work_unit_id AND w.organisation_id = current_organisation_id())
    AND EXISTS (SELECT 1 FROM mycelium.work_units w WHERE w.id = successor_work_unit_id AND w.organisation_id = current_organisation_id())
);
