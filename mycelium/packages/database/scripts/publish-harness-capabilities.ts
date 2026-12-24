/**
 * Grant the six harness capabilities by publishing NEW role versions.
 *
 * The Guardian authorised granting the six capability keys from
 * `packages/policy-engine/src/capability-keys.ts`. Because capability grants
 * live inside an immutable, hash-pinned RoleSpec, the only correct way to grant
 * them is a new version per role — v1 rows are left exactly as they are.
 *
 *   guardian              v1 -> v2   HUMAN  : + run.fail, escalation.answer,
 *                                             evidence.attach, budget.reserve
 *   critic                v1 -> v2   AGENT  : + evidence.attach
 *   gaot_harness_worker   new v1     AGENT  : + work_unit.claim, run.fail,
 *                                             escalation.open, evidence.attach,
 *                                             budget.reserve
 *
 * Deliberately NOT granted to the guardian: work_unit.claim and
 * escalation.open. Both are AGENT-only by actor rule, so a HUMAN grant could
 * never be exercised; least privilege is to omit the key rather than carry a
 * permission that is dead by construction.
 *
 * Idempotent and pinned: each call names the exact version it publishes, so
 * re-running reuses that row when the hash matches, leaves the assignment
 * alone, and REFUSES when the same number already holds a different hash. A
 * later grant is therefore a new pinned version (v3), never an edit to v2.
 *
 *   DATABASE_URL=postgres://... node --import tsx scripts/publish-harness-capabilities.ts
 */
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import pg from "pg";
import { publishRoleVersion, type PublishRoleVersionResult } from "./lib/publish-role-version.ts";

const here = dirname(fileURLToPath(import.meta.url));
const rolespecDir = join(here, "..", "rolespecs");

const databaseUrl = process.env.DATABASE_URL;
if (!databaseUrl) {
  console.error("DATABASE_URL is required");
  process.exit(2);
}

const readSpec = (file: string): unknown => JSON.parse(readFileSync(join(rolespecDir, file), "utf8"));

const client = new pg.Client({ connectionString: databaseUrl });
await client.connect();

const results: PublishRoleVersionResult[] = [];

try {
  await client.query("BEGIN");

  const organisation = await client.query("select id from org.organisations order by created_at limit 1");
  if (organisation.rowCount === 0) throw new Error("no organisation exists; seed one first");
  const organisationId: string = organisation.rows[0].id;

  // The Guardian is both the publishing authority and the HUMAN actor bound to
  // the guardian role. Its identity user must already exist.
  const guardianUser = await client.query(
    `select id from identity.users where display_name = 'Guardian' and status = 'ACTIVE'
     order by created_at limit 1`,
  );
  if (guardianUser.rowCount === 0) throw new Error("no ACTIVE Guardian identity user exists");
  const guardianUserId: string = guardianUser.rows[0].id;
  const publisher = { actorType: "HUMAN" as const, actorId: guardianUserId };

  const criticAgent = await client.query(
    `select id from agents.instances
     where organisation_id = $1 and display_name = 'Independent Critic' order by created_at limit 1`,
    [organisationId],
  );
  if (criticAgent.rowCount === 0) throw new Error("no 'Independent Critic' agent instance exists");
  const criticAgentId: string = criticAgent.rows[0].id;

  results.push(
    await publishRoleVersion(client, {
      organisationId,
      roleKey: "guardian",
      version: 2,
      category: "EXECUTIVE",
      displayName: "Guardian of Genesis Holdings",
      description: "Final human authority: accepts work, answers escalations, holds the governing documents.",
      specification: readSpec("guardian.v2.json"),
      publishedBy: publisher,
      binding: { actorType: "HUMAN", actorId: guardianUserId },
    }),
  );

  results.push(
    await publishRoleVersion(client, {
      organisationId,
      roleKey: "critic",
      version: 2,
      category: "REVIEWER",
      displayName: "Independent Critic",
      description: "Independent reviewer of finished Runs; never executes, accepts or dispatches work.",
      specification: readSpec("critic.v2.json"),
      publishedBy: publisher,
      binding: { actorType: "AGENT", actorId: criticAgentId },
    }),
  );

  results.push(
    await publishRoleVersion(client, {
      organisationId,
      roleKey: "gaot_harness_worker",
      version: 1,
      category: "EXECUTOR",
      displayName: "GAOT Harness Worker",
      description:
        "The identity a harness uses to execute one explicitly assigned WorkUnit; it never selects its own work.",
      specification: readSpec("gaot_harness_worker.v1.json"),
      publishedBy: publisher,
      binding: { actorType: "AGENT", agentDisplayName: "GAOT Harness Worker" },
    }),
  );

  await client.query("COMMIT");

  console.log(JSON.stringify({ organisationId, guardianUserId, published: results }, null, 2));
} catch (error) {
  await client.query("ROLLBACK").catch(() => {});
  console.error("publish failed:", (error as Error).message);
  process.exitCode = 1;
} finally {
  await client.end();
}
