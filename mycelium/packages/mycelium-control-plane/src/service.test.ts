import { describe, expect, it } from "vitest";
import type { AttachEvidenceCommand, AttestEvidenceCommand, CanonicalId, MyceliumActor } from "@genesis/mycelium-contracts";
import { CommandDeniedError, CommandPreconditionError, GovernedMyceliumCommandService } from "./service.js";
import { workUnitStatusForCriticOutcome } from "./postgres-store.js";
import type { CommandAuthorizer, MyceliumCommandStore, StoredCommandReceipt, StoredPlan, StoredRun, StoredWorkUnit, StoredCriticReview, StoredGoal, StoredLeaseReceipt, StoredRunFailureReceipt, StoredEscalationReceipt, StoredEvidenceReceipt, StoredAttestationReceipt, StoredGuardianVerdictReceipt, StoredBudgetReservationReceipt } from "./ports.js";

const id = (value: string) => value as CanonicalId;
const org = id("00000000-0000-4000-8000-000000000001");
const human: MyceliumActor = { type: "HUMAN", id: id("00000000-0000-4000-8000-000000000002") };
const worker = id("00000000-0000-4000-8000-000000000003");
const planId = id("00000000-0000-4000-8000-000000000004");
const unitId = id("00000000-0000-4000-8000-000000000005");
const runId = id("00000000-0000-4000-8000-000000000006");
const receipt: StoredCommandReceipt = { id: unitId, version: 2, acceptedAt: new Date("2026-09-12T00:00:00.000Z") };

class Store implements MyceliumCommandStore {
  calls: string[] = [];
  criticInput: { outcome: "PASS" | "REVISE" | "ESCALATE" } | undefined;
  plan: StoredPlan | undefined = { id: planId, organisationId: org, status: "CONFIRMED", version: 1 };
  unit: StoredWorkUnit | undefined = { id: unitId, organisationId: org, status: "DRAFT", planId, version: 1 };
  run: StoredRun | undefined = { id: runId, organisationId: org, workUnitId: unitId, workerId: worker, status: "SUCCEEDED" };
  critic: StoredCriticReview | undefined = { workUnitId: unitId, runId, outcome: "PASS" };
  goal: StoredGoal | undefined = { id: id("00000000-0000-4000-8000-000000000009"), organisationId: org, status: "ACTIVE", title: "Goal", description: "Goal", scope: "ORGANISATION" };
  async bootstrapMembership(): Promise<StoredCommandReceipt> { this.calls.push("bootstrapMembership"); return receipt; }
  async authorizeProvisioning(): Promise<StoredCommandReceipt> { this.calls.push("authorizeProvisioning"); return receipt; }
  async registerWorker(): Promise<StoredCommandReceipt> { this.calls.push("registerWorker"); return receipt; }
  async createWorkUnit(): Promise<StoredCommandReceipt> { this.calls.push("createWorkUnit"); return receipt; }
  async startWorkUnitRun(): Promise<StoredCommandReceipt> { this.calls.push("startWorkUnitRun"); return { ...receipt, id: runId }; }
  async completeWorkUnitRun(): Promise<StoredCommandReceipt> { this.calls.push("completeWorkUnitRun"); return { ...receipt, id: runId }; }
  async createIntent(): Promise<StoredCommandReceipt> { this.calls.push("createIntent"); return receipt; }
  async createGoal(): Promise<StoredCommandReceipt> { this.calls.push("createGoal"); return receipt; }
  async getGoal(): Promise<StoredGoal | undefined> { return this.goal; }
  async updateGoal(): Promise<StoredCommandReceipt> { this.calls.push("updateGoal"); return receipt; }
  async achieveGoal(): Promise<StoredCommandReceipt> { this.calls.push("achieveGoal"); return receipt; }
  async getPlan(): Promise<StoredPlan | undefined> { return this.plan; }
  async confirmPlan(): Promise<StoredCommandReceipt> { this.calls.push("confirmPlan"); return receipt; }
  async getWorkUnit(): Promise<StoredWorkUnit | undefined> { return this.unit; }
  async dispatchWorkUnit(): Promise<StoredCommandReceipt> { this.calls.push("dispatchWorkUnit"); return receipt; }
  async getRun(): Promise<StoredRun | undefined> { return this.run; }
  async getCriticReview(): Promise<StoredCriticReview | undefined> { return this.critic; }
  async submitCriticReview(input: { outcome: "PASS" | "REVISE" | "ESCALATE" }): Promise<StoredCommandReceipt> { this.calls.push("submitCriticReview"); this.criticInput = input; return { ...receipt, id: runId }; }
  async submitGuardianVerdict(): Promise<StoredGuardianVerdictReceipt> { this.calls.push("submitGuardianVerdict"); return { ...receipt, evidenceVerification: { total: 0, verified: 0, unverified: 0, unverifiedIds: [], attested: 0, unattested: 0, unattestedIds: [] } }; }
  // Harness-contract store methods. They are exercised against PostgreSQL by
  // the harness suite; these returns keep the fake store implementable here.
  async claimWorkUnit(): Promise<StoredLeaseReceipt> { this.calls.push("claimWorkUnit"); return { ...receipt, leaseToken: id("00000000-0000-4000-8000-00000000000a"), leaseExpiresAt: new Date("2026-09-12T00:15:00.000Z"), workUnitStatus: "LEASED", idempotentReplay: false }; }
  async failWorkUnitRun(): Promise<StoredRunFailureReceipt> { this.calls.push("failWorkUnitRun"); return { ...receipt, runId, workUnitId: unitId, runStatus: "FAILED", workUnitStatus: "BLOCKED", receiptsWritten: 0 }; }
  async openEscalation(): Promise<StoredEscalationReceipt> { this.calls.push("openEscalation"); return { ...receipt, escalationId: id("00000000-0000-4000-8000-00000000000b"), runId, workUnitId: unitId, workUnitStatus: "ESCALATED" }; }
  async answerEscalation(): Promise<StoredEscalationReceipt> { this.calls.push("answerEscalation"); return { ...receipt, escalationId: id("00000000-0000-4000-8000-00000000000b"), runId, workUnitId: unitId, workUnitStatus: "LEASED" }; }
  attachCommand: AttachEvidenceCommand | undefined;
  async attachEvidence(input: AttachEvidenceCommand): Promise<StoredEvidenceReceipt> { this.calls.push("attachEvidence"); this.attachCommand = input; return { ...receipt, evidenceId: id("00000000-0000-4000-8000-00000000000c"), runId, workUnitId: unitId, kind: "MANIFEST", contentHash: "a".repeat(64), verified: false, idempotentReplay: false }; }
  attestCommand: AttestEvidenceCommand | undefined;
  async attestEvidence(input: AttestEvidenceCommand): Promise<StoredAttestationReceipt> { this.calls.push("attestEvidence"); this.attestCommand = input; return { ...receipt, attestationId: id("00000000-0000-4000-8000-00000000000e"), verifierId: "verifier-1", verifierKeyId: id("00000000-0000-4000-8000-00000000000f"), runId, workUnitId: unitId, artefactKind: "MANIFEST", contentHash: input.contentHash, signedPayloadHash: "b".repeat(64), idempotentReplay: false }; }
  async reserveBudget(): Promise<StoredBudgetReservationReceipt> { this.calls.push("reserveBudget"); return { ...receipt, reservationId: id("00000000-0000-4000-8000-00000000000d"), workUnitId: unitId, units: 1, remainingUnits: 0, committedUnits: 1, limitUnits: 1 }; }
}

const allow: CommandAuthorizer = { async authorize() { return { outcome: "ALLOW" }; } };

describe("GovernedMyceliumCommandService", () => {
  it("maps Critic outcomes without allowing a PASS to become acceptance", () => {
    expect(workUnitStatusForCriticOutcome("PASS")).toBe("AWAITING_REVIEW");
    expect(workUnitStatusForCriticOutcome("REVISE")).toBe("REVISION_REQUIRED");
    expect(workUnitStatusForCriticOutcome("ESCALATE")).toBe("ESCALATED");
  });

  it("fails closed: a denied authority decision reaches no canonical write", async () => {
    const store = new Store();
    const denied: CommandAuthorizer = { async authorize() { return { outcome: "DENY", reason: "constitution prohibits this" }; } };
    const service = new GovernedMyceliumCommandService(denied, store);
    await expect(service.createIntent({ organisationId: org, requestedBy: human, text: "Acquire source checkout" })).rejects.toBeInstanceOf(CommandDeniedError);
    expect(store.calls).toEqual([]);
  });

  it("permits only an agent to start a governed work-unit run", async () => {
    const store = new Store();
    const service = new GovernedMyceliumCommandService(allow, store);
    await expect(service.startWorkUnitRun({ organisationId: org, workUnitId: unitId, requestedBy: human })).rejects.toBeInstanceOf(CommandPreconditionError);
    const result = await service.startWorkUnitRun({ organisationId: org, workUnitId: unitId, requestedBy: { type: "AGENT", id: worker } });
    expect(store.calls).toEqual(["startWorkUnitRun"]);
    expect(result.commandId).toBe(runId);
    // GAP-RUNID: the run is named on the receipt itself. The store's run/start
    // receipt carries one id — the run's — so the two fields are the same value;
    // a client reads `runId` instead of depending on that identity.
    expect(result.runId).toBe(runId);
    expect(result.runId).toBe(result.commandId);
  });

  it("requires an agent and a SHA-256 evidence hash before completing a run", async () => {
    const store = new Store();
    const service = new GovernedMyceliumCommandService(allow, store);
    const agent: MyceliumActor = { type: "AGENT", id: worker };
    await expect(service.completeWorkUnitRun({ organisationId: org, workUnitId: unitId, runId, requestedBy: agent, evidence: { kind: "TEST_RESULT", uri: "https://evidence.invalid/result", contentHash: "not-a-hash" } })).rejects.toBeInstanceOf(CommandPreconditionError);
    const result = await service.completeWorkUnitRun({ organisationId: org, workUnitId: unitId, runId, requestedBy: agent, evidence: { kind: "TEST_RESULT", uri: " https://evidence.invalid/result ", contentHash: "A".repeat(64) } });
    expect(store.calls).toEqual(["completeWorkUnitRun"]);
    expect(result.commandId).toBe(runId);
  });

  it("requires confirmation of the canonical plan before dispatch", async () => {
    const store = new Store();
    store.plan = { ...store.plan!, status: "PREVIEW" };
    const service = new GovernedMyceliumCommandService(allow, store);
    await expect(service.dispatchWorkUnit({ organisationId: org, workUnitId: unitId, workerId: worker, requestedBy: human })).rejects.toBeInstanceOf(CommandPreconditionError);
    expect(store.calls).toEqual([]);
  });

  it("does not permit ACCEPT without an exact reviewed run", async () => {
    const store = new Store();
    const service = new GovernedMyceliumCommandService(allow, store);
    await expect(service.submitGuardianVerdict({ organisationId: org, verdict: { workUnitId: unitId, outcome: "ACCEPT", decidedBy: human, rationale: "Evidence is sufficient", evidenceIds: [] } })).rejects.toThrow("exact run");
    expect(store.calls).toEqual([]);
  });

  it("records an independent PASS review and retains the work unit for Guardian review", async () => {
    const store = new Store();
    store.unit = { ...store.unit!, status: "AWAITING_REVIEW" };
    const critic = id("00000000-0000-4000-8000-000000000008");
    const service = new GovernedMyceliumCommandService(allow, store);
    const result = await service.submitCriticReview({ organisationId: org, review: { workUnitId: unitId, runId, criticWorkerId: critic, reviewedBy: { type: "AGENT", id: critic }, outcome: "PASS", rationale: "Output matches the contract" } });
    expect(store.calls).toEqual(["submitCriticReview"]);
    expect(store.criticInput?.outcome).toBe("PASS");
    expect(result.commandId).toBe(runId);
  });

  it("fails before storage when the executor attempts to review its own run", async () => {
    const store = new Store();
    store.unit = { ...store.unit!, status: "AWAITING_REVIEW" };
    const service = new GovernedMyceliumCommandService(allow, store);
    await expect(service.submitCriticReview({ organisationId: org, review: { workUnitId: unitId, runId, criticWorkerId: worker, reviewedBy: { type: "AGENT", id: worker }, outcome: "REVISE", rationale: "Independent review cannot be self-assigned" } })).rejects.toThrow("executor cannot review");
    expect(store.calls).toEqual([]);
  });

  it("fails closed when policy denies a Critic review", async () => {
    const store = new Store();
    store.unit = { ...store.unit!, status: "AWAITING_REVIEW" };
    const critic = id("00000000-0000-4000-8000-000000000008");
    const denied: CommandAuthorizer = { async authorize() { return { outcome: "REQUIRE_APPROVAL", reason: "reviewer authority required" }; } };
    const service = new GovernedMyceliumCommandService(denied, store);
    await expect(service.submitCriticReview({ organisationId: org, review: { workUnitId: unitId, runId, criticWorkerId: critic, reviewedBy: { type: "AGENT", id: critic }, outcome: "ESCALATE", rationale: "Needs a human decision" } })).rejects.toBeInstanceOf(CommandDeniedError);
    expect(store.calls).toEqual([]);
  });

  it("accepts an attributable Guardian verdict only after policy and lifecycle checks", async () => {
    const store = new Store();
    store.unit = { ...store.unit!, status: "AWAITING_REVIEW" };
    const service = new GovernedMyceliumCommandService(allow, store);
    const result = await service.submitGuardianVerdict({ organisationId: org, verdict: { workUnitId: unitId, runId, outcome: "ACCEPT", decidedBy: human, rationale: "Evidence is sufficient", evidenceIds: [id("00000000-0000-4000-8000-000000000007")] } });
    expect(store.calls).toEqual(["submitGuardianVerdict"]);
    expect(result).toEqual({
      commandId: unitId,
      canonicalVersion: 2,
      acceptedAt: "2026-09-12T00:00:00.000Z",
      // The verdict carries what the Guardian was shown about the evidence it
      // cited; ACCEPT itself is unchanged by it.
      evidenceVerification: { total: 0, verified: 0, unverified: 0, unverifiedIds: [], attested: 0, unattested: 0, unattestedIds: [] },
    });
  });

  it("rejects Guardian acceptance when the exact run has no independent Critic PASS", async () => {
    const store = new Store();
    store.unit = { ...store.unit!, status: "AWAITING_REVIEW" };
    store.critic = undefined;
    const service = new GovernedMyceliumCommandService(allow, store);
    await expect(service.submitGuardianVerdict({ organisationId: org, verdict: { workUnitId: unitId, runId, outcome: "ACCEPT", decidedBy: human, rationale: "Evidence is sufficient", evidenceIds: [id("00000000-0000-4000-8000-000000000007")] } })).rejects.toThrow("independent Critic PASS");
    expect(store.calls).toEqual([]);
  });

  it("forwards evidence/attach's lease token to the store, where the fence reads it", async () => {
    // The token is the whole fence on a RUNNING run (`assertEvidenceAttachmentAuthority`
    // -> `assertLeaseToken`), and it reaches the store only because the command type
    // carries it and the service spreads the command rather than rebuilding it. If
    // either changes, this drops silently and the fence falls open — so assert the
    // value arrives, not just that the call happened.
    const store = new Store();
    const service = new GovernedMyceliumCommandService(allow, store);
    const leaseToken = id("00000000-0000-4000-8000-00000000000e");
    await service.attachEvidence({
      organisationId: org,
      workUnitId: unitId,
      runId,
      kind: "MANIFEST",
      uri: "s3://evidence.invalid/manifest.json",
      contentHash: "a".repeat(64),
      leaseToken,
      requestedBy: { type: "AGENT", id: worker },
    });
    expect(store.calls).toEqual(["attachEvidence"]);
    expect(store.attachCommand?.leaseToken).toBe(leaseToken);
  });
});
