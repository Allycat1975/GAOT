/**
 * Bootstrap the Guardian actor in the canonical database.
 *
 * Creates, idempotently:
 *   identity.users            one HUMAN actor
 *   org.memberships           that user as an active member of the organisation
 *   roles.role_specs          the "guardian" role
 *   roles.role_versions       version 1, ACTIVE, carrying the approved RoleSpec
 *   mycelium.actor_role_assignments   the assignment that proves authority
 *
 * Then mints an HS256 access token for that actor so a governed command can be
 * issued. Nothing here bypasses the policy engine: the capability grants and
 * authority flags live in the RoleSpec, and the engine still evaluates them.
 *
 *   SUPABASE_JWT_SECRET=<32+ chars> DATABASE_URL=... \
 *     node --import tsx scripts/bootstrap-guardian.ts <rolespec.json>
 */
import { readFileSync } from "node:fs";
import { createHmac, randomUUID } from "node:crypto";
import pg from "pg";
import { roleVersionSpecSchema, SCHEMA_VERSION } from "../../role-factory/src/schema.ts";
import { contentHash } from "../../role-factory/src/hash.ts";

const specPath = process.argv[2];
if (!specPath) {
  console.error("usage: bootstrap-guardian.ts <rolespec.json>");
  process.exit(2);
}
const databaseUrl = process.env.DATABASE_URL;
if (!databaseUrl) {
  console.error("DATABASE_URL is required");
  process.exit(2);
}
const jwtSecret = process.env.SUPABASE_JWT_SECRET;
if (!jwtSecret || jwtSecret.length < 32) {
  console.error("SUPABASE_JWT_SECRET (32+ chars) is required to mint the actor token");
  process.exit(2);
}

const rawSpec = JSON.parse(readFileSync(specPath, "utf8"));
const parsed = roleVersionSpecSchema.safeParse(rawSpec);
if (!parsed.success) {
  console.error("RoleSpec is invalid:");
  for (const issue of parsed.error.issues) console.error(" -", issue.path.join("."), ":", issue.message);
  process.exit(1);
}
const specification = parsed.data;
const specificationHash = contentHash(specification);

// Wrapped in an async IIFE: this repository compiles TypeScript as CJS, which
// does not support top-level await.
void (async () => {
const client = new pg.Client({ connectionString: databaseUrl });
await client.connect();

try {
  await client.query("BEGIN");

  const organisation = await client.query(
    `select id from org.organisations order by created_at limit 1`,
  );
  if (organisation.rowCount === 0) throw new Error("no organisation exists; seed one first");
  const organisationId = organisation.rows[0].id;

  // An existing member is reused so re-running does not multiply actors.
  const existingUser = await client.query(
    `select id, auth_subject from identity.users where display_name = $1 order by created_at limit 1`,
    ["Guardian"],
  );
  let userId;
  let authSubject;
  if (existingUser.rowCount > 0) {
    userId = existingUser.rows[0].id;
    authSubject = existingUser.rows[0].auth_subject;
  } else {
    authSubject = randomUUID();
    const created = await client.query(
      `insert into identity.users (auth_subject, email, display_name, status)
       values ($1, $2, $3, 'ACTIVE') returning id`,
      [authSubject, "guardian@genesis.local", "Guardian"],
    );
    userId = created.rows[0].id;
  }

  await client.query(
    `insert into org.memberships (organisation_id, user_id, role, status)
     select $1, $2, 'OWNER', 'ACTIVE'
     where not exists (
       select 1 from org.memberships where organisation_id = $1 and user_id = $2
     )`,
    [organisationId, userId],
  );

  const existingSpec = await client.query(
    `select id from roles.role_specs where organisation_id = $1 and role_key = 'guardian'`,
    [organisationId],
  );
  let roleSpecId;
  if (existingSpec.rowCount > 0) {
    roleSpecId = existingSpec.rows[0].id;
  } else {
    const created = await client.query(
      `insert into roles.role_specs (organisation_id, role_key, display_name, category, description)
       values ($1, 'guardian', $2, 'EXECUTIVE', $3) returning id`,
      [organisationId, specification.identity.title, specification.mission.slice(0, 400)],
    );
    roleSpecId = created.rows[0].id;
  }

  const existingVersion = await client.query(
    `select id, specification_hash from roles.role_versions
     where role_spec_id = $1 and role_version = 1`,
    [roleSpecId],
  );
  let roleVersionId;
  if (existingVersion.rowCount > 0) {
    roleVersionId = existingVersion.rows[0].id;
    if (existingVersion.rows[0].specification_hash !== specificationHash) {
      throw new Error(
        "role version 1 already exists with a different specification hash; bump the version instead of overwriting",
      );
    }
  } else {
    const created = await client.query(
      `insert into roles.role_versions
         (organisation_id, role_spec_id, role_version, status, specification,
          schema_version, specification_hash, created_by_actor_type, created_by_actor_id, effective_from)
       values ($1, $2, 1, 'ACTIVE', $3::jsonb, $4, $5, 'HUMAN', $6, now() - interval '1 minute')
       returning id`,
      [organisationId, roleSpecId, JSON.stringify(specification), SCHEMA_VERSION, specificationHash, userId],
    );
    roleVersionId = created.rows[0].id;
  }

  const existingAssignment = await client.query(
    `select id from mycelium.actor_role_assignments
     where organisation_id = $1 and actor_type = 'HUMAN' and actor_id = $2`,
    [organisationId, userId],
  );
  if (existingAssignment.rowCount === 0) {
    await client.query(
      `insert into mycelium.actor_role_assignments
         (organisation_id, actor_type, actor_id, role_version_id, status,
          effective_from, assigned_by_actor_type, assigned_by_actor_id)
       values ($1, 'HUMAN', $2, $3, 'ACTIVE', now() - interval '1 minute', 'SYSTEM', $2)`,
      [organisationId, userId, roleVersionId],
    );
  }

  await client.query("COMMIT");

  const now = Math.floor(Date.now() / 1000);
  const header = Buffer.from(JSON.stringify({ alg: "HS256", typ: "JWT" })).toString("base64url");
  const payload = Buffer.from(
    JSON.stringify({ sub: authSubject, role: "authenticated", aud: "authenticated", iat: now, exp: now + 3600 }),
  ).toString("base64url");
  const signature = createHmac("sha256", jwtSecret).update(`${header}.${payload}`).digest("base64url");
  const token = `${header}.${payload}.${signature}`;

  console.log(JSON.stringify({
    organisationId,
    userId,
    authSubject,
    roleSpecId,
    roleVersionId,
    specificationHash,
    token,
  }, null, 2));
} catch (error) {
  await client.query("ROLLBACK").catch(() => {});
  console.error("bootstrap failed:", error.message);
  process.exitCode = 1;
} finally {
  await client.end();
}
})();
