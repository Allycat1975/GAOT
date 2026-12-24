/**
 * Publish Critic v3 — the version that may attest evidence.
 *
 * `verifier/attest` (migration 000027) is gated on the capability
 * `evidence.attest`, which no published role version carries. Critic v2 carries
 * `evidence.attach` only, and role versions are hash-pinned, so the grant is a
 * new version — never an edit to v2.
 *
 *   critic v2 -> v3   AGENT : + evidence.attest (ALLOW, AUTO)
 *
 * Nothing else changes, and this script proves it rather than asserting it: it
 * parses v2 and v3, strips `capabilities` from both, and refuses to publish if
 * the residue differs or if the capability delta is anything other than exactly
 * one added `evidence.attest` grant. A drift in mission, authority, output
 * requirements or prohibitions therefore cannot ride along unnoticed.
 *
 * Idempotent and pinned, exactly like `publish-harness-capabilities.ts`: the
 * call names version 3, so a re-run reuses the row when the hash matches and
 * REFUSES when v3 already holds a different hash. v2 is never touched — the
 * primitive only ever INSERTs a new version and re-points the assignment.
 *
 *   DATABASE_URL=postgres://... node --import tsx scripts/publish-critic-v3.ts
 */
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import pg from "pg";
import { publishRoleVersion, type PublishRoleVersionResult } from "./lib/publish-role-version.ts";
import { contentHash } from "../../role-factory/src/hash.ts";

const here = dirname(fileURLToPath(import.meta.url));
const rolespecDir = join(here, "..", "rolespecs");

const databaseUrl = process.env.DATABASE_URL;
if (!databaseUrl) {
  console.error("DATABASE_URL is required");
  process.exit(2);
}

const readSpec = (file: string): Record<string, unknown> =>
  JSON.parse(readFileSync(join(rolespecDir, file), "utf8")) as Record<string, unknown>;

const canonicalJson = (value: unknown): string => JSON.stringify(value);

/**
 * The proof that v3 is v2 plus one capability and nothing else.
 *
 * Returns the added and removed capability keys so the operator can see the
 * delta; throws when any non-capability field moved, when a capability that
 * existed in v2 was removed or altered, or when the only added grant is not
 * `evidence.attest` ALLOW AUTO.
 */
function assertOnlyAttestationCapabilityChanged(
  v2: Record<string, unknown>,
  v3: Record<string, unknown>,
): { added: string[]; removed: string[] } {
  const { capabilities: v2Caps, ...v2Rest } = v2 as { capabilities?: unknown[] };
  const { capabilities: v3Caps, ...v3Rest } = v3 as { capabilities?: unknown[] };
  if (canonicalJson(v2Rest) !== canonicalJson(v3Rest)) {
    const differing = Object.keys({ ...v2Rest, ...v3Rest }).filter(
      (key) => canonicalJson((v2Rest as Record<string, unknown>)[key]) !== canonicalJson((v3Rest as Record<string, unknown>)[key]),
    );
    throw new Error(
      `critic v3 differs from v2 outside \`capabilities\` (${differing.join(", ")}); ` +
        "the attestation version must change nothing else",
    );
  }

  const key = (capability: unknown): string =>
    String((capability as { capabilityKey?: unknown }).capabilityKey);
  const before = new Map((v2Caps ?? []).map((capability) => [key(capability), canonicalJson(capability)]));
  const after = new Map((v3Caps ?? []).map((capability) => [key(capability), canonicalJson(capability)]));

  const added = [...after.keys()].filter((candidate) => !before.has(candidate));
  const removed = [...before.keys()].filter((candidate) => !after.has(candidate));
  const altered = [...before.keys()].filter(
    (candidate) => after.has(candidate) && before.get(candidate) !== after.get(candidate),
  );

  if (removed.length > 0) throw new Error(`v3 drops capability ${removed.join(", ")}; an attestation version may only add`);
  if (altered.length > 0) throw new Error(`v3 re-grants capability ${altered.join(", ")} differently; that is a separate change`);
  if (added.length !== 1 || added[0] !== "evidence.attest") {
    throw new Error(`v3 adds ${added.length === 0 ? "nothing" : added.join(", ")}; the only new grant may be evidence.attest`);
  }
  const grant = JSON.parse(after.get("evidence.attest") as string) as {
    effect?: string;
    executionMode?: string;
  };
  if (grant.effect !== "ALLOW" || grant.executionMode !== "AUTO") {
    throw new Error(
      `evidence.attest is granted ${grant.effect}/${grant.executionMode}; attestation needs ALLOW/AUTO to be exercisable`,
    );
  }
  return { added, removed };
}

const v2 = readSpec("critic.v2.json");
const v3 = readSpec("critic.v3.json");
const capabilityDelta = assertOnlyAttestationCapabilityChanged(v2, v3);

const client = new pg.Client({ connectionString: databaseUrl });
await client.connect();

const results: PublishRoleVersionResult[] = [];

try {
  await client.query("BEGIN");

  const organisation = await client.query("select id from org.organisations order by created_at limit 1");
  if (organisation.rowCount === 0) throw new Error("no organisation exists; seed one first");
  const organisationId: string = organisation.rows[0].id;

  // The Guardian is the publishing authority here exactly as it was for
  // guardian v2 / critic v2 / gaot_harness_worker v1.
  const guardianUser = await client.query(
    `select id from identity.users where display_name = 'Guardian' and status = 'ACTIVE'
     order by created_at limit 1`,
  );
  if (guardianUser.rowCount === 0) throw new Error("no ACTIVE Guardian identity user exists");
  const guardianUserId: string = guardianUser.rows[0].id;

  // The binding actor is the existing Critic instance: its authority binding
  // is re-pointed at v3, and the v2 binding stays as REVOKEd history.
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
      roleKey: "critic",
      version: 3,
      category: "REVIEWER",
      displayName: "Independent Critic",
      description: "Independent reviewer of finished Runs; never executes, accepts or dispatches work.",
      specification: v3,
      publishedBy: { actorType: "HUMAN", actorId: guardianUserId },
      binding: { actorType: "AGENT", actorId: criticAgentId },
    }),
  );

  await client.query("COMMIT");

  console.log(JSON.stringify({
    organisationId,
    guardianUserId,
    criticAgentId,
    capabilityDelta,
    v2Hash: contentHash(v2),
    v3Hash: contentHash(v3),
    published: results,
  }, null, 2));
} catch (error) {
  await client.query("ROLLBACK").catch(() => {});
  console.error("publish failed:", (error as Error).message);
  process.exitCode = 1;
} finally {
  await client.end();
}
