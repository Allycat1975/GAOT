-- 000020_mycelium_guardian_acceptance_provenance.sql
-- Database-level mirror of the application acceptance gate. This closes the
-- raw-SQL path: ACCEPT is valid only for the exact succeeded run, after an
-- independent Critic PASS, with evidence belonging to that same run.

CREATE FUNCTION mycelium.enforce_guardian_acceptance_provenance()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
  unit_status text;
  run_status text;
  executor_id uuid;
  evidence_total integer;
  evidence_matching integer;
BEGIN
  IF NEW.outcome <> 'ACCEPT' THEN
    RETURN NEW;
  END IF;

  IF NEW.run_id IS NULL THEN
    RAISE EXCEPTION 'Guardian acceptance requires an exact run';
  END IF;

  SELECT status INTO unit_status
    FROM mycelium.work_units
   WHERE id = NEW.work_unit_id
     AND organisation_id = NEW.organisation_id;
  IF unit_status IS DISTINCT FROM 'AWAITING_REVIEW' THEN
    RAISE EXCEPTION 'Guardian acceptance requires an AWAITING_REVIEW work unit';
  END IF;

  SELECT status, worker_id INTO run_status, executor_id
    FROM mycelium.runs
   WHERE id = NEW.run_id
     AND work_unit_id = NEW.work_unit_id
     AND organisation_id = NEW.organisation_id;
  IF run_status IS DISTINCT FROM 'SUCCEEDED' THEN
    RAISE EXCEPTION 'Guardian acceptance requires a SUCCEEDED run of the work unit';
  END IF;

  IF NOT EXISTS (
    SELECT 1
      FROM mycelium.critic_reviews review
     WHERE review.organisation_id = NEW.organisation_id
       AND review.work_unit_id = NEW.work_unit_id
       AND review.run_id = NEW.run_id
       AND review.outcome = 'PASS'
       AND review.critic_worker_id <> executor_id
  ) THEN
    RAISE EXCEPTION 'Guardian acceptance requires an independent Critic PASS for the exact run';
  END IF;

  evidence_total := jsonb_array_length(NEW.evidence_ids);
  IF evidence_total = 0 THEN
    RAISE EXCEPTION 'Guardian acceptance requires evidence for the exact run';
  END IF;

  SELECT count(DISTINCT evidence.id)::integer INTO evidence_matching
    FROM jsonb_array_elements_text(NEW.evidence_ids) requested(value)
    JOIN mycelium.evidence evidence
      ON evidence.id = requested.value::uuid
     AND evidence.organisation_id = NEW.organisation_id
     AND evidence.work_unit_id = NEW.work_unit_id
     AND evidence.run_id = NEW.run_id;
  IF evidence_matching IS DISTINCT FROM evidence_total THEN
    RAISE EXCEPTION 'Guardian evidence must belong to the exact reviewed run';
  END IF;

  RETURN NEW;
END;
$$;

CREATE TRIGGER mycelium_guardian_acceptance_provenance
BEFORE INSERT OR UPDATE OF outcome, organisation_id, work_unit_id, run_id, evidence_ids
ON mycelium.guardian_decisions
FOR EACH ROW EXECUTE FUNCTION mycelium.enforce_guardian_acceptance_provenance();
