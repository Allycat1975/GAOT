import { randomUUID } from "node:crypto";
import type { Kysely, Transaction } from "kysely";
import { sql } from "kysely";
import type { Database } from "@genesis/database";
import type { ActorRef, DomainEvent } from "@genesis/domain";
import { writeOutboxEvent } from "@genesis/events";
import { contentHash, roleVersionSpecSchema } from "@genesis/role-factory";
import type {
  AnswerEscalationCommand,
  AttachEvidenceCommand,
  AttestEvidenceCommand,
  CanonicalId,
  ClaimWorkUnitCommand,
  CompleteWorkUnitRunCommand,
  CreateWorkUnitCommand,
  FailWorkUnitRunCommand,
  MyceliumActor,
  OpenEscalationCommand,
  RegisterWorkerCommand,
  ReserveBudgetCommand,
  RunStatus,
  StartWorkUnitRunCommand,
  WorkUnitStatus,
} from "@genesis/mycelium-contracts";
import { RUN_FAILURE_REASON_CODES } from "@genesis/mycelium-contracts";
import type {
  MyceliumCommandStore,
  StoredAttestationReceipt,
  StoredBudgetReservationReceipt,
  StoredCommandReceipt,
  StoredEscalationReceipt,
  StoredEvidenceReceipt,
  StoredGuardianVerdictReceipt,
  StoredLeaseReceipt,
  StoredPlan,
  StoredRun,
  StoredRunFailureReceipt,
  StoredWorkUnit,
  StoredCriticReview,
  StoredGoal,
  SubmitGuardianVerdictInput,
} from "./ports.js";
import { isLegalGoalTransition } from "./goals.js";
import { CommandDeniedError, CommandPreconditionError } from "./errors.js";
import {
  ESCALATION_RESUME_LEASE_SECONDS,
  SELF_ANSWER_REASON,
  admitAttestation,
  assertEvidenceAttachmentAuthority,
  assertLeaseToken,
  assertReservation,
  assertRunFailureOutcome,
  assertRunReceipts,
  claimAssignmentRefusal,
  escalationClosureReason,
  leaseIsLive,
  normaliseContentHash,
  normaliseSignedAt,
  resolveLeaseSeconds,
  runStatusForFailureOutcome,
  summariseEvidenceVerification,
  verifyEvidenceContent,
  workUnitStatusForFailureOutcome,
} from "./harness-rules.js";

const canonical = (value: string): CanonicalId => value as CanonicalId;
const actorRef = (actor: MyceliumActor): ActorRef => actor as ActorRef;

/** Establish the tenant context before any transaction touches RLS-protected donor tables. */
const setOrganisationContext = (trx: Transaction<Database>, organisationId: CanonicalId): Promise<void> =>
  sql`select set_organisation(${organisationId}::uuid)`.execute(trx).then(() => undefined);

async function assertOwnerActor(trx: Transaction<Database>, organisationId: CanonicalId, actor: MyceliumActor): Promise<void> {
  if (actor.type === "SYSTEM") return;
  const found = actor.type === "AGENT"
    ? await trx.selectFrom("agents.instances").select("id").where("id", "=", actor.id).where("organisation_id", "=", organisationId).where("status", "!=", "RETIRED").executeTakeFirst()
    : await trx.selectFrom("org.memberships as m").innerJoin("identity.users as u", "u.id", "m.user_id").select("m.user_id").where("m.user_id", "=", actor.id).where("m.organisation_id", "=", organisationId).where("m.status", "=", "ACTIVE").where("u.status", "=", "ACTIVE").executeTakeFirst();
  if (!found) throw new Error("owner actor must be an in-organisation principal");
}

async function assertNoGoalCycle(trx: Transaction<Database>, organisationId: CanonicalId, goalId: CanonicalId, parentGoalId: CanonicalId): Promise<void> {
  const result = await sql<{ cycle: boolean }>`
    WITH RECURSIVE ancestors(id, parent_goal_id) AS (
      SELECT id, parent_goal_id FROM work.goals
      WHERE organisation_id = ${organisationId}::uuid AND id = ${parentGoalId}::uuid
      UNION
      SELECT g.id, g.parent_goal_id FROM work.goals g
      JOIN ancestors a ON g.id = a.parent_goal_id
      WHERE g.organisation_id = ${organisationId}::uuid
    )
    SELECT EXISTS (SELECT 1 FROM ancestors WHERE id = ${goalId}::uuid) AS cycle
  `.execute(trx);
  if (result.rows[0]?.cycle) throw new Error("goal parent relationship would create a cycle");
}

/** Critic PASS deliberately does not imply acceptance: only Guardian can do that. */
export const workUnitStatusForCriticOutcome = (outcome: "PASS" | "REVISE" | "ESCALATE"): "AWAITING_REVIEW" | "REVISION_REQUIRED" | "ESCALATED" =>
  outcome === "PASS" ? "AWAITING_REVIEW" : outcome === "REVISE" ? "REVISION_REQUIRED" : "ESCALATED";

/**
 * The work-unit row as the lease rules need it. Read through raw SQL because
 * the Kysely mirror in `@genesis/database` has not been regenerated for
 * migration 000023; the column names are the migration's, not invented here.
 */
type WorkUnitLeaseRow = {
  id: string;
  status: WorkUnitStatus;
  assigned_worker_id: string | null;
  role_version_id: string | null;
  leased_by_agent_id: string | null;
  lease_expires_at: Date | null;
  lease_token: string | null;
  version: number;
};

/** Lock the unit row so every lease decision is serialised against its rival. */
async function lockWorkUnit(trx: Transaction<Database>, organisationId: CanonicalId, workUnitId: CanonicalId): Promise<WorkUnitLeaseRow | undefined> {
  const result = await sql<WorkUnitLeaseRow>`
    select id, status, assigned_worker_id, role_version_id, leased_by_agent_id, lease_expires_at, lease_token, version
    from mycelium.work_units
    where organisation_id = ${organisationId}::uuid and id = ${workUnitId}::uuid
    for update
  `.execute(trx);
  return result.rows[0];
}

/** One `mycelium.run_receipts` row, written inside the caller's transaction. */
async function writeRunReceipt(
  trx: Transaction<Database>,
  input: { organisationId: CanonicalId; runId: string; workUnitId: string; kind: string; status: string; payload: unknown },
): Promise<void> {
  await sql`
    insert into mycelium.run_receipts (organisation_id, run_id, work_unit_id, kind, status, payload)
    values (
      ${input.organisationId}::uuid,
      ${input.runId}::uuid,
      ${input.workUnitId}::uuid,
      ${input.kind},
      ${input.status},
      ${JSON.stringify(input.payload ?? {})}::jsonb
    )
  `.execute(trx);
}

/**
 * PostgreSQL implementation. It never exposes a table repository: each
 * method owns a transaction containing canonical mutation, audit event, and
 * transactional outbox event.
 */
export class PostgresMyceliumCommandStore implements MyceliumCommandStore {
  constructor(private readonly db: Kysely<Database>) {}

  async bootstrapMembership(input: { organisationId: CanonicalId; actor: MyceliumActor }): Promise<StoredCommandReceipt> {
    return this.db.transaction().execute(async (trx) => {
      await setOrganisationContext(trx, input.organisationId);
      if (input.actor.type !== "HUMAN") throw new Error("initial membership requires a human actor");
      await sql`select pg_advisory_xact_lock(hashtextextended(${input.organisationId}::text, 0))`.execute(trx);
      const organisation = await trx.selectFrom("org.organisations").select("id")
        .where("id", "=", input.organisationId).where("status", "=", "ACTIVE").executeTakeFirst();
      const assignment = await trx.selectFrom("mycelium.actor_role_assignments as assignment")
        .innerJoin("roles.role_versions as role", "role.id", "assignment.role_version_id")
        .select("assignment.id")
        .where("assignment.organisation_id", "=", input.organisationId)
        .where("assignment.actor_type", "=", "HUMAN")
        .where("assignment.actor_id", "=", input.actor.id)
        .where("assignment.status", "=", "ACTIVE")
        .where("role.status", "=", "ACTIVE")
        .executeTakeFirst();
      const existing = await trx.selectFrom("org.memberships").select(({ fn }) => fn.countAll<number>().as("count"))
        .where("organisation_id", "=", input.organisationId).executeTakeFirstOrThrow();
      if (!organisation || !assignment) throw new Error("initial membership requires an active organisation and pre-authorised human role assignment");
      if (Number(existing.count) !== 0) throw new Error("initial membership bootstrap is closed once any membership exists");
      const row = await trx.insertInto("org.memberships").values({ organisation_id: input.organisationId, user_id: input.actor.id, role: "OWNER", status: "ACTIVE" })
        .returning(["id", "version", "updated_at"]).executeTakeFirstOrThrow();
      await this.record(trx, { organisationId: input.organisationId, actor: input.actor, eventType: "mycelium.membership.bootstrapped", aggregateType: "org.membership", aggregateId: row.id, version: row.version, payload: { membershipId: row.id, role: "OWNER" } });
      return { id: canonical(row.id), version: row.version, acceptedAt: row.updated_at };
    });
  }

  async authorizeProvisioning(input: { organisationId: CanonicalId; actor: MyceliumActor; approvalReference: string }): Promise<StoredCommandReceipt> {
    return this.db.transaction().execute(async (trx) => {
      await setOrganisationContext(trx, input.organisationId);
      if (input.actor.type !== "HUMAN") throw new Error("provisioning authority requires a human owner");
      await sql`select pg_advisory_xact_lock(hashtextextended(${input.organisationId}::text, 0))`.execute(trx);
      const membership = await trx.selectFrom("org.memberships").select("id")
        .where("organisation_id", "=", input.organisationId)
        .where("user_id", "=", input.actor.id)
        .where("role", "=", "OWNER")
        .where("status", "=", "ACTIVE")
        .executeTakeFirst();
      const current = await trx.selectFrom("mycelium.actor_role_assignments as assignment")
        .innerJoin("roles.role_versions as role", "role.id", "assignment.role_version_id")
        .select([
          "assignment.id as assignment_id",
          "assignment.role_version_id as previous_role_version_id",
          "assignment.effective_from as assignment_effective_from",
          "role.specification",
        ])
        .where("assignment.organisation_id", "=", input.organisationId)
        .where("assignment.actor_type", "=", "HUMAN")
        .where("assignment.actor_id", "=", input.actor.id)
        .where("assignment.status", "=", "ACTIVE")
        .where("role.status", "=", "ACTIVE")
        .executeTakeFirst();
      if (!membership || !current) throw new Error("provisioning authority requires an active OWNER membership and RoleVersion assignment");
      const parsed = roleVersionSpecSchema.safeParse(current.specification);
      if (!parsed.success) throw new Error("current RoleVersion specification is invalid");
      const existing = await trx.selectFrom("roles.role_specs").select("id")
        .where("organisation_id", "=", input.organisationId)
        .where("role_key", "=", "A1_A10_PROVISIONER")
        .executeTakeFirst();
      if (existing) throw new Error("A1_A10_PROVISIONER authority has already been created");

      const specification = {
        ...parsed.data,
        identity: {
          ...parsed.data.identity,
          title: "A1-A10 Acceptance Provisioner",
          organisationalPurpose: "Provision governed principals and operational state for production acceptance.",
        },
        authority: {
          ...parsed.data.authority,
          decisionClasses: [
            ...parsed.data.authority.decisionClasses.filter(({ decisionClass }) => decisionClass !== "critic_review" && decisionClass !== "guardian_verdict"),
            { decisionClass: "critic_review", effect: "ALLOW" as const },
            { decisionClass: "guardian_verdict", effect: "ALLOW" as const },
          ],
          mayCreateTask: true,
          mayAssignTask: true,
          mayInstantiateAgent: true,
          mayChangeWorkflow: true,
        },
      };
      const roleSpec = await trx.insertInto("roles.role_specs").values({
        organisation_id: input.organisationId,
        role_key: "A1_A10_PROVISIONER",
        display_name: "A1-A10 Acceptance Provisioner",
        category: "EXECUTIVE",
        description: "Guardian-approved, auditable provisioning authority for the live A1-A10 acceptance run.",
      }).returning("id").executeTakeFirstOrThrow();
      const roleVersion = await trx.insertInto("roles.role_versions").values({
        organisation_id: input.organisationId,
        role_spec_id: roleSpec.id,
        role_version: 1,
        status: "ACTIVE",
        specification,
        schema_version: specification.schemaVersion,
        specification_hash: contentHash(specification),
        supersedes_id: null,
        created_by_actor_type: input.actor.type,
        created_by_actor_id: input.actor.id,
        effective_from: new Date(),
      }).returning(["id", "role_version", "created_at"]).executeTakeFirstOrThrow();

      const now = new Date();
      await trx.updateTable("mycelium.actor_role_assignments").set({
        status: "REVOKED",
        effective_until: now,
        revoked_by_actor_type: input.actor.type,
        revoked_by_actor_id: input.actor.id,
        revoked_at: now,
        revocation_reason: `Superseded by Guardian-approved provisioning authority: ${input.approvalReference}`,
      }).where("id", "=", current.assignment_id).executeTakeFirstOrThrow();
      await trx.insertInto("mycelium.actor_role_assignments").values({
        organisation_id: input.organisationId,
        actor_type: "HUMAN",
        actor_id: input.actor.id,
        role_version_id: roleVersion.id,
        status: "ACTIVE",
        effective_until: null,
        assigned_by_actor_type: input.actor.type,
        assigned_by_actor_id: input.actor.id,
        revoked_by_actor_type: null,
        revoked_by_actor_id: null,
        revoked_at: null,
        revocation_reason: null,
      }).execute();
      await this.record(trx, {
        organisationId: input.organisationId,
        actor: input.actor,
        eventType: "mycelium.provisioning.authorized",
        aggregateType: "roles.role_version",
        aggregateId: roleVersion.id,
        version: roleVersion.role_version,
        payload: { approvalReference: input.approvalReference, previousRoleVersionId: current.previous_role_version_id, provisionerRoleVersionId: roleVersion.id },
      });
      return { id: canonical(roleVersion.id), version: roleVersion.role_version, acceptedAt: roleVersion.created_at };
    });
  }

  async registerWorker(input: RegisterWorkerCommand): Promise<StoredCommandReceipt> {
    return this.db.transaction().execute(async (trx) => {
      await setOrganisationContext(trx, input.organisationId);
      const role = await trx.selectFrom("roles.role_versions").select("id")
        .where("id", "=", input.roleVersionId).where("organisation_id", "=", input.organisationId).where("status", "=", "ACTIVE").executeTakeFirst();
      if (!role) throw new Error("worker role version must be active in this organisation");
      const row = await trx.insertInto("agents.instances").values({
        organisation_id: input.organisationId,
        role_version_id: input.roleVersionId,
        display_name: input.displayName,
        manager_agent_id: null,
        department_id: null,
        project_id: null,
        employment_type: "TEMPORARY",
        status: "AVAILABLE",
        autonomy_level: input.autonomyLevel,
        runtime_profile_key: input.runtimeProfileKey,
        current_task_id: null,
      }).returning(["id", "version", "updated_at"]).executeTakeFirstOrThrow();
      await trx.insertInto("mycelium.actor_role_assignments").values({
        organisation_id: input.organisationId,
        actor_type: "AGENT",
        actor_id: row.id,
        role_version_id: input.roleVersionId,
        status: "ACTIVE",
        effective_until: null,
        assigned_by_actor_type: input.requestedBy.type,
        assigned_by_actor_id: input.requestedBy.id,
        revoked_by_actor_type: null,
        revoked_by_actor_id: null,
        revoked_at: null,
        revocation_reason: null,
      }).execute();
      await this.record(trx, { organisationId: input.organisationId, actor: input.requestedBy, eventType: "mycelium.worker.registered", aggregateType: "agents.instance", aggregateId: row.id, version: row.version, payload: { workerId: row.id, roleVersionId: input.roleVersionId, purpose: input.purpose } });
      return { id: canonical(row.id), version: row.version, acceptedAt: row.updated_at };
    });
  }

  async createWorkUnit(input: CreateWorkUnitCommand): Promise<StoredCommandReceipt> {
    return this.db.transaction().execute(async (trx) => {
      await setOrganisationContext(trx, input.organisationId);
      const intent = await trx.insertInto("mycelium.intents").values({ organisation_id: input.organisationId, requested_by_actor_type: input.requestedBy.type, requested_by_actor_id: input.requestedBy.id, text: input.description, status: "DRAFT" }).returning("id").executeTakeFirstOrThrow();
      const plan = await trx.insertInto("mycelium.execution_plans").values({ organisation_id: input.organisationId, intent_id: intent.id, status: "PREVIEW", plan: { source: "governed-work-unit-create" }, confirmed_by_actor_type: null, confirmed_by_actor_id: null, confirmed_at: null }).returning("id").executeTakeFirstOrThrow();
      const row = await trx.insertInto("mycelium.work_units").values({ organisation_id: input.organisationId, intent_id: intent.id, plan_id: plan.id, title: input.title, description: input.description, status: "DRAFT", assigned_worker_id: null, role_version_id: null, output_contract: input.outputContract ?? null }).returning(["id", "version", "updated_at"]).executeTakeFirstOrThrow();
      await this.record(trx, { organisationId: input.organisationId, actor: input.requestedBy, eventType: "mycelium.work-unit.created", aggregateType: "mycelium.work_unit", aggregateId: row.id, version: row.version, payload: { workUnitId: row.id, intentId: intent.id, planId: plan.id } });
      return { id: canonical(row.id), version: row.version, acceptedAt: row.updated_at };
    });
  }

  /**
   * PRD §3.1/§3.2 — run/start makes one unit RUNNING under one worker.
   *
   * Two entry states, each fenced by its own ownership proof:
   *  - `QUEUED`: only the dispatched worker may start; no lease exists yet.
   *  - `LEASED`: the caller must be the live lease holder AND present that
   *    lease's token, and must be the dispatched worker or the legal holder of
   *    an expired-lease takeover. A takeover executes under the STARTER's own
   *    RoleVersion, so it cannot inherit the previous worker's
   *    `role_version_id` or the authority manifest derived from it (E1 attack 1).
   *
   * A unit that already has a `RUNNING` run is RESUMED, never duplicated: that
   * is how an answered escalation hands control back to the same run instead of
   * opening a second one over a still-running first (E1 attack 2). The resume
   * writes no run row and no new authority manifest, because the executing
   * worker and its role have not changed.
   */
  async startWorkUnitRun(input: StartWorkUnitRunCommand): Promise<StoredCommandReceipt> {
    return this.db.transaction().execute(async (trx) => {
      await setOrganisationContext(trx, input.organisationId);
      if (input.requestedBy.type !== "AGENT") throw new CommandPreconditionError("run start requires an AGENT actor");
      const unit = await lockWorkUnit(trx, input.organisationId, input.workUnitId);
      if (!unit) throw new CommandPreconditionError("work unit does not belong to this organisation");
      if (unit.status !== "QUEUED" && unit.status !== "LEASED") {
        throw new CommandPreconditionError(`work unit is ${unit.status}; only QUEUED or LEASED work may start a run`);
      }
      const workerId = input.requestedBy.id;
      const isAssignedWorker = unit.assigned_worker_id === workerId;
      const now = new Date();
      if (unit.status === "QUEUED") {
        if (!isAssignedWorker) {
          const owner = unit.assigned_worker_id === null ? "no worker" : unit.assigned_worker_id;
          throw new CommandPreconditionError(`assigned_worker_required: work unit is assigned to ${owner}; only the assigned worker may start it`);
        }
      } else {
        if (unit.leased_by_agent_id !== workerId || !leaseIsLive(unit.lease_expires_at, now)) {
          throw new CommandPreconditionError(`lease_required: ${workerId} does not hold a live lease on ${input.workUnitId}`);
        }
        assertLeaseToken(input.leaseToken, unit.lease_token, "run/start");
      }

      const openRun = (await sql<{ id: string; worker_id: string; version: number }>`
        select id, worker_id, version from mycelium.runs
        where organisation_id = ${input.organisationId}::uuid
          and work_unit_id = ${input.workUnitId}::uuid
          and status = 'RUNNING'
        order by created_at desc
        limit 1
      `.execute(trx)).rows[0];
      if (openRun) {
        // One unit, one open run. A different worker holding the lease here would
        // be running somebody else's live execution, which no command may do.
        if (openRun.worker_id !== workerId) {
          throw new CommandPreconditionError(`run_in_flight: run ${openRun.id} is already RUNNING for worker ${openRun.worker_id}`);
        }
        if (unit.status !== "LEASED") {
          throw new CommandPreconditionError(`run_in_flight: work unit is ${unit.status} while run ${openRun.id} is still RUNNING`);
        }
        // Resume: the escalation paused the unit, not the run. The lease was kept
        // alive by `escalation/answer`, so this only moves the unit back.
        const resumedUnit = (await sql<{ id: string; version: number; updated_at: Date }>`
          update mycelium.work_units
             set status = 'RUNNING', version = version + 1, updated_at = ${now}
           where organisation_id = ${input.organisationId}::uuid
             and id = ${input.workUnitId}::uuid
             and status = 'LEASED'
             and version = ${unit.version}
          returning id, version, updated_at
        `.execute(trx)).rows[0];
        if (!resumedUnit) throw new CommandPreconditionError("work unit changed while the run was being resumed");
        await trx.updateTable("agents.instances").set({ status: "WORKING", version: sql<number>`version + 1`, updated_at: now })
          .where("id", "=", workerId).where("organisation_id", "=", input.organisationId).executeTakeFirstOrThrow();
        await this.record(trx, {
          organisationId: input.organisationId,
          actor: input.requestedBy,
          eventType: "mycelium.run.resumed",
          aggregateType: "mycelium.run",
          aggregateId: openRun.id,
          version: openRun.version,
          payload: { runId: openRun.id, workUnitId: input.workUnitId, workerId, resumedWorkUnitVersion: resumedUnit.version },
          ...(input.correlationId === undefined ? {} : { correlationId: input.correlationId }),
        });
        return { id: canonical(openRun.id), version: openRun.version, acceptedAt: now };
      }

      // The run executes under a RoleVersion the starter actually holds: the one
      // dispatch pinned for the assigned worker, or the takeover worker's own.
      const worker = await trx.selectFrom("agents.instances").select(["id", "role_version_id"])
        .where("organisation_id", "=", input.organisationId).where("id", "=", workerId).executeTakeFirst();
      if (!worker) throw new CommandPreconditionError("run start requires a registered worker in this organisation");
      const roleVersionId = isAssignedWorker ? unit.role_version_id ?? worker.role_version_id : worker.role_version_id;
      if (!roleVersionId) throw new CommandPreconditionError("work unit has no RoleVersion to execute under");

      const authorityManifestHash = contentHash({ organisationId: input.organisationId, workUnitId: input.workUnitId, workerId, roleVersionId });
      const run = await trx.insertInto("mycelium.runs").values({
        organisation_id: input.organisationId,
        work_unit_id: input.workUnitId,
        worker_id: workerId,
        role_version_id: roleVersionId,
        workspace_ref: null,
        authority_manifest_hash: authorityManifestHash,
        status: "RUNNING",
        started_at: now,
        completed_at: null,
      }).returning(["id", "version", "created_at"]).executeTakeFirstOrThrow();
      const started = await trx.updateTable("mycelium.work_units").set({ status: "RUNNING", version: sql<number>`version + 1`, updated_at: now })
        .where("id", "=", input.workUnitId).where("organisation_id", "=", input.organisationId)
        .where("status", "=", unit.status)
        .where("version", "=", unit.version).executeTakeFirst();
      if (!started) throw new CommandPreconditionError("work unit changed while the run was starting");
      await trx.updateTable("agents.instances").set({ status: "WORKING", version: sql<number>`version + 1`, updated_at: now })
        .where("id", "=", workerId).where("organisation_id", "=", input.organisationId).executeTakeFirstOrThrow();
      await this.record(trx, {
        organisationId: input.organisationId,
        actor: input.requestedBy,
        eventType: "mycelium.run.started",
        aggregateType: "mycelium.run",
        aggregateId: run.id,
        version: run.version,
        payload: { runId: run.id, workUnitId: input.workUnitId, workerId, roleVersionId, authorityManifestHash, fromStatus: unit.status },
        ...(input.correlationId === undefined ? {} : { correlationId: input.correlationId }),
      });
      return { id: canonical(run.id), version: run.version, acceptedAt: run.created_at };
    });
  }

  async completeWorkUnitRun(input: CompleteWorkUnitRunCommand): Promise<StoredCommandReceipt> {
    return this.db.transaction().execute(async (trx) => {
      await setOrganisationContext(trx, input.organisationId);
      if (input.requestedBy.type !== "AGENT") throw new Error("run completion requires an AGENT actor");
      const current = await trx.selectFrom("mycelium.runs").select(["id", "worker_id", "work_unit_id", "status"])
        .where("organisation_id", "=", input.organisationId)
        .where("id", "=", input.runId)
        .where("work_unit_id", "=", input.workUnitId)
        .forUpdate()
        .executeTakeFirst();
      if (!current || current.status !== "RUNNING" || current.worker_id !== input.requestedBy.id) {
        throw new Error("only the executing worker may complete its RUNNING work-unit run");
      }
      const now = new Date();
      const run = await trx.updateTable("mycelium.runs").set({ status: "SUCCEEDED", completed_at: now, version: sql<number>`version + 1` })
        .where("id", "=", input.runId).where("organisation_id", "=", input.organisationId).where("status", "=", "RUNNING")
        .returning(["id", "version", "completed_at"]).executeTakeFirstOrThrow();
      // The lease ends with the run it authorised: a finished run leaves no live
      // token behind for a later command to be judged against. Raw SQL because
      // the Kysely mirror in `@genesis/database` has no 000023 lease columns.
      const finishedUnit = (await sql<{ id: string }>`
        update mycelium.work_units
           set status = 'AWAITING_REVIEW',
               leased_by_agent_id = null,
               lease_expires_at = null,
               lease_token = null,
               version = version + 1,
               updated_at = ${now}
         where organisation_id = ${input.organisationId}::uuid
           and id = ${input.workUnitId}::uuid
           and status = 'RUNNING'
        returning id
      `.execute(trx)).rows[0];
      if (!finishedUnit) throw new CommandPreconditionError("run completion lost its RUNNING work-unit precondition");
      const evidenceId = randomUUID();
      await trx.insertInto("mycelium.evidence").values({
        id: evidenceId,
        organisation_id: input.organisationId,
        work_unit_id: input.workUnitId,
        run_id: input.runId,
        kind: input.evidence.kind,
        uri: input.evidence.uri,
        content_hash: input.evidence.contentHash,
        // `run/complete` carries a uri and a hash, never bytes, so this row can
        // only ever be an unverified claim (000025). Stated explicitly rather
        // than left to the column default: the Guardian's summary counts it, and
        // a reader of this line should not have to go looking for the default.
        verified: false,
      }).execute();
      await trx.updateTable("agents.instances").set({ status: "AVAILABLE", version: sql<number>`version + 1`, updated_at: now })
        .where("id", "=", input.requestedBy.id).where("organisation_id", "=", input.organisationId).executeTakeFirstOrThrow();
      await this.record(trx, { organisationId: input.organisationId, actor: input.requestedBy, eventType: "mycelium.run.completed", aggregateType: "mycelium.run", aggregateId: run.id, version: run.version, payload: { runId: run.id, workUnitId: input.workUnitId, workerId: input.requestedBy.id, evidenceId, evidenceHash: input.evidence.contentHash } });
      return { id: canonical(run.id), version: run.version, acceptedAt: run.completed_at ?? now };
    });
  }

  async createIntent(input: { organisationId: CanonicalId; actor: MyceliumActor; text: string }): Promise<StoredCommandReceipt> {
    return this.db.transaction().execute(async (trx) => {
      await setOrganisationContext(trx, input.organisationId);
      const id = randomUUID();
      const row = await trx.insertInto("mycelium.intents").values({ id, organisation_id: input.organisationId, requested_by_actor_type: input.actor.type, requested_by_actor_id: input.actor.id, text: input.text, status: "DRAFT" }).returning(["id", "version", "updated_at"]).executeTakeFirstOrThrow();
      await this.record(trx, { organisationId: input.organisationId, actor: input.actor, eventType: "mycelium.intent.created", aggregateType: "mycelium.intent", aggregateId: id, version: row.version, payload: { text: input.text } });
      return { id: canonical(row.id), version: row.version, acceptedAt: row.updated_at };
    });
  }

  async createGoal(input: { organisationId: CanonicalId; requestedBy: MyceliumActor; title: string; description: string; scope: "ORGANISATION" | "DEPARTMENT" | "PROJECT" | "TEAM"; ownerActor: MyceliumActor; parentGoalId?: CanonicalId; projectId?: CanonicalId; successMeasures?: readonly string[]; targetAt?: string }): Promise<StoredCommandReceipt> {
    return this.db.transaction().execute(async (trx) => {
      await setOrganisationContext(trx, input.organisationId);
      await assertOwnerActor(trx, input.organisationId, input.ownerActor);
      if (input.parentGoalId) {
        const parent = await trx.selectFrom("work.goals").select("id").where("id", "=", input.parentGoalId).where("organisation_id", "=", input.organisationId).executeTakeFirst();
        if (!parent) throw new Error("parent goal must belong to this organisation");
      }
      if (input.projectId) {
        const project = await trx.selectFrom("work.projects").select("id").where("id", "=", input.projectId).where("organisation_id", "=", input.organisationId).executeTakeFirst();
        if (!project) throw new Error("project must belong to this organisation");
      }
      const id = randomUUID();
      const row = await trx.insertInto("work.goals").values({
        id,
        organisation_id: input.organisationId,
        project_id: input.projectId ?? null,
        parent_goal_id: input.parentGoalId ?? null,
        scope: input.scope,
        title: input.title,
        description: input.description,
        status: "PLANNED",
        owner_actor_type: input.ownerActor.type,
        owner_actor_id: input.ownerActor.id,
        success_measures: input.successMeasures ?? [],
        target_at: input.targetAt ? new Date(input.targetAt) : null,
      }).returning(["id", "version", "updated_at"]).executeTakeFirstOrThrow();
      await this.record(trx, { organisationId: input.organisationId, actor: input.requestedBy, eventType: "goal.created", aggregateType: "work.goal", aggregateId: id, version: row.version, payload: { title: input.title, scope: input.scope } });
      return { id: canonical(row.id), version: row.version, acceptedAt: row.updated_at };
    });
  }

  async getGoal(organisationId: CanonicalId, goalId: CanonicalId): Promise<StoredGoal | undefined> {
    return this.db.transaction().execute(async (trx) => {
      await setOrganisationContext(trx, organisationId);
      const row = await trx.selectFrom("work.goals").select(["id", "organisation_id", "status", "title", "description", "scope"]).where("organisation_id", "=", organisationId).where("id", "=", goalId).executeTakeFirst();
      return row ? { id: canonical(row.id), organisationId: canonical(row.organisation_id), status: row.status as StoredGoal["status"], title: row.title, description: row.description, scope: row.scope } : undefined;
    });
  }

  async updateGoal(input: { organisationId: CanonicalId; requestedBy: MyceliumActor; goalId: CanonicalId; title?: string; description?: string; scope?: "ORGANISATION" | "DEPARTMENT" | "PROJECT" | "TEAM"; ownerActor?: MyceliumActor; parentGoalId?: CanonicalId | null; projectId?: CanonicalId | null; successMeasures?: readonly string[]; targetAt?: string | null; status?: "PLANNED" | "ACTIVE" | "FAILED" | "CANCELLED" }): Promise<StoredCommandReceipt> {
    return this.db.transaction().execute(async (trx) => {
      await setOrganisationContext(trx, input.organisationId);
      const current = await trx.selectFrom("work.goals").select(["status", "parent_goal_id", "project_id"]).where("organisation_id", "=", input.organisationId).where("id", "=", input.goalId).executeTakeFirst();
      if (!current) throw new Error("goal does not belong to this organisation");
      if (current.status === "ACHIEVED") throw new Error("achieved goals are immutable");
      if (input.status !== undefined && !isLegalGoalTransition(current.status as never, input.status)) throw new Error(`illegal goal status transition: ${current.status} -> ${input.status}`);
      if (input.parentGoalId) {
        const parent = await trx.selectFrom("work.goals").select("id").where("id", "=", input.parentGoalId).where("organisation_id", "=", input.organisationId).executeTakeFirst();
        if (!parent || parent.id === input.goalId) throw new Error("parent goal must belong to this organisation and cannot be itself");
        await assertNoGoalCycle(trx, input.organisationId, input.goalId, input.parentGoalId);
      }
      if (input.projectId) {
        const project = await trx.selectFrom("work.projects").select("id").where("id", "=", input.projectId).where("organisation_id", "=", input.organisationId).executeTakeFirst();
        if (!project) throw new Error("project must belong to this organisation");
      }
      const changes: Record<string, unknown> = { updated_at: new Date() };
      if (input.title !== undefined) changes.title = input.title.trim();
      if (input.description !== undefined) changes.description = input.description.trim();
      if (input.scope !== undefined) changes.scope = input.scope;
      if (input.ownerActor !== undefined) { await assertOwnerActor(trx, input.organisationId, input.ownerActor); changes.owner_actor_type = input.ownerActor.type; changes.owner_actor_id = input.ownerActor.id; }
      if (input.parentGoalId !== undefined) changes.parent_goal_id = input.parentGoalId;
      if (input.projectId !== undefined) changes.project_id = input.projectId;
      if (input.successMeasures !== undefined) changes.success_measures = input.successMeasures;
      if (input.targetAt !== undefined) changes.target_at = input.targetAt === null ? null : new Date(input.targetAt);
      if (input.status !== undefined) changes.status = input.status;
      changes.version = sql<number>`version + 1`;
      const row = await trx.updateTable("work.goals").set(changes as never).where("organisation_id", "=", input.organisationId).where("id", "=", input.goalId).where("status", "=", current.status).returning(["id", "version", "updated_at"]).executeTakeFirst();
      if (!row) throw new Error("goal does not belong to this organisation or is already achieved");
      await this.record(trx, { organisationId: input.organisationId, actor: input.requestedBy, eventType: "goal.updated", aggregateType: "work.goal", aggregateId: row.id, version: row.version, payload: { goalId: row.id, status: input.status ?? null } });
      return { id: canonical(row.id), version: row.version, acceptedAt: row.updated_at };
    });
  }

  async achieveGoal(input: { organisationId: CanonicalId; requestedBy: MyceliumActor; goalId: CanonicalId; rationale: string }): Promise<StoredCommandReceipt> {
    return this.db.transaction().execute(async (trx) => {
      await setOrganisationContext(trx, input.organisationId);
      const row = await trx.updateTable("work.goals").set({ status: "ACHIEVED", version: sql<number>`version + 1`, updated_at: new Date() }).where("organisation_id", "=", input.organisationId).where("id", "=", input.goalId).where("status", "=", "ACTIVE").returning(["id", "version", "updated_at"]).executeTakeFirst();
      if (!row) throw new Error("only an ACTIVE goal may be achieved");
      await this.record(trx, { organisationId: input.organisationId, actor: input.requestedBy, eventType: "goal.achieved", aggregateType: "work.goal", aggregateId: row.id, version: row.version, payload: { goalId: row.id, rationale: input.rationale } });
      return { id: canonical(row.id), version: row.version, acceptedAt: row.updated_at };
    });
  }

  async getPlan(organisationId: CanonicalId, planId: CanonicalId): Promise<StoredPlan | undefined> {
    return this.db.transaction().execute(async (trx) => {
      await setOrganisationContext(trx, organisationId);
      const row = await trx.selectFrom("mycelium.execution_plans").select(["id", "organisation_id", "status", "version"]).where("organisation_id", "=", organisationId).where("id", "=", planId).executeTakeFirst();
      return row ? { id: canonical(row.id), organisationId: canonical(row.organisation_id), status: row.status, version: row.version } : undefined;
    });
  }

  async confirmPlan(input: { organisationId: CanonicalId; planId: CanonicalId; actor: MyceliumActor }): Promise<StoredCommandReceipt> {
    return this.db.transaction().execute(async (trx) => {
      await setOrganisationContext(trx, input.organisationId);
      const row = await trx.updateTable("mycelium.execution_plans").set({ status: "CONFIRMED", confirmed_by_actor_type: input.actor.type, confirmed_by_actor_id: input.actor.id, confirmed_at: new Date(), version: sql<number>`version + 1`, updated_at: new Date() }).where("organisation_id", "=", input.organisationId).where("id", "=", input.planId).where("status", "=", "PREVIEW").returning(["id", "version", "updated_at"]).executeTakeFirst();
      if (!row) throw new Error("plan confirmation lost its PREVIEW precondition");
      await this.record(trx, { organisationId: input.organisationId, actor: input.actor, eventType: "mycelium.plan.confirmed", aggregateType: "mycelium.execution_plan", aggregateId: row.id, version: row.version, payload: { planId: row.id } });
      return { id: canonical(row.id), version: row.version, acceptedAt: row.updated_at };
    });
  }

  async getWorkUnit(organisationId: CanonicalId, workUnitId: CanonicalId): Promise<StoredWorkUnit | undefined> {
    return this.db.transaction().execute(async (trx) => {
      await setOrganisationContext(trx, organisationId);
      const row = await trx.selectFrom("mycelium.work_units").select(["id", "organisation_id", "status", "plan_id", "version"]).where("organisation_id", "=", organisationId).where("id", "=", workUnitId).executeTakeFirst();
      return row ? { id: canonical(row.id), organisationId: canonical(row.organisation_id), status: row.status, planId: canonical(row.plan_id), version: row.version } : undefined;
    });
  }

  /**
   * PRD §5 — dispatch names the worker, the role it executes as, and nothing
   * else. It is also the only exit from `BLOCKED` and the operator's remedy for
   * a `QUEUED` unit whose worker is gone (re-assignment), which is what keeps
   * those two states from becoming dead ends.
   *
   * Dispatch clears the lease columns: a re-queued unit must not carry the
   * previous holder's token or expiry, or the next claim would be fenced out by
   * a lease nobody holds any more.
   */
  async dispatchWorkUnit(input: { organisationId: CanonicalId; workUnitId: CanonicalId; workerId: CanonicalId; actor: MyceliumActor }): Promise<StoredCommandReceipt> {
    return this.db.transaction().execute(async (trx) => {
      await setOrganisationContext(trx, input.organisationId);
      const worker = await trx.selectFrom("agents.instances").select(["id", "role_version_id", "status"]).where("organisation_id", "=", input.organisationId).where("id", "=", input.workerId).executeTakeFirst();
      if (!worker || (worker.status !== "AVAILABLE" && worker.status !== "WAITING")) throw new Error("assigned worker is unavailable or belongs to another organisation");
      const now = new Date();
      const row = (await sql<{ id: string; version: number; updated_at: Date }>`
        update mycelium.work_units
           set status = 'QUEUED',
               assigned_worker_id = ${worker.id}::uuid,
               role_version_id = ${worker.role_version_id}::uuid,
               leased_by_agent_id = null,
               lease_expires_at = null,
               lease_token = null,
               version = version + 1,
               updated_at = ${now}
         where organisation_id = ${input.organisationId}::uuid
           and id = ${input.workUnitId}::uuid
           and status in ('DRAFT', 'REVISION_REQUIRED', 'QUEUED', 'BLOCKED')
        returning id, version, updated_at
      `.execute(trx)).rows[0];
      if (!row) throw new Error("work-unit dispatch lost its state precondition");
      await this.record(trx, { organisationId: input.organisationId, actor: input.actor, eventType: "mycelium.work-unit.dispatched", aggregateType: "mycelium.work_unit", aggregateId: row.id, version: row.version, payload: { workUnitId: row.id, workerId: worker.id } });
      return { id: canonical(row.id), version: row.version, acceptedAt: row.updated_at };
    });
  }

  async getRun(organisationId: CanonicalId, runId: CanonicalId): Promise<StoredRun | undefined> {
    return this.db.transaction().execute(async (trx) => {
      await setOrganisationContext(trx, organisationId);
      const row = await trx.selectFrom("mycelium.runs").select(["id", "organisation_id", "work_unit_id", "worker_id", "status"]).where("organisation_id", "=", organisationId).where("id", "=", runId).executeTakeFirst();
      return row ? { id: canonical(row.id), organisationId: canonical(row.organisation_id), workUnitId: canonical(row.work_unit_id), workerId: canonical(row.worker_id), status: row.status } : undefined;
    });
  }

  async getCriticReview(organisationId: CanonicalId, workUnitId: CanonicalId, runId: CanonicalId): Promise<StoredCriticReview | undefined> {
    return this.db.transaction().execute(async (trx) => {
      await setOrganisationContext(trx, organisationId);
      const row = await trx.selectFrom("mycelium.critic_reviews").select(["work_unit_id", "run_id", "outcome"]).where("organisation_id", "=", organisationId).where("work_unit_id", "=", workUnitId).where("run_id", "=", runId).orderBy("created_at", "desc").executeTakeFirst();
      return row ? { workUnitId: canonical(row.work_unit_id), runId: canonical(row.run_id), outcome: row.outcome } : undefined;
    });
  }

  async submitCriticReview(input: { organisationId: CanonicalId; workUnitId: CanonicalId; runId: CanonicalId; criticWorkerId: CanonicalId; actor: MyceliumActor; outcome: "PASS" | "REVISE" | "ESCALATE"; rationale: string }): Promise<StoredCommandReceipt> {
    return this.db.transaction().execute(async (trx) => {
      await setOrganisationContext(trx, input.organisationId);
      // Re-establish cross-record ownership inside the mutation transaction;
      // foreign keys alone do not prove a run and review share a tenant/work unit.
      const [run, critic] = await Promise.all([
        trx.selectFrom("mycelium.runs").select(["id", "worker_id", "status"]).where("organisation_id", "=", input.organisationId).where("id", "=", input.runId).where("work_unit_id", "=", input.workUnitId).executeTakeFirst(),
        trx.selectFrom("agents.instances").select("id").where("organisation_id", "=", input.organisationId).where("id", "=", input.criticWorkerId).executeTakeFirst(),
      ]);
      if (!run || run.status !== "SUCCEEDED") throw new Error("Critic review run is not a succeeded run of this work unit");
      if (!critic) throw new Error("Critic worker does not belong to this organisation");
      if (run.worker_id === input.criticWorkerId) throw new Error("executor cannot review its own run");

      const reviewId = randomUUID();
      await trx.insertInto("mycelium.critic_reviews").values({ id: reviewId, organisation_id: input.organisationId, work_unit_id: input.workUnitId, run_id: input.runId, critic_worker_id: input.criticWorkerId, outcome: input.outcome, rationale: input.rationale }).execute();
      const status = workUnitStatusForCriticOutcome(input.outcome);
      const row = await trx.updateTable("mycelium.work_units").set({ status, version: sql<number>`version + 1`, updated_at: new Date() }).where("organisation_id", "=", input.organisationId).where("id", "=", input.workUnitId).where("status", "=", "AWAITING_REVIEW").returning(["id", "version", "updated_at"]).executeTakeFirst();
      if (!row) throw new Error("Critic review lost its AWAITING_REVIEW lifecycle precondition");
      await this.record(trx, { organisationId: input.organisationId, actor: input.actor, eventType: "mycelium.critic.review-recorded", aggregateType: "mycelium.work_unit", aggregateId: row.id, version: row.version, payload: { reviewId, runId: input.runId, criticWorkerId: input.criticWorkerId, outcome: input.outcome } });
      return { id: canonical(reviewId), version: row.version, acceptedAt: row.updated_at };
    });
  }

  /**
   * PRD §3 / 000020 — a verdict on an exact run.
   *
   * Evidence must still belong to the reviewed work unit and run; nothing about
   * that changes. What this adds is the fact the verdict was missing: whether
   * the evidence it cited was ever checked against its bytes, and (000027)
   * whether a registered verifier attested it. `verified = true` only for rows
   * canonical hashed itself on `evidence/attach`; `attested = true` only when a
   * row carries an attestation from a verifier whose signature canonical
   * verified at insert time. Every uri-only, unattested row is a claim, and
   * before this the states were indistinguishable at the moment of accepting.
   *
   * The two counts are independent on purpose: a row can be hash-matched by
   * canonical and never attested, attested by a verifier canonical cannot
   * double-check, or both. `attested + unattested = total` is the only
   * partition here; `verified` overlaps it.
   *
   * ACCEPT still means ACCEPTED. The summary is recorded on the decision, in
   * the verdict event and in the receipt, so an acceptance of unchecked or
   * unattested evidence is legible rather than silent. A Guardian who wants to
   * refuse the unverified case says so per verdict with `requireVerifiedEvidence`
   * — attestation is deliberately NOT a gate. See
   * `docs/2026-10-27-verifier-attestations.md` §6 for what making it one costs.
   */
  async submitGuardianVerdict(input: SubmitGuardianVerdictInput): Promise<StoredGuardianVerdictReceipt> {
    return this.db.transaction().execute(async (trx) => {
      await setOrganisationContext(trx, input.organisationId);
      if (input.outcome === "ACCEPT" && input.evidenceIds.length === 0) throw new Error("Guardian acceptance requires evidence");
      let cited: { id: string; verified: boolean; attested: boolean }[] = [];
      if (input.evidenceIds.length > 0) {
        // One statement, so the three states are read from one snapshot: the
        // evidence row, its `verified` flag, and whether any attestation names
        // this exact (run, kind, contentHash). `is not distinct from` because a
        // verdict without a runId cites evidence whose run_id is NULL, and such
        // a row can never be attested (attestations always name a run).
        const rows = (await sql<{ id: string; verified: boolean; attested: boolean }>`
          select e.id,
                 e.verified,
                 exists (
                   select 1 from mycelium.evidence_attestations a
                   where a.organisation_id = e.organisation_id
                     and a.run_id is not distinct from e.run_id
                     and a.work_unit_id = e.work_unit_id
                     and a.artefact_kind = e.kind
                     and a.content_hash = e.content_hash
                 ) as attested
          from mycelium.evidence e
          where e.organisation_id = ${input.organisationId}::uuid
            and e.work_unit_id = ${input.workUnitId}::uuid
            and e.id in (${sql.join(input.evidenceIds.map((evidenceId) => sql`${evidenceId}::uuid`), sql`, `)})
            and ${input.runId === undefined ? sql`e.run_id is null` : sql`e.run_id = ${input.runId}::uuid`}
        `.execute(trx)).rows;
        if (rows.length !== new Set(input.evidenceIds).size) throw new Error("Guardian evidence must belong to the reviewed work unit");
        // Cited order, deduplicated: the summary the Guardian reads names the
        // evidence in the order the verdict named it.
        const byId = new Map(rows.map((row) => [row.id, row]));
        cited = [...new Set(input.evidenceIds)].map((evidenceId) => {
          const row = byId.get(evidenceId);
          return { id: evidenceId, verified: row?.verified === true, attested: row?.attested === true };
        });
      }
      const evidenceVerification = summariseEvidenceVerification(cited);
      if (input.requireVerifiedEvidence === true && evidenceVerification.unverified > 0) {
        throw new CommandPreconditionError(
          `unverified_evidence: ${evidenceVerification.unverified} of ${evidenceVerification.total} cited evidence rows were never checked against their bytes (${evidenceVerification.unverifiedIds.join(", ")}); omit requireVerifiedEvidence to record a verdict on the executor's attestation`,
        );
      }
      const decisionId = randomUUID();
      await trx.insertInto("mycelium.guardian_decisions").values({ id: decisionId, organisation_id: input.organisationId, work_unit_id: input.workUnitId, run_id: input.runId ?? null, guardian_actor_type: input.actor.type, guardian_actor_id: input.actor.id, outcome: input.outcome, rationale: input.rationale, evidence_ids: sql`${JSON.stringify(input.evidenceIds)}::jsonb` as never, evidence_verification: sql`${JSON.stringify(evidenceVerification)}::jsonb` as never }).execute();
      const status = input.outcome === "ACCEPT" ? "ACCEPTED" : input.outcome === "REVISE" ? "REVISION_REQUIRED" : input.outcome === "ESCALATE" ? "ESCALATED" : "BLOCKED";
      const row = await trx.updateTable("mycelium.work_units").set({ status, version: sql<number>`version + 1`, updated_at: new Date() }).where("organisation_id", "=", input.organisationId).where("id", "=", input.workUnitId).where("status", "=", "AWAITING_REVIEW").returning(["id", "version", "updated_at"]).executeTakeFirst();
      if (!row) throw new Error("reviewed work unit disappeared during Guardian verdict");
      await this.record(trx, { organisationId: input.organisationId, actor: input.actor, eventType: "mycelium.guardian.verdict-recorded", aggregateType: "mycelium.work_unit", aggregateId: row.id, version: row.version, payload: { decisionId, outcome: input.outcome, runId: input.runId ?? null, evidenceIds: input.evidenceIds, evidenceVerification } });
      return { id: canonical(row.id), version: row.version, acceptedAt: row.updated_at, evidenceVerification };
    });
  }

  // -------------------------------------------------------------------------
  // Harness contract commands (PRD §3). Each method owns exactly one
  // transaction: a refused precondition throws, the transaction rolls back, and
  // no partial row (lease, receipt, escalation, evidence, reservation) survives.
  // -------------------------------------------------------------------------

  /**
   * PRD §3.1 — the exclusive lease.
   *
   * A unit is claimable only by the worker its dispatch named. `QUEUED` is
   * claimable by that worker alone; `LEASED` is claimable by the current holder
   * (extension) or by another agent once the holder's lease has EXPIRED
   * (takeover, recorded as a `LEASE_EXPIRED` run receipt). A live lease held by
   * someone else is a refusal, never a silent steal.
   *
   * The assignment gate is what stops a theft that needs no race at all: an
   * agent that never held this work cannot claim it just because the row says
   * QUEUED, and therefore cannot start a run that inherits the assigned
   * worker's `role_version_id` and authority manifest (E1 attack 1).
   */
  async claimWorkUnit(input: ClaimWorkUnitCommand): Promise<StoredLeaseReceipt> {
    const leaseSeconds = resolveLeaseSeconds(input.leaseSeconds);
    return this.db.transaction().execute(async (trx) => {
      await setOrganisationContext(trx, input.organisationId);
      // A lease is held by an executing agent, and `leased_by_agent_id` is
      // written from `requestedBy.id`: a HUMAN or SYSTEM caller would either
      // land a non-agent id in an agent column or lease work it cannot execute.
      // run/start carries the same rule; run/fail deliberately does not, because
      // a human operator must be able to record a failure.
      if (input.requestedBy.type !== "AGENT") {
        throw new CommandPreconditionError(`claim requires an AGENT actor; ${input.requestedBy.type} actors cannot hold a work-unit lease`);
      }
      const unit = await lockWorkUnit(trx, input.organisationId, input.workUnitId);
      if (!unit) throw new CommandPreconditionError("work unit does not belong to this organisation");
      if (unit.status !== "QUEUED" && unit.status !== "LEASED") {
        throw new CommandPreconditionError(`work unit is ${unit.status}; only QUEUED work may be claimed`);
      }
      // Claiming undispatched work would lease a unit that cannot be started
      // (`role_version_id` is written by dispatch), so the claim refuses instead
      // of creating a LEASED unit with no exit.
      if (unit.assigned_worker_id === null) {
        throw new CommandPreconditionError("unassigned: work unit has no assigned worker; dispatch it before claiming");
      }
      const now = new Date();
      const holder = unit.leased_by_agent_id;
      const expiresAt = unit.lease_expires_at;
      if (holder !== null && holder !== input.requestedBy.id && expiresAt !== null && leaseIsLive(expiresAt, now)) {
        throw new CommandPreconditionError(`lease_held: ${holder} until ${expiresAt.toISOString()}`);
      }
      const assignmentRefusal = claimAssignmentRefusal({
        assignedWorkerId: unit.assigned_worker_id,
        claimerId: input.requestedBy.id,
        leaseExpiresAt: expiresAt,
        now,
      });
      if (assignmentRefusal !== undefined) throw new CommandPreconditionError(assignmentRefusal);
      // A unit whose run is still open can only be leased to that run's worker.
      // Otherwise a takeover of a revived-but-expired lease would hand a rival a
      // lease over work it can neither resume nor stop, and the executing worker
      // would have lost the token mid-run (E1 attack 2's residue).
      //
      // Read without `for update` on purpose: a run row is always locked before
      // its unit (run/fail, run/complete), so locking it here after the unit
      // would invert the order and invite a deadlock. The unit lock already
      // serialises everything that can create or finish a run for this unit.
      const openRun = (await sql<{ id: string; worker_id: string }>`
        select id, worker_id from mycelium.runs
        where organisation_id = ${input.organisationId}::uuid
          and work_unit_id = ${input.workUnitId}::uuid
          and status = 'RUNNING'
        order by created_at desc
        limit 1
      `.execute(trx)).rows[0];
      if (openRun && openRun.worker_id !== input.requestedBy.id) {
        throw new CommandPreconditionError(`run_in_flight: run ${openRun.id} is RUNNING for worker ${openRun.worker_id}; only that worker may hold this unit's lease`);
      }
      const replayedOwnLease = unit.status === "LEASED" && holder === input.requestedBy.id && leaseIsLive(expiresAt, now);
      const takeover = unit.status === "LEASED" && holder !== null && holder !== input.requestedBy.id;

      const leaseToken = randomUUID();
      const leaseExpiresAt = new Date(now.getTime() + leaseSeconds * 1000);
      const updated = (await sql<{ id: string; status: WorkUnitStatus; version: number; updated_at: Date; lease_token: string; lease_expires_at: Date }>`
        update mycelium.work_units
           set status = 'LEASED',
               leased_by_agent_id = ${input.requestedBy.id}::uuid,
               lease_expires_at = ${leaseExpiresAt},
               lease_token = ${leaseToken}::uuid,
               version = version + 1,
               updated_at = ${now}
         where organisation_id = ${input.organisationId}::uuid
           and id = ${input.workUnitId}::uuid
           and version = ${unit.version}
        returning id, status, version, updated_at, lease_token, lease_expires_at
      `.execute(trx)).rows[0];
      if (!updated) throw new CommandPreconditionError("work-unit claim lost its version precondition");

      if (takeover && expiresAt !== null) {
        // PRD §3.1: the previous holder is recorded so the takeover is auditable.
        // run_receipts.run_id is NOT NULL and a claimed-but-never-started unit
        // has no run, so the unit's most recent run is named when one exists and
        // the work unit's own id is used otherwise; `payload.attributedTo` says
        // which, so the row is never silently dropped or misfiled.
        const priorRun = (await sql<{ id: string }>`
          select id from mycelium.runs
          where organisation_id = ${input.organisationId}::uuid and work_unit_id = ${input.workUnitId}::uuid
          order by created_at desc limit 1
        `.execute(trx)).rows[0];
        await writeRunReceipt(trx, {
          organisationId: input.organisationId,
          runId: priorRun?.id ?? unit.id,
          workUnitId: unit.id,
          kind: "LEASE_EXPIRED",
          status: "EXPIRED",
          payload: { workUnitId: unit.id, previousHolderId: holder, leaseExpiredAt: expiresAt.toISOString(), attributedTo: priorRun ? "run" : "work_unit" },
        });
      }

      await this.record(trx, {
        organisationId: input.organisationId,
        actor: input.requestedBy,
        eventType: "mycelium.work-unit.claimed",
        aggregateType: "mycelium.work_unit",
        aggregateId: updated.id,
        version: updated.version,
        payload: { workUnitId: updated.id, leaseToken: updated.lease_token, leaseExpiresAt: updated.lease_expires_at.toISOString(), leaseSeconds, takeover: takeover && expiresAt !== null, idempotentReplay: replayedOwnLease },
        ...(input.correlationId === undefined ? {} : { correlationId: input.correlationId }),
      });
      return {
        id: canonical(updated.id),
        version: updated.version,
        acceptedAt: updated.updated_at,
        leaseToken: canonical(updated.lease_token),
        leaseExpiresAt: updated.lease_expires_at,
        workUnitStatus: updated.status,
        idempotentReplay: replayedOwnLease,
      };
    });
  }

  /**
   * PRD §3.2 — make a stop recordable.
   *
   * Who may stop a run is decided by the lease, not by knowing an id:
   *
   *  - An `AGENT` must be the worker executing this run AND hold the lease row
   *    AND present its `lease_token`. The token is the fence: after an expiry
   *    and a takeover both the holder column and the token have moved on, so a
   *    revoked holder can no longer terminate the new holder's work
   *    (E1 attack 3). Liveness of the lease is deliberately NOT required — the
   *    lease may lapse under a long run, and the worker that is still executing
   *    it must still be able to record that it stopped.
   *  - A `HUMAN` or `SYSTEM` operator needs no token and no lease: a stuck run
   *    must always be stoppable, which is exactly why this command is not
   *    AGENT-only.
   *
   * Failing a run that has an open escalation closes that escalation in the
   * same transaction, because the run that could have answered it is over: left
   * PENDING it would be unanswerable forever and inflate the pending count
   * (E1 attack 4).
   */
  async failWorkUnitRun(input: FailWorkUnitRunCommand): Promise<StoredRunFailureReceipt> {
    assertRunFailureOutcome(input.outcome);
    if (!(RUN_FAILURE_REASON_CODES as readonly string[]).includes(input.reasonCode)) {
      throw new CommandPreconditionError(`reasonCode must be one of ${RUN_FAILURE_REASON_CODES.join(", ")}`);
    }
    if (!input.reason.trim()) throw new CommandPreconditionError("run failure reason is required");
    const receipts = [...assertRunReceipts(input.receipts)];
    return this.db.transaction().execute(async (trx) => {
      await setOrganisationContext(trx, input.organisationId);
      const run = (await sql<{ id: string; worker_id: string; work_unit_id: string; status: string }>`
        select id, worker_id, work_unit_id, status from mycelium.runs
        where organisation_id = ${input.organisationId}::uuid
          and id = ${input.runId}::uuid
          and work_unit_id = ${input.workUnitId}::uuid
        for update
      `.execute(trx)).rows[0];
      if (!run) throw new CommandPreconditionError("run does not belong to this work unit in this organisation");
      if (run.status !== "RUNNING") throw new CommandPreconditionError(`run is ${run.status}; only a RUNNING run may record a failure`);
      const unit = await lockWorkUnit(trx, input.organisationId, input.workUnitId);
      if (!unit) throw new CommandPreconditionError("work unit does not belong to this organisation");
      if (unit.status !== "RUNNING" && unit.status !== "ESCALATED") {
        throw new CommandPreconditionError(`work unit is ${unit.status}; only RUNNING or ESCALATED work may record a run failure`);
      }
      if (input.requestedBy.type === "AGENT") {
        if (unit.leased_by_agent_id !== input.requestedBy.id) {
          throw new CommandPreconditionError(`lease_required: ${input.requestedBy.id} does not hold the lease on ${input.workUnitId}`);
        }
        assertLeaseToken(input.leaseToken, unit.lease_token, "run/fail");
        if (run.worker_id !== input.requestedBy.id) {
          throw new CommandPreconditionError(`run_worker_mismatch: run ${input.runId} is executed by worker ${run.worker_id}`);
        }
      }
      const now = new Date();

      const runStatus = runStatusForFailureOutcome(input.outcome);
      const workUnitStatus = workUnitStatusForFailureOutcome(input.outcome);
      const updatedRun = (await sql<{ id: string; version: number; completed_at: Date | null }>`
        update mycelium.runs
           set status = ${runStatus}, completed_at = ${now}, version = version + 1
         where organisation_id = ${input.organisationId}::uuid and id = ${input.runId}::uuid and status = 'RUNNING'
        returning id, version, completed_at
      `.execute(trx)).rows[0];
      if (!updatedRun) throw new CommandPreconditionError("run/fail lost its RUNNING precondition");
      // The stopped run ends its lease: the token that authorised it must not
      // survive to authorise anything else.
      const updatedUnit = (await sql<{ id: string; status: WorkUnitStatus; version: number; updated_at: Date }>`
        update mycelium.work_units
           set status = ${workUnitStatus},
               leased_by_agent_id = null,
               lease_expires_at = null,
               lease_token = null,
               version = version + 1,
               updated_at = ${now}
         where organisation_id = ${input.organisationId}::uuid
           and id = ${input.workUnitId}::uuid
           and status = ${unit.status}
           and version = ${unit.version}
        returning id, status, version, updated_at
      `.execute(trx)).rows[0];
      if (!updatedUnit) throw new CommandPreconditionError("work unit changed while the run failure was recorded");

      // A TIMEOUT always leaves a typed receipt, even if the caller supplied
      // none, so the timeout is legible to readers that only look at receipts.
      if (input.outcome === "TIMEOUT" && !receipts.some((receipt) => receipt.kind === "TIMEOUT")) {
        receipts.push({ kind: "TIMEOUT", status: "TIMEOUT", payload: { outcome: input.outcome, reasonCode: input.reasonCode } });
      }
      for (const receipt of receipts) {
        await writeRunReceipt(trx, {
          organisationId: input.organisationId,
          runId: input.runId,
          workUnitId: input.workUnitId,
          kind: receipt.kind,
          status: receipt.status,
          payload: receipt.payload ?? {},
        });
      }

      // The stopping run can never answer its own escalation. Close it with a
      // reason that says so, in the same transaction, so `pendingEscalations`
      // cannot count an escalation whose run is already over.
      const closureReason = escalationClosureReason(input.outcome, input.reasonCode, input.reason);
      const closedEscalations = (await sql<{ id: string }>`
        update mycelium.escalations
           set status = 'CLOSED',
               answer = ${closureReason},
               answered_by_actor_type = ${input.requestedBy.type},
               answered_by_actor_id = ${input.requestedBy.id}::uuid,
               answered_at = ${now}
         where organisation_id = ${input.organisationId}::uuid
           and work_unit_id = ${input.workUnitId}::uuid
           and status = 'PENDING'
        returning id
      `.execute(trx)).rows;
      for (const escalation of closedEscalations) {
        await this.record(trx, {
          organisationId: input.organisationId,
          actor: input.requestedBy,
          eventType: "mycelium.escalation.closed",
          aggregateType: "mycelium.escalation",
          aggregateId: escalation.id,
          version: updatedUnit.version,
          payload: { escalationId: escalation.id, workUnitId: input.workUnitId, runId: input.runId, outcome: input.outcome, reasonCode: input.reasonCode, reason: closureReason },
          ...(input.correlationId === undefined ? {} : { correlationId: input.correlationId }),
        });
      }

      await sql`
        update agents.instances set status = 'AVAILABLE', version = version + 1, updated_at = ${now}
        where id = ${run.worker_id}::uuid and organisation_id = ${input.organisationId}::uuid
      `.execute(trx);

      await this.record(trx, {
        organisationId: input.organisationId,
        actor: input.requestedBy,
        eventType: "mycelium.run.failed",
        aggregateType: "mycelium.run",
        aggregateId: input.runId,
        version: updatedRun.version,
        payload: {
          runId: input.runId,
          workUnitId: input.workUnitId,
          outcome: input.outcome,
          runStatus,
          workUnitStatus,
          reasonCode: input.reasonCode,
          reason: input.reason.trim(),
          receipts: receipts.length,
          escalationsClosed: closedEscalations.length,
        },
        ...(input.correlationId === undefined ? {} : { correlationId: input.correlationId }),
      });
      return {
        id: canonical(input.runId),
        version: updatedRun.version,
        acceptedAt: updatedRun.completed_at ?? now,
        runId: input.runId,
        workUnitId: input.workUnitId,
        runStatus,
        workUnitStatus,
        receiptsWritten: receipts.length,
        escalationsClosed: closedEscalations.length,
      };
    });
  }

  /**
   * PRD §3.3 — the asking half of a two-party act. Only the live lease holder
   * on a RUNNING unit may escalate it, and the unit then stops at ESCALATED.
   */
  async openEscalation(input: OpenEscalationCommand): Promise<StoredEscalationReceipt> {
    return this.db.transaction().execute(async (trx) => {
      await setOrganisationContext(trx, input.organisationId);
      // Escalating is the asking half of the lease holder's two-party act, so
      // the caller must be capable of holding the lease at all. Stated
      // explicitly rather than left implicit in the lease check below, so a
      // HUMAN/SYSTEM caller gets a reason instead of a bare lease_required.
      if (input.requestedBy.type !== "AGENT") {
        throw new CommandPreconditionError(`escalation open requires an AGENT actor; ${input.requestedBy.type} actors cannot hold a work-unit lease`);
      }
      const unit = await lockWorkUnit(trx, input.organisationId, input.workUnitId);
      if (!unit) throw new CommandPreconditionError("work unit does not belong to this organisation");
      if (unit.status !== "RUNNING") throw new CommandPreconditionError(`work unit is ${unit.status}; only RUNNING work may be escalated`);
      const now = new Date();
      if (unit.leased_by_agent_id !== input.requestedBy.id || !leaseIsLive(unit.lease_expires_at, now)) {
        throw new CommandPreconditionError(`lease_required: ${input.requestedBy.id} does not hold a live lease on ${input.workUnitId}`);
      }
      // Escalating halts the unit for everyone; the token proves the caller is
      // acting under the lease it still holds, not one that was revoked and
      // reissued to somebody else (E1 attack 3).
      assertLeaseToken(input.leaseToken, unit.lease_token, "escalation/open");
      const run = (await sql<{ id: string; status: string; worker_id: string }>`
        select id, status, worker_id from mycelium.runs
        where organisation_id = ${input.organisationId}::uuid
          and id = ${input.runId}::uuid
          and work_unit_id = ${input.workUnitId}::uuid
        for update
      `.execute(trx)).rows[0];
      if (!run) throw new CommandPreconditionError("run does not belong to this work unit in this organisation");
      if (run.status !== "RUNNING") throw new CommandPreconditionError(`run is ${run.status}; only a RUNNING run may open an escalation`);
      // Only the worker executing the run may halt it: the lease says who owns
      // the unit, this says who owns the run, and an escalation needs both.
      if (run.worker_id !== input.requestedBy.id) {
        throw new CommandPreconditionError(`run_worker_mismatch: run ${input.runId} is executed by worker ${run.worker_id}`);
      }

      const escalationId = randomUUID();
      await sql`
        insert into mycelium.escalations
          (id, organisation_id, work_unit_id, run_id, question, status, asked_by_actor_type, asked_by_actor_id)
        values
          (${escalationId}::uuid, ${input.organisationId}::uuid, ${input.workUnitId}::uuid, ${input.runId}::uuid,
           ${input.question.trim()}, 'PENDING', ${input.requestedBy.type}, ${input.requestedBy.id}::uuid)
      `.execute(trx);
      const updated = (await sql<{ id: string; status: WorkUnitStatus; version: number; updated_at: Date }>`
        update mycelium.work_units
           set status = 'ESCALATED', version = version + 1, updated_at = ${now}
         where organisation_id = ${input.organisationId}::uuid
           and id = ${input.workUnitId}::uuid
           and status = 'RUNNING'
           and version = ${unit.version}
        returning id, status, version, updated_at
      `.execute(trx)).rows[0];
      if (!updated) throw new CommandPreconditionError("work unit changed while the escalation was opened");

      await this.record(trx, {
        organisationId: input.organisationId,
        actor: input.requestedBy,
        eventType: "mycelium.escalation.opened",
        aggregateType: "mycelium.escalation",
        aggregateId: escalationId,
        version: updated.version,
        payload: { escalationId, workUnitId: input.workUnitId, runId: input.runId },
        ...(input.correlationId === undefined ? {} : { correlationId: input.correlationId }),
      });
      return {
        id: canonical(escalationId),
        version: updated.version,
        acceptedAt: updated.updated_at,
        escalationId: canonical(escalationId),
        runId: input.runId,
        workUnitId: input.workUnitId,
        workUnitStatus: updated.status,
      };
    });
  }

  /**
   * PRD §3.4 — the answering half. An actor may never answer its own
   * escalation: that is a denial (`self_answer_forbidden`), not a
   * precondition failure.
   *
   * The unit returns to LEASED (gate C3) with a LIVE lease for the worker whose
   * run is still open, so resumption stays an explicit harness act — but a
   * resumable one. Leaving the lease expired while the run stayed RUNNING is
   * what made two concurrent runs possible: the unit looked claimable, a
   * takeover became legal, and the second worker's start produced a second open
   * run over an unrecoverable zombie (E1 attack 2). Reviving the lease for the
   * run's own worker removes the takeover window without closing a run whose
   * work is still valid; `run/start` then RESUMES that same run.
   *
   * When the escalation did not pause a run (a Critic or Guardian ESCALATE on a
   * unit whose last run already SUCCEEDED), the lease is granted fresh to the
   * assigned worker and `run/start` opens a new run for the rework.
   */
  async answerEscalation(input: AnswerEscalationCommand): Promise<StoredEscalationReceipt> {
    return this.db.transaction().execute(async (trx) => {
      await setOrganisationContext(trx, input.organisationId);
      const escalation = (await sql<{
        id: string; status: string; work_unit_id: string; run_id: string; asked_by_actor_type: string; asked_by_actor_id: string;
      }>`
        select id, status, work_unit_id, run_id, asked_by_actor_type, asked_by_actor_id
        from mycelium.escalations
        where organisation_id = ${input.organisationId}::uuid and id = ${input.escalationId}::uuid
        for update
      `.execute(trx)).rows[0];
      if (!escalation) throw new CommandPreconditionError("escalation does not belong to this organisation");
      if (escalation.status !== "PENDING") {
        throw new CommandPreconditionError(`escalation is ${escalation.status}; only a PENDING escalation may be answered`);
      }
      if (escalation.asked_by_actor_type === input.requestedBy.type && escalation.asked_by_actor_id === input.requestedBy.id) {
        throw new CommandDeniedError("mycelium.escalation.answer", SELF_ANSWER_REASON);
      }
      const unit = await lockWorkUnit(trx, input.organisationId, canonical(escalation.work_unit_id));
      if (!unit) throw new CommandPreconditionError("the answered escalation's work unit does not belong to this organisation");
      if (unit.status !== "ESCALATED") {
        throw new CommandPreconditionError(`the answered escalation's work unit is ${unit.status}, not ESCALATED`);
      }
      const run = (await sql<{ id: string; worker_id: string; status: string }>`
        select id, worker_id, status from mycelium.runs
        where organisation_id = ${input.organisationId}::uuid
          and id = ${escalation.run_id}::uuid
          and work_unit_id = ${escalation.work_unit_id}::uuid
      `.execute(trx)).rows[0];
      if (!run) throw new CommandPreconditionError("escalation run does not belong to this work unit in this organisation");
      const runIsOpen = run.status === "RUNNING";
      // An open run is resumed by its own worker, so that worker gets the lease
      // back. A closed run leaves the unit to the worker dispatch assigned.
      const leaseHolderId = runIsOpen ? run.worker_id : unit.assigned_worker_id ?? run.worker_id;

      const now = new Date();
      const answered = (await sql<{ id: string }>`
        update mycelium.escalations
           set status = 'ANSWERED',
               answer = ${input.answer.trim()},
               answered_by_actor_type = ${input.requestedBy.type},
               answered_by_actor_id = ${input.requestedBy.id}::uuid,
               answered_at = ${now}
         where organisation_id = ${input.organisationId}::uuid and id = ${input.escalationId}::uuid and status = 'PENDING'
        returning id
      `.execute(trx)).rows[0];
      if (!answered) throw new CommandPreconditionError("escalation changed while it was being answered");
      // Keep the live lease alive: same holder, same token, new expiry. A
      // revived lease means the holder can resume without re-claiming, and no
      // rival can claim the unit that is about to resume.
      const leaseExpiresAt = new Date(now.getTime() + ESCALATION_RESUME_LEASE_SECONDS * 1000);
      const leaseToken = runIsOpen && unit.lease_token !== null ? unit.lease_token : randomUUID();
      const updated = (await sql<{ id: string; status: WorkUnitStatus; version: number; updated_at: Date; lease_expires_at: Date }>`
        update mycelium.work_units
           set status = 'LEASED',
               leased_by_agent_id = ${leaseHolderId}::uuid,
               lease_expires_at = ${leaseExpiresAt},
               lease_token = ${leaseToken}::uuid,
               version = version + 1,
               updated_at = ${now}
         where organisation_id = ${input.organisationId}::uuid
           and id = ${escalation.work_unit_id}::uuid
           and status = 'ESCALATED'
           and version = ${unit.version}
        returning id, status, version, updated_at, lease_expires_at
      `.execute(trx)).rows[0];
      if (!updated) throw new CommandPreconditionError("the answered escalation's work unit is not ESCALATED");

      await this.record(trx, {
        organisationId: input.organisationId,
        actor: input.requestedBy,
        eventType: "mycelium.escalation.answered",
        aggregateType: "mycelium.escalation",
        aggregateId: escalation.id,
        version: updated.version,
        payload: {
          escalationId: escalation.id,
          workUnitId: escalation.work_unit_id,
          runId: escalation.run_id,
          runStatus: run.status,
          workUnitStatus: updated.status,
          leaseHolderId,
          leaseExpiresAt: updated.lease_expires_at.toISOString(),
          resumption: runIsOpen ? "run/start resumes the open run" : "run/start opens a new run",
        },
        ...(input.correlationId === undefined ? {} : { correlationId: input.correlationId }),
      });
      return {
        id: canonical(escalation.id),
        version: updated.version,
        acceptedAt: updated.updated_at,
        escalationId: canonical(escalation.id),
        runId: canonical(escalation.run_id),
        workUnitId: canonical(escalation.work_unit_id),
        workUnitStatus: updated.status,
        leaseExpiresAt: updated.lease_expires_at,
      };
    });
  }

  /**
   * PRD §3.5 — many artefacts per run. Uniqueness is (org, run, kind,
   * contentHash); re-attaching the same triple returns the existing row as a
   * replay instead of raising a duplicate-key fault. A replay writes no row and
   * no event.
   *
   * Two things this command must never pretend: that any agent may write
   * evidence onto any run, and that a hash it never recomputed is verified.
   * Both are decided here, inside the transaction, under row locks:
   *
   *   1. the run row is locked, then the work unit, so the status and lease the
   *      authority rule reads cannot move between the decision and the insert
   *      (a run completing mid-command cannot authorise a stale status);
   *   2. `assertEvidenceAttachmentAuthority` decides who may write — the live
   *      lease holder that presents that lease's token while RUNNING, only the
   *      executor once the run is terminal. The token fence is the same one
   *      run/start, run/fail and escalation/open use: the holder column and the
   *      token move together, so a revoked holder (or the `assigned_worker_id`
   *      the takeover never touched) that still knows its own id is refused;
   *   3. `verifyEvidenceContent` decides whether `verified` is true. Bytes
   *      supplied -> recomputed and compared, mismatch refused. Bytes absent ->
   *      the row is recorded unverified, explicitly, with the reason in its
   *      metadata, because a hash of bytes canonical never saw is a claim.
   */
  async attachEvidence(input: AttachEvidenceCommand): Promise<StoredEvidenceReceipt> {
    const verification = verifyEvidenceContent({
      contentHash: input.contentHash,
      ...(input.contentBase64 === undefined ? {} : { contentBase64: input.contentBase64 }),
      ...(input.bytes === undefined ? {} : { bytes: input.bytes }),
    });
    const hash = verification.contentHash;
    const uri = input.uri.trim();
    if (!uri) throw new CommandPreconditionError("evidence URI is required");
    return this.db.transaction().execute(async (trx) => {
      await setOrganisationContext(trx, input.organisationId);
      const run = (await sql<{ id: string; worker_id: string; status: RunStatus }>`
        select id, worker_id, status from mycelium.runs
        where organisation_id = ${input.organisationId}::uuid
          and id = ${input.runId}::uuid
          and work_unit_id = ${input.workUnitId}::uuid
        for update
      `.execute(trx)).rows[0];
      if (!run) throw new CommandPreconditionError("run does not belong to this work unit in this organisation");
      const unit = await lockWorkUnit(trx, input.organisationId, input.workUnitId);
      if (!unit) throw new CommandPreconditionError("work unit does not belong to this organisation");
      // Authority is decided before the replay lookup: a caller with no claim on
      // this run must not be able to probe which hashes are already attached.
      assertEvidenceAttachmentAuthority({
        runStatus: run.status,
        runWorkerId: run.worker_id,
        assignedWorkerId: unit.assigned_worker_id,
        leasedByAgentId: unit.leased_by_agent_id,
        leaseExpiresAt: unit.lease_expires_at,
        heldLeaseToken: unit.lease_token,
        presentedLeaseToken: input.leaseToken,
        actor: input.requestedBy,
        now: new Date(),
      });

      const existing = (await sql<{ id: string; content_hash: string; verified: boolean; immutable_at: Date }>`
        select id, content_hash, verified, immutable_at from mycelium.evidence
        where organisation_id = ${input.organisationId}::uuid
          and run_id = ${input.runId}::uuid
          and kind = ${input.kind}
          and content_hash = ${hash}
      `.execute(trx)).rows[0];
      if (existing) {
        return {
          id: canonical(existing.id),
          version: 1,
          acceptedAt: existing.immutable_at,
          evidenceId: canonical(existing.id),
          runId: input.runId,
          workUnitId: input.workUnitId,
          kind: input.kind,
          contentHash: existing.content_hash,
          verified: existing.verified,
          idempotentReplay: true,
        };
      }

      const evidenceId = randomUUID();
      const metadata = {
        bytes: verification.bytes,
        attachedByActorType: input.requestedBy.type,
        attachedByActorId: input.requestedBy.id,
        verification: { verified: verification.verified, basis: verification.basis },
      };
      const inserted = (await sql<{ id: string; immutable_at: Date }>`
        insert into mycelium.evidence (id, organisation_id, work_unit_id, run_id, kind, uri, content_hash, verified, metadata)
        values (
          ${evidenceId}::uuid, ${input.organisationId}::uuid, ${input.workUnitId}::uuid, ${input.runId}::uuid,
          ${input.kind}, ${uri}, ${hash}, ${verification.verified},
          ${JSON.stringify(metadata)}::jsonb
        )
        on conflict (organisation_id, run_id, kind, content_hash) do nothing
        returning id, immutable_at
      `.execute(trx)).rows[0];
      if (!inserted) {
        // A concurrent transaction won the unique index; its row is the truth.
        const raced = (await sql<{ id: string; content_hash: string; verified: boolean; immutable_at: Date }>`
          select id, content_hash, verified, immutable_at from mycelium.evidence
          where organisation_id = ${input.organisationId}::uuid
            and run_id = ${input.runId}::uuid
            and kind = ${input.kind}
            and content_hash = ${hash}
        `.execute(trx)).rows[0];
        if (!raced) throw new CommandPreconditionError("evidence could not be recorded");
        return {
          id: canonical(raced.id),
          version: 1,
          acceptedAt: raced.immutable_at,
          evidenceId: canonical(raced.id),
          runId: input.runId,
          workUnitId: input.workUnitId,
          kind: input.kind,
          contentHash: raced.content_hash,
          verified: raced.verified,
          idempotentReplay: true,
        };
      }

      await this.record(trx, {
        organisationId: input.organisationId,
        actor: input.requestedBy,
        eventType: "mycelium.evidence.attached",
        aggregateType: "mycelium.evidence",
        aggregateId: inserted.id,
        version: 1,
        payload: { evidenceId: inserted.id, workUnitId: input.workUnitId, runId: input.runId, kind: input.kind, contentHash: hash, bytes: verification.bytes, verified: verification.verified, verificationBasis: verification.basis },
        ...(input.correlationId === undefined ? {} : { correlationId: input.correlationId }),
      });
      return {
        id: canonical(inserted.id),
        version: 1,
        acceptedAt: inserted.immutable_at,
        evidenceId: canonical(inserted.id),
        runId: input.runId,
        workUnitId: input.workUnitId,
        kind: input.kind,
        contentHash: hash,
        verified: verification.verified,
        idempotentReplay: false,
      };
    });
  }

  /**
   * `verifier/attest` (000027; decision paper of 26 Oct 2026, option (iii)).
   *
   * Canonical records a *signed assertion*, not a verification. Three things are
   * decided here and nowhere else:
   *
   *   1. who is signing — the authenticated actor's id, never a body field. The
   *      verifier's keys are read `for share`, so a concurrent revocation either
   *      lands before this decision (and the attestation is refused) or waits for
   *      it; there is no window in which a revoked key signs a new row;
   *   2. whether the signature verifies over the canonical payload. This is the
   *      whole trust root: `admitAttestation` refuses an unknown or revoked
   *      verifier (`403 verifier_not_registered`) and a bad signature
   *      (`403 attestation_signature_invalid`);
   *   3. that the bytes being spoken about were actually attached. The composite
   *      foreign key enforces it in SQL; this read states the refusal in the
   *      caller's language rather than as a constraint violation, and refuses a
   *      work unit that does not own the evidence.
   *
   * Idempotency is the unique constraint, not a lookup: a retry inserts nothing,
   * writes no event, and returns the row that already existed with
   * `idempotentReplay: true`, so a harness retry cannot inflate the Guardian's
   * attested count.
   */
  async attestEvidence(input: AttestEvidenceCommand): Promise<StoredAttestationReceipt> {
    const signedAt = normaliseSignedAt(input.signedAt);
    const contentHash = normaliseContentHash(input.contentHash);
    return this.db.transaction().execute(async (trx) => {
      await setOrganisationContext(trx, input.organisationId);
      if (input.requestedBy.type !== "AGENT") {
        throw new CommandPreconditionError(`attestation requires an AGENT verifier; ${input.requestedBy.type} actors hold no verification key`);
      }
      const verifierId = input.requestedBy.id;
      const keys = (await sql<{ id: string; verifier_id: string; public_key_pem: string; status: "ACTIVE" | "REVOKED"; revoked_at: Date | null }>`
        select id, verifier_id, public_key_pem, status, revoked_at
        from mycelium.verifier_keys
        where organisation_id = ${input.organisationId}::uuid
          and verifier_id = ${verifierId}
        for share
      `.execute(trx)).rows;

      const admission = admitAttestation({
        organisationId: input.organisationId,
        runId: input.runId,
        workUnitId: input.workUnitId,
        artefactKind: input.artefactKind,
        contentHash,
        signedAt,
        signature: input.signature,
        signerId: verifierId,
        keys: keys.map((row) => ({
          id: row.id,
          verifierId: row.verifier_id,
          publicKeyPem: row.public_key_pem,
          status: row.status,
          revokedAt: row.revoked_at,
        })),
      });

      const evidence = (await sql<{ id: string; work_unit_id: string; verified: boolean }>`
        select id, work_unit_id, verified from mycelium.evidence
        where organisation_id = ${input.organisationId}::uuid
          and run_id = ${input.runId}::uuid
          and kind = ${input.artefactKind}
          and content_hash = ${contentHash}
      `.execute(trx)).rows[0];
      if (!evidence) {
        throw new CommandPreconditionError(
          `attestation_target_missing: no ${input.artefactKind} evidence with hash ${contentHash} is attached to run ${input.runId}; canonical will not record an assertion about bytes nobody attached`,
        );
      }
      if (evidence.work_unit_id !== input.workUnitId) {
        throw new CommandPreconditionError("the attested evidence belongs to a different work unit than this command names");
      }

      const payload = {
        canonicalPayload: admission.canonicalPayload,
        signedAt,
        signatureEncoding: "base64",
        verifierId: admission.verifierId,
        verifierKeyId: admission.verifierKeyId,
        submittedByActorType: input.requestedBy.type,
        submittedByActorId: input.requestedBy.id,
        evidenceId: evidence.id,
        evidenceHashMatchedByCanonical: evidence.verified === true,
      };
      const attestationId = randomUUID();
      const inserted = (await sql<{ id: string; created_at: Date; signed_payload_hash: string }>`
        insert into mycelium.evidence_attestations
          (id, organisation_id, run_id, work_unit_id, artefact_kind, content_hash, verifier_id, verifier_key_id, payload, signature, signed_payload_hash)
        values (
          ${attestationId}::uuid, ${input.organisationId}::uuid, ${input.runId}::uuid, ${input.workUnitId}::uuid,
          ${input.artefactKind}, ${contentHash}, ${admission.verifierId}, ${admission.verifierKeyId}::uuid,
          ${JSON.stringify(payload)}::jsonb, ${input.signature.trim()}, ${admission.signedPayloadHash}
        )
        on conflict (organisation_id, run_id, artefact_kind, content_hash, verifier_id) do nothing
        returning id, created_at, signed_payload_hash
      `.execute(trx)).rows[0];

      if (!inserted) {
        // A retry — or a concurrent duplicate that won the unique index. The
        // existing row is the truth and nothing is written a second time.
        const existing = (await sql<{ id: string; created_at: Date; signed_payload_hash: string }>`
          select id, created_at, signed_payload_hash from mycelium.evidence_attestations
          where organisation_id = ${input.organisationId}::uuid
            and run_id = ${input.runId}::uuid
            and artefact_kind = ${input.artefactKind}
            and content_hash = ${contentHash}
            and verifier_id = ${admission.verifierId}
        `.execute(trx)).rows[0];
        if (!existing) throw new CommandPreconditionError("attestation could not be recorded");
        return {
          id: canonical(existing.id),
          version: 1,
          acceptedAt: existing.created_at,
          attestationId: canonical(existing.id),
          verifierId: admission.verifierId,
          verifierKeyId: canonical(admission.verifierKeyId),
          runId: input.runId,
          workUnitId: input.workUnitId,
          artefactKind: input.artefactKind,
          contentHash,
          signedPayloadHash: existing.signed_payload_hash,
          idempotentReplay: true,
        };
      }

      await this.record(trx, {
        organisationId: input.organisationId,
        actor: input.requestedBy,
        eventType: "mycelium.evidence.attested",
        aggregateType: "mycelium.evidence",
        aggregateId: evidence.id,
        version: 1,
        payload: {
          attestationId: inserted.id,
          evidenceId: evidence.id,
          workUnitId: input.workUnitId,
          runId: input.runId,
          artefactKind: input.artefactKind,
          contentHash,
          verifierId: admission.verifierId,
          verifierKeyId: admission.verifierKeyId,
          signedPayloadHash: inserted.signed_payload_hash,
          evidenceHashMatchedByCanonical: evidence.verified === true,
        },
        ...(input.correlationId === undefined ? {} : { correlationId: input.correlationId }),
      });
      return {
        id: canonical(inserted.id),
        version: 1,
        acceptedAt: inserted.created_at,
        attestationId: canonical(inserted.id),
        verifierId: admission.verifierId,
        verifierKeyId: canonical(admission.verifierKeyId),
        runId: input.runId,
        workUnitId: input.workUnitId,
        artefactKind: input.artefactKind,
        contentHash,
        signedPayloadHash: inserted.signed_payload_hash,
        idempotentReplay: false,
      };
    });
  }

  /**
   * PRD §3.6 — spend canonical can see.
   *
   * The window limit is the organisation's ACTIVE `finance.budgets` row with
   * `scope = ORGANISATION` (that is the only canonical budget register in the
   * schema); a missing row fails closed rather than inventing a limit. "Used"
   * is the immutable cost ledger over the trailing window, "reserved" is the
   * live ACTIVE reservations, and both are counted in the same integer unit as
   * the command's `units` (the command carries no currency, so none is
   * applied). Reservations that have passed `expires_at` are marked EXPIRED —
   * recorded, never deleted — inside the same transaction.
   */
  async reserveBudget(input: ReserveBudgetCommand): Promise<StoredBudgetReservationReceipt> {
    assertReservation(input.units, input.windowSeconds);
    return this.db.transaction().execute(async (trx) => {
      await setOrganisationContext(trx, input.organisationId);
      const unit = (await sql<{ id: string }>`
        select id from mycelium.work_units
        where organisation_id = ${input.organisationId}::uuid and id = ${input.workUnitId}::uuid
      `.execute(trx)).rows[0];
      if (!unit) throw new CommandPreconditionError("work unit does not belong to this organisation");

      // One budget decision at a time per organisation: two concurrent
      // reservations must not both read the same remaining headroom.
      await sql`select pg_advisory_xact_lock(hashtextextended(${input.organisationId}::text || ':budget', 0))`.execute(trx);

      const now = new Date();
      const windowStart = new Date(now.getTime() - input.windowSeconds * 1000);
      await sql`
        update mycelium.budget_reservations set status = 'EXPIRED'
        where organisation_id = ${input.organisationId}::uuid and status = 'ACTIVE' and expires_at <= ${now}
      `.execute(trx);
      const reservedRow = (await sql<{ total: string }>`
        select coalesce(sum(units), 0)::text as total from mycelium.budget_reservations
        where organisation_id = ${input.organisationId}::uuid and status = 'ACTIVE' and expires_at > ${now}
      `.execute(trx)).rows[0];
      const usedRow = (await sql<{ total: string }>`
        select coalesce(sum(amount_minor), 0)::text as total from mycelium.cost_ledger_entries
        where organisation_id = ${input.organisationId}::uuid and observed_at >= ${windowStart}
      `.execute(trx)).rows[0];
      const reserved = Number(reservedRow?.total ?? "0");
      const used = Number(usedRow?.total ?? "0");

      const budget = (await sql<{ hard_limit: string }>`
        select hard_limit::text as hard_limit from finance.budgets
        where organisation_id = ${input.organisationId}::uuid
          and scope = 'ORGANISATION'
          and scope_id = ${input.organisationId}::uuid
          and status = 'ACTIVE'
        order by period asc
        limit 1
      `.execute(trx)).rows[0];
      if (!budget) throw new CommandPreconditionError("budget_unavailable: no ACTIVE organisation budget in this organisation");
      const limit = Number(budget.hard_limit);

      if (reserved + used + input.units > limit) {
        // Name the refused request's own units: `reserved + used` alone can sit
        // under the limit (60 + 30 <= 100) while the request is what breaks it.
        throw new CommandPreconditionError(
          `budget_exceeded: requested ${input.units} + reserved ${reserved} + used ${used} > limit ${limit}`,
        );
      }

      const reservationId = randomUUID();
      const expiresAt = new Date(now.getTime() + input.windowSeconds * 1000);
      await sql`
        insert into mycelium.budget_reservations (id, organisation_id, work_unit_id, window_seconds, units, status, expires_at, created_at)
        values (${reservationId}::uuid, ${input.organisationId}::uuid, ${input.workUnitId}::uuid, ${input.windowSeconds}, ${input.units}, 'ACTIVE', ${expiresAt}, ${now})
      `.execute(trx);

      await this.record(trx, {
        organisationId: input.organisationId,
        actor: input.requestedBy,
        eventType: "mycelium.budget.reserved",
        aggregateType: "mycelium.budget_reservation",
        aggregateId: reservationId,
        version: 1,
        payload: { reservationId, workUnitId: input.workUnitId, units: input.units, windowSeconds: input.windowSeconds, reserved, used, limit, remainingUnits: limit - (reserved + used + input.units) },
        ...(input.correlationId === undefined ? {} : { correlationId: input.correlationId }),
      });
      return {
        id: canonical(reservationId),
        version: 1,
        acceptedAt: now,
        reservationId: canonical(reservationId),
        workUnitId: input.workUnitId,
        units: input.units,
        remainingUnits: limit - (reserved + used + input.units),
        committedUnits: reserved + used + input.units,
        limitUnits: limit,
      };
    });
  }

  private async record(trx: Transaction<Database>, input: { organisationId: CanonicalId; actor: MyceliumActor; eventType: string; aggregateType: string; aggregateId: string; version: number; payload: unknown; correlationId?: string }): Promise<void> {
    const event: DomainEvent = { id: randomUUID(), type: input.eventType, version: input.version, organisationId: input.organisationId as unknown as DomainEvent["organisationId"], aggregateType: input.aggregateType, aggregateId: input.aggregateId, actor: actorRef(input.actor), payload: input.payload, occurredAt: new Date().toISOString(), ...(input.correlationId === undefined ? {} : { correlationId: input.correlationId }) };
    await writeOutboxEvent(trx, event);
    await trx.insertInto("audit.events").values({ id: randomUUID(), organisation_id: input.organisationId, actor_type: input.actor.type, actor_id: input.actor.id, action: input.eventType, resource_type: input.aggregateType, resource_id: input.aggregateId, request_id: null, workflow_run_id: null, agent_run_id: null, metadata: input.payload }).execute();
  }
}
