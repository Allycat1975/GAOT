/**
 * The only integration boundary between GAOT (the Paperclip-derived shell)
 * and Mycelium (Genesis' canonical control plane).
 *
 * Read ports may serve projected state. Command ports are always live,
 * canonical operations. Neither exposes storage repositories or credentials.
 */
export * from "./gaot.js";
export * from "./ports.js";
export * from "./redaction.js";

import type { GaotEscalationFilter, GaotEscalationView } from "./gaot.js";

export type CanonicalId = string & { readonly __brand: "CanonicalId" };
export type IsoDateTime = string;

/** Every canonical command has an attributable caller; raw identifiers are insufficient. */
export interface MyceliumActor {
  type: "HUMAN" | "AGENT" | "SYSTEM";
  id: CanonicalId;
}

/**
 * The canonical status of one `mycelium.work_units` row, and the exact command
 * that moves it out of each state. The machine is total: every state a command
 * can reach has at least one command that leaves it, or is terminal by design
 * (`ACCEPTED`, `CANCELLED`).
 *
 * ```
 * DRAFT            → dispatch            → QUEUED
 * QUEUED           → claim               → LEASED   (assigned worker only)
 *                  → run/start           → RUNNING  (assigned worker only)
 *                  → dispatch            → QUEUED   (re-assignment by an operator)
 * LEASED           → claim               → LEASED   (extension, or takeover of an expired lease)
 *                  → run/start           → RUNNING  (assignee, or the live lease holder + token)
 * RUNNING          → run/complete        → AWAITING_REVIEW
 *                  → run/fail            → BLOCKED | CANCELLED
 *                  → escalation/open     → ESCALATED
 * ESCALATED        → escalation/answer   → LEASED   (lease revived for the run's worker)
 *                  → run/fail            → BLOCKED | CANCELLED  (open escalation is closed)
 * AWAITING_REVIEW  → critic review       → AWAITING_REVIEW | REVISION_REQUIRED | ESCALATED
 *                  → guardian verdict    → ACCEPTED | REVISION_REQUIRED | BLOCKED | ESCALATED
 * REVISION_REQUIRED→ dispatch            → QUEUED
 * BLOCKED          → dispatch            → QUEUED   (recovery after a recorded stop)
 * ACCEPTED         → terminal
 * CANCELLED        → terminal
 * ```
 *
 * The two invariants behind it: a RUNNING unit has exactly one open
 * (`RUNNING`) run, and only the worker that executes that run holds its lease.
 */
export type WorkUnitStatus =
  | "DRAFT"
  | "QUEUED"
  | "LEASED"
  | "RUNNING"
  | "AWAITING_REVIEW"
  | "REVISION_REQUIRED"
  | "ACCEPTED"
  | "BLOCKED"
  | "ESCALATED"
  | "CANCELLED";

/**
 * The canonical status of one `mycelium.runs` row.
 *
 * Migration 000024 widened the column so a run records the outcome that
 * actually stopped it: `TIMEOUT`, `BLOCKED` and `REFUSED` are terminal states
 * in their own right, not aliases of `FAILED`. `SUCCEEDED` is reachable only
 * through `run/complete`; the other six terminal values only through `run/fail`.
 */
export type RunStatus =
  | "QUEUED"
  | "RUNNING"
  | "SUCCEEDED"
  | "FAILED"
  | "TIMEOUT"
  | "BLOCKED"
  | "REFUSED"
  | "CANCELLED";

/** A narrow GAOT read representation; it is never a writable donor record. */
export interface MyceliumWorkUnit {
  id: CanonicalId;
  organisationId: CanonicalId;
  title: string;
  description: string;
  status: WorkUnitStatus;
  intentId?: CanonicalId;
  planId?: CanonicalId;
  leasedByAgentId?: CanonicalId;
  leaseExpiresAt?: IsoDateTime;
  roleVersionId?: CanonicalId;
  version: number;
}

export interface MyceliumRun {
  id: CanonicalId;
  organisationId: CanonicalId;
  workUnitId: CanonicalId;
  workerId: CanonicalId;
  roleVersionId: CanonicalId;
  /** Every value 000024 admits, so a TIMEOUT/BLOCKED/REFUSED run crosses the boundary. */
  status: RunStatus;
  authorityManifestHash: string;
  criticRunId?: CanonicalId;
}

export interface EvidenceArtifact {
  id: CanonicalId;
  organisationId: CanonicalId;
  workUnitId: CanonicalId;
  runId?: CanonicalId;
  kind: "REPORT" | "COMMIT" | "TEST_RESULT" | "DOCUMENT" | "DATASET" | "SCREENSHOT" | "EXTERNAL_RECEIPT";
  uri: string;
  contentHash: string;
  observedAt: IsoDateTime;
}

export interface GuardianVerdict {
  workUnitId: CanonicalId;
  /** An ACCEPT verdict always names the reviewed execution exactly. */
  runId?: CanonicalId;
  outcome: "ACCEPT" | "REVISE" | "ESCALATE" | "REJECT";
  decidedBy: MyceliumActor;
  rationale: string;
  evidenceIds: CanonicalId[];
  /**
   * Opt-in, default false. When true, a verdict is refused if any cited
   * evidence row was never checked against its bytes (`verified = false`).
   * Acceptance itself is unchanged: by default an ACCEPT still accepts, and the
   * decision records how much of the cited evidence canonical actually checked.
   */
  requireVerifiedEvidence?: boolean;
}

/** An independent assessment of one completed execution, before Guardian review. */
export interface CriticReview {
  workUnitId: CanonicalId;
  runId: CanonicalId;
  /** The registered worker instance performing the independent review. */
  criticWorkerId: CanonicalId;
  reviewedBy: MyceliumActor;
  outcome: "PASS" | "REVISE" | "ESCALATE";
  rationale: string;
}

export interface CompanyView {
  id: CanonicalId;
  name: string;
  status: "ACTIVE" | "PAUSED" | "SUSPENDED" | "ARCHIVED";
  observedAt: IsoDateTime;
  version: number;
}

export interface WorkerView {
  id: CanonicalId;
  organisationId: CanonicalId;
  displayName: string;
  roleVersionId: CanonicalId;
  status: "AVAILABLE" | "WORKING" | "WAITING" | "NEEDS_HUMAN" | "PAUSED" | "ERROR" | "RETIRED";
  observedAt: IsoDateTime;
}

export interface Page<T> {
  items: T[];
  nextCursor?: string;
  observedAt: IsoDateTime;
}

export interface GoalView { id: CanonicalId; organisationId: CanonicalId; title: string; description: string; status: "PLANNED" | "ACTIVE" | "ACHIEVED" | "FAILED" | "CANCELLED"; }

export type GoalScope = "ORGANISATION" | "DEPARTMENT" | "PROJECT" | "TEAM";

export interface CreateGoalCommand {
  organisationId: CanonicalId;
  requestedBy: MyceliumActor;
  title: string;
  description: string;
  scope: GoalScope;
  ownerActor: MyceliumActor;
  parentGoalId?: CanonicalId;
  projectId?: CanonicalId;
  successMeasures?: readonly string[];
  targetAt?: string;
}

export interface UpdateGoalCommand {
  organisationId: CanonicalId;
  requestedBy: MyceliumActor;
  goalId: CanonicalId;
  title?: string;
  description?: string;
  scope?: GoalScope;
  ownerActor?: MyceliumActor;
  parentGoalId?: CanonicalId | null;
  projectId?: CanonicalId | null;
  successMeasures?: readonly string[];
  targetAt?: string | null;
  status?: Exclude<GoalView["status"], "ACHIEVED">;
}

export interface AchieveGoalCommand {
  organisationId: CanonicalId;
  requestedBy: MyceliumActor;
  goalId: CanonicalId;
  rationale: string;
}

/** Read-only, projection-friendly queries used by GAOT presentation routes. */
export interface MyceliumReadPort {
  getCompany(companyId: CanonicalId): Promise<CompanyView | undefined>;
  listWorkers(companyId: CanonicalId, cursor?: string): Promise<Page<WorkerView>>;
  listGoals(companyId: CanonicalId, cursor?: string): Promise<Page<GoalView>>;
  listWorkUnits(companyId: CanonicalId, cursor?: string): Promise<Page<MyceliumWorkUnit>>;
  getWorkUnit(companyId: CanonicalId, workUnitId: CanonicalId): Promise<MyceliumWorkUnit | undefined>;
  /** One run by id, scoped to the company; `undefined` when it is not this company's. */
  getRun(companyId: CanonicalId, runId: CanonicalId): Promise<MyceliumRun | undefined>;
  listRuns(companyId: CanonicalId, workUnitId?: CanonicalId, cursor?: string): Promise<Page<MyceliumRun>>;
  listEvidence(companyId: CanonicalId, workUnitId: CanonicalId): Promise<Page<EvidenceArtifact>>;
  /**
   * Escalations for one company (000023 §3.3). Same projection as the GAOT
   * boundary — one shape at both ends, so the harness adapter cannot read a
   * different escalation than the console does — and the same redaction.
   */
  listEscalations(companyId: CanonicalId, filter?: GaotEscalationFilter): Promise<Page<GaotEscalationView>>;
  /** One escalation by id, scoped to the company; `undefined` when it is not this company's. */
  getEscalation(companyId: CanonicalId, escalationId: CanonicalId): Promise<GaotEscalationView | undefined>;
}

export interface CreateIntentCommand {
  organisationId: CanonicalId;
  requestedBy: MyceliumActor;
  text: string;
}

export interface BootstrapMembershipCommand {
  organisationId: CanonicalId;
  requestedBy: MyceliumActor;
}

export interface AuthorizeProvisioningCommand {
  organisationId: CanonicalId;
  requestedBy: MyceliumActor;
  approvalReference: string;
}

export interface RegisterWorkerCommand {
  organisationId: CanonicalId;
  requestedBy: MyceliumActor;
  roleVersionId: CanonicalId;
  displayName: string;
  purpose: string;
  runtimeProfileKey: string;
  autonomyLevel: "GUIDED" | "ASSISTED" | "AUTONOMOUS";
}

export interface CreateWorkUnitCommand {
  organisationId: CanonicalId;
  requestedBy: MyceliumActor;
  title: string;
  description: string;
  outputContract?: unknown;
}

export interface StartWorkUnitRunCommand {
  organisationId: CanonicalId;
  requestedBy: MyceliumActor;
  workUnitId: CanonicalId;
  /**
   * Required when the unit is `LEASED`: the `leaseToken` returned by
   * `work-unit/claim`. It is not needed on the `QUEUED` path, where no lease
   * exists yet and the dispatched worker owns the start.
   */
  leaseToken?: CanonicalId;
  correlationId?: string;
}

export interface CompleteWorkUnitRunCommand {
  organisationId: CanonicalId;
  requestedBy: MyceliumActor;
  workUnitId: CanonicalId;
  runId: CanonicalId;
  evidence: {
    kind: EvidenceArtifact["kind"];
    uri: string;
    contentHash: string;
  };
}

export interface ConfirmPlanCommand {
  organisationId: CanonicalId;
  planId: CanonicalId;
  confirmedBy: MyceliumActor;
}

export interface DispatchWorkUnitCommand {
  organisationId: CanonicalId;
  workUnitId: CanonicalId;
  workerId: CanonicalId;
  requestedBy: MyceliumActor;
}

/**
 * Harness command surface — harness contract PRD, 26 Oct 2026 §3.
 * Six commands, each additive: no existing command changed shape.
 */

/**
 * A terminal, non-success outcome for a run. `SUCCEEDED` remains reachable only
 * through `run/complete`; `ACCEPTED` only through `guardian/verdict`.
 */
export type RunFailureOutcome = "FAILED" | "TIMEOUT" | "BLOCKED" | "REFUSED" | "CANCELLED";

/** The closed set of machine-readable reasons a run may stop for. */
export type RunFailureReasonCode =
  | "licence_not_full"
  | "budget_exceeded"
  | "boundary_breach"
  | "unit_timeout"
  | "provider_error"
  | "output_contract_invalid"
  | "evidence_incomplete"
  | "escalation_unanswered"
  | "harness_halted"
  | "cancelled_by_operator";

/** Runtime form of {@link RunFailureReasonCode}, for request validation. */
export const RUN_FAILURE_REASON_CODES = [
  "licence_not_full",
  "budget_exceeded",
  "boundary_breach",
  "unit_timeout",
  "provider_error",
  "output_contract_invalid",
  "evidence_incomplete",
  "escalation_unanswered",
  "harness_halted",
  "cancelled_by_operator",
] as const satisfies readonly RunFailureReasonCode[];

/**
 * Evidence kinds the harness contract introduces. Distinct from the legacy
 * `EvidenceArtifact` kinds, which stay readable under their existing names.
 */
export type EvidenceKind =
  | "MANIFEST"
  | "LEDGER"
  | "RATIONALE"
  | "ARTIFACT"
  | "VERIFIER_REPORT"
  | "PROVIDER_RECEIPT"
  | "OTHER";

/** Runtime form of {@link EvidenceKind}, for request validation. */
export const EVIDENCE_KINDS = [
  "MANIFEST",
  "LEDGER",
  "RATIONALE",
  "ARTIFACT",
  "VERIFIER_REPORT",
  "PROVIDER_RECEIPT",
  "OTHER",
] as const satisfies readonly EvidenceKind[];

/**
 * Receipt kinds a caller may write with a command. `LEASE_EXPIRED` is recorded
 * by the service on takeover and is therefore not caller-supplied.
 */
export type RunReceiptKind = "LICENCE" | "BUDGET" | "TIMEOUT" | "ROLLBACK";

/** One row to be written to `mycelium.run_receipts` alongside a command. */
export interface RunReceiptInput {
  kind: RunReceiptKind;
  /** The receipt state, recorded verbatim (for example `SATISFIED`, `EXCEEDED`). */
  status: string;
  payload?: Readonly<Record<string, unknown>>;
}

/** Take the exclusive lease on a queued unit. Closes GAP-CLAIM. */
export interface ClaimWorkUnitCommand {
  organisationId: CanonicalId;
  workUnitId: CanonicalId;
  requestedBy: MyceliumActor;
  /**
   * Lease length in seconds; default 900, minimum 60, maximum 3600.
   *
   * The unit must carry an `assigned_worker_id` (dispatch precedes claiming),
   * and only that worker may claim it until its lease EXPIRES. Another agent
   * may then take it over and the loss is recorded as a `LEASE_EXPIRED` run
   * receipt. A claim never inherits the assigned worker's role.
   */
  leaseSeconds?: number;
  correlationId?: string;
}

/** Record that a run stopped, and why. Closes GAP-OUTCOME-SUCCESS. */
export interface FailWorkUnitRunCommand {
  organisationId: CanonicalId;
  workUnitId: CanonicalId;
  runId: CanonicalId;
  outcome: RunFailureOutcome;
  /** One of {@link RunFailureReasonCode}. */
  reasonCode: string;
  /** Human-readable, required, non-empty. */
  reason: string;
  requestedBy: MyceliumActor;
  /**
   * The `leaseToken` returned by `work-unit/claim`, required from an `AGENT`
   * caller: the token — not the actor id — proves the caller still holds the
   * lease it is stopping work under. It is ignored for a `HUMAN` or `SYSTEM`
   * operator, who must always be able to record a stop.
   */
  leaseToken?: CanonicalId;
  receipts?: readonly RunReceiptInput[];
  correlationId?: string;
}

/** Ask a two-party question that halts the run until it is answered. */
export interface OpenEscalationCommand {
  organisationId: CanonicalId;
  workUnitId: CanonicalId;
  runId: CanonicalId;
  /** Required, non-empty, at most 4000 characters. */
  question: string;
  /** Must be the lease holder, and must present that lease's `leaseToken`. */
  requestedBy: MyceliumActor;
  /** The `leaseToken` returned by `work-unit/claim`; required of an `AGENT`. */
  leaseToken?: CanonicalId;
  correlationId?: string;
}

/**
 * Answer an escalation. Never by the agent that asked it. The unit returns to
 * `LEASED` with a LIVE lease for the worker whose run is still open, so the
 * harness resumes that same run with `run/start` instead of starting a second
 * one; the caller of this command needs no lease of its own.
 */
export interface AnswerEscalationCommand {
  organisationId: CanonicalId;
  escalationId: CanonicalId;
  /** Required, non-empty. */
  answer: string;
  requestedBy: MyceliumActor;
  correlationId?: string;
}

/** Attach one artefact to a run. Many per run, one per `kind` per attempt. */
export interface AttachEvidenceCommand {
  organisationId: CanonicalId;
  workUnitId: CanonicalId;
  runId: CanonicalId;
  kind: EvidenceKind;
  uri: string;
  /** 64 hexadecimal characters; enforced by the service. */
  contentHash: string;
  /**
   * The artefact bytes, standard base64. Supplying them is what makes the hash
   * checkable: canonical recomputes SHA-256 over the decoded bytes, refuses a
   * mismatch with `contentHash`, and records the row `verified`. Omitted, the
   * hash is recorded as an unverified claim (`verified = false`) — never as
   * something canonical checked.
   */
  contentBase64?: string;
  bytes?: number;
  requestedBy: MyceliumActor;
  /**
   * The `leaseToken` returned by `work-unit/claim`. Required of an `AGENT`
   * attaching to a RUNNING run: the live lease is the right to speak for the
   * run, and the token is what proves the caller is acting under the lease that
   * is live now rather than one that expired and was reissued to somebody else
   * (`assertLeaseToken`). A terminal run needs none — its executor owns the
   * account of what it produced.
   */
  leaseToken?: CanonicalId;
  correlationId?: string;
}

/**
 * `verifier/attest` — a registered verifier asserts, under its own ed25519 key,
 * that the artefact attached at `(runId, artefactKind, contentHash)` hashes to
 * `contentHash`.
 *
 * The verifier is NOT a field of this command. Canonical derives it from the
 * authenticated actor (`requestedBy.id`) and looks up that verifier's ACTIVE
 * registered key, so a caller cannot speak under somebody else's identity and a
 * signature cannot be filed against the wrong verifier. The signature is what
 * proves the identity; the name only files it.
 *
 * The signature is detached ed25519, standard base64, over exactly:
 *
 *   v1|<organisationId>|<runId>|<workUnitId>|<artefactKind>|<contentHash>|<signedAt>
 *
 * with `signedAt` normalised to `new Date(signedAt).toISOString()`
 * (`YYYY-MM-DDTHH:mm:ss.sssZ`) before the payload is built — sign the normalised
 * value, not the string you sent. See `buildAttestationPayload` in
 * `@genesis/mycelium-control-plane` for the single implementation and
 * `docs/2026-10-27-verifier-attestations.md` for the contract.
 */
export interface AttestEvidenceCommand {
  organisationId: CanonicalId;
  runId: CanonicalId;
  workUnitId: CanonicalId;
  artefactKind: EvidenceKind;
  /** 64 hexadecimal characters; lowercase hex is what gets signed and stored. */
  contentHash: string;
  /** Detached ed25519 signature over the canonical payload, standard base64. */
  signature: string;
  /** ISO-8601 instant the verifier says it observed the bytes. Normalised. */
  signedAt: IsoDateTime;
  requestedBy: MyceliumActor;
  correlationId?: string;
}

/** Reserve spend inside a rolling window, so canonical can see it. */
export interface ReserveBudgetCommand {
  organisationId: CanonicalId;
  workUnitId: CanonicalId;
  /** Window length in seconds, for example 18000 (5h). */
  windowSeconds: number;
  /** Cost units requested. */
  units: number;
  requestedBy: MyceliumActor;
  correlationId?: string;
}

export interface SubmitGuardianVerdictCommand {
  organisationId: CanonicalId;
  verdict: GuardianVerdict;
}

export interface SubmitCriticReviewCommand {
  organisationId: CanonicalId;
  review: CriticReview;
}

export type MyceliumCommand =
  | BootstrapMembershipCommand
  | AuthorizeProvisioningCommand
  | RegisterWorkerCommand
  | CreateWorkUnitCommand
  | StartWorkUnitRunCommand
  | CompleteWorkUnitRunCommand
  | CreateIntentCommand
  | CreateGoalCommand
  | UpdateGoalCommand
  | AchieveGoalCommand
  | ConfirmPlanCommand
  | DispatchWorkUnitCommand
  | SubmitCriticReviewCommand
  | SubmitGuardianVerdictCommand
  | ClaimWorkUnitCommand
  | FailWorkUnitRunCommand
  | OpenEscalationCommand
  | AnswerEscalationCommand
  | AttachEvidenceCommand
  | AttestEvidenceCommand
  | ReserveBudgetCommand;

export interface CommandReceipt {
  commandId: CanonicalId;
  acceptedAt: IsoDateTime;
  canonicalVersion: number;
  /** True when an `Idempotency-Key` replay returned the original receipt (PRD §4). */
  idempotentReplay?: boolean;
  /** The run the command acted on, present whenever a command acts on a run (GAP-RUNID). */
  runId?: CanonicalId;
}

/**
 * Receipt for `budget/reserve`: the reservation id the harness records in its
 * manifest, plus what is left of the window limit. Structurally a
 * `CommandReceipt`, so the port may declare the narrower return type.
 */
export interface BudgetReservationReceipt extends CommandReceipt {
  reservationId: CanonicalId;
  remainingUnits: number;
}

/** The exclusive write boundary for canonical Genesis state. */
export interface MyceliumCommandPort {
  bootstrapMembership(command: BootstrapMembershipCommand): Promise<CommandReceipt>;
  authorizeProvisioning(command: AuthorizeProvisioningCommand): Promise<CommandReceipt>;
  registerWorker(command: RegisterWorkerCommand): Promise<CommandReceipt>;
  createWorkUnit(command: CreateWorkUnitCommand): Promise<CommandReceipt>;
  startWorkUnitRun(command: StartWorkUnitRunCommand): Promise<CommandReceipt>;
  completeWorkUnitRun(command: CompleteWorkUnitRunCommand): Promise<CommandReceipt>;
  createIntent(command: CreateIntentCommand): Promise<CommandReceipt>;
  createGoal(command: CreateGoalCommand): Promise<CommandReceipt>;
  updateGoal(command: UpdateGoalCommand): Promise<CommandReceipt>;
  achieveGoal(command: AchieveGoalCommand): Promise<CommandReceipt>;
  confirmPlan(command: ConfirmPlanCommand): Promise<CommandReceipt>;
  dispatchWorkUnit(command: DispatchWorkUnitCommand): Promise<CommandReceipt>;
  submitCriticReview(command: SubmitCriticReviewCommand): Promise<CommandReceipt>;
  submitGuardianVerdict(command: SubmitGuardianVerdictCommand): Promise<CommandReceipt>;
  claimWorkUnit(command: ClaimWorkUnitCommand): Promise<CommandReceipt>;
  failWorkUnitRun(command: FailWorkUnitRunCommand): Promise<CommandReceipt>;
  openEscalation(command: OpenEscalationCommand): Promise<CommandReceipt>;
  answerEscalation(command: AnswerEscalationCommand): Promise<CommandReceipt>;
  attachEvidence(command: AttachEvidenceCommand): Promise<CommandReceipt>;
  /**
   * A registered verifier's signed assertion about attached evidence. Refused
   * with 403 `verifier_not_registered` (unknown or revoked key) or 403
   * `attestation_signature_invalid` (signature does not verify); idempotent per
   * `(organisation, run, artefactKind, contentHash, verifier)`.
   */
  attestEvidence(command: AttestEvidenceCommand): Promise<CommandReceipt>;
  reserveBudget(command: ReserveBudgetCommand): Promise<CommandReceipt>;
}

/**
 * The two facts the confirmation rule needs. Both `MyceliumWorkUnit` and the
 * store's `StoredWorkUnit` satisfy this shape structurally.
 */
export interface ConfirmableWorkUnit {
  status: WorkUnitStatus;
  planId?: CanonicalId;
}

/** The plan side of the confirmation rule. */
export interface ConfirmablePlan {
  status: "PREVIEW" | "CONFIRMED" | "SUPERSEDED" | "COMPLETED";
}

/**
 * Normative definition of a "confirmed" work unit (PRD §5, GAP-CONFIRMED): the
 * unit's plan is `CONFIRMED` **and** the unit is `QUEUED`. This is the single
 * definition — canonical, harness and console must not reinterpret it. A missing
 * unit or plan is never confirmed.
 */
export function isConfirmed(
  unit: ConfirmableWorkUnit | undefined | null,
  plan: ConfirmablePlan | undefined | null,
): boolean {
  return unit?.status === "QUEUED" && plan?.status === "CONFIRMED";
}

export interface MyceliumEvent<T = unknown> {
  id: CanonicalId;
  type:
    | "company.changed"
    | "worker.changed"
    | "goal.changed"
    | "workunit.changed"
    | "run.changed"
    | "evidence.recorded"
    | "guardian.verdict";
  organisationId: CanonicalId;
  aggregateId: CanonicalId;
  aggregateVersion: number;
  occurredAt: IsoDateTime;
  payload: T;
}

/** At-least-once event delivery; consumers must project idempotently. */
export interface MyceliumEventPort {
  subscribe(handler: (event: MyceliumEvent) => Promise<void>): Promise<() => Promise<void>>;
}

export interface MyceliumHealth {
  status: "HEALTHY" | "DEGRADED" | "UNAVAILABLE";
  checkedAt: IsoDateTime;
  detail?: string;
}

export interface MyceliumHealthPort {
  health(): Promise<MyceliumHealth>;
}

export interface ToolAuthorisationEnvelope {
  organisationId: CanonicalId;
  workUnitId: CanonicalId;
  runId: CanonicalId;
  capabilityKey: string;
  riskClass: "R0" | "R1" | "R2" | "R3";
  payloadHash: string;
  issuedAt: IsoDateTime;
  expiresAt: IsoDateTime;
  nonce: string;
  signature: string;
}
