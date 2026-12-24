/**
 * Bootstrap the Critic agent in the canonical database.
 *
 * Creates, idempotently:
 *   roles.role_specs / roles.role_versions   the "critic" role (REVIEWER)
 *   agents.instances                         one AGENT worker holding it
 *   mycelium.actor_role_assignments          the authority proof for that agent
 *
 * The agent token carries `app_metadata` so the canonical authenticator resolves
 * it as an AGENT rather than a human:
 *   mycelium_actor_type, mycelium_actor_id, mycelium_organisation_id
 *
 * This creates no WorkUnit, no Run and no evidence. It only makes an independent
 * reviewer exist, which is what the canonical service requires before it will
 * accept a Critic review at all.
 *
 *   DATABASE_URL=... SUPABASE_JWT_SECRET=<32+> \
 *     node --import tsx scripts/bootstrap-critic.ts <critic-rolespec.json>
 */
import { readFileSync } from "node:fs";
import { createHmac } from "node:crypto";
import pg from "pg";
import { roleVersionSpecSchema, SCHEMA_VERSION } from "../../role-factory/src/schema.ts";
import { contentHash } from "../../role-factory/src/hash.ts";

const specPath = process.argv[2];
if (!specPath) {
  console.error("usage: bootstrap-critic.ts <rolespec.json>");
  process.exit(2);
}
const databaseUrl = process.env.DATABASE_URL;
const jwtSecret = process.env.SUPABASE_JWT_SECRET;
if (!databaseUrl) throw new Error("DATABASE_URL is required");
if (!jwtSecret || jwtSecret.length < 32) throw new Error("SUPABASE_JWT_SECRET (32+ chars) is required");

const parsed = roleVersionSpecSchema.safeParse(JSON.parse(readFileSync(specPath, "utf8")));
if (!parsed.success) {
  console.error("RoleSpec is invalid:");
  for (const issue of parsed.error.issues) console.error(" -", issue.path.join("."), ":", issue.message);
  process.exit(1);
}
const specification = parsed.data;
const specificationHash = contentHash(specification);

void (async () => {
  const client = new pg.Client({ connectionString: databaseUrl });
  await client.connect();
  try {
    await client.query("BEGIN");

    const org = await client.query("select id from org.organisations order by created_at limit 1");
    if (org.rowCount === 0) throw new Error("no organisation exists");
    const organisationId = org.rows[0].id;

    const existingSpec = await client.query(
      "select id from roles.role_specs where organisation_id = $1 and role_key = 'critic'",
      [organisationId],
    );
    let roleSpecId;
    if (existingSpec.rowCount > 0) {
      roleSpecId = existingSpec.rows[0].id;
    } else {
      const created = await client.query(
        `insert into roles.role_specs (organisation_id, role_key, display_name, category, description)
         values ($1, 'critic', $2, 'REVIEWER', $3) returning id`,
        [organisationId, specification.identity.title, specification.mission.slice(0, 400)],
      );
      roleSpecId = created.rows[0].id;
    }

    const existingVersion = await client.query(
      "select id, specification_hash from roles.role_versions where role_spec_id = $1 and role_version = 1",
      [roleSpecId],
    );
    let roleVersionId;
    const creator = await client.query(
      "select id from identity.users where status = 'ACTIVE' order by created_at limit 1",
    );
    if (creator.rowCount === 0) throw new Error("no active human actor to attribute the role version to");
    const creatorId = creator.rows[0].id;
    if (existingVersion.rowCount > 0) {
      roleVersionId = existingVersion.rows[0].id;
      if (existingVersion.rows[0].specification_hash !== specificationHash) {
        throw new Error("critic role version 1 exists with a different specification hash; bump the version");
      }
      // A role version with no recorded creator is rejected by the authority
      // resolver, so repair it rather than leaving an unusable version behind.
      await client.query(
        `update roles.role_versions
         set created_by_actor_type = 'HUMAN', created_by_actor_id = $2
         where id = $1 and created_by_actor_id is null`,
        [roleVersionId, creatorId],
      );
    } else {
      const created = await client.query(
        `insert into roles.role_versions
           (organisation_id, role_spec_id, role_version, status, specification,
            schema_version, specification_hash, created_by_actor_type, created_by_actor_id, effective_from)
         values ($1, $2, 1, 'ACTIVE', $3::jsonb, $4, $5, 'HUMAN', $6, now() - interval '1 minute')
         returning id`,
        [organisationId, roleSpecId, JSON.stringify(specification), SCHEMA_VERSION, specificationHash, creatorId],
      );
      roleVersionId = created.rows[0].id;
    }

    const existingAgent = await client.query(
      "select id from agents.instances where organisation_id = $1 and display_name = $2 limit 1",
      [organisationId, "Independent Critic"],
    );
    let agentId;
    if (existingAgent.rowCount > 0) {
      agentId = existingAgent.rows[0].id;
    } else {
      const created = await client.query(
        `insert into agents.instances
           (organisation_id, role_version_id, display_name, employment_type, status,
            autonomy_level, runtime_profile_key)
         values ($1, $2, $3, 'PERMANENT', 'AVAILABLE', 'GUIDED', 'hermes-generic')
         returning id`,
        [organisationId, roleVersionId, "Independent Critic"],
      );
      agentId = created.rows[0].id;
    }

    const existingAssignment = await client.query(
      `select id from mycelium.actor_role_assignments
       where organisation_id = $1 and actor_type = 'AGENT' and actor_id = $2`,
      [organisationId, agentId],
    );
    if (existingAssignment.rowCount === 0) {
      await client.query(
        `insert into mycelium.actor_role_assignments
           (organisation_id, actor_type, actor_id, role_version_id, status,
            effective_from, assigned_by_actor_type, assigned_by_actor_id)
         values ($1, 'AGENT', $2, $3, 'ACTIVE', now() - interval '1 minute', 'SYSTEM', $2)`,
        [organisationId, agentId, roleVersionId],
      );
    }

    await client.query("COMMIT");

    const now = Math.floor(Date.now() / 1000);
    const header = Buffer.from(JSON.stringify({ alg: "HS256", typ: "JWT" })).toString("base64url");
    const payload = Buffer.from(JSON.stringify({
      sub: `agent:${agentId}`,
      role: "authenticated",
      aud: "authenticated",
      iat: now,
      exp: now + 3600,
      app_metadata: {
        mycelium_actor_type: "AGENT",
        mycelium_actor_id: agentId,
        mycelium_organisation_id: organisationId,
      },
    })).toString("base64url");
    const signature = createHmac("sha256", jwtSecret).update(`${header}.${payload}`).digest("base64url");

    console.log(JSON.stringify({
      organisationId,
      roleSpecId,
      roleVersionId,
      agentId,
      specificationHash,
      token: `${header}.${payload}.${signature}`,
    }, null, 2));
  } catch (error) {
    await client.query("ROLLBACK").catch(() => {});
    console.error("bootstrap failed:", error.message);
    process.exitCode = 1;
  } finally {
    await client.end();
  }
})();
