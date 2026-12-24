import type { AchieveGoalCommand, AnswerEscalationCommand, AttachEvidenceCommand, AttestEvidenceCommand, AuthorizeProvisioningCommand, BootstrapMembershipCommand, ClaimWorkUnitCommand, CommandReceipt, CompleteWorkUnitRunCommand, ConfirmPlanCommand, CreateGoalCommand, CreateIntentCommand, CreateWorkUnitCommand, DispatchWorkUnitCommand, FailWorkUnitRunCommand, MyceliumCommandPort, OpenEscalationCommand, RegisterWorkerCommand, ReserveBudgetCommand, StartWorkUnitRunCommand, SubmitCriticReviewCommand, SubmitGuardianVerdictCommand, UpdateGoalCommand } from "@genesis/mycelium-contracts";
import { EVIDENCE_KINDS, RUN_FAILURE_REASON_CODES } from "@genesis/mycelium-contracts";
import type { CommandAuthorizer, GovernedCommandType, MyceliumCommandStore } from "./ports.js";
import { CommandDeniedError, CommandPreconditionError } from "./errors.js";
import { validateAchieveGoal, validateCreateGoal, validateUpdateGoal } from "./goals.js";
import {
  ESCALATION_QUESTION_MAX_LENGTH,
  assertReservation,
  assertRunFailureOutcome,
  assertRunReceipts,
  normaliseContentHash,
  normaliseSignedAt,
  resolveLeaseSeconds,
  verifyEvidenceContent,
} from "./harness-rules.js";

/** Re-exported from `errors.ts` so every existing import path keeps working. */
export { CommandDeniedError, CommandPreconditionError } from "./errors.js";

export class GovernedMyceliumCommandService implements MyceliumCommandPort {
  constructor(private readonly authorizer: CommandAuthorizer, private readonly store: MyceliumCommandStore) {}

  async bootstrapMembership(command: BootstrapMembershipCommand): Promise<CommandReceipt> {
    if (command.requestedBy.type !== "HUMAN") throw new CommandPreconditionError("initial membership requires an authenticated human actor");
    return this.receipt(await this.store.bootstrapMembership({ organisationId: command.organisationId, actor: command.requestedBy }));
  }

  async authorizeProvisioning(command: AuthorizeProvisioningCommand): Promise<CommandReceipt> {
    if (command.requestedBy.type !== "HUMAN") throw new CommandPreconditionError("provisioning authority requires an authenticated human owner");
    this.requireText(command.approvalReference, "Guardian approval reference");
    return this.receipt(await this.store.authorizeProvisioning({ organisationId: command.organisationId, actor: command.requestedBy, approvalReference: command.approvalReference.trim() }));
  }

  async registerWorker(command: RegisterWorkerCommand): Promise<CommandReceipt> {
    this.requireText(command.displayName, "worker display name");
    this.requireText(command.purpose, "worker purpose");
    this.requireText(command.runtimeProfileKey, "runtime profile key");
    await this.authorize("mycelium.worker.register", command.organisationId, command.requestedBy, command);
    return this.receipt(await this.store.registerWorker({ ...command, displayName: command.displayName.trim(), purpose: command.purpose.trim(), runtimeProfileKey: command.runtimeProfileKey.trim() }));
  }

  async createWorkUnit(command: CreateWorkUnitCommand): Promise<CommandReceipt> {
    this.requireText(command.title, "work-unit title");
    this.requireText(command.description, "work-unit description");
    await this.authorize("mycelium.work-unit.create", command.organisationId, command.requestedBy, command);
    return this.receipt(await this.store.createWorkUnit({ ...command, title: command.title.trim(), description: command.description.trim() }));
  }

  async startWorkUnitRun(command: StartWorkUnitRunCommand): Promise<CommandReceipt> {
    if (command.requestedBy.type !== "AGENT") throw new CommandPreconditionError("only the assigned AGENT may start a work-unit run");
    await this.authorize("mycelium.run.start", command.organisationId, command.requestedBy, command);
    const result = await this.store.startWorkUnitRun(command);
    // GAP-RUNID: the run id is stated as its own field so a caller never has to
    // know that `commandId` happens to be it. The store's run/start receipt
    // carries exactly ONE id — the run's, whether it just inserted that run or
    // RESUMED the unit's already-open one — and reports it as `id`, which
    // `receipt()` maps to `commandId`. So `runId` is attached from the same
    // value rather than read from a field of its own: the two names are one
    // identifier, and the identity is documented here instead of assumed by
    // clients (PRD §5).
    return this.withDetail(result, { runId: result.id });
  }

  async completeWorkUnitRun(command: CompleteWorkUnitRunCommand): Promise<CommandReceipt> {
    if (command.requestedBy.type !== "AGENT") throw new CommandPreconditionError("only the executing AGENT may complete a work-unit run");
    this.requireText(command.evidence.uri, "evidence URI");
    if (!/^[a-f0-9]{64}$/i.test(command.evidence.contentHash)) throw new CommandPreconditionError("evidence content hash must be SHA-256 hex");
    await this.authorize("mycelium.run.complete", command.organisationId, command.requestedBy, command);
    return this.receipt(await this.store.completeWorkUnitRun({ ...command, evidence: { ...command.evidence, uri: command.evidence.uri.trim(), contentHash: command.evidence.contentHash.toLowerCase() } }));
  }

  async createIntent(command: CreateIntentCommand): Promise<CommandReceipt> {
    this.requireText(command.text, "intent text");
    await this.authorize("mycelium.intent.create", command.organisationId, command.requestedBy, command);
    return this.receipt(await this.store.createIntent({ organisationId: command.organisationId, actor: command.requestedBy, text: command.text.trim() }));
  }

  async createGoal(command: CreateGoalCommand): Promise<CommandReceipt> {
    this.validate(validateCreateGoal(command));
    await this.authorize("mycelium.goal.create", command.organisationId, command.requestedBy, command);
    return this.receipt(await this.store.createGoal({ ...command, title: command.title.trim(), description: command.description.trim() }));
  }

  async updateGoal(command: UpdateGoalCommand): Promise<CommandReceipt> {
    const current = await this.store.getGoal(command.organisationId, command.goalId);
    this.validate(validateUpdateGoal(command, current));
    await this.authorize("mycelium.goal.update", command.organisationId, command.requestedBy, command);
    return this.receipt(await this.store.updateGoal(command));
  }

  async achieveGoal(command: AchieveGoalCommand): Promise<CommandReceipt> {
    const current = await this.store.getGoal(command.organisationId, command.goalId);
    this.validate(validateAchieveGoal(command, current));
    await this.authorize("mycelium.goal.achieve", command.organisationId, command.requestedBy, command);
    return this.receipt(await this.store.achieveGoal({ ...command, rationale: command.rationale.trim() }));
  }

  async confirmPlan(command: ConfirmPlanCommand): Promise<CommandReceipt> {
    await this.authorize("mycelium.plan.confirm", command.organisationId, command.confirmedBy, command);
    const plan = await this.store.getPlan(command.organisationId, command.planId);
    if (!plan) throw new CommandPreconditionError("execution plan does not belong to this organisation");
    if (plan.status !== "PREVIEW") throw new CommandPreconditionError(`only PREVIEW plans may be confirmed; plan is ${plan.status}`);
    return this.receipt(await this.store.confirmPlan({ organisationId: command.organisationId, planId: command.planId, actor: command.confirmedBy }));
  }

  async dispatchWorkUnit(command: DispatchWorkUnitCommand): Promise<CommandReceipt> {
    await this.authorize("mycelium.work-unit.dispatch", command.organisationId, command.requestedBy, command);
    const unit = await this.store.getWorkUnit(command.organisationId, command.workUnitId);
    if (!unit) throw new CommandPreconditionError("work unit does not belong to this organisation");
    if (unit.status !== "DRAFT" && unit.status !== "REVISION_REQUIRED" && unit.status !== "BLOCKED" && unit.status !== "QUEUED") throw new CommandPreconditionError(`only DRAFT, REVISION_REQUIRED, QUEUED or BLOCKED work may be dispatched; work unit is ${unit.status}`);
    const plan = await this.store.getPlan(command.organisationId, unit.planId);
    if (!plan || plan.status !== "CONFIRMED") throw new CommandPreconditionError("work unit cannot dispatch before its plan is CONFIRMED");
    return this.receipt(await this.store.dispatchWorkUnit({ organisationId: command.organisationId, workUnitId: command.workUnitId, workerId: command.workerId, actor: command.requestedBy }));
  }

  async submitCriticReview(command: SubmitCriticReviewCommand): Promise<CommandReceipt> {
    const { review } = command;
    this.requireText(review.rationale, "Critic rationale");
    // A caller may not name an unrelated worker as the critic. This makes the
    // policy decision, audit event, and database review attributable to one actor.
    if (review.reviewedBy.type !== "AGENT" || review.reviewedBy.id !== review.criticWorkerId) {
      throw new CommandPreconditionError("a Critic review must be submitted by its attributable AGENT worker");
    }
    await this.authorize("mycelium.critic.review", command.organisationId, review.reviewedBy, command);
    const unit = await this.store.getWorkUnit(command.organisationId, review.workUnitId);
    if (!unit) throw new CommandPreconditionError("work unit does not belong to this organisation");
    if (unit.status !== "AWAITING_REVIEW") throw new CommandPreconditionError(`only AWAITING_REVIEW work may receive a Critic review; work unit is ${unit.status}`);
    const run = await this.store.getRun(command.organisationId, review.runId);
    if (!run || run.workUnitId !== review.workUnitId) throw new CommandPreconditionError("Critic review run must belong to the reviewed work unit");
    if (run.status !== "SUCCEEDED") throw new CommandPreconditionError(`only a SUCCEEDED run may receive a Critic review; run is ${run.status}`);
    if (run.workerId === review.criticWorkerId) throw new CommandPreconditionError("executor cannot review its own run");
    return this.receipt(await this.store.submitCriticReview({ organisationId: command.organisationId, workUnitId: review.workUnitId, runId: review.runId, criticWorkerId: review.criticWorkerId, actor: review.reviewedBy, outcome: review.outcome, rationale: review.rationale.trim() }));
  }

  async submitGuardianVerdict(command: SubmitGuardianVerdictCommand): Promise<CommandReceipt> {
    const { verdict } = command;
    this.requireText(verdict.rationale, "Guardian rationale");
    if (verdict.outcome === "ACCEPT" && !verdict.runId) throw new CommandPreconditionError("Guardian acceptance requires an exact run");
    await this.authorize("mycelium.guardian.verdict", command.organisationId, verdict.decidedBy, command);
    const unit = await this.store.getWorkUnit(command.organisationId, verdict.workUnitId);
    if (!unit) throw new CommandPreconditionError("work unit does not belong to this organisation");
    if (verdict.outcome === "ACCEPT" && unit.status !== "AWAITING_REVIEW") {
      throw new CommandPreconditionError(`Guardian acceptance requires AWAITING_REVIEW work; work unit is ${unit.status}`);
    }
    if (verdict.runId) {
      const run = await this.store.getRun(command.organisationId, verdict.runId);
      if (!run || run.workUnitId !== verdict.workUnitId) throw new CommandPreconditionError("Guardian verdict run must belong to the reviewed work unit");
      if (verdict.outcome === "ACCEPT") {
        if (run.status !== "SUCCEEDED") throw new CommandPreconditionError(`Guardian acceptance requires a SUCCEEDED run; run is ${run.status}`);
        const critic = await this.store.getCriticReview(command.organisationId, verdict.workUnitId, verdict.runId);
        if (!critic || critic.outcome !== "PASS") throw new CommandPreconditionError("Guardian acceptance requires an independent Critic PASS for the exact run");
      }
    }
    const result = await this.store.submitGuardianVerdict({ organisationId: command.organisationId, workUnitId: verdict.workUnitId, ...(verdict.runId ? { runId: verdict.runId } : {}), actor: verdict.decidedBy, outcome: verdict.outcome, rationale: verdict.rationale.trim(), evidenceIds: verdict.evidenceIds, ...(verdict.requireVerifiedEvidence === undefined ? {} : { requireVerifiedEvidence: verdict.requireVerifiedEvidence }) });
    // The receipt carries what the Guardian was shown: how much of the cited
    // evidence canonical had actually checked. ACCEPT itself is unchanged.
    return this.withDetail(result, { evidenceVerification: result.evidenceVerification });
  }

  // -------------------------------------------------------------------------
  // Harness contract commands (PRD §3). Order is always: validate the shape,
  // take the policy decision, then write. No command reaches the store without
  // an ALLOW (PRD §2.3), and every store call is one transaction.
  // -------------------------------------------------------------------------

  async claimWorkUnit(command: ClaimWorkUnitCommand): Promise<CommandReceipt> {
    const leaseSeconds = resolveLeaseSeconds(command.leaseSeconds);
    await this.authorize("mycelium.work-unit.claim", command.organisationId, command.requestedBy, command);
    const result = await this.store.claimWorkUnit({ ...command, leaseSeconds });
    return this.withDetail(result, {
      leaseToken: result.leaseToken,
      leaseExpiresAt: result.leaseExpiresAt.toISOString(),
      workUnitStatus: result.workUnitStatus,
      idempotentReplay: result.idempotentReplay,
    });
  }

  async failWorkUnitRun(command: FailWorkUnitRunCommand): Promise<CommandReceipt> {
    assertRunFailureOutcome(command.outcome);
    if (!(RUN_FAILURE_REASON_CODES as readonly string[]).includes(command.reasonCode)) {
      throw new CommandPreconditionError(`reasonCode must be one of ${RUN_FAILURE_REASON_CODES.join(", ")}`);
    }
    this.requireText(command.reason, "run failure reason");
    assertRunReceipts(command.receipts);
    await this.authorize("mycelium.run.fail", command.organisationId, command.requestedBy, command);
    const result = await this.store.failWorkUnitRun({ ...command, reason: command.reason.trim() });
    return this.withDetail(result, {
      runId: result.runId,
      runStatus: result.runStatus,
      workUnitStatus: result.workUnitStatus,
      receiptsWritten: result.receiptsWritten,
      // The stop closes every PENDING escalation on the unit (a stopped run can
      // never answer one). An operator reading the response has to be able to
      // see that this command closed them, or the pending count drops for no
      // stated reason. Omitted rather than reported as 0 when a store does not
      // compute it: "unknown" is not "closed none".
      ...(result.escalationsClosed === undefined ? {} : { escalationsClosed: result.escalationsClosed }),
    });
  }

  async openEscalation(command: OpenEscalationCommand): Promise<CommandReceipt> {
    const question = command.question.trim();
    if (!question) throw new CommandPreconditionError("escalation question is required");
    if (question.length > ESCALATION_QUESTION_MAX_LENGTH) {
      throw new CommandPreconditionError(`escalation question must be at most ${ESCALATION_QUESTION_MAX_LENGTH} characters`);
    }
    await this.authorize("mycelium.escalation.open", command.organisationId, command.requestedBy, command);
    const result = await this.store.openEscalation({ ...command, question });
    return this.withDetail(result, {
      runId: result.runId,
      escalationId: result.escalationId,
      workUnitStatus: result.workUnitStatus,
    });
  }

  async answerEscalation(command: AnswerEscalationCommand): Promise<CommandReceipt> {
    this.requireText(command.answer, "escalation answer");
    await this.authorize("mycelium.escalation.answer", command.organisationId, command.requestedBy, command);
    // The self-answer refusal is enforced in the store transaction, where the
    // asking actor is read from the locked escalation row (PRD §3.4).
    const result = await this.store.answerEscalation({ ...command, answer: command.answer.trim() });
    return this.withDetail(result, {
      runId: result.runId,
      escalationId: result.escalationId,
      workUnitStatus: result.workUnitStatus,
      // The answer revives the lease for the worker whose run is still open, so
      // the expiry is the caller's only way to know how long it has before a
      // rival may claim the unit. Emitted as an ISO string like every other
      // `leaseExpiresAt` on this surface (claim, run/start).
      ...(result.leaseExpiresAt === undefined ? {} : { leaseExpiresAt: result.leaseExpiresAt.toISOString() }),
    });
  }

  async attachEvidence(command: AttachEvidenceCommand): Promise<CommandReceipt> {
    this.requireText(command.uri, "evidence URI");
    // Shape and verification are decided before the policy call so a malformed
    // or self-contradictory body is a 409, not an authorisation question. The
    // store repeats the check inside its transaction; this is the early refusal.
    const verification = verifyEvidenceContent({
      contentHash: command.contentHash,
      ...(command.contentBase64 === undefined ? {} : { contentBase64: command.contentBase64 }),
      ...(command.bytes === undefined ? {} : { bytes: command.bytes }),
    });
    await this.authorize("mycelium.evidence.attach", command.organisationId, command.requestedBy, command);
    const result = await this.store.attachEvidence({ ...command, contentHash: verification.contentHash });
    return this.withDetail(result, {
      runId: result.runId,
      evidenceId: result.evidenceId,
      kind: result.kind,
      contentHash: result.contentHash,
      verified: result.verified,
      idempotentReplay: result.idempotentReplay,
    });
  }

  /**
   * `verifier/attest` (000027, decision paper option (iii)).
   *
   * Shape is decided before the policy call, exactly as `attachEvidence` does:
   * a malformed hash, an unparseable `signedAt` or a signature that is not
   * base64 is refused as a precondition, never as an authorisation question.
   * The *admission* decision — is this signer a registered verifier, and does
   * the signature verify — is made in the store, inside the transaction that
   * locks the key row, because only there can the key be read and the revocation
   * race be closed.
   *
   * The command names no verifier: `requestedBy` is the signer, and canonical
   * files the attestation under that actor's id. A caller cannot attest as
   * somebody else without that somebody's private key.
   */
  async attestEvidence(command: AttestEvidenceCommand): Promise<CommandReceipt> {
    if (command.requestedBy.type !== "AGENT") {
      throw new CommandPreconditionError("only a registered AGENT verifier may attest evidence");
    }
    if (!(EVIDENCE_KINDS as readonly string[]).includes(command.artefactKind)) {
      throw new CommandPreconditionError(`artefactKind must be one of ${EVIDENCE_KINDS.join(", ")}`);
    }
    const contentHash = normaliseContentHash(command.contentHash);
    const signedAt = normaliseSignedAt(command.signedAt);
    this.requireText(command.signature, "attestation signature");
    await this.authorize("mycelium.verifier.attest", command.organisationId, command.requestedBy, command);
    const result = await this.store.attestEvidence({ ...command, contentHash, signedAt });
    return this.withDetail(result, {
      attestationId: result.attestationId,
      verifierId: result.verifierId,
      verifierKeyId: result.verifierKeyId,
      runId: result.runId,
      artefactKind: result.artefactKind,
      contentHash: result.contentHash,
      signedPayloadHash: result.signedPayloadHash,
      idempotentReplay: result.idempotentReplay,
    });
  }

  async reserveBudget(command: ReserveBudgetCommand): Promise<CommandReceipt> {
    assertReservation(command.units, command.windowSeconds);
    await this.authorize("mycelium.budget.reserve", command.organisationId, command.requestedBy, command);
    const result = await this.store.reserveBudget(command);
    return this.withDetail(result, {
      reservationId: result.reservationId,
      units: result.units,
      remainingUnits: result.remainingUnits,
      committedUnits: result.committedUnits,
      limitUnits: result.limitUnits,
    });
  }

  private async authorize(commandType: GovernedCommandType, organisationId: CreateIntentCommand["organisationId"], actor: CreateIntentCommand["requestedBy"], payload: unknown): Promise<void> {
    const decision = await this.authorizer.authorize({ commandType, organisationId, actor, payload });
    if (decision.outcome !== "ALLOW") throw new CommandDeniedError(commandType, decision.reason);
  }
  private receipt(value: { id: CommandReceipt["commandId"]; version: number; acceptedAt: Date }): CommandReceipt { return { commandId: value.id, canonicalVersion: value.version, acceptedAt: value.acceptedAt.toISOString() }; }
  /**
   * A `CommandReceipt` that also carries the command's own result
   * (`leaseToken`, `reservationId`, `idempotentReplay`, ...). `MyceliumCommandPort`
   * declares `CommandReceipt`, so these fields are attached rather than added to
   * the shared contract shape; their names are documented in HARNESS_COMMANDS.md
   * and are what the HTTP layer returns to the caller.
   */
  private withDetail(value: { id: CommandReceipt["commandId"]; version: number; acceptedAt: Date }, detail: Readonly<Record<string, unknown>>): CommandReceipt {
    return Object.assign(this.receipt(value), detail) as CommandReceipt;
  }
  private requireText(value: string, label: string): void { if (!value.trim()) throw new CommandPreconditionError(`${label} is required`); }
  private validate(result: { valid: true } | { valid: false; errors: string[] }): void { if (!result.valid) throw new CommandPreconditionError(result.errors.join("; ")); }
}
