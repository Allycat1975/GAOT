import { readdir, readFile } from "node:fs/promises";
import { join, resolve } from "node:path";
import { PGlite } from "@electric-sql/pglite";
import { pgcrypto } from "@electric-sql/pglite/contrib/pgcrypto";
import { citext } from "@electric-sql/pglite/contrib/citext";

/**
 * Validates the authoritative SQL migrations against an embedded PostgreSQL
 * (PGlite). Development-time check only; production migrations run through
 * packages/database/src/migrate.ts against a real PostgreSQL server.
 *
 * PGlite does not ship the `vector` extension, so this validator substitutes
 * `vector(1536)` with `jsonb` for the memory table. The authoritative
 * migration keeps `vector(1536)` for pgvector.
 */
const migrationsDir = resolve(process.cwd(), "migrations");
const files = (await readdir(migrationsDir))
  .filter((f) => f.endsWith(".sql"))
  .sort();

const db = new PGlite({ extensions: { pgcrypto, citext } });

function devSubstitute(sql) {
  return sql
    .replace(/CREATE EXTENSION IF NOT EXISTS vector;/g, "")
    .replace(/vector\(1536\)/g, "jsonb");
}

let failed = 0;
for (const file of files) {
  const raw = await readFile(join(migrationsDir, file), "utf8");
  const contents = devSubstitute(raw);
  try {
    await db.exec(contents);
    console.log(`OK   ${file}`);
  } catch (err) {
    failed += 1;
    console.error(`FAIL ${file}`);
    console.error(`     ${err.message}`);
  }
}

// Smoke-test the RLS helper and a tenant-scoped insert.
try {
  await db.exec(`
    INSERT INTO org.organisations (id, name, slug, status, default_autonomy_level)
    VALUES ('11111111-1111-1111-1111-111111111111', 'Demo', 'demo', 'ACTIVE', 'GUIDED');
    SELECT set_organisation('11111111-1111-1111-1111-111111111111');
    INSERT INTO work.projects (organisation_id, code, name, objective, status, priority, risk_level, created_by_actor_type)
    VALUES ('11111111-1111-1111-1111-111111111111', 'P1', 'Project 1', 'Objective', 'DRAFT', 'NORMAL', 'LOW', 'SYSTEM');
    SELECT count(*) FROM work.projects;
  `);
  console.log("OK   rls smoke test");
} catch (err) {
  failed += 1;
  console.error("FAIL rls smoke test");
  console.error(`     ${err.message}`);
}

// The canonical acceptance trigger must reject a raw SQL attempt that omits
// the exact reviewed run. This proves the database closes the bypass path.
try {
  await db.exec(`
    INSERT INTO org.organisations (id, name, slug, status, default_autonomy_level)
    VALUES ('22222222-2222-2222-2222-222222222222', 'Trigger Smoke', 'trigger-smoke', 'ACTIVE', 'GUIDED');
    INSERT INTO mycelium.intents (id, organisation_id, requested_by_actor_type, requested_by_actor_id, text, status)
    VALUES ('22222222-2222-2222-2222-222222222223', '22222222-2222-2222-2222-222222222222', 'SYSTEM', '22222222-2222-2222-2222-222222222224', 'trigger smoke', 'DRAFT');
    INSERT INTO mycelium.execution_plans (id, organisation_id, intent_id, status, confirmed_at)
    VALUES ('22222222-2222-2222-2222-222222222225', '22222222-2222-2222-2222-222222222222', '22222222-2222-2222-2222-222222222223', 'PREVIEW', NULL);
    INSERT INTO mycelium.work_units (id, organisation_id, intent_id, plan_id, title, description, status)
    VALUES ('22222222-2222-2222-2222-222222222226', '22222222-2222-2222-2222-222222222222', '22222222-2222-2222-2222-222222222223', '22222222-2222-2222-2222-222222222225', 'trigger smoke', 'trigger smoke', 'AWAITING_REVIEW');
  `);
  let rejected = false;
  try {
    await db.exec(`
      INSERT INTO mycelium.guardian_decisions (organisation_id, work_unit_id, guardian_actor_type, guardian_actor_id, outcome, rationale, evidence_ids)
      VALUES ('22222222-2222-2222-2222-222222222222', '22222222-2222-2222-2222-222222222226', 'HUMAN', '22222222-2222-2222-2222-222222222227', 'ACCEPT', 'must reject', '[]'::jsonb);
    `);
  } catch (err) {
    rejected = /exact run/i.test(err.message);
  }
  if (!rejected) throw new Error("Guardian acceptance trigger did not reject a missing exact run");
  console.log("OK   Guardian acceptance raw-SQL guard");
} catch (err) {
  failed += 1;
  console.error("FAIL Guardian acceptance raw-SQL guard");
  console.error(`     ${err.message}`);
}

// 000025: verification is honest by default and cannot be laundered later.
// Two claims are proved here — a uri-only row is `verified = false`, and the
// flag cannot be flipped by a later UPDATE on an existing row (000016 freezes
// the whole row, which is what makes write-once verification safe).
try {
  await db.exec(`
    INSERT INTO org.organisations (id, name, slug, status, default_autonomy_level)
    VALUES ('33333333-3333-3333-3333-333333333333', 'Evidence Smoke', 'evidence-smoke', 'ACTIVE', 'GUIDED');
    SELECT set_organisation('33333333-3333-3333-3333-333333333333');
    INSERT INTO mycelium.intents (id, organisation_id, requested_by_actor_type, requested_by_actor_id, text, status)
    VALUES ('33333333-3333-3333-3333-333333333334', '33333333-3333-3333-3333-333333333333', 'SYSTEM', '33333333-3333-3333-3333-333333333335', 'evidence smoke', 'DRAFT');
    INSERT INTO mycelium.execution_plans (id, organisation_id, intent_id, status, confirmed_at)
    VALUES ('33333333-3333-3333-3333-333333333336', '33333333-3333-3333-3333-333333333333', '33333333-3333-3333-3333-333333333334', 'PREVIEW', NULL);
    INSERT INTO mycelium.work_units (id, organisation_id, intent_id, plan_id, title, description, status)
    VALUES ('33333333-3333-3333-3333-333333333337', '33333333-3333-3333-3333-333333333333', '33333333-3333-3333-3333-333333333334', '33333333-3333-3333-3333-333333333336', 'evidence smoke', 'evidence smoke', 'AWAITING_REVIEW');
  `);
  const inserted = await db.query(
    `INSERT INTO mycelium.evidence (id, organisation_id, work_unit_id, kind, uri, content_hash)
     VALUES ('33333333-3333-3333-3333-333333333338', '33333333-3333-3333-3333-333333333333', '33333333-3333-3333-3333-333333333337', 'ARTIFACT', 's3://nothing', repeat('a', 64))
     RETURNING verified`,
  );
  if (inserted.rows[0]?.verified !== false) throw new Error("a uri-only evidence row must default to verified = false");

  let laundered = false;
  try {
    await db.exec(`UPDATE mycelium.evidence SET verified = true WHERE id = '33333333-3333-3333-3333-333333333338';`);
    laundered = true;
  } catch (err) {
    if (!/immutable/i.test(err.message)) throw new Error(`expected an immutability refusal, got: ${err.message}`);
  }
  if (laundered) throw new Error("verified was flipped after insert; write-once verification is broken");
  console.log("OK   evidence verification is write-once and false by default");
} catch (err) {
  failed += 1;
  console.error("FAIL evidence verification is write-once and false by default");
  console.error(`     ${err.message}`);
}

// 000027: an attestation is write-once and idempotent, and it cannot name
// evidence that was never attached. The three claims proved here are the SQL
// half of `verifier/attest`; the signature half is proved in
// packages/mycelium-control-plane/src/verifier-attestation.test.ts.
try {
  await db.exec(`
    INSERT INTO org.organisations (id, name, slug, status, default_autonomy_level)
    VALUES ('44444444-4444-4444-4444-444444444444', 'Attestation Smoke', 'attestation-smoke', 'ACTIVE', 'GUIDED');
    SELECT set_organisation('44444444-4444-4444-4444-444444444444');
    INSERT INTO mycelium.intents (id, organisation_id, requested_by_actor_type, requested_by_actor_id, text, status)
    VALUES ('44444444-4444-4444-4444-444444444445', '44444444-4444-4444-4444-444444444444', 'SYSTEM', '44444444-4444-4444-4444-444444444446', 'attestation smoke', 'DRAFT');
    INSERT INTO mycelium.execution_plans (id, organisation_id, intent_id, status, confirmed_at)
    VALUES ('44444444-4444-4444-4444-444444444447', '44444444-4444-4444-4444-444444444444', '44444444-4444-4444-4444-444444444445', 'PREVIEW', NULL);
    INSERT INTO mycelium.work_units (id, organisation_id, intent_id, plan_id, title, description, status)
    VALUES ('44444444-4444-4444-4444-444444444448', '44444444-4444-4444-4444-444444444444', '44444444-4444-4444-4444-444444444445', '44444444-4444-4444-4444-444444444447', 'attestation smoke', 'attestation smoke', 'AWAITING_REVIEW');
    INSERT INTO roles.role_specs (id, organisation_id, role_key, display_name, category, description)
    VALUES ('44444444-4444-4444-4444-44444444444b', '44444444-4444-4444-4444-444444444444', 'attestation-smoke', 'Attestation Smoke', 'REVIEWER', 'attestation smoke');
    INSERT INTO roles.role_versions (id, organisation_id, role_spec_id, role_version, status, specification, schema_version, specification_hash, created_by_actor_type)
    VALUES ('44444444-4444-4444-4444-44444444445b', '44444444-4444-4444-4444-444444444444', '44444444-4444-4444-4444-44444444444b', 1, 'ACTIVE', '{}'::jsonb, 'role-version.v1', repeat('0', 64), 'SYSTEM');
    INSERT INTO agents.instances (id, organisation_id, role_version_id, display_name, employment_type, status, autonomy_level, runtime_profile_key)
    VALUES ('44444444-4444-4444-4444-44444444444a', '44444444-4444-4444-4444-444444444444', '44444444-4444-4444-4444-44444444445b', 'Attestation Smoke Critic', 'PERMANENT', 'AVAILABLE', 'GUIDED', 'test');
    INSERT INTO mycelium.runs (id, organisation_id, work_unit_id, worker_id, role_version_id, status, authority_manifest_hash, completed_at)
    VALUES ('44444444-4444-4444-4444-444444444449', '44444444-4444-4444-4444-444444444444', '44444444-4444-4444-4444-444444444448', '44444444-4444-4444-4444-44444444444a', '44444444-4444-4444-4444-44444444445b', 'SUCCEEDED', repeat('0', 64), now());
    INSERT INTO mycelium.evidence (id, organisation_id, work_unit_id, run_id, kind, uri, content_hash)
    VALUES ('44444444-4444-4444-4444-44444444444c', '44444444-4444-4444-4444-444444444444', '44444444-4444-4444-4444-444444444448', '44444444-4444-4444-4444-444444444449', 'MANIFEST', 's3://nothing', repeat('a', 64));
    INSERT INTO mycelium.verifier_keys (id, organisation_id, verifier_id, public_key_pem, registered_by_actor_type, registered_by_actor_id)
    VALUES ('44444444-4444-4444-4444-44444444444d', '44444444-4444-4444-4444-444444444444', '44444444-4444-4444-4444-44444444444e', '-----BEGIN PUBLIC KEY-----\nMCowBQYDK2VwAyEAGb9ECWmEzf6FQbrBZ9w7lshQhqowtrbLDFw4rXAxZuE=\n-----END PUBLIC KEY-----', 'HUMAN', '44444444-4444-4444-4444-44444444444f');
  `);
  await db.query(
    `INSERT INTO mycelium.evidence_attestations
       (id, organisation_id, run_id, work_unit_id, artefact_kind, content_hash, verifier_id, verifier_key_id, payload, signature, signed_payload_hash)
     VALUES ('44444444-4444-4444-4444-444444444450', '44444444-4444-4444-4444-444444444444', '44444444-4444-4444-4444-444444444449',
             '44444444-4444-4444-4444-444444444448', 'MANIFEST', repeat('a', 64), '44444444-4444-4444-4444-44444444444e',
             '44444444-4444-4444-4444-44444444444d', '{"canonicalPayload":"v1|..."}'::jsonb, 'c2lnbmF0dXJl', repeat('b', 64))`,
  );

  // Idempotency is the constraint, so a duplicate is impossible to write twice.
  let duplicated = false;
  try {
    await db.exec(
      `INSERT INTO mycelium.evidence_attestations
         (organisation_id, run_id, work_unit_id, artefact_kind, content_hash, verifier_id, verifier_key_id, payload, signature, signed_payload_hash)
       VALUES ('44444444-4444-4444-4444-444444444444', '44444444-4444-4444-4444-444444444449', '44444444-4444-4444-4444-444444444448',
               'MANIFEST', repeat('a', 64), '44444444-4444-4444-4444-44444444444e', '44444444-4444-4444-4444-44444444444d',
               '{}'::jsonb, 'c2lnbmF0dXJl', repeat('b', 64));`,
    );
    duplicated = true;
  } catch (err) {
    if (!/duplicate key|unique/i.test(err.message)) throw new Error(`expected a uniqueness refusal, got: ${err.message}`);
  }
  if (duplicated) throw new Error("a duplicate attestation was accepted; the unique tuple is not enforced");

  // And the statement cannot be edited or removed afterwards.
  for (const statement of [
    `UPDATE mycelium.evidence_attestations SET content_hash = repeat('c', 64) WHERE id = '44444444-4444-4444-4444-444444444450';`,
    `DELETE FROM mycelium.evidence_attestations WHERE id = '44444444-4444-4444-4444-444444444450';`,
  ]) {
    let refused = false;
    try {
      await db.exec(statement);
    } catch (err) {
      refused = /append-only/i.test(err.message);
    }
    if (!refused) throw new Error(`an attestation mutation was not refused: ${statement}`);
  }

  // An attestation cannot exist for evidence that was never attached.
  let orphan = false;
  try {
    await db.exec(
      `INSERT INTO mycelium.evidence_attestations
         (organisation_id, run_id, work_unit_id, artefact_kind, content_hash, verifier_id, verifier_key_id, payload, signature, signed_payload_hash)
       VALUES ('44444444-4444-4444-4444-444444444444', '44444444-4444-4444-4444-444444444449', '44444444-4444-4444-4444-444444444448',
               'RATIONALE', repeat('d', 64), '44444444-4444-4444-4444-44444444444e', '44444444-4444-4444-4444-44444444444d',
               '{}'::jsonb, 'c2lnbmF0dXJl', repeat('b', 64));`,
    );
    orphan = true;
  } catch (err) {
    if (!/foreign key|not attached/i.test(err.message)) throw new Error(`expected a foreign-key refusal, got: ${err.message}`);
  }
  if (orphan) throw new Error("an attestation was accepted for evidence that is not attached");

  // Revocation is forward-looking and one-way.
  await db.exec(`UPDATE mycelium.verifier_keys SET status = 'REVOKED', revoked_at = now() WHERE id = '44444444-4444-4444-4444-44444444444d';`);
  let reRevoked = false;
  try {
    await db.exec(`UPDATE mycelium.verifier_keys SET revoked_at = now() WHERE id = '44444444-4444-4444-4444-44444444444d';`);
    reRevoked = true;
  } catch (err) {
    if (!/REVOKED verifier key is final/i.test(err.message)) throw new Error(`expected a lifecycle refusal, got: ${err.message}`);
  }
  if (reRevoked) throw new Error("a revoked verifier key was changed again");

  // Both tables are tenant-isolated, like every other mycelium table (000022).
  const rls = await db.query(
    `SELECT tablename, rowsecurity FROM pg_tables WHERE schemaname = 'mycelium' AND tablename IN ('verifier_keys', 'evidence_attestations') ORDER BY tablename`,
  );
  if (rls.rows.length !== 2 || rls.rows.some((row) => row.rowsecurity !== true)) {
    throw new Error(`verifier tables are not RLS-enabled: ${JSON.stringify(rls.rows)}`);
  }
  console.log("OK   attestations are append-only, idempotent, evidence-bound and tenant-isolated");
} catch (err) {
  failed += 1;
  console.error("FAIL attestations are append-only, idempotent, evidence-bound and tenant-isolated");
  console.error(`     ${err.message}`);
}

await db.close();

if (failed > 0) {
  console.error(`\n${failed} migration(s) failed.`);
  process.exit(1);
}
console.log(`\nAll ${files.length} migrations applied successfully.`);
