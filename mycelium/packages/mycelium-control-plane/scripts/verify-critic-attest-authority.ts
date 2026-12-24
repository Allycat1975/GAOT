/**
 * Prove who may attest, by executing the policy engine.
 *
 * This is the same composition `createPostgresMyceliumCommandService` uses —
 * `PolicyEngineCommandAuthorizer` over `PostgresMyceliumAuthorityResolver` over
 * `PostgresMyceliumPolicyContextSource` — so the decision below is the decision
 * the API would take, not a re-implementation of it. Nothing here is stubbed:
 * the role version is loaded from `mycelium.actor_role_assignments` joined to
 * the hash-pinned `roles.role_versions` row, exactly as production does.
 *
 * Expected, after Critic v3:
 *
 *   critic  (AGENT)  mycelium.verifier.attest -> ALLOW   v3 grants evidence.attest
 *   worker  (AGENT)  mycelium.verifier.attest -> DENY    CAPABILITY_NOT_GRANTED
 *   guardian(HUMAN)  mycelium.verifier.attest -> DENY    ACTOR_TYPE_NOT_PERMITTED
 *
 * A mismatch exits non-zero: this is an assertion, not a report.
 *
 *   DATABASE_URL=postgres://... node --import tsx scripts/verify-critic-attest-authority.ts
 */
import { createDatabase } from "../../database/src/index.ts";
import { PolicyEngineCommandAuthorizer } from "../src/policy-authorizer.ts";
import {
  PostgresMyceliumAuthorityResolver,
  PostgresMyceliumPolicyContextSource,
} from "../src/postgres-authority-resolver.ts";
import { DefaultPolicyEngine } from "../../policy-engine/src/index.ts";
import type { CanonicalId, MyceliumActor } from "../../mycelium-contracts/src/index.ts";

const databaseUrl = process.env.DATABASE_URL;
if (!databaseUrl) {
  console.error("DATABASE_URL is required");
  process.exit(2);
}

const db = createDatabase(databaseUrl);
const authorizer = new PolicyEngineCommandAuthorizer(
  new PostgresMyceliumAuthorityResolver(db, new PostgresMyceliumPolicyContextSource(db)),
  new DefaultPolicyEngine(),
);

const organisation = await db.selectFrom("org.organisations").select("id").limit(1).executeTakeFirst();
if (!organisation) throw new Error("no organisation exists; seed one first");
const organisationId = organisation.id as unknown as CanonicalId;

const resolver = new PostgresMyceliumAuthorityResolver(db, new PostgresMyceliumPolicyContextSource(db));

async function actorByDisplayName(displayName: string): Promise<MyceliumActor> {
  const agent = await db
    .selectFrom("agents.instances")
    .select(["id"])
    .where("organisation_id", "=", organisation.id)
    .where("display_name", "=", displayName)
    .executeTakeFirst();
  if (!agent) throw new Error(`no agent instance named "${displayName}"`);
  return { type: "AGENT", id: agent.id as unknown as CanonicalId };
}

async function guardianActor(): Promise<MyceliumActor> {
  const user = await db
    .selectFrom("identity.users")
    .select(["id"])
    .where("display_name", "=", "Guardian")
    .where("status", "=", "ACTIVE")
    .executeTakeFirst();
  if (!user) throw new Error("no ACTIVE Guardian identity user exists");
  return { type: "HUMAN", id: user.id as unknown as CanonicalId };
}

// The payload is a well-formed attestation body. Its content does not affect
// the capability decision, but a realistic one keeps this honest: the same
// authorizer is later handed the real command.
const payload = {
  organisationId,
  runId: "00000000-0000-4000-8000-000000000003",
  workUnitId: "00000000-0000-4000-8000-000000000002",
  artefactKind: "MANIFEST",
  contentHash: "a".repeat(64),
  signature: "AA==",
  signedAt: new Date(0).toISOString(),
};

const cases: { label: string; actor: MyceliumActor; expected: "ALLOW" | "DENY" }[] = [
  { label: "critic", actor: await actorByDisplayName("Independent Critic"), expected: "ALLOW" },
  { label: "worker", actor: await actorByDisplayName("GAOT Harness Worker"), expected: "DENY" },
  { label: "guardian", actor: await guardianActor(), expected: "DENY" },
];

const results: unknown[] = [];
let failures = 0;

for (const testCase of cases) {
  const roleVersion = await resolver.loadActorRole({ organisationId, actor: testCase.actor });
  const decision = await authorizer.authorize({
    commandType: "mycelium.verifier.attest",
    organisationId,
    actor: testCase.actor,
    payload,
  });
  const observed = decision.outcome === "ALLOW" ? "ALLOW" : "DENY";
  const ok = observed === testCase.expected;
  if (!ok) failures += 1;
  results.push({
    actor: testCase.label,
    actorType: testCase.actor.type,
    actorId: testCase.actor.id,
    roleVersion: roleVersion ? `v${roleVersion.version} (${roleVersion.identity?.shortTitle ?? "?"})` : "none",
    roleVersionId: roleVersion?.id ?? null,
    decision: decision.outcome,
    ...(decision.outcome === "ALLOW" ? {} : { reason: decision.reason }),
    expected: testCase.expected,
    ok,
  });
}

await db.destroy();
console.log(JSON.stringify(results, null, 2));
if (failures > 0) {
  console.error(`${failures} of ${cases.length} expectations failed`);
  process.exitCode = 1;
}
