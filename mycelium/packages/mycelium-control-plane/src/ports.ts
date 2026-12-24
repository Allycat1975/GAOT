import type {
  CanonicalId,
  MyceliumActor,
  RunStatus,
  WorkUnitStatus,
  AchieveGoalCommand,
  AttachEvidenceCommand,
  AttestEvidenceCommand,
  AnswerEscalationCommand,
  ClaimWorkUnitCommand,
  CreateGoalCommand,
  FailWorkUnitRunCommand,
  OpenEscalationCommand,
  ReserveBudgetCommand,
  UpdateGoalCommand,
  RegisterWorkerCommand,
  CreateWorkUnitCommand,
  CompleteWorkUnitRunCommand,
  StartWorkUnitRunCommand,
} from "@genesis/mycelium-contracts";
import type { EvidenceVerificationSummary } from "./harness-rules.js";

export type GovernedCommandType =
  | "mycelium.worker.register"
  | "mycelium.work-unit.create"
  | "mycelium.run.start"
  | "mycelium.run.complete"
  | "mycelium.intent.create"
  | "mycelium.goal.create"
  | "mycelium.goal.update"
  | "mycelium.goal.achieve"
  | "mycelium.plan.confirm"
  | "mycelium.work-unit.dispatch"
  | "mycelium.critic.review"
  | "mycelium.guardian.verdict"
  | "mycelium.work-unit.claim"
  | "mycelium.run.fail"
  | "mycelium.escalation.open"
  | "mycelium.escalation.answer"
  | "mycelium.evidence.attach"
  | "mycelium.budget.reserve"
  | "mycelium.verifier.attest";

/** The command service deliberately cannot infer authority from a caller id. */
export interface CommandAuthorizer {
  authorize(request: {
    commandType: GovernedCommandType;
    organisationId: CanonicalId;
    actor: MyceliumActor;
    payload: unknown;
  }): Promise<{ outcome: "ALLOW" } | { outcome: "DENY"; reason: string } | { outcome: "REQUIRE_APPROVAL"; reason: string }>;
}

export interface StoredCommandReceipt { id: CanonicalId; version: number; acceptedAt: Date; }

/**
 * Harness-contract store results (PRD §3). Each extends the ordinary receipt,
 * so a caller that only needs `{id, version, acceptedAt}` keeps working while
 * the harness can read the lease token, reservation id, or replay flag it
 * needs. `idempotentReplay` is the store-level fact ("this command changed
 * nothing because the effect already existed"); the HTTP idempotency layer sets
 * the receipt field of the same name from `mycelium.command_idempotency`.
 */
export interface StoredLeaseReceipt extends StoredCommandReceipt {
  leaseToken: CanonicalId;
  leaseExpiresAt: Date;
  workUnitStatus: WorkUnitStatus;
  /** True when the caller re-claimed its own unexpired lease (extension only). */
  idempotentReplay: boolean;
}

export interface StoredRunFailureReceipt extends StoredCommandReceipt {
  runId: CanonicalId;
  workUnitId: CanonicalId;
  /** The run row's own status, i.e. the outcome that stopped it (000024). */
  runStatus: RunStatus;
  workUnitStatus: WorkUnitStatus;
  /** Rows written to mycelium.run_receipts, including a service-written TIMEOUT. */
  receiptsWritten: number;
  /**
   * Escalations this failure closed because they were still `PENDING` on the
   * unit. A stopped run can never answer them, so leaving them PENDING would
   * inflate the pending count forever (E1 attack 4).
   */
  escalationsClosed?: number;
}

export interface StoredEscalationReceipt extends StoredCommandReceipt {
  escalationId: CanonicalId;
  runId: CanonicalId;
  workUnitId: CanonicalId;
  workUnitStatus: WorkUnitStatus;
  /**
   * Set by `answerEscalation`: the expiry of the lease it revived for the
   * worker whose run is still open. The holder and its token are unchanged, so
   * this is the only part of the lease the answer moves.
   */
  leaseExpiresAt?: Date;
}

export interface StoredEvidenceReceipt extends StoredCommandReceipt {
  evidenceId: CanonicalId;
  runId: CanonicalId;
  workUnitId: CanonicalId;
  kind: string;
  contentHash: string;
  /**
   * True only when canonical recomputed this hash from bytes supplied on the
   * command and they matched. False means the row records a caller's claim; it
   * is never a statement that the artefact exists or is what it says it is.
   */
  verified: boolean;
  /** True when (org, run, kind, contentHash) already existed. */
  idempotentReplay: boolean;
}

/** The Guardian verdict input. `requireVerifiedEvidence` opts into a gate. */
export interface SubmitGuardianVerdictInput {
  organisationId: CanonicalId;
  workUnitId: CanonicalId;
  runId?: CanonicalId;
  actor: MyceliumActor;
  outcome: "ACCEPT" | "REVISE" | "ESCALATE" | "REJECT";
  rationale: string;
  evidenceIds: CanonicalId[];
  /** When true, a verdict citing evidence canonical never checked is refused. */
  requireVerifiedEvidence?: boolean;
}

export interface StoredGuardianVerdictReceipt extends StoredCommandReceipt {
  /** What the verdict cited, and how much of it canonical actually checked. */
  evidenceVerification: EvidenceVerificationSummary;
}

/**
 * `verifier/attest`. `idempotentReplay` is the store-level fact that this exact
 * `(organisation, run, artefactKind, contentHash, verifier)` already had an
 * attestation and nothing new was written — a retry never inflates a count.
 */
export interface StoredAttestationReceipt extends StoredCommandReceipt {
  attestationId: CanonicalId;
  verifierId: string;
  verifierKeyId: CanonicalId;
  runId: CanonicalId;
  workUnitId: CanonicalId;
  artefactKind: string;
  contentHash: string;
  /** sha256 of the canonical signed payload — the statement's fingerprint. */
  signedPayloadHash: string;
  idempotentReplay: boolean;
}

export interface StoredBudgetReservationReceipt extends StoredCommandReceipt {
  reservationId: CanonicalId;
  workUnitId: CanonicalId;
  units: number;
  remainingUnits: number;
  /** reserved + used + units, i.e. what this reservation commits the window to. */
  committedUnits: number;
  limitUnits: number;
}

export interface StoredPlan { id: CanonicalId; organisationId: CanonicalId; status: "PREVIEW" | "CONFIRMED" | "SUPERSEDED" | "COMPLETED"; version: number; }
export interface StoredWorkUnit { id: CanonicalId; organisationId: CanonicalId; status: WorkUnitStatus; planId: CanonicalId; version: number; }
export interface StoredRun { id: CanonicalId; organisationId: CanonicalId; workUnitId: CanonicalId; workerId: CanonicalId; status: RunStatus; }
export interface StoredCriticReview { workUnitId: CanonicalId; runId: CanonicalId; outcome: "PASS" | "REVISE" | "ESCALATE"; }
export interface StoredGoal { id: CanonicalId; organisationId: CanonicalId; status: "PLANNED" | "ACTIVE" | "ACHIEVED" | "FAILED" | "CANCELLED"; title: string; description: string; scope: CreateGoalCommand["scope"]; }

/**
 * The only persistence port granted to canonical command handlers. Each
 * method commits its state change, audit event, and outbox event atomically.
 */
export interface MyceliumCommandStore {
  bootstrapMembership(input: { organisationId: CanonicalId; actor: MyceliumActor }): Promise<StoredCommandReceipt>;
  authorizeProvisioning(input: { organisationId: CanonicalId; actor: MyceliumActor; approvalReference: string }): Promise<StoredCommandReceipt>;
  registerWorker(input: RegisterWorkerCommand): Promise<StoredCommandReceipt>;
  createWorkUnit(input: CreateWorkUnitCommand): Promise<StoredCommandReceipt>;
  startWorkUnitRun(input: StartWorkUnitRunCommand): Promise<StoredCommandReceipt>;
  completeWorkUnitRun(input: CompleteWorkUnitRunCommand): Promise<StoredCommandReceipt>;
  createIntent(input: { organisationId: CanonicalId; actor: MyceliumActor; text: string }): Promise<StoredCommandReceipt>;
  createGoal(input: CreateGoalCommand): Promise<StoredCommandReceipt>;
  getGoal(organisationId: CanonicalId, goalId: CanonicalId): Promise<StoredGoal | undefined>;
  updateGoal(input: UpdateGoalCommand): Promise<StoredCommandReceipt>;
  achieveGoal(input: AchieveGoalCommand): Promise<StoredCommandReceipt>;
  getPlan(organisationId: CanonicalId, planId: CanonicalId): Promise<StoredPlan | undefined>;
  confirmPlan(input: { organisationId: CanonicalId; planId: CanonicalId; actor: MyceliumActor }): Promise<StoredCommandReceipt>;
  getWorkUnit(organisationId: CanonicalId, workUnitId: CanonicalId): Promise<StoredWorkUnit | undefined>;
  dispatchWorkUnit(input: { organisationId: CanonicalId; workUnitId: CanonicalId; workerId: CanonicalId; actor: MyceliumActor }): Promise<StoredCommandReceipt>;
  getRun(organisationId: CanonicalId, runId: CanonicalId): Promise<StoredRun | undefined>;
  getCriticReview(organisationId: CanonicalId, workUnitId: CanonicalId, runId: CanonicalId): Promise<StoredCriticReview | undefined>;
  submitCriticReview(input: { organisationId: CanonicalId; workUnitId: CanonicalId; runId: CanonicalId; criticWorkerId: CanonicalId; actor: MyceliumActor; outcome: "PASS" | "REVISE" | "ESCALATE"; rationale: string }): Promise<StoredCommandReceipt>;
  submitGuardianVerdict(input: SubmitGuardianVerdictInput): Promise<StoredGuardianVerdictReceipt>;

  // Harness contract (PRD §3). One method per command; each owns a single
  // transaction and refuses its own preconditions there.
  claimWorkUnit(input: ClaimWorkUnitCommand): Promise<StoredLeaseReceipt>;
  failWorkUnitRun(input: FailWorkUnitRunCommand): Promise<StoredRunFailureReceipt>;
  openEscalation(input: OpenEscalationCommand): Promise<StoredEscalationReceipt>;
  answerEscalation(input: AnswerEscalationCommand): Promise<StoredEscalationReceipt>;
  attachEvidence(input: AttachEvidenceCommand): Promise<StoredEvidenceReceipt>;
  /**
   * `verifier/attest` (000027). Loads the signer's verifier keys, admits or
   * refuses the attestation through `admitAttestation`, then records it
   * idempotently on `(organisation, run, artefactKind, contentHash, verifier)`.
   */
  attestEvidence(input: AttestEvidenceCommand): Promise<StoredAttestationReceipt>;
  reserveBudget(input: ReserveBudgetCommand): Promise<StoredBudgetReservationReceipt>;
}
