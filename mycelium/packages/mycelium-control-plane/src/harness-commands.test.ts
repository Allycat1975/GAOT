/**
 * Service-layer tests for the six harness-contract commands
 * (`docs/2026-10-26-harness-contract-prd.md` §3, gates C1–C5 in §7), plus the
 * standing rule from §2.3 that **no command reaches the store without an
 * `ALLOW`**.
 *
 * SCOPE — read this before trusting a green run:
 *
 * The authoritative enforcement of C1 (lease exclusivity), C3 (two-party
 * escalation) and C5 (budget arithmetic) is the locked SQL transaction in
 * `postgres-store.ts` (`select … for update`, `pg_advisory_xact_lock`, the
 * `(org, run, kind, content_hash)` unique index). This package has no store-level
 * suite and no PGlite/Kysely harness — PGlite appears in the repo only inside
 * `scripts/validate-migrations.mjs` — so these tests use the same inline
 * fake-store style as `service.test.ts` rather than inventing a new technique.
 *
 * `HarnessStore` below is a *model of the store contract as written down in*
 * `HARNESS_COMMANDS.md` §1–§6. What that buys, and what it does not:
 *
 *   proves: the service consults `authorize()` first and exactly once, with the
 *           documented governed command type; validation runs before the policy
 *           decision; a refusal thrown by the store surfaces to the caller
 *           unchanged (no swallowing, no receipt); the receipt a caller gets
 *           back carries the documented detail fields; the service normalises
 *           (trim / lowercase / default lease) before the store sees the input.
 *   does NOT prove: that PostgreSQL refuses a second claimant, that a rollback
 *           leaves no partial lease, or that two concurrent reservations cannot
 *           read the same headroom. Those need a real store test.
 */

import { describe, expect, it, vi } from "vitest";
import type {
  AnswerEscalationCommand,
  AttachEvidenceCommand,
  CanonicalId,
  ClaimWorkUnitCommand,
  CommandReceipt,
  EvidenceKind,
  FailWorkUnitRunCommand,
  MyceliumActor,
  OpenEscalationCommand,
  ReserveBudgetCommand,
  RunFailureOutcome,
  RunReceiptInput,
  StartWorkUnitRunCommand,
  WorkUnitStatus,
} from "@genesis/mycelium-contracts";
import { CommandDeniedError, CommandPreconditionError, GovernedMyceliumCommandService } from "./service.js";
import {
  ESCALATION_RESUME_LEASE_SECONDS,
  assertLeaseToken,
  claimAssignmentRefusal,
  escalationClosureReason,
  runStatusForFailureOutcome,
  workUnitStatusForFailureOutcome,
} from "./harness-rules.js";
import type {
  CommandAuthorizer,
  GovernedCommandType,
  MyceliumCommandStore,
  StoredAttestationReceipt,
  StoredBudgetReservationReceipt,
  StoredCommandReceipt,
  StoredEscalationReceipt,
  StoredEvidenceReceipt,
  StoredGuardianVerdictReceipt,
  StoredLeaseReceipt,
  StoredPlan,
  StoredRunFailureReceipt,
  StoredWorkUnit,
} from "./ports.js";

const id = (value: string) => value as CanonicalId;

const org = id("00000000-0000-4000-8000-000000000001");
const humanId = id("00000000-0000-4000-8000-000000000002");
const agentAId = id("00000000-0000-4000-8000-000000000010");
const agentBId = id("00000000-0000-4000-8000-000000000011");
const unitId = id("00000000-0000-4000-8000-000000000005");
const runId = id("00000000-0000-4000-8000-000000000006");
const otherRunId = id("00000000-0000-4000-8000-000000000007");
const planId = id("00000000-0000-4000-8000-000000000008");

const human: MyceliumActor = { type: "HUMAN", id: humanId };
const agentA: MyceliumActor = { type: "AGENT", id: agentAId };
const agentB: MyceliumActor = { type: "AGENT", id: agentBId };

const T0 = new Date("2026-10-26T09:00:00.000Z");
const seconds = (n: number) => n * 1000;

/** The receipt fields the HTTP layer reads; `CommandReceipt` is the declared type. */
type DetailedReceipt = CommandReceipt & {
  leaseToken?: CanonicalId;
  leaseExpiresAt?: string;
  workUnitStatus?: WorkUnitStatus;
  idempotentReplay?: boolean;
  runId?: CanonicalId;
  runStatus?: RunStatus;
  receiptsWritten?: number;
  escalationsClosed?: number;
  escalationId?: CanonicalId;
  evidenceId?: CanonicalId;
  kind?: string;
  contentHash?: string;
  reservationId?: CanonicalId;
  units?: number;
  remainingUnits?: number;
  committedUnits?: number;
  limitUnits?: number;
};
const detail = (receipt: CommandReceipt) => receipt as DetailedReceipt;

type RunStatus = "QUEUED" | "RUNNING" | "SUCCEEDED" | "FAILED" | "TIMEOUT" | "BLOCKED" | "REFUSED" | "CANCELLED";

interface RunRow {
  id: CanonicalId;
  workUnitId: CanonicalId;
  workerId: CanonicalId;
  status: RunStatus;
  version: number;
}

interface ReceiptRow {
  runId: CanonicalId;
  kind: string;
  status: string;
  payload: Readonly<Record<string, unknown>>;
}

interface EscalationRow {
  id: CanonicalId;
  workUnitId: CanonicalId;
  runId: CanonicalId;
  question: string;
  status: "PENDING" | "ANSWERED" | "CLOSED";
  askedBy: MyceliumActor;
  answer?: string;
  answeredBy?: MyceliumActor;
}

interface EvidenceRow {
  id: CanonicalId;
  runId: CanonicalId;
  kind: EvidenceKind;
  contentHash: string;
  uri: string;
}

interface ReservationRow {
  id: CanonicalId;
  units: number;
  status: "ACTIVE" | "EXPIRED";
  expiresAt: Date;
}

/**
 * In-memory model of `HARNESS_COMMANDS.md` §1–§6. Every method records its own
 * name in `calls` first, so "the store was never reached" is observable.
 */
class HarnessStore implements MyceliumCommandStore {
  readonly calls: string[] = [];

  /** Injectable clock: lease expiry and budget windows must be testable. */
  now = new Date(T0.getTime());

  /** What the service actually handed the store, before the store's own default. */
  leaseSecondsSeen: number | undefined;

  unit: {
    status: WorkUnitStatus;
    leasedBy?: CanonicalId;
    leaseExpiresAt?: Date;
    leaseToken?: CanonicalId;
    assignedWorkerId?: CanonicalId;
    version: number;
  } = { status: "QUEUED", assignedWorkerId: agentAId, version: 1 };

  private readonly runs = new Map<CanonicalId, RunRow>();
  private readonly runOrder: CanonicalId[] = [];

  /**
   * The number of run rows on the unit. A resumed run must not add one, so
   * "one open run per unit" is asserted against a count, not a status.
   */
  get runCount(): number {
    return this.runs.size;
  }

  readonly runReceipts: ReceiptRow[] = [];
  /** Every outcome the service handed the store, verbatim (see the C2 tests). */
  readonly seenFailureOutcomes: RunFailureOutcome[] = [];
  readonly escalations = new Map<CanonicalId, EscalationRow>();
  readonly evidence = new Map<string, EvidenceRow>();
  /**
   * Every hash the service handed the store, verbatim. The production store
   * normalises too, so this model deliberately does not: it stores what it is
   * given, which is what makes the service's own normalisation observable.
   */
  readonly seenEvidenceHashes: string[] = [];
  /** Free-text the service handed the store, verbatim, so trimming is observable. */
  readonly seenQuestions: string[] = [];
  readonly seenAnswers: string[] = [];

  reservations: ReservationRow[] = [];
  usedUnits = 0;
  /** `undefined` models "no ACTIVE organisation budget" → fail closed (§6.5). */
  budgetLimit: number | undefined = 100;

  private sequence = 0;

  addRun(row: { id: CanonicalId; workerId: CanonicalId; workUnitId?: CanonicalId; status: RunStatus }): void {
    const { workUnitId: runUnit, ...rest } = row;
    this.runs.set(row.id, { ...rest, workUnitId: runUnit ?? unitId, version: 1 });
    this.runOrder.push(row.id);
  }

  run(id: CanonicalId): RunRow | undefined {
    return this.runs.get(id);
  }

  /** §1: `run_id` is the unit's most recent run, else the unit's own id. */
  private latestRunForUnit(): CanonicalId | undefined {
    for (let index = this.runOrder.length - 1; index >= 0; index -= 1) {
      const candidate = this.runOrder[index];
      if (candidate !== undefined && this.runs.get(candidate)?.workUnitId === unitId) return candidate;
    }
    return undefined;
  }

  /** The unit's one open run, if it has one. `run/start` resumes this row. */
  private openRunForUnit(): RunRow | undefined {
    for (let index = this.runOrder.length - 1; index >= 0; index -= 1) {
      const candidate = this.runOrder[index];
      if (candidate === undefined) continue;
      const run = this.runs.get(candidate);
      if (run?.workUnitId === unitId && run.status === "RUNNING") return run;
    }
    return undefined;
  }

  private nextId(): CanonicalId {
    this.sequence += 1;
    return id(`00000000-0000-4000-9000-${String(this.sequence).padStart(12, "0")}`);
  }

  private leaseLive(expiresAt: Date | undefined): boolean {
    return expiresAt !== undefined && expiresAt.getTime() > this.now.getTime();
  }

  private unsupported(method: string): never {
    throw new Error(`HarnessStore.${method} is outside the harness contract tests`);
  }

  // --- §1 work-unit/claim --------------------------------------------------
  async claimWorkUnit(input: ClaimWorkUnitCommand): Promise<StoredLeaseReceipt> {
    this.calls.push("claimWorkUnit");
    this.leaseSecondsSeen = input.leaseSeconds;
    const leaseSeconds = input.leaseSeconds ?? 900;
    // Ordered as the store orders it: actor type, lifecycle, assignment, then
    // the live lease, then the open run. The assignment and token rules come
    // from `harness-rules.ts` rather than being restated here, so this model
    // cannot drift from the shipped decision.
    if (input.requestedBy.type !== "AGENT") {
      throw new CommandPreconditionError(`claim requires an AGENT actor; ${input.requestedBy.type} actors cannot hold a work-unit lease`);
    }
    if (this.unit.status !== "QUEUED" && this.unit.status !== "LEASED") {
      throw new CommandPreconditionError(`work unit is ${this.unit.status}; only QUEUED work may be claimed`);
    }
    if (this.unit.assignedWorkerId === undefined) {
      throw new CommandPreconditionError("unassigned: work unit has no assigned worker; dispatch it before claiming");
    }
    const holder = this.unit.leasedBy;
    const expiresAt = this.unit.leaseExpiresAt;
    if (holder !== undefined && holder !== input.requestedBy.id && this.leaseLive(expiresAt)) {
      throw new CommandPreconditionError(`lease_held: ${holder} until ${(expiresAt as Date).toISOString()}`);
    }
    // Theft is not a takeover: a unit that has never been leased to its
    // assigned worker is not claimable by anyone else.
    const assignmentRefusal = claimAssignmentRefusal({
      assignedWorkerId: this.unit.assignedWorkerId,
      claimerId: input.requestedBy.id,
      leaseExpiresAt: expiresAt ?? null,
      now: this.now,
    });
    if (assignmentRefusal !== undefined) throw new CommandPreconditionError(assignmentRefusal);
    const openRun = this.openRunForUnit();
    if (openRun !== undefined && openRun.workerId !== input.requestedBy.id) {
      throw new CommandPreconditionError(`run_in_flight: run ${openRun.id} is RUNNING for worker ${openRun.workerId}; only that worker may hold this unit's lease`);
    }
    const replayedOwnLease = this.unit.status === "LEASED" && holder === input.requestedBy.id && this.leaseLive(expiresAt);
    const takeover = this.unit.status === "LEASED" && holder !== undefined && holder !== input.requestedBy.id;

    const leaseToken = this.nextId();
    const leaseExpiresAt = new Date(this.now.getTime() + seconds(leaseSeconds));
    this.unit = {
      status: "LEASED",
      leasedBy: input.requestedBy.id,
      leaseExpiresAt,
      leaseToken,
      version: this.unit.version + 1,
      ...(this.unit.assignedWorkerId === undefined ? {} : { assignedWorkerId: this.unit.assignedWorkerId }),
    };

    if (takeover && expiresAt !== undefined) {
      const priorRun = this.latestRunForUnit();
      this.runReceipts.push({
        runId: priorRun ?? unitId,
        kind: "LEASE_EXPIRED",
        status: "EXPIRED",
        payload: {
          workUnitId: unitId,
          previousHolderId: holder,
          leaseExpiredAt: expiresAt.toISOString(),
          attributedTo: priorRun === undefined ? "work_unit" : "run",
        },
      });
    }

    return {
      id: unitId,
      version: this.unit.version,
      acceptedAt: this.now,
      leaseToken,
      leaseExpiresAt,
      workUnitStatus: this.unit.status,
      idempotentReplay: replayedOwnLease,
    };
  }

  // --- run/start: QUEUED start, LEASED start, and resume --------------------
  /**
   * A unit runs under exactly one open run. `LEASED` needs the holder *and* the
   * token; an open run for the same worker is RESUMED (no second row), which is
   * how an answered escalation hands control back to the run it paused.
   */
  async startWorkUnitRun(input: StartWorkUnitRunCommand): Promise<StoredCommandReceipt> {
    this.calls.push("startWorkUnitRun");
    if (input.requestedBy.type !== "AGENT") throw new CommandPreconditionError("run start requires an AGENT actor");
    if (this.unit.status !== "QUEUED" && this.unit.status !== "LEASED") {
      throw new CommandPreconditionError(`work unit is ${this.unit.status}; only QUEUED or LEASED work may start a run`);
    }
    const workerId = input.requestedBy.id;
    if (this.unit.status === "QUEUED") {
      if (this.unit.assignedWorkerId !== workerId) {
        const owner = this.unit.assignedWorkerId ?? "no worker";
        throw new CommandPreconditionError(`assigned_worker_required: work unit is assigned to ${owner}; only the assigned worker may start it`);
      }
    } else {
      if (this.unit.leasedBy !== workerId || !this.leaseLive(this.unit.leaseExpiresAt)) {
        throw new CommandPreconditionError(`lease_required: ${workerId} does not hold a live lease on ${input.workUnitId}`);
      }
      assertLeaseToken(input.leaseToken, this.unit.leaseToken ?? null, "run/start");
    }

    const openRun = this.openRunForUnit();
    if (openRun !== undefined) {
      if (openRun.workerId !== workerId) {
        throw new CommandPreconditionError(`run_in_flight: run ${openRun.id} is already RUNNING for worker ${openRun.workerId}`);
      }
      if (this.unit.status !== "LEASED") {
        throw new CommandPreconditionError(`run_in_flight: work unit is ${this.unit.status} while run ${openRun.id} is still RUNNING`);
      }
      this.unit = { ...this.unit, status: "RUNNING", version: this.unit.version + 1 };
      return { id: openRun.id, version: openRun.version, acceptedAt: this.now };
    }

    const startedRunId = this.nextId();
    this.runs.set(startedRunId, { id: startedRunId, workUnitId: unitId, workerId, status: "RUNNING", version: 1 });
    this.runOrder.push(startedRunId);
    this.unit = { ...this.unit, status: "RUNNING", version: this.unit.version + 1 };
    return { id: startedRunId, version: 1, acceptedAt: this.now };
  }

  // --- dispatch: BLOCKED is recoverable ------------------------------------
  async dispatchWorkUnit(input: { organisationId: CanonicalId; workUnitId: CanonicalId; workerId: CanonicalId; actor: MyceliumActor }): Promise<StoredCommandReceipt> {
    this.calls.push("dispatchWorkUnit");
    if (!["DRAFT", "REVISION_REQUIRED", "QUEUED", "BLOCKED"].includes(this.unit.status)) {
      throw new CommandPreconditionError(`work unit is ${this.unit.status}; only DRAFT, REVISION_REQUIRED, QUEUED or BLOCKED work may be dispatched`);
    }
    // Dispatch clears the lease: the next claim issues a new token.
    this.unit = { status: "QUEUED", assignedWorkerId: input.workerId, version: this.unit.version + 1 };
    return { id: unitId, version: this.unit.version, acceptedAt: this.now };
  }

  async getWorkUnit(): Promise<StoredWorkUnit> {
    this.calls.push("getWorkUnit");
    return { id: unitId, organisationId: org, status: this.unit.status, planId, version: this.unit.version };
  }

  async getPlan(): Promise<StoredPlan> {
    this.calls.push("getPlan");
    return { id: planId, organisationId: org, status: "CONFIRMED", version: 1 };
  }

  // --- §2 run/fail --------------------------------------------------------
  async failWorkUnitRun(input: FailWorkUnitRunCommand): Promise<StoredRunFailureReceipt> {
    this.calls.push("failWorkUnitRun");
    this.seenFailureOutcomes.push(input.outcome);
    const run = this.runs.get(input.runId);
    if (!run || run.workUnitId !== input.workUnitId) {
      throw new CommandPreconditionError("run does not belong to this work unit in this organisation");
    }
    if (run.status !== "RUNNING") {
      throw new CommandPreconditionError(`run is ${run.status}; only a RUNNING run may record a failure`);
    }
    if (this.unit.status !== "RUNNING" && this.unit.status !== "ESCALATED") {
      throw new CommandPreconditionError(`work unit is ${this.unit.status}; only RUNNING or ESCALATED work may record a run failure`);
    }
    // §2: an AGENT stops work only under the lease it can prove it holds — the
    // token, not the actor id. A HUMAN or SYSTEM operator needs neither: a
    // stuck run must always be stoppable.
    if (input.requestedBy.type === "AGENT") {
      if (this.unit.leasedBy !== input.requestedBy.id) {
        throw new CommandPreconditionError(`lease_required: ${input.requestedBy.id} does not hold the lease on ${input.workUnitId}`);
      }
      assertLeaseToken(input.leaseToken, this.unit.leaseToken ?? null, "run/fail");
      if (run.workerId !== input.requestedBy.id) {
        throw new CommandPreconditionError(`run_worker_mismatch: run ${input.runId} is executed by worker ${run.workerId}`);
      }
    }

    const receipts: RunReceiptInput[] = [...(input.receipts ?? [])];
    if (input.outcome === "TIMEOUT" && !receipts.some((receipt) => receipt.kind === "TIMEOUT")) {
      receipts.push({ kind: "TIMEOUT", status: "TIMEOUT", payload: { outcome: input.outcome, reasonCode: input.reasonCode } });
    }

    const runStatus = runStatusForFailureOutcome(input.outcome);
    const workUnitStatus = workUnitStatusForFailureOutcome(input.outcome);
    this.runs.set(input.runId, { ...run, status: runStatus });
    // The stopped run ends its lease: no token survives to authorise anything else.
    this.unit = {
      status: workUnitStatus,
      version: this.unit.version + 1,
      ...(this.unit.assignedWorkerId === undefined ? {} : { assignedWorkerId: this.unit.assignedWorkerId }),
    };
    for (const receipt of receipts) {
      this.runReceipts.push({ runId: input.runId, kind: receipt.kind, status: receipt.status, payload: receipt.payload ?? {} });
    }

    // §2/E1 attack 4: the run that could have answered a pending escalation is
    // over, so the escalation is closed in the same command — never left
    // PENDING and unanswerable.
    const closureReason = escalationClosureReason(input.outcome, input.reasonCode, input.reason);
    let escalationsClosed = 0;
    for (const [escalationId, escalation] of this.escalations) {
      if (escalation.workUnitId !== input.workUnitId || escalation.status !== "PENDING") continue;
      this.escalations.set(escalationId, {
        ...escalation,
        status: "CLOSED",
        answer: closureReason,
        answeredBy: input.requestedBy,
      });
      escalationsClosed += 1;
    }

    return {
      id: input.runId,
      version: this.unit.version,
      acceptedAt: this.now,
      runId: input.runId,
      workUnitId: input.workUnitId,
      runStatus,
      workUnitStatus,
      receiptsWritten: receipts.length,
      escalationsClosed,
    };
  }

  // --- §3 escalation/open -------------------------------------------------
  async openEscalation(input: OpenEscalationCommand): Promise<StoredEscalationReceipt> {
    this.calls.push("openEscalation");
    this.seenQuestions.push(input.question);
    if (input.requestedBy.type !== "AGENT") {
      throw new CommandPreconditionError(`escalation open requires an AGENT actor; ${input.requestedBy.type} actors cannot hold a work-unit lease`);
    }
    if (this.unit.status !== "RUNNING") {
      throw new CommandPreconditionError(`work unit is ${this.unit.status}; only RUNNING work may be escalated`);
    }
    if (this.unit.leasedBy !== input.requestedBy.id || !this.leaseLive(this.unit.leaseExpiresAt)) {
      throw new CommandPreconditionError(`lease_required: ${input.requestedBy.id} does not hold a live lease on ${input.workUnitId}`);
    }
    assertLeaseToken(input.leaseToken, this.unit.leaseToken ?? null, "escalation/open");
    const run = this.runs.get(input.runId);
    if (!run || run.workUnitId !== input.workUnitId) {
      throw new CommandPreconditionError("run does not belong to this work unit in this organisation");
    }
    if (run.status !== "RUNNING") {
      throw new CommandPreconditionError(`run is ${run.status}; only a RUNNING run may open an escalation`);
    }
    if (run.workerId !== input.requestedBy.id) {
      throw new CommandPreconditionError(`run_worker_mismatch: run ${input.runId} is executed by worker ${run.workerId}`);
    }

    const escalationId = this.nextId();
    this.escalations.set(escalationId, {
      id: escalationId,
      workUnitId: input.workUnitId,
      runId: input.runId,
      question: input.question,
      status: "PENDING",
      askedBy: input.requestedBy,
    });
    this.unit = { ...this.unit, status: "ESCALATED", version: this.unit.version + 1 };
    return {
      id: escalationId,
      version: this.unit.version,
      acceptedAt: this.now,
      escalationId,
      runId: input.runId,
      workUnitId: input.workUnitId,
      workUnitStatus: "ESCALATED",
    };
  }

  // --- §4 escalation/answer -----------------------------------------------
  async answerEscalation(input: AnswerEscalationCommand): Promise<StoredEscalationReceipt> {
    this.calls.push("answerEscalation");
    this.seenAnswers.push(input.answer);
    const escalation = this.escalations.get(input.escalationId);
    if (!escalation) throw new CommandPreconditionError("escalation does not belong to this organisation");
    if (escalation.status !== "PENDING") {
      throw new CommandPreconditionError(`escalation is ${escalation.status}; only a PENDING escalation may be answered`);
    }
    if (escalation.askedBy.type === input.requestedBy.type && escalation.askedBy.id === input.requestedBy.id) {
      throw new CommandDeniedError("mycelium.escalation.answer", "self_answer_forbidden");
    }
    this.escalations.set(escalation.id, {
      ...escalation,
      status: "ANSWERED",
      answer: input.answer,
      answeredBy: input.requestedBy,
    });
    // §4: the unit returns to LEASED with a LIVE lease for the worker whose run
    // is still open — same holder, same token, new expiry. Resumption stays an
    // explicit `run/start`, but one that can neither be stolen nor duplicated:
    // a rival's claim is refused `lease_held`, and the open run is resumed, not
    // replaced.
    const run = this.runs.get(escalation.runId);
    const runIsOpen = run?.status === "RUNNING";
    const leaseHolderId = runIsOpen
      ? (run as RunRow).workerId
      : (this.unit.assignedWorkerId ?? run?.workerId ?? escalation.askedBy.id);
    const leaseExpiresAt = new Date(this.now.getTime() + seconds(ESCALATION_RESUME_LEASE_SECONDS));
    const leaseToken = runIsOpen && this.unit.leaseToken !== undefined ? this.unit.leaseToken : this.nextId();
    this.unit = {
      status: "LEASED",
      leasedBy: leaseHolderId,
      leaseExpiresAt,
      leaseToken,
      version: this.unit.version + 1,
      ...(this.unit.assignedWorkerId === undefined ? {} : { assignedWorkerId: this.unit.assignedWorkerId }),
    };
    return {
      id: escalation.id,
      version: this.unit.version,
      acceptedAt: this.now,
      escalationId: escalation.id,
      runId: escalation.runId,
      workUnitId: escalation.workUnitId,
      workUnitStatus: "LEASED",
      leaseExpiresAt,
    };
  }

  // --- §5 evidence/attach --------------------------------------------------
  async attachEvidence(input: AttachEvidenceCommand): Promise<StoredEvidenceReceipt> {
    this.calls.push("attachEvidence");
    const run = this.runs.get(input.runId);
    if (!run || run.workUnitId !== input.workUnitId) {
      throw new CommandPreconditionError("run does not belong to this work unit in this organisation");
    }
    const contentHash = input.contentHash;
    this.seenEvidenceHashes.push(contentHash);
    const key = `${input.runId}:${input.kind}:${contentHash}`;
    const existing = this.evidence.get(key);
    if (existing) {
      return {
        id: existing.id,
        version: 1,
        acceptedAt: this.now,
        evidenceId: existing.id,
        runId: input.runId,
        workUnitId: input.workUnitId,
        kind: existing.kind,
        contentHash: existing.contentHash,
        verified: false,
        idempotentReplay: true,
      };
    }
    const evidenceId = this.nextId();
    this.evidence.set(key, { id: evidenceId, runId: input.runId, kind: input.kind, contentHash, uri: input.uri });
    return {
      id: evidenceId,
      version: 1,
      acceptedAt: this.now,
      evidenceId,
      runId: input.runId,
      workUnitId: input.workUnitId,
      kind: input.kind,
      contentHash,
      verified: false,
      idempotentReplay: false,
    };
  }

  // --- §6 budget/reserve ---------------------------------------------------
  async reserveBudget(input: ReserveBudgetCommand): Promise<StoredBudgetReservationReceipt> {
    this.calls.push("reserveBudget");
    for (const reservation of this.reservations) {
      if (reservation.status === "ACTIVE" && reservation.expiresAt.getTime() <= this.now.getTime()) {
        reservation.status = "EXPIRED"; // recorded, never deleted (§6.2)
      }
    }
    const reserved = this.reservations
      .filter((reservation) => reservation.status === "ACTIVE")
      .reduce((total, reservation) => total + reservation.units, 0);
    const used = this.usedUnits;
    const limit = this.budgetLimit;
    if (limit === undefined) throw new CommandPreconditionError("budget_unavailable: no ACTIVE organisation budget in this organisation");
    if (reserved + used + input.units > limit) {
      throw new CommandPreconditionError(`budget_exceeded: reserved ${reserved} + used ${used} > limit ${limit}`);
    }

    const reservationId = this.nextId();
    this.reservations.push({
      id: reservationId,
      units: input.units,
      status: "ACTIVE",
      expiresAt: new Date(this.now.getTime() + seconds(input.windowSeconds)),
    });
    return {
      id: reservationId,
      version: 1,
      acceptedAt: this.now,
      reservationId,
      workUnitId: input.workUnitId,
      units: input.units,
      remainingUnits: limit - (reserved + used + input.units),
      committedUnits: reserved + used + input.units,
      limitUnits: limit,
    };
  }

  // --- everything else is out of scope ------------------------------------
  async bootstrapMembership(): Promise<StoredCommandReceipt> { return this.unsupported("bootstrapMembership"); }
  async authorizeProvisioning(): Promise<StoredCommandReceipt> { return this.unsupported("authorizeProvisioning"); }
  async registerWorker(): Promise<StoredCommandReceipt> { return this.unsupported("registerWorker"); }
  async createWorkUnit(): Promise<StoredCommandReceipt> { return this.unsupported("createWorkUnit"); }
  async completeWorkUnitRun(): Promise<StoredCommandReceipt> { return this.unsupported("completeWorkUnitRun"); }
  async createIntent(): Promise<StoredCommandReceipt> { return this.unsupported("createIntent"); }
  async createGoal(): Promise<StoredCommandReceipt> { return this.unsupported("createGoal"); }
  async getGoal(): Promise<undefined> { return this.unsupported("getGoal"); }
  async updateGoal(): Promise<StoredCommandReceipt> { return this.unsupported("updateGoal"); }
  async achieveGoal(): Promise<StoredCommandReceipt> { return this.unsupported("achieveGoal"); }
  async confirmPlan(): Promise<StoredCommandReceipt> { return this.unsupported("confirmPlan"); }
  async getRun(): Promise<undefined> { return this.unsupported("getRun"); }
  async getCriticReview(): Promise<undefined> { return this.unsupported("getCriticReview"); }
  async submitCriticReview(): Promise<StoredCommandReceipt> { return this.unsupported("submitCriticReview"); }
  async submitGuardianVerdict(): Promise<StoredGuardianVerdictReceipt> { return this.unsupported("submitGuardianVerdict"); }
  async attestEvidence(): Promise<StoredAttestationReceipt> { return this.unsupported("attestEvidence"); }
}

/** Records every policy decision so ordering and governed type are assertable. */
class RecordingAuthorizer implements CommandAuthorizer {
  readonly requests: Array<{ commandType: GovernedCommandType; organisationId: CanonicalId; actor: MyceliumActor }> = [];
  constructor(private readonly outcome: "ALLOW" | "DENY" = "ALLOW") {}

  async authorize(request: {
    commandType: GovernedCommandType;
    organisationId: CanonicalId;
    actor: MyceliumActor;
    payload: unknown;
  }): Promise<{ outcome: "ALLOW" } | { outcome: "DENY"; reason: string }> {
    this.requests.push({ commandType: request.commandType, organisationId: request.organisationId, actor: request.actor });
    return this.outcome === "ALLOW"
      ? { outcome: "ALLOW" }
      : { outcome: "DENY", reason: "constitution prohibits this command" };
  }
}

const serviceWith = (store: HarnessStore, authorizer: CommandAuthorizer = new RecordingAuthorizer()) =>
  new GovernedMyceliumCommandService(authorizer, store);

const leaseToken = id("00000000-0000-4000-8000-00000000000a");

/** A unit already LEASED by `holder`, with a lease that expires `secondsLeft` in. */
const seedLeasedUnit = (store: HarnessStore, holder: CanonicalId, secondsLeft = 600): void => {
  store.unit = {
    status: "LEASED",
    leasedBy: holder,
    leaseExpiresAt: new Date(store.now.getTime() + seconds(secondsLeft)),
    leaseToken,
    // Dispatch always precedes a claim, so the holder is the assigned worker.
    assignedWorkerId: holder,
    version: 2,
  };
};

/** A RUNNING unit, leased to `holder`, with a RUNNING run owned by `workerId`. */
const seedRunningUnit = (store: HarnessStore, holder: CanonicalId, workerId: CanonicalId = holder, secondsLeft = 600): void => {
  store.unit = {
    status: "RUNNING",
    leasedBy: holder,
    leaseExpiresAt: new Date(store.now.getTime() + seconds(secondsLeft)),
    leaseToken,
    assignedWorkerId: workerId,
    version: 3,
  };
  store.addRun({ id: runId, workerId, status: "RUNNING" });
};

describe("harness commands — authorization precedes every store write (PRD §2.3)", () => {
  const governed: ReadonlyArray<{
    wire: string;
    commandType: GovernedCommandType;
    method: "claimWorkUnit" | "failWorkUnitRun" | "openEscalation" | "answerEscalation" | "attachEvidence" | "reserveBudget";
    invoke: (service: GovernedMyceliumCommandService) => Promise<CommandReceipt>;
  }> = [
    {
      wire: "work-unit/claim",
      commandType: "mycelium.work-unit.claim",
      method: "claimWorkUnit",
      invoke: (service) => service.claimWorkUnit({ organisationId: org, workUnitId: unitId, requestedBy: agentA }),
    },
    {
      wire: "run/fail",
      commandType: "mycelium.run.fail",
      method: "failWorkUnitRun",
      invoke: (service) =>
        service.failWorkUnitRun({
          organisationId: org,
          workUnitId: unitId,
          runId,
          outcome: "FAILED",
          reasonCode: "provider_error",
          reason: "provider returned 503",
          requestedBy: agentA,
          leaseToken,
        }),
    },
    {
      wire: "escalation/open",
      commandType: "mycelium.escalation.open",
      method: "openEscalation",
      invoke: (service) =>
        service.openEscalation({
          organisationId: org,
          workUnitId: unitId,
          runId,
          question: "Which of the two licences applies?",
          requestedBy: agentA,
          leaseToken,
        }),
    },
    {
      wire: "escalation/answer",
      commandType: "mycelium.escalation.answer",
      method: "answerEscalation",
      invoke: (service) =>
        service.answerEscalation({ organisationId: org, escalationId: id("00000000-0000-4000-9000-0000000000e1"), answer: "The first", requestedBy: human }),
    },
    {
      wire: "evidence/attach",
      commandType: "mycelium.evidence.attach",
      method: "attachEvidence",
      invoke: (service) =>
        service.attachEvidence({
          organisationId: org,
          workUnitId: unitId,
          runId,
          kind: "MANIFEST",
          uri: "https://evidence.invalid/manifest.json",
          contentHash: "a".repeat(64),
          requestedBy: agentA,
        }),
    },
    {
      wire: "budget/reserve",
      commandType: "mycelium.budget.reserve",
      method: "reserveBudget",
      invoke: (service) => service.reserveBudget({ organisationId: org, workUnitId: unitId, windowSeconds: 18_000, units: 10, requestedBy: agentA }),
    },
  ];

  for (const entry of governed) {
    it(`refuses ${entry.wire} on a denied decision and never touches the store`, async () => {
      const store = new HarnessStore();
      seedRunningUnit(store, agentAId);
      const authorizer = new RecordingAuthorizer("DENY");
      const service = serviceWith(store, authorizer);
      const spy = vi.spyOn(store, entry.method);

      await expect(entry.invoke(service)).rejects.toBeInstanceOf(CommandDeniedError);

      expect(authorizer.requests.map((request) => request.commandType)).toEqual([entry.commandType]);
      expect(spy).not.toHaveBeenCalled();
      expect(store.calls).toEqual([]);
    });
  }

  it("takes the policy decision for the documented actor and organisation", async () => {
    const store = new HarnessStore();
    const authorizer = new RecordingAuthorizer("ALLOW");
    const service = serviceWith(store, authorizer);

    await service.claimWorkUnit({ organisationId: org, workUnitId: unitId, requestedBy: agentA });

    expect(authorizer.requests).toHaveLength(1);
    expect(authorizer.requests[0]).toEqual({ commandType: "mycelium.work-unit.claim", organisationId: org, actor: agentA });
    expect(store.calls).toEqual(["claimWorkUnit"]);
  });

  it("validates shape before it asks for a policy decision", async () => {
    const store = new HarnessStore();
    seedRunningUnit(store, agentAId);
    const authorizer = new RecordingAuthorizer("ALLOW");
    const service = serviceWith(store, authorizer);

    await expect(
      service.attachEvidence({
        organisationId: org,
        workUnitId: unitId,
        runId,
        kind: "MANIFEST",
        uri: "https://evidence.invalid/manifest.json",
        contentHash: "not-a-hash",
        requestedBy: agentA,
      }),
    ).rejects.toBeInstanceOf(CommandPreconditionError);

    expect(authorizer.requests).toEqual([]);
    expect(store.calls).toEqual([]);
  });
});

describe("C1 — work-unit/claim is exclusive", () => {
  const claim = (service: GovernedMyceliumCommandService, actor: MyceliumActor, command: Partial<ClaimWorkUnitCommand> = {}) =>
    service.claimWorkUnit({ organisationId: org, workUnitId: unitId, requestedBy: actor, ...command });

  it("leases a QUEUED unit to the first claimant and returns the lease", async () => {
    const store = new HarnessStore();
    const service = serviceWith(store);

    const receipt = detail(await claim(service, agentA));

    expect(store.calls).toEqual(["claimWorkUnit"]);
    expect(store.unit.status).toBe("LEASED");
    expect(store.unit.leasedBy).toBe(agentAId);
    expect(receipt.workUnitStatus).toBe("LEASED");
    expect(receipt.idempotentReplay).toBe(false);
    expect(receipt.leaseToken).toEqual(store.unit.leaseToken);
    // Default lease is 900s (PRD §3.1) and is resolved by the service before the store.
    expect(store.leaseSecondsSeen).toBe(900);
    expect(receipt.leaseExpiresAt).toBe(new Date(T0.getTime() + seconds(900)).toISOString());
    expect(typeof receipt.leaseExpiresAt).toBe("string");
    expect(receipt.canonicalVersion).toBe(2);
    expect(new Date(receipt.acceptedAt).toISOString()).toBe(receipt.acceptedAt);
  });

  it("refuses a second actor while the lease is live, naming the holder and expiry", async () => {
    const store = new HarnessStore();
    seedLeasedUnit(store, agentAId, 600);
    const expiry = (store.unit.leaseExpiresAt as Date).toISOString();
    const token = store.unit.leaseToken;
    const service = serviceWith(store);

    const failure = await claim(service, agentB).catch((error: unknown) => error);

    expect(failure).toBeInstanceOf(CommandPreconditionError);
    expect((failure as Error).message).toContain("lease_held");
    expect((failure as Error).message).toContain(agentAId);
    expect((failure as Error).message).toContain(expiry);
    // Not a silent steal: the first holder keeps the lease and the token.
    expect(store.unit.leasedBy).toBe(agentAId);
    expect(store.unit.leaseToken).toBe(token);
    expect(store.runReceipts).toEqual([]);
  });

  it("refuses a claim by a non-assignee before the assigned worker was ever leased (theft, not takeover)", async () => {
    const store = new HarnessStore();
    // QUEUED, assigned to agentA, never leased: there is no expiry to take over.
    const service = serviceWith(store);

    const failure = await claim(service, agentB).catch((error: unknown) => error);

    expect(failure).toBeInstanceOf(CommandPreconditionError);
    expect((failure as Error).message).toContain("lease_assigned");
    expect((failure as Error).message).toContain(agentAId);
    // Nothing moved: no lease, no token, no LEASE_EXPIRED receipt.
    expect(store.unit.status).toBe("QUEUED");
    expect(store.unit.leasedBy).toBeUndefined();
    expect(store.unit.leaseToken).toBeUndefined();
    expect(store.runReceipts).toEqual([]);
  });

  it("treats the holder's re-claim as an idempotent extension", async () => {
    const store = new HarnessStore();
    seedLeasedUnit(store, agentAId, 60);
    const firstExpiry = store.unit.leaseExpiresAt as Date;
    const service = serviceWith(store);

    const receipt = detail(await claim(service, agentA, { leaseSeconds: 1800 }));

    expect(receipt.idempotentReplay).toBe(true);
    expect(store.leaseSecondsSeen).toBe(1800);
    expect(new Date(receipt.leaseExpiresAt as string).getTime()).toBeGreaterThan(firstExpiry.getTime());
    expect(new Date(receipt.leaseExpiresAt as string).toISOString()).toBe(new Date(T0.getTime() + seconds(1800)).toISOString());
    expect(store.unit.leasedBy).toBe(agentAId);
    expect(store.runReceipts).toEqual([]);
  });

  it("allows a takeover once the lease has expired and records the loss", async () => {
    const store = new HarnessStore();
    seedLeasedUnit(store, agentAId, 60);
    const expiredAt = (store.unit.leaseExpiresAt as Date).toISOString();
    store.now = new Date(T0.getTime() + seconds(61));
    const service = serviceWith(store);

    const receipt = detail(await claim(service, agentB));

    expect(receipt.idempotentReplay).toBe(false);
    expect(receipt.workUnitStatus).toBe("LEASED");
    expect(store.unit.leasedBy).toBe(agentBId);
    expect(store.unit.leaseToken).not.toBe(leaseToken);
    // The expired holder is recorded so the takeover is auditable (PRD §3.1).
    expect(store.runReceipts).toEqual([
      {
        runId: unitId,
        kind: "LEASE_EXPIRED",
        status: "EXPIRED",
        payload: { workUnitId: unitId, previousHolderId: agentAId, leaseExpiredAt: expiredAt, attributedTo: "work_unit" },
      },
    ]);
  });

  it("attributes an expired lease to the unit's most recent run when one exists", async () => {
    const store = new HarnessStore();
    seedLeasedUnit(store, agentAId, 60);
    store.addRun({ id: otherRunId, workerId: agentAId, status: "FAILED" });
    store.now = new Date(T0.getTime() + seconds(61));
    const service = serviceWith(store);

    await claim(service, agentB);

    expect(store.runReceipts).toHaveLength(1);
    expect(store.runReceipts[0]?.runId).toBe(otherRunId);
    expect(store.runReceipts[0]?.payload.attributedTo).toBe("run");
  });

  it("refuses a unit that is past the leaseable part of its life", async () => {
    const store = new HarnessStore();
    store.unit = { status: "AWAITING_REVIEW", version: 4 };
    const service = serviceWith(store);

    await expect(claim(service, agentA)).rejects.toThrow(/only QUEUED work may be claimed/);
  });

  it("bounds leaseSeconds before any policy decision", async () => {
    const store = new HarnessStore();
    const authorizer = new RecordingAuthorizer("ALLOW");
    const service = serviceWith(store, authorizer);

    await expect(claim(service, agentA, { leaseSeconds: 59 })).rejects.toThrow(/between 60 and 3600/);
    await expect(claim(service, agentA, { leaseSeconds: 3601 })).rejects.toThrow(/between 60 and 3600/);
    await expect(claim(service, agentA, { leaseSeconds: 90.5 })).rejects.toThrow(/whole number/);
    expect(authorizer.requests).toEqual([]);
    expect(store.calls).toEqual([]);
  });
});

describe("C2 — run/fail makes a stop recordable", () => {
  const fail = (service: GovernedMyceliumCommandService, command: Partial<FailWorkUnitRunCommand> = {}) =>
    service.failWorkUnitRun({
      organisationId: org,
      workUnitId: unitId,
      runId,
      outcome: "FAILED",
      reasonCode: "provider_error",
      reason: "provider returned 503",
      requestedBy: agentA,
      // The lease holder's token: `run/fail` from an AGENT is fenced on it.
      leaseToken,
      ...command,
    });

  /**
   * The five outcomes, the run status each stores, and the unit state left
   * behind (PRD §3.2). `runStatusForFailureOutcome` is an exhaustive map from
   * outcome to the run's own status (000024 widened the column), so a TIMEOUT
   * is a TIMEOUT and not a FAILED — pinned here, since the store's whole point
   * is that the outcome that stopped the run survives on the run row.
   */
  const outcomes: ReadonlyArray<{ outcome: RunFailureOutcome; runStatus: RunStatus; unitStatus: "BLOCKED" | "CANCELLED"; receipts: number }> = [
    { outcome: "FAILED", runStatus: "FAILED", unitStatus: "BLOCKED", receipts: 0 },
    { outcome: "TIMEOUT", runStatus: "TIMEOUT", unitStatus: "BLOCKED", receipts: 1 },
    { outcome: "BLOCKED", runStatus: "BLOCKED", unitStatus: "BLOCKED", receipts: 0 },
    { outcome: "REFUSED", runStatus: "REFUSED", unitStatus: "BLOCKED", receipts: 0 },
    { outcome: "CANCELLED", runStatus: "CANCELLED", unitStatus: "CANCELLED", receipts: 0 },
  ];

  for (const expected of outcomes) {
    it(`records ${expected.outcome} and leaves the unit ${expected.unitStatus}`, async () => {
      const store = new HarnessStore();
      seedRunningUnit(store, agentAId);
      const service = serviceWith(store);

      const receipt = detail(await fail(service, { outcome: expected.outcome }));

      expect(store.calls).toEqual(["failWorkUnitRun"]);
      expect(store.seenFailureOutcomes).toEqual([expected.outcome]);
      expect(store.run(runId)?.status).toBe(expected.runStatus);
      expect(receipt.runId).toBe(runId);
      expect(receipt.runStatus).toBe(expected.runStatus);
      expect(store.unit.status).toBe(expected.unitStatus);
      expect(receipt.workUnitStatus).toBe(expected.unitStatus);
      expect(receipt.receiptsWritten).toBe(expected.receipts);
      // GAP-ESCALATIONS: the closure count is on the receipt even when nothing
      // was closed, so a caller can read 0 rather than nothing at all.
      expect(receipt.escalationsClosed).toBe(0);
      expect(store.runReceipts).toHaveLength(expected.receipts);
      // The stop ends the lease: no token outlives the run it authorised.
      expect(store.unit.leaseToken).toBeUndefined();
      expect(store.unit.leasedBy).toBeUndefined();
    });
  }

  it("writes a TIMEOUT receipt when the caller supplied none", async () => {
    const store = new HarnessStore();
    seedRunningUnit(store, agentAId);
    const service = serviceWith(store);

    await fail(service, { outcome: "TIMEOUT", reasonCode: "unit_timeout", reason: "unit exceeded its budget" });

    expect(store.runReceipts).toEqual([
      { runId, kind: "TIMEOUT", status: "TIMEOUT", payload: { outcome: "TIMEOUT", reasonCode: "unit_timeout" } },
    ]);
  });

  it("passes caller receipts through untouched", async () => {
    const store = new HarnessStore();
    seedRunningUnit(store, agentAId);
    const service = serviceWith(store);
    const receipts: RunReceiptInput[] = [
      { kind: "LICENCE", status: "SATISFIED", payload: { licenceId: "lic-1", scope: "read" } },
      { kind: "BUDGET", status: "EXCEEDED", payload: { spent: 120, limit: 100 } },
    ];

    const receipt = detail(await fail(service, { reasonCode: "budget_exceeded", receipts }));

    expect(receipt.receiptsWritten).toBe(2);
    expect(store.runReceipts).toEqual([
      { runId, kind: "LICENCE", status: "SATISFIED", payload: { licenceId: "lic-1", scope: "read" } },
      { runId, kind: "BUDGET", status: "EXCEEDED", payload: { spent: 120, limit: 100 } },
    ]);
  });

  it("refuses a run that is not RUNNING and writes nothing", async () => {
    const store = new HarnessStore();
    seedRunningUnit(store, agentAId);
    store.addRun({ id: runId, workerId: agentAId, status: "SUCCEEDED" });
    const service = serviceWith(store);

    await expect(fail(service, { receipts: [{ kind: "BUDGET", status: "EXCEEDED" }] })).rejects.toThrow(
      "run is SUCCEEDED; only a RUNNING run may record a failure",
    );
    expect(store.runReceipts).toEqual([]);
    expect(store.unit.status).toBe("RUNNING");
  });

  it("refuses an AGENT that presents no leaseToken (`lease_token_required`) and writes nothing", async () => {
    const store = new HarnessStore();
    seedRunningUnit(store, agentAId);
    const service = serviceWith(store);

    const failure = await service.failWorkUnitRun({
      organisationId: org,
      workUnitId: unitId,
      runId,
      outcome: "FAILED",
      reasonCode: "provider_error",
      reason: "provider returned 503",
      requestedBy: agentA,
    }).catch((error: unknown) => error);

    expect(failure).toBeInstanceOf(CommandPreconditionError);
    expect((failure as Error).message).toContain("lease_token_required");
    expect((failure as Error).message).toContain("run/fail");
    expect(store.run(runId)?.status).toBe("RUNNING");
    expect(store.unit.status).toBe("RUNNING");
    expect(store.runReceipts).toEqual([]);
  });

  it("refuses a stale leaseToken (`lease_token_mismatch`), so a revoked holder cannot stop the new holder's work", async () => {
    const store = new HarnessStore();
    seedRunningUnit(store, agentAId);
    const service = serviceWith(store);

    await expect(fail(service, { leaseToken: id("00000000-0000-4000-8000-00000000000b") })).rejects.toThrow(/lease_token_mismatch/);

    expect(store.run(runId)?.status).toBe("RUNNING");
    expect(store.unit.status).toBe("RUNNING");
    expect(store.unit.leaseToken).toBe(leaseToken);
    expect(store.runReceipts).toEqual([]);
  });

  it("stops the run for the lease holder that presents the live token", async () => {
    const store = new HarnessStore();
    seedRunningUnit(store, agentAId);
    const service = serviceWith(store);

    const receipt = detail(await fail(service));

    expect(receipt.runStatus).toBe("FAILED");
    expect(store.run(runId)?.status).toBe("FAILED");
    expect(store.unit.status).toBe("BLOCKED");
  });

  it("refuses the assigned worker when another actor holds the lease: a stop needs the lease, not an id", async () => {
    const store = new HarnessStore();
    // agentB holds the lease; agentA is the dispatched worker and the executor.
    seedRunningUnit(store, agentBId, agentAId);
    const service = serviceWith(store);

    await expect(fail(service)).rejects.toThrow(/lease_required/);

    expect(store.run(runId)?.status).toBe("RUNNING");
    expect(store.unit.status).toBe("RUNNING");
    expect(store.runReceipts).toEqual([]);
  });

  it("lets a HUMAN operator stop a run with no lease and no token", async () => {
    const store = new HarnessStore();
    seedRunningUnit(store, agentAId);
    const service = serviceWith(store);

    const receipt = detail(await service.failWorkUnitRun({
      organisationId: org,
      workUnitId: unitId,
      runId,
      outcome: "CANCELLED",
      reasonCode: "cancelled_by_operator",
      reason: "operator stopped a stuck run",
      requestedBy: human,
    }));

    expect(receipt.runStatus).toBe("CANCELLED");
    expect(receipt.workUnitStatus).toBe("CANCELLED");
    expect(store.unit.status).toBe("CANCELLED");
    expect(store.run(runId)?.status).toBe("CANCELLED");
  });

  it("closes the unit's pending escalation when a FAILED run is recorded while it is ESCALATED", async () => {
    const store = new HarnessStore();
    seedRunningUnit(store, agentAId);
    const service = serviceWith(store);
    const opened = detail(await service.openEscalation({
      organisationId: org,
      workUnitId: unitId,
      runId,
      question: "Which licence applies?",
      requestedBy: agentA,
      leaseToken,
    }));

    const receipt = detail(await fail(service, { reasonCode: "escalation_unanswered", reason: "the asking run stopped" }));

    expect(receipt.workUnitStatus).toBe("BLOCKED");
    // GAP-ESCALATIONS: the operator sees that this stop closed the escalation,
    // not just that the unit moved to BLOCKED.
    expect(receipt.escalationsClosed).toBe(1);
    // A stopped run can never answer its own escalation, so leaving it PENDING
    // would make it unanswerable for ever and inflate `pendingEscalations`.
    const escalation = store.escalations.get(opened.escalationId as CanonicalId);
    expect(escalation?.status).toBe("CLOSED");
    expect(escalation?.answer).toBe("CLOSED: run stopped (FAILED/escalation_unanswered): the asking run stopped");
    expect(escalation?.answeredBy).toEqual(agentA);
  });

  it("rejects an unknown outcome, reason code, empty reason or foreign receipt kind before the store", async () => {
    const store = new HarnessStore();
    seedRunningUnit(store, agentAId);
    const authorizer = new RecordingAuthorizer("ALLOW");
    const service = serviceWith(store, authorizer);

    await expect(fail(service, { outcome: "SUCCEEDED" as RunFailureOutcome })).rejects.toThrow(/outcome must be one of/);
    await expect(fail(service, { reasonCode: "because_i_said_so" })).rejects.toThrow(/reasonCode must be one of/);
    await expect(fail(service, { reason: "   " })).rejects.toThrow(/run failure reason is required/);
    await expect(fail(service, { receipts: [{ kind: "LEASE_EXPIRED" as RunReceiptInput["kind"], status: "EXPIRED" }] })).rejects.toThrow(
      /receipt kind must be one of/,
    );
    await expect(fail(service, { receipts: [{ kind: "BUDGET", status: " " }] })).rejects.toThrow(/receipt status is required/);

    expect(authorizer.requests).toEqual([]);
    expect(store.calls).toEqual([]);
  });
});

describe("C3 — escalation is a two-party act", () => {
  const answer = (service: GovernedMyceliumCommandService, actor: MyceliumActor, escalationId: CanonicalId) =>
    service.answerEscalation({ organisationId: org, escalationId, answer: "  the second licence applies  ", requestedBy: actor });

  const escalate = async (store: HarnessStore) => {
    const service = serviceWith(store);
    const receipt = detail(
      await service.openEscalation({
        organisationId: org,
        workUnitId: unitId,
        runId,
        question: "  Which of the two licences applies?  ",
        requestedBy: agentA,
        leaseToken,
      }),
    );
    return { service, escalationId: receipt.escalationId as CanonicalId, receipt };
  };

  it("halts the unit at ESCALATED for the lease holder", async () => {
    const store = new HarnessStore();
    seedRunningUnit(store, agentAId);

    const { escalationId, receipt } = await escalate(store);

    expect(store.calls).toEqual(["openEscalation"]);
    expect(store.unit.status).toBe("ESCALATED");
    expect(receipt.workUnitStatus).toBe("ESCALATED");
    expect(receipt.runId).toBe(runId);
    // The escalation is named on the receipt: this is the id the answering call
    // must present, so it is never something the caller has to go and look up.
    expect(receipt.escalationId).toBe(escalationId);
    // Opening does not move the lease, so it reports no expiry.
    expect(receipt.leaseExpiresAt).toBeUndefined();
    // The store is handed the trimmed question, not the raw one.
    expect(store.seenQuestions).toEqual(["Which of the two licences applies?"]);
    expect(store.escalations.get(escalationId)?.question).toBe("Which of the two licences applies?");
    expect(store.escalations.get(escalationId)?.status).toBe("PENDING");
    expect(store.escalations.get(escalationId)?.askedBy).toEqual(agentA);
  });

  it("refuses to open an escalation without the live lease", async () => {
    const store = new HarnessStore();
    seedRunningUnit(store, agentAId);

    await expect(
      serviceWith(store).openEscalation({
        organisationId: org,
        workUnitId: unitId,
        runId,
        question: "Which licence applies?",
        requestedBy: agentB,
      }),
    ).rejects.toThrow(/lease_required/);

    expect(store.unit.status).toBe("RUNNING");
    expect(store.escalations.size).toBe(0);
  });

  it("refuses a question over 4000 characters before the store", async () => {
    const store = new HarnessStore();
    seedRunningUnit(store, agentAId);
    const authorizer = new RecordingAuthorizer("ALLOW");

    await expect(
      serviceWith(store, authorizer).openEscalation({
        organisationId: org,
        workUnitId: unitId,
        runId,
        question: "q".repeat(4001),
        requestedBy: agentA,
      }),
    ).rejects.toThrow(/at most 4000 characters/);

    expect(authorizer.requests).toEqual([]);
    expect(store.calls).toEqual([]);
  });

  it("denies an agent answering its own escalation", async () => {
    const store = new HarnessStore();
    seedRunningUnit(store, agentAId);
    const { service, escalationId } = await escalate(store);

    const failure = await answer(service, agentA, escalationId).catch((error: unknown) => error);

    expect(failure).toBeInstanceOf(CommandDeniedError);
    expect((failure as CommandDeniedError).reason).toBe("self_answer_forbidden");
    expect((failure as Error).message).toContain("self_answer_forbidden");
    // The refusal rolled back: nothing was answered and the unit did not move.
    expect(store.escalations.get(escalationId)?.status).toBe("PENDING");
    expect(store.escalations.get(escalationId)?.answer).toBeUndefined();
    expect(store.unit.status).toBe("ESCALATED");
  });

  it("revives a LIVE lease for the run's worker when a different actor answers, and refuses a rival claim", async () => {
    const store = new HarnessStore();
    seedRunningUnit(store, agentAId);
    const { service, escalationId, receipt: opened } = await escalate(store);
    const leasedTo = store.unit.leasedBy;
    const token = store.unit.leaseToken;

    // The asking worker's lease is allowed to lapse while it waits.
    store.now = new Date(store.now.getTime() + seconds(1200));

    const receipt = detail(await answer(service, human, escalationId));

    expect(store.escalations.get(escalationId)?.status).toBe("ANSWERED");
    expect(store.seenAnswers).toEqual(["the second licence applies"]);
    expect(store.escalations.get(escalationId)?.answer).toBe("the second licence applies");
    expect(store.escalations.get(escalationId)?.answeredBy).toEqual(human);
    expect(store.unit.status).toBe("LEASED");
    expect(receipt.workUnitStatus).toBe("LEASED");
    expect(receipt.escalationId).toBe(opened.escalationId);
    expect(receipt.runId).toBe(runId);
    // GAP-LEASE-EXPIRY: the caller is told when the revived lease lapses, as an
    // ISO string like every other expiry on this surface — otherwise its only
    // source is the audit event, which the HTTP caller never sees.
    expect(typeof receipt.leaseExpiresAt).toBe("string");
    expect(receipt.leaseExpiresAt).toBe(new Date(store.now.getTime() + seconds(ESCALATION_RESUME_LEASE_SECONDS)).toISOString());
    // §4: the lease is REVIVED, not re-acquired — same holder, same token, new
    // expiry — so the worker whose run is still open can resume without
    // re-claiming and no rival can take the unit out from under it.
    expect(store.unit.leasedBy).toBe(leasedTo);
    expect(store.unit.leaseToken).toBe(token);
    expect((store.unit.leaseExpiresAt as Date).getTime()).toBe(store.now.getTime() + seconds(ESCALATION_RESUME_LEASE_SECONDS));

    // A takeover of a revived lease is what made two open runs possible, so the
    // rival claim is refused while that lease is live.
    const rivalService = serviceWith(store);
    const rival = await rivalService.claimWorkUnit({ organisationId: org, workUnitId: unitId, requestedBy: agentB })
      .catch((error: unknown) => error);
    expect(rival).toBeInstanceOf(CommandPreconditionError);
    expect((rival as Error).message).toContain("lease_held");
    expect(store.unit.leasedBy).toBe(leasedTo);
    expect(store.unit.leaseToken).toBe(token);
  });

  it("refuses to answer an escalation twice", async () => {
    const store = new HarnessStore();
    seedRunningUnit(store, agentAId);
    const { service, escalationId } = await escalate(store);
    await answer(service, human, escalationId);

    await expect(answer(service, agentB, escalationId)).rejects.toThrow(/only a PENDING escalation may be answered/);
  });

  it("requires a non-empty answer before the store", async () => {
    const store = new HarnessStore();
    const authorizer = new RecordingAuthorizer("ALLOW");

    await expect(
      serviceWith(store, authorizer).answerEscalation({
        organisationId: org,
        escalationId: id("00000000-0000-4000-9000-0000000000e1"),
        answer: "   ",
        requestedBy: human,
      } satisfies AnswerEscalationCommand),
    ).rejects.toThrow(/escalation answer is required/);

    expect(authorizer.requests).toEqual([]);
    expect(store.calls).toEqual([]);
  });
});

describe("C4 — evidence is many per run", () => {
  const kinds: ReadonlyArray<EvidenceKind> = ["MANIFEST", "LEDGER", "RATIONALE", "ARTIFACT", "VERIFIER_REPORT", "PROVIDER_RECEIPT"];

  const attach = (service: GovernedMyceliumCommandService, command: Partial<AttachEvidenceCommand> = {}) =>
    service.attachEvidence({
      organisationId: org,
      workUnitId: unitId,
      runId,
      kind: "MANIFEST",
      uri: "https://evidence.invalid/manifest.json",
      contentHash: "a".repeat(64),
      requestedBy: agentA,
      ...command,
    });

  it("attaches six kinds to one run", async () => {
    const store = new HarnessStore();
    seedRunningUnit(store, agentAId);
    const service = serviceWith(store);

    const receipts = [];
    for (const [index, kind] of kinds.entries()) {
      receipts.push(
        detail(
          await attach(service, {
            kind,
            uri: `https://evidence.invalid/${kind.toLowerCase()}`,
            contentHash: String(index + 1).repeat(64),
          }),
        ),
      );
    }

    expect(store.calls).toHaveLength(6);
    expect(store.evidence.size).toBe(6);
    expect(new Set(receipts.map((receipt) => receipt.evidenceId)).size).toBe(6);
    expect(receipts.every((receipt) => receipt.idempotentReplay === false)).toBe(true);
    expect(receipts.map((receipt) => receipt.kind)).toEqual([...kinds]);
    expect(receipts.every((receipt) => receipt.runId === runId)).toBe(true);
    // Evidence rows are immutable and unversioned (§5).
    expect(receipts.every((receipt) => receipt.canonicalVersion === 1)).toBe(true);
  });

  it("returns the existing row for an identical (run, kind, contentHash) re-attach", async () => {
    const store = new HarnessStore();
    seedRunningUnit(store, agentAId);
    const service = serviceWith(store);

    const first = detail(await attach(service));
    const second = detail(await attach(service, { uri: "https://evidence.invalid/manifest-again.json" }));

    expect(second.idempotentReplay).toBe(true);
    expect(second.evidenceId).toBe(first.evidenceId);
    expect(second.commandId).toBe(first.commandId);
    expect(store.evidence.size).toBe(1);
  });

  it("detects the replay across letter case, because the service normalises the hash", async () => {
    const store = new HarnessStore();
    seedRunningUnit(store, agentAId);
    const service = serviceWith(store);

    const first = detail(await attach(service, { contentHash: "A".repeat(64) }));
    const second = detail(await attach(service, { contentHash: "a".repeat(64) }));

    // The store is handed a normalised hash, not whatever the caller typed.
    expect(store.seenEvidenceHashes).toEqual(["a".repeat(64), "a".repeat(64)]);
    expect(second.idempotentReplay).toBe(true);
    expect(second.evidenceId).toBe(first.evidenceId);
    expect(second.contentHash).toBe("a".repeat(64));
  });

  it("treats the same content under a different kind as a distinct artefact", async () => {
    const store = new HarnessStore();
    seedRunningUnit(store, agentAId);
    const service = serviceWith(store);

    const manifest = detail(await attach(service, { kind: "MANIFEST" }));
    const ledger = detail(await attach(service, { kind: "LEDGER" }));

    expect(ledger.evidenceId).not.toBe(manifest.evidenceId);
    expect(store.evidence.size).toBe(2);
  });

  it("attaches evidence to a run that has already stopped", async () => {
    const store = new HarnessStore();
    seedRunningUnit(store, agentAId);
    store.addRun({ id: runId, workerId: agentAId, status: "FAILED" });
    store.unit = { ...store.unit, status: "BLOCKED" };

    const receipt = detail(await attach(serviceWith(store)));

    expect(receipt.runId).toBe(runId);
    expect(store.evidence.size).toBe(1);
  });

  it("refuses a run outside this work unit", async () => {
    const store = new HarnessStore();
    seedRunningUnit(store, agentAId);
    const service = serviceWith(store);

    await expect(attach(service, { runId: otherRunId })).rejects.toThrow(/run does not belong to this work unit/);
    expect(store.evidence.size).toBe(0);
  });

  it("rejects a malformed hash, empty URI or non-integer bytes before the store", async () => {
    const store = new HarnessStore();
    seedRunningUnit(store, agentAId);
    const authorizer = new RecordingAuthorizer("ALLOW");
    const service = serviceWith(store, authorizer);

    await expect(attach(service, { contentHash: "abc" })).rejects.toThrow(/SHA-256 hex/);
    await expect(attach(service, { uri: "  " })).rejects.toThrow(/evidence URI is required/);
    await expect(attach(service, { bytes: -1 })).rejects.toThrow(/whole number of zero or more/);
    await expect(attach(service, { bytes: 1.5 })).rejects.toThrow(/whole number of zero or more/);

    expect(authorizer.requests).toEqual([]);
    expect(store.calls).toEqual([]);
  });
});

describe("C5 — budget is enforced", () => {
  const reserve = (service: GovernedMyceliumCommandService, command: Partial<ReserveBudgetCommand> = {}) =>
    service.reserveBudget({ organisationId: org, workUnitId: unitId, windowSeconds: 18_000, units: 30, requestedBy: agentA, ...command });

  it("reserves under the limit and reports what remains", async () => {
    const store = new HarnessStore();
    seedRunningUnit(store, agentAId);
    store.budgetLimit = 100;
    store.usedUnits = 20;

    const receipt = detail(await reserve(serviceWith(store)));

    expect(store.calls).toEqual(["reserveBudget"]);
    expect(receipt.units).toBe(30);
    expect(receipt.limitUnits).toBe(100);
    expect(receipt.committedUnits).toBe(50);
    expect(receipt.remainingUnits).toBe(50);
    expect(receipt.reservationId).toBeDefined();
    expect(store.reservations).toHaveLength(1);
    expect(store.reservations[0]?.status).toBe("ACTIVE");
    expect((store.reservations[0]?.expiresAt.getTime() as number) - store.now.getTime()).toBe(seconds(18_000));
  });

  it("refuses a reservation over the limit, naming reserved, used and limit", async () => {
    const store = new HarnessStore();
    seedRunningUnit(store, agentAId);
    store.budgetLimit = 100;
    store.usedUnits = 30;
    const service = serviceWith(store);
    await reserve(service, { units: 60 });

    const failure = await reserve(service, { units: 50 }).catch((error: unknown) => error);

    expect(failure).toBeInstanceOf(CommandPreconditionError);
    expect((failure as Error).message).toContain("budget_exceeded");
    expect((failure as Error).message).toContain("reserved 60");
    expect((failure as Error).message).toContain("used 30");
    expect((failure as Error).message).toContain("limit 100");
    // The refused request wrote no reservation.
    expect(store.reservations).toHaveLength(1);
  });

  it("fails closed when the organisation has no ACTIVE budget", async () => {
    const store = new HarnessStore();
    seedRunningUnit(store, agentAId);
    store.budgetLimit = undefined;

    await expect(reserve(serviceWith(store))).rejects.toThrow(/budget_unavailable/);
    expect(store.reservations).toEqual([]);
  });

  it("lets expired reservations release their headroom", async () => {
    const store = new HarnessStore();
    seedRunningUnit(store, agentAId);
    store.budgetLimit = 100;
    const service = serviceWith(store);
    await reserve(service, { units: 90, windowSeconds: 60 });
    store.now = new Date(T0.getTime() + seconds(61));

    const receipt = detail(await reserve(service, { units: 90, windowSeconds: 60 }));

    expect(receipt.remainingUnits).toBe(10);
    expect(store.reservations.map((reservation) => reservation.status)).toEqual(["EXPIRED", "ACTIVE"]);
  });

  it("rejects a negative or fractional reservation before the store", async () => {
    const store = new HarnessStore();
    seedRunningUnit(store, agentAId);
    const authorizer = new RecordingAuthorizer("ALLOW");
    const service = serviceWith(store, authorizer);

    await expect(reserve(service, { units: -1 })).rejects.toThrow(/whole number of zero or more/);
    await expect(reserve(service, { units: 1.5 })).rejects.toThrow(/whole number of zero or more/);
    await expect(reserve(service, { windowSeconds: 0 })).rejects.toThrow(/greater than zero/);

    expect(authorizer.requests).toEqual([]);
    expect(store.calls).toEqual([]);
  });
});

describe("R3 — one unit, one open run; BLOCKED is recoverable", () => {
  const start = (service: GovernedMyceliumCommandService, actor: MyceliumActor = agentA, token: CanonicalId | null = leaseToken) =>
    service.startWorkUnitRun({
      organisationId: org,
      workUnitId: unitId,
      requestedBy: actor,
      ...(token === null ? {} : { leaseToken: token }),
    });

  it("resumes the SAME runId for the original worker after an escalation is answered", async () => {
    const store = new HarnessStore();
    seedRunningUnit(store, agentAId);
    const service = serviceWith(store);
    const opened = detail(
      await service.openEscalation({
        organisationId: org,
        workUnitId: unitId,
        runId,
        question: "Which of the two licences applies?",
        requestedBy: agentA,
        leaseToken,
      }),
    );
    await service.answerEscalation({
      organisationId: org,
      escalationId: opened.escalationId as CanonicalId,
      answer: "the second licence applies",
      requestedBy: human,
    });

    const resumed = detail(await start(service));

    // The escalation paused the unit, not the run: the harness resumes the same
    // run instead of opening a second one over a still-running first.
    expect(resumed.commandId).toBe(runId);
    // GAP-RUNID: a resume names the run it re-entered, not a fresh one.
    expect(resumed.runId).toBe(runId);
    expect(store.runCount).toBe(1);
    expect(store.run(runId)?.status).toBe("RUNNING");
    expect(store.unit.status).toBe("RUNNING");
    expect(store.calls).toContain("startWorkUnitRun");
  });

  it("names the started run on the receipt instead of leaving the caller to infer it", async () => {
    const store = new HarnessStore();
    const service = serviceWith(store);

    const receipt = detail(await start(service));

    // The store's run/start receipt has exactly one id and it is the run's;
    // `runId` is attached from it, so the field is never absent. Its equality to
    // `commandId` is the documented identity, not the way a client finds the run.
    expect(receipt.runId).toBeDefined();
    expect(receipt.runId).toBe(receipt.commandId);
    expect(store.runCount).toBe(1);
    // The named id is the row run/start created and left open.
    expect(store.run(receipt.runId as CanonicalId)).toMatchObject({ workUnitId: unitId, workerId: agentAId, status: "RUNNING" });
  });

  it("refuses a resume without the live lease token, and refuses a rival's resume", async () => {
    const store = new HarnessStore();
    seedRunningUnit(store, agentAId);
    const service = serviceWith(store);
    const opened = detail(
      await service.openEscalation({
        organisationId: org,
        workUnitId: unitId,
        runId,
        question: "Which of the two licences applies?",
        requestedBy: agentA,
        leaseToken,
      }),
    );
    await service.answerEscalation({
      organisationId: org,
      escalationId: opened.escalationId as CanonicalId,
      answer: "the second licence applies",
      requestedBy: human,
    });

    await expect(start(service, agentA, null)).rejects.toThrow(/lease_token_required/);
    await expect(start(service, agentB)).rejects.toThrow(/lease_required/);

    expect(store.runCount).toBe(1);
    expect(store.unit.status).toBe("LEASED");
  });

  it("returns a BLOCKED unit to QUEUED on dispatch, so it can be claimed and started again", async () => {
    const store = new HarnessStore();
    seedRunningUnit(store, agentAId);
    const service = serviceWith(store);
    await service.failWorkUnitRun({
      organisationId: org,
      workUnitId: unitId,
      runId,
      outcome: "FAILED",
      reasonCode: "provider_error",
      reason: "provider returned 503",
      requestedBy: agentA,
      leaseToken,
    });
    expect(store.unit.status).toBe("BLOCKED");

    await service.dispatchWorkUnit({ organisationId: org, workUnitId: unitId, workerId: agentBId, requestedBy: human });

    expect(store.unit.status).toBe("QUEUED");
    expect(store.unit.assignedWorkerId).toBe(agentBId);
    // The stopped run's token is gone: the next claim issues a new one.
    expect(store.unit.leaseToken).toBeUndefined();
    const claimed = detail(await service.claimWorkUnit({ organisationId: org, workUnitId: unitId, requestedBy: agentB }));
    expect(claimed.workUnitStatus).toBe("LEASED");
    expect(claimed.leaseToken).toBeDefined();
    expect(store.unit.leasedBy).toBe(agentBId);
  });
});
