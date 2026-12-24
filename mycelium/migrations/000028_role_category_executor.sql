-- 000028_role_category_executor.sql
-- Widen roles.role_specs.category to admit EXECUTOR.
--
-- The GAOT harness worker is the identity a harness uses to execute an
-- explicitly assigned WorkUnit. It is not a SPECIALIST (it holds no domain
-- expertise), not a REVIEWER (it may not review) and not a SERVICE (it is not
-- a shared utility): it is an executor, and the role category must say so.
--
-- Additive and reversible: the constraint is only widened, so every row that
-- was valid before this migration remains valid after it.

ALTER TABLE roles.role_specs DROP CONSTRAINT role_specs_category_check;

ALTER TABLE roles.role_specs
    ADD CONSTRAINT role_specs_category_check
    CHECK (category IN ('EXECUTIVE', 'MANAGER', 'SPECIALIST', 'REVIEWER', 'SERVICE', 'EXECUTOR'));
