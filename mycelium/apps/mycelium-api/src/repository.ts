import { createHash } from "node:crypto";
import { sql, type Kysely, type Transaction } from "kysely";
import type { Database } from "@genesis/database";
import { redactFreeText, type GaotActivityView, type GaotCanonicalId, type GaotCompanyView, type GaotCostView, type GaotEscalationFilter, type GaotEscalationStatus, type GaotEscalationView, type GaotEvidenceView, type GaotGoalView, type GaotReadPort, type GaotRunView, type GaotWorkerView, type GaotWorkUnitStatus, type GaotWorkUnitView } from "@genesis/mycelium-contracts";


const observedAt = (): string => new Date().toISOString();
const canonicalId = (value: string): GaotCanonicalId => value as GaotCanonicalId;
const hash = (value: unknown): string => createHash("sha256").update(JSON.stringify(value)).digest("hex");

/**
 * The projection of one `mycelium.runs` row, shared by `getRun` and `listRuns`
 * so a single run and a listed run can never answer with different shapes.
 */
function runView(
  row: { id: string; version: number; worker_id: string; role_version_id: string; status: GaotRunView["status"]; workspace_ref: string | null; work_unit_id: string },
  companyId: GaotCanonicalId,
): GaotRunView {
  const result: GaotRunView = { canonicalId: canonicalId(row.id), canonicalVersion: row.version, sourceHash: hash(row), observedAt: observedAt(), companyId, workerId: canonicalId(row.worker_id), roleVersionId: canonicalId(row.role_version_id), status: row.status };
  const withWorkspace = row.workspace_ref ? { ...result, workspaceRef: row.workspace_ref } : result;
  return { ...withWorkspace, workUnitId: canonicalId(row.work_unit_id) };
}

/**
 * One `mycelium.escalations` row as the read boundary projects it.
 *
 * `answer` / `answeredAt` / `answeredByActorType` are attached only when the
 * row actually holds them, so a PENDING escalation answers `answer: undefined`
 * (the key is absent from the JSON) rather than `answer: ""` — the harness
 * must be able to tell "still waiting" from "answered with nothing".
 *
 * Both free-text fields are redacted here, at the boundary, not in the router:
 * every read of this table gets the same treatment, so a future console route
 * cannot accidentally serve unscrubbed prose.
 */
function escalationView(
  row: {
    id: string;
    work_unit_id: string;
    run_id: string;
    question: string;
    status: GaotEscalationStatus;
    answer: string | null;
    answered_by_actor_type: string | null;
    asked_at: Date;
    answered_at: Date | null;
  },
  companyId: GaotCanonicalId,
): GaotEscalationView {
  const view: GaotEscalationView = {
    escalationId: canonicalId(row.id),
    companyId,
    runId: canonicalId(row.run_id),
    workUnitId: canonicalId(row.work_unit_id),
    status: row.status,
    question: redactFreeText(row.question),
    askedAt: row.asked_at.toISOString(),
  };
  // A PENDING row is projected without an answer at all. `CLOSED` without an
  // answer is possible (000023 allows it: a run/fail closes an open
  // escalation), and then it is still "no answer", not an empty one.
  if (row.status === "PENDING" || row.answer === null) return view;
  return {
    ...view,
    answer: redactFreeText(row.answer),
    ...(row.answered_at === null ? {} : { answeredAt: row.answered_at.toISOString() }),
    // The actor *type* only: a caller needs to know whether a human or an
    // agent answered, never which one.
    ...(row.answered_by_actor_type === null
      ? {}
      : { answeredByActorType: row.answered_by_actor_type as "HUMAN" | "AGENT" | "SYSTEM" }),
  };
}

/** PostgreSQL-backed, read-only canonical projection source for GAOT. */
export class PostgresGaotReadPort implements GaotReadPort {
  public constructor(private readonly db: Kysely<Database>) {}

  public async getCompany(companyId: GaotCanonicalId): Promise<GaotCompanyView | undefined> {
    return this.tenant(companyId, async (trx) => {
      const row = await trx.selectFrom("org.organisations").selectAll().where("id", "=", companyId).executeTakeFirst();
      if (!row) return undefined;
      return { canonicalId: canonicalId(row.id), canonicalVersion: row.version, sourceHash: hash(row), observedAt: observedAt(), name: row.name, status: row.status };
    });
  }

  public async listWorkers(companyId: GaotCanonicalId): Promise<GaotWorkerView[]> {
    return this.tenant(companyId, async (trx) => {
      const rows = await trx.selectFrom("agents.instances").selectAll().where("organisation_id", "=", companyId).orderBy("created_at", "asc").execute();
      return rows.map((row) => {
      const result: GaotWorkerView = { canonicalId: canonicalId(row.id), canonicalVersion: row.version, sourceHash: hash(row), observedAt: observedAt(), companyId, displayName: row.display_name, roleVersionId: canonicalId(row.role_version_id), controlPlane: "MYCELIUM", status: row.status as GaotWorkerView["status"] };
      return row.manager_agent_id ? { ...result, managerWorkerId: canonicalId(row.manager_agent_id) } : result;
      });
    });
  }

  public async listGoals(companyId: GaotCanonicalId): Promise<GaotGoalView[]> {
    return this.tenant(companyId, async (trx) => {
      const rows = await trx.selectFrom("work.goals").selectAll().where("organisation_id", "=", companyId).orderBy("created_at", "asc").execute();
      return rows.map((row) => {
      const result: GaotGoalView = { canonicalId: canonicalId(row.id), canonicalVersion: row.version, sourceHash: hash(row), observedAt: observedAt(), companyId, title: row.title, description: row.description, status: row.status as GaotGoalView["status"] };
      return row.parent_goal_id ? { ...result, parentGoalId: canonicalId(row.parent_goal_id) } : result;
      });
    });
  }

  public async listWorkUnits(companyId: GaotCanonicalId): Promise<GaotWorkUnitView[]> {
    return this.tenant(companyId, async (trx) => {
      const rows = await trx.selectFrom("mycelium.work_units").selectAll().where("organisation_id", "=", companyId).orderBy("created_at", "asc").execute();
      return rows.map((row) => {
      const result: GaotWorkUnitView = { canonicalId: canonicalId(row.id), canonicalVersion: row.version, sourceHash: hash(row), observedAt: observedAt(), companyId, title: row.title, description: row.description, status: row.status as GaotWorkUnitStatus };
      const withAssignee = row.assigned_worker_id ? { ...result, assigneeWorkerId: canonicalId(row.assigned_worker_id) } : result;
      const contract = row.output_contract as { schemaRef?: unknown } | null;
      return typeof contract?.schemaRef === "string" ? { ...withAssignee, outputContractRef: contract.schemaRef } : withAssignee;
      });
    });
  }

  public async getRun(companyId: GaotCanonicalId, runId: GaotCanonicalId): Promise<GaotRunView | undefined> {
    // Arbitration B: one run is one indexed read, not a scan of every run the
    // company ever started followed by a filter in the router.
    return this.tenant(companyId, async (trx) => {
      const row = await trx.selectFrom("mycelium.runs")
        .selectAll()
        .where("organisation_id", "=", companyId)
        .where("id", "=", runId)
        .executeTakeFirst();
      return row ? runView(row, companyId) : undefined;
    });
  }

  public async listRuns(companyId: GaotCanonicalId, workUnitId?: GaotCanonicalId): Promise<GaotRunView[]> {
    return this.tenant(companyId, async (trx) => {
      let query = trx.selectFrom("mycelium.runs").selectAll().where("organisation_id", "=", companyId);
      if (workUnitId) query = query.where("work_unit_id", "=", workUnitId);
      const rows = await query.orderBy("created_at", "asc").execute();
      return rows.map((row) => runView(row, companyId));
    });
  }

  public async listActivity(companyId: GaotCanonicalId): Promise<GaotActivityView[]> {
    return this.tenant(companyId, async (trx) => {
      const rows = await trx.selectFrom("events.domain_events").selectAll().where("organisation_id", "=", companyId).orderBy("occurred_at", "desc").limit(250).execute();
      return rows.map((row) => ({ canonicalId: canonicalId(row.id), canonicalVersion: row.version, sourceHash: hash(row), observedAt: observedAt(), companyId, type: row.type, summary: `${row.aggregate_type}.${row.type}`, occurredAt: row.occurred_at.toISOString() }));
    });
  }

  public async listCosts(companyId: GaotCanonicalId): Promise<GaotCostView[]> {
    return this.tenant(companyId, async (trx) => {
      const rows = await trx.selectFrom("mycelium.cost_ledger_entries").selectAll().where("organisation_id", "=", companyId).orderBy("observed_at", "desc").execute();
      return rows.map((row) => ({ canonicalId: canonicalId(row.id), canonicalVersion: 1, sourceHash: hash(row), observedAt: observedAt(), companyId, workUnitId: canonicalId(row.work_unit_id), runId: canonicalId(row.run_id), amountMinor: row.amount_minor, currency: row.currency, sourceKind: row.source_kind, occurredAt: row.observed_at.toISOString() }));
    });
  }

  public async listEvidence(companyId: GaotCanonicalId, workUnitId?: GaotCanonicalId): Promise<GaotEvidenceView[]> {
    return this.tenant(companyId, async (trx) => {
      // `attested` is the 000027 fact, read here so a Guardian can see it before
      // deciding rather than only in the verdict receipt. It is computed, not
      // stored: an attestation names the evidence by (run, kind, contentHash),
      // which is exactly the immutability key of the row.
      let query = trx.selectFrom("mycelium.evidence").selectAll().select(
        sql<boolean>`exists (
          select 1 from mycelium.evidence_attestations a
          where a.organisation_id = mycelium.evidence.organisation_id
            and a.run_id is not distinct from mycelium.evidence.run_id
            and a.work_unit_id = mycelium.evidence.work_unit_id
            and a.artefact_kind = mycelium.evidence.kind
            and a.content_hash = mycelium.evidence.content_hash
        )`.as("attested"),
      ).where("organisation_id", "=", companyId);
      if (workUnitId) query = query.where("work_unit_id", "=", workUnitId);
      const rows = await query.orderBy("immutable_at", "desc").execute();
      return rows.map((row) => {
      const result: GaotEvidenceView = { canonicalId: canonicalId(row.id), canonicalVersion: 1, sourceHash: hash(row), observedAt: observedAt(), companyId, workUnitId: canonicalId(row.work_unit_id), kind: row.kind, uri: row.uri, contentHash: row.content_hash, verified: row.verified === true, attested: row.attested === true };
      return row.run_id ? { ...result, runId: canonicalId(row.run_id) } : result;
      });
    });
  }

  public async listEscalations(companyId: GaotCanonicalId, filter: GaotEscalationFilter = {}): Promise<GaotEscalationView[]> {
    // Tenancy is `companyId` alone — never a query value — and the read runs
    // under `set_organisation`, so `tenant_isolation` (000023) is evaluated on
    // this query rather than trusted to be redundant with the predicate below.
    return this.tenant(companyId, async (trx) => {
      let query = trx.selectFrom("mycelium.escalations")
        .select(["id", "work_unit_id", "run_id", "question", "status", "answer", "answered_by_actor_type", "asked_at", "answered_at"])
        .where("organisation_id", "=", companyId);
      if (filter.workUnitId) query = query.where("work_unit_id", "=", filter.workUnitId);
      if (filter.runId) query = query.where("run_id", "=", filter.runId);
      if (filter.status) query = query.where("status", "=", filter.status);
      // Newest first, matching the index 000023 created for the pending read.
      const rows = await query.orderBy("asked_at", "desc").execute();
      return rows.map((row) => escalationView(row, companyId));
    });
  }

  public async getEscalation(companyId: GaotCanonicalId, escalationId: GaotCanonicalId): Promise<GaotEscalationView | undefined> {
    // One keyed read, not a list scan: the id is only reachable inside this
    // company, so another tenant's id is a 404 rather than someone else's row.
    return this.tenant(companyId, async (trx) => {
      const row = await trx.selectFrom("mycelium.escalations")
        .select(["id", "work_unit_id", "run_id", "question", "status", "answer", "answered_by_actor_type", "asked_at", "answered_at"])
        .where("organisation_id", "=", companyId)
        .where("id", "=", escalationId)
        .executeTakeFirst();
      return row ? escalationView(row, companyId) : undefined;
    });
  }

  private async tenant<T>(organisationId: GaotCanonicalId, work: (trx: Transaction<Database>) => Promise<T>): Promise<T> {
    return this.db.transaction().execute(async (trx) => {
      await sql`select set_organisation(${organisationId}::uuid)`.execute(trx);
      return work(trx);
    });
  }
}
