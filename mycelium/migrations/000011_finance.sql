-- 000011_finance.sql
-- Budgets (Build Bible §25).
-- Money uses integer minor units. Never IEEE floating point.

CREATE TABLE finance.budgets (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id uuid NOT NULL REFERENCES org.organisations(id) ON DELETE RESTRICT,
    scope text NOT NULL CHECK (scope IN ('ORGANISATION', 'DEPARTMENT', 'PROJECT', 'AGENT')),
    scope_id uuid NOT NULL,
    currency text NOT NULL,
    hard_limit bigint NOT NULL,
    soft_limit bigint,
    period text NOT NULL CHECK (period IN ('TASK', 'DAY', 'MONTH', 'PROJECT', 'UNBOUNDED')),
    spent bigint NOT NULL DEFAULT 0,
    reserved bigint NOT NULL DEFAULT 0,
    status text NOT NULL CHECK (status IN ('ACTIVE', 'EXHAUSTED', 'PAUSED'))
);
