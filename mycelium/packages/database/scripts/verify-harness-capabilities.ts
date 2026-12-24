/**
 * Verify the harness-capability grant on the LIVE database, by execution.
 *
 * For every actor it resolves the role version through its ACTIVE
 * `mycelium.actor_role_assignments` row (the same path the canonical
 * PostgresMyceliumAuthorityResolver uses), parses that version's specification
 * with the role-factory schema, and runs the real policy engine
 * (`evaluateDomainCommand`) for each of the six harness commands. Nothing about
 * the decision is inferred by reading the spec: the engine returns it.
 *
 *   DATABASE_URL=postgres://... node --import tsx scripts/verify-harness-capabilities.ts [--history]
 *
 * `--history` additionally evaluates role version 1 of the guardian and critic,
 * which remain ACTIVE rows, to show the before-grant decision for the same
 * command and the same actor.
 */
import pg from "pg";
import { roleVersionSpecSchema } from "../../role-factory/src/schema.ts";
import { evaluateDomainCommand } from "../../policy-engine/src/domain-command.ts";
import { COMMAND_CAPABILITY_REQUIREMENTS } from "../../policy-engine/src/capability-keys.ts";
import type { ActorRef, DomainCommandPolicyRequest, RoleVersion } from "@genesis/domain";

const databaseUrl = process.env.DATABASE_URL;
if (!databaseUrl) {
  console.error("DATABASE_URL is required");
  process.exit(2);
}
const includeHistory = process.argv.includes("--history");

const ACTORS = [
  { label: "guardian (HUMAN)", roleKey: "guardian", actorType: "HUMAN", displayName: "Guardian" },
  { label: "critic (AGENT)", roleKey: "critic", actorType: "AGENT", displayName: "Independent Critic" },
  { label: "harness worker (AGENT)", roleKey: "gaot_harness_worker", actorType: "AGENT", displayName: "GAOT Harness Worker" },
] as const;

const client = new pg.Client({ connectionString: databaseUrl });
await client.connect();

type DecisionRow = {
  actor: string;
  actorType: string;
  roleKey: string;
  roleVersion: number;
  roleVersionId: string;
  roleStatus: string;
  assignmentStatus: string;
  command: string;
  capabilityKey: string;
  outcome: string;
  reasonCode: string | null;
  explanation: string | null;
};

const decisions: DecisionRow[] = [];

async function evaluateActor(input: {
  label: string;
  roleKey: string;
  actorType: "HUMAN" | "AGENT";
  actorId: string;
  roleVersionId: string;
  roleVersion: number;
  roleStatus: string;
  assignmentStatus: string;
  organisationId: string;
  organisationStatus: "ACTIVE" | "PAUSED" | "SUSPENDED" | "ARCHIVED";
  specification: unknown;
}): Promise<void> {
  const spec = roleVersionSpecSchema.parse(input.specification);
  const roleVersion = {
    id: input.roleVersionId,
    roleSpecId: "",
    organisationId: input.organisationId,
    version: input.roleVersion,
    status: input.roleStatus,
    ...spec,
  } as unknown as RoleVersion;

  const actor = { type: input.actorType, id: input.actorId } as unknown as ActorRef;

  for (const [command, requirement] of Object.entries(COMMAND_CAPABILITY_REQUIREMENTS)) {
    const request = {
      organisationId: input.organisationId,
      actor,
      commandType: command,
      payload: {},
      context: {
        organisation: { id: input.organisationId, status: input.organisationStatus },
        roleVersion,
        autonomyLevel: "GUIDED",
      },
    } as unknown as DomainCommandPolicyRequest;

    const decision = evaluateDomainCommand(request);
    decisions.push({
      actor: input.label,
      actorType: input.actorType,
      roleKey: input.roleKey,
      roleVersion: input.roleVersion,
      roleVersionId: input.roleVersionId,
      roleStatus: input.roleStatus,
      assignmentStatus: input.assignmentStatus,
      command,
      capabilityKey: requirement.capabilityKey,
      outcome: decision.outcome,
      reasonCode: "reasonCode" in decision ? decision.reasonCode : null,
      explanation: "explanation" in decision ? decision.explanation : null,
    });
  }
}

try {
  const org = await client.query("select id, status from org.organisations order by created_at limit 1");
  if (org.rowCount === 0) throw new Error("no organisation");
  const organisationId: string = org.rows[0].id;
  const organisationStatus = org.rows[0].status;

  for (const target of ACTORS) {
    const actorRow =
      target.actorType === "HUMAN"
        ? await client.query(
            `select id from identity.users where display_name = $1 and status = 'ACTIVE' order by created_at limit 1`,
            [target.displayName],
          )
        : await client.query(
            `select id from agents.instances where organisation_id = $1 and display_name = $2
             order by created_at limit 1`,
            [organisationId, target.displayName],
          );

    if (actorRow.rowCount === 0) {
      decisions.push({
        actor: target.label,
        actorType: target.actorType,
        roleKey: target.roleKey,
        roleVersion: 0,
        roleVersionId: "",
        roleStatus: "MISSING",
        assignmentStatus: "MISSING",
        command: "*",
        capabilityKey: "*",
        outcome: "ABSENT",
        reasonCode: "ACTOR_NOT_FOUND",
        explanation: `no ${target.actorType} actor named "${target.displayName}"`,
      });
      continue;
    }
    const actorId: string = actorRow.rows[0].id;

    const binding = await client.query(
      `select a.status as assignment_status, v.id, v.role_version, v.status as role_status, v.specification
       from mycelium.actor_role_assignments a
       join roles.role_versions v on v.id = a.role_version_id
       where a.organisation_id = $1 and a.actor_type = $2 and a.actor_id = $3 and a.status = 'ACTIVE'`,
      [organisationId, target.actorType, actorId],
    );

    if (binding.rowCount === 0) {
      decisions.push({
        actor: target.label,
        actorType: target.actorType,
        roleKey: target.roleKey,
        roleVersion: 0,
        roleVersionId: "",
        roleStatus: "MISSING",
        assignmentStatus: "MISSING",
        command: "*",
        capabilityKey: "*",
        outcome: "ABSENT",
        reasonCode: "NO_ACTIVE_ASSIGNMENT",
        explanation: "actor has no ACTIVE role assignment; the authorizer would deny every command",
      });
    } else {
      const row = binding.rows[0];
      await evaluateActor({
        label: target.label,
        roleKey: target.roleKey,
        actorType: target.actorType,
        actorId,
        roleVersionId: row.id,
        roleVersion: row.role_version,
        roleStatus: row.role_status,
        assignmentStatus: row.assignment_status,
        organisationId,
        organisationStatus,
        specification: row.specification,
      });
    }

    if (includeHistory && target.roleKey !== "gaot_harness_worker") {
      const historic = await client.query(
        `select v.id, v.role_version, v.status as role_status, v.specification
         from roles.role_versions v
         join roles.role_specs s on s.id = v.role_spec_id
         where s.organisation_id = $1 and s.role_key = $2 and v.role_version = 1`,
        [organisationId, target.roleKey],
      );
      if ((historic.rowCount ?? 0) > 0) {
        const row = historic.rows[0];
        await evaluateActor({
          label: `${target.label} [history]`,
          roleKey: target.roleKey,
          actorType: target.actorType,
          actorId,
          roleVersionId: row.id,
          roleVersion: row.role_version,
          roleStatus: row.role_status,
          assignmentStatus: "HISTORIC",
          organisationId,
          organisationStatus,
          specification: row.specification,
        });
      }
    }
  }

  console.log(JSON.stringify({ organisationId, decisions }, null, 2));
} catch (error) {
  console.error("verify failed:", (error as Error).message);
  process.exitCode = 1;
} finally {
  await client.end();
}
