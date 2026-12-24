import type { AddressInfo } from "node:net";
import type { Server } from "node:http";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { CommandReceipt, GaotCanonicalId, GaotEscalationFilter, GaotEscalationView, GaotHealthPort, GaotReadPort, MyceliumCommandPort } from "@genesis/mycelium-contracts";
import {
  AttestationRefusedError,
  GovernedMyceliumCommandService,
  type CommandAuthorizer,
  type MyceliumCommandStore,
} from "@genesis/mycelium-control-plane";
import type { IdempotencyRecord, IdempotencyScope, IdempotencyStore } from "./idempotency.js";
import type { MyceliumActorAuthenticator } from "./supabase-auth.js";
import { createMyceliumApi, type MyceliumHealthPort } from "./http.js";

const companyId = "company-1" as GaotCanonicalId;
const readPort: GaotReadPort = {
  async getCompany(id) { return id === companyId ? { canonicalId: id, canonicalVersion: 1, sourceHash: "hash", observedAt: "2026-01-01T00:00:00.000Z", name: "MYCI", status: "ACTIVE" } : undefined; },
  async listWorkers() { return []; },
  async listGoals() { return []; },
  async listWorkUnits() { return []; },
  async getRun(id, runId) {
    if (id !== companyId || runId !== ("run-1" as GaotCanonicalId)) return undefined;
    return { canonicalId: runId, canonicalVersion: 2, sourceHash: "hash", observedAt: "2026-01-01T00:00:00.000Z", companyId: id, workUnitId: "wu-1" as GaotCanonicalId, workerId: "worker-1" as GaotCanonicalId, roleVersionId: "role-1" as GaotCanonicalId, status: "SUCCEEDED" };
  },
  async listRuns() { return []; },
  async listActivity() { return []; },
  async listCosts() { return []; },
  async listEvidence() { return []; },
  async listEscalations() { return []; },
  async getEscalation() { return undefined; },
};
const healthPort: GaotHealthPort = { async inspect() { return { status: "live", observedAt: "2026-01-01T00:00:00.000Z", version: "test" }; } };
let server: Server | undefined;

async function request(path: string, init: RequestInit = {}, extras: { commandPort?: MyceliumCommandPort; actorAuthenticator?: MyceliumActorAuthenticator; readPort?: GaotReadPort; healthPort?: GaotHealthPort; provisioningApprovalReference?: string; idempotencyStore?: IdempotencyStore } = {}): Promise<Response> {
  server = createMyceliumApi({ ...extras, readPort: extras.readPort ?? readPort, healthPort: extras.healthPort ?? healthPort, bearerToken: "x".repeat(32) });
  await new Promise<void>((resolve) => server?.listen(0, "127.0.0.1", resolve));
  const address = server.address() as AddressInfo;
  return fetch(`http://127.0.0.1:${address.port}${path}`, init);
}

/** An in-memory `command_idempotency` table, so replay is exercised end to end. */
function memoryIdempotencyStore(): IdempotencyStore & { readonly calls: string[] } {
  const rows = new Map<string, IdempotencyRecord>();
  const calls: string[] = [];
  const scopeOf = (scope: IdempotencyScope): string => `${scope.organisationId}:${scope.actorType}:${scope.actorId}:${scope.idempotencyKey}`;
  return {
    calls,
    async claim(scope) {
      calls.push(`claim ${scope.idempotencyKey}`);
      const existing = rows.get(scopeOf(scope));
      if (existing) {
        return existing.state === "COMPLETED" ? { outcome: "COMPLETED", record: existing } : { outcome: "IN_PROGRESS", record: existing };
      }
      rows.set(scopeOf(scope), { ...scope, state: "IN_PROGRESS", claimedAt: new Date().toISOString() });
      return { outcome: "CLAIMED" };
    },
    async complete(scope) {
      calls.push(`complete ${scope.idempotencyKey}`);
      const existing = rows.get(scopeOf(scope));
      if (existing) rows.set(scopeOf(scope), { ...existing, state: "COMPLETED", receipt: scope.receipt, completedAt: new Date().toISOString() });
    },
    async release(scope) {
      calls.push(`release ${scope.idempotencyKey}`);
      rows.delete(scopeOf(scope));
    },
  };
}

const apiToken = "x".repeat(32);
const authHeaders = { authorization: `Bearer ${apiToken}` };
const jsonHeaders = { ...authHeaders, "x-supabase-access-token": "supabase-token", "content-type": "application/json" };
const agentAuthenticator: MyceliumActorAuthenticator = { async authenticate() { return { type: "AGENT", id: "worker-1" as never }; } };

function receiptFor(commandId: string, runId?: string): CommandReceipt {
  return {
    commandId: commandId as never,
    canonicalVersion: 1,
    acceptedAt: "2026-01-01T00:00:00.000Z",
    ...(runId === undefined ? {} : { runId: runId as never }),
  };
}

/**
 * A command port that records every call and answers with one receipt. The cast
 * keeps the helper independent of which methods `MyceliumCommandPort` grows.
 */
function commandSpy(receipt: CommandReceipt = receiptFor("command-1")): { port: MyceliumCommandPort; calls: Array<{ method: string; command: unknown }> } {
  const calls: Array<{ method: string; command: unknown }> = [];
  const record = (method: string) => async (command: unknown) => { calls.push({ method, command }); return receipt; };
  const port = {
    bootstrapMembership: record("bootstrapMembership"),
    authorizeProvisioning: record("authorizeProvisioning"),
    registerWorker: record("registerWorker"),
    createWorkUnit: record("createWorkUnit"),
    startWorkUnitRun: record("startWorkUnitRun"),
    completeWorkUnitRun: record("completeWorkUnitRun"),
    createGoal: record("createGoal"),
    updateGoal: record("updateGoal"),
    achieveGoal: record("achieveGoal"),
    createIntent: record("createIntent"),
    confirmPlan: record("confirmPlan"),
    dispatchWorkUnit: record("dispatchWorkUnit"),
    submitCriticReview: record("submitCriticReview"),
    submitGuardianVerdict: record("submitGuardianVerdict"),
    claimWorkUnit: record("claimWorkUnit"),
    failWorkUnitRun: record("failWorkUnitRun"),
    openEscalation: record("openEscalation"),
    answerEscalation: record("answerEscalation"),
    attachEvidence: record("attachEvidence"),
    attestEvidence: record("attestEvidence"),
    reserveBudget: record("reserveBudget"),
  } as unknown as MyceliumCommandPort;
  return { port, calls };
}

/** A store that must not be touched: any lookup or write is recorded and then throws. */
function hostileIdempotencyStore(consulted: string[]): IdempotencyStore {
  return {
    async claim() { consulted.push("claim"); throw new Error("the idempotency store must not be consulted"); },
    async complete() { consulted.push("complete"); throw new Error("the idempotency store must not be consulted"); },
    async release() { consulted.push("release"); throw new Error("the idempotency store must not be consulted"); },
  };
}

/** A read port that records the filters it is handed (GAP-READ-FILTER). */
function filterRecordingReadPort(received: { runs: unknown[][]; evidence: unknown[][] }): GaotReadPort {
  return {
    ...readPort,
    async listRuns(company, workUnitId) { received.runs.push([company, workUnitId]); return []; },
    async listEvidence(company, workUnitId) { received.evidence.push([company, workUnitId]); return []; },
  };
}

afterEach(async () => { if (server) await new Promise<void>((resolve) => server?.close(() => resolve())); server = undefined; });

describe("Mycelium API", () => {
  it("denies a request without the canonical API token", async () => {
    const response = await request("/v1/health");
    expect(response.status).toBe(401);
  });

  it("returns a canonical company projection to an authenticated caller", async () => {
    const response = await request(`/v1/companies/${companyId}`, { headers: { authorization: `Bearer ${"x".repeat(32)}` } });
    expect(response.status).toBe(200);
    await expect(response.json()).resolves.toMatchObject({ canonicalId: companyId, name: "MYCI" });
  });

  it("rejects all mutation methods", async () => {
    const response = await request(`/v1/companies/${companyId}`, { method: "POST", headers: { authorization: `Bearer ${"x".repeat(32)}` } });
    expect(response.status).toBe(405);
  });

  it("exposes only named commands and derives the actor from the authenticator", async () => {
    const calls: unknown[] = [];
    const actor = { type: "HUMAN", id: "human-1" as never } as const;
    const commandPort = {
      async createIntent(command: unknown) { calls.push(command); return { commandId: "intent-1" as never, canonicalVersion: 1, acceptedAt: "2026-01-01T00:00:00.000Z" }; },
    } as unknown as MyceliumCommandPort;
    const actorAuthenticator: MyceliumActorAuthenticator = { async authenticate() { return actor; } };
    const response = await request("/v1/commands/intent", {
      method: "POST",
      headers: { authorization: `Bearer ${"x".repeat(32)}`, "x-supabase-access-token": "supabase-token", "content-type": "application/json" },
      body: JSON.stringify({ organisationId: "org-1", text: "Create governed work", requestedBy: { type: "AGENT", id: "spoofed" } }),
    }, { commandPort, actorAuthenticator });
    expect(response.status).toBe(201);
    expect(calls).toEqual([{ organisationId: "org-1", requestedBy: actor, text: "Create governed work" }]);
  });

  it("keeps command transport unavailable unless both command and actor ports are composed", async () => {
    const response = await request("/v1/commands/intent", { method: "POST", headers: { authorization: `Bearer ${"x".repeat(32)}` }, body: "{}" });
    expect(response.status).toBe(503);
  });

  it("keeps canonical command history available when the GAOT read port is offline", async () => {
    const calls: unknown[] = [];
    const commandPort = {
      async createIntent(command: unknown) { calls.push(command); return { commandId: "intent-2" as never, canonicalVersion: 2, acceptedAt: "2026-01-01T00:00:00.000Z" }; },
    } as unknown as MyceliumCommandPort;
    const actorAuthenticator: MyceliumActorAuthenticator = { async authenticate() { return { type: "HUMAN", id: "human-2" as never }; } };
    const offlineReadPort = { ...readPort, async getCompany() { throw new Error("GAOT unavailable"); } };
    const response = await request("/v1/commands/intent", {
      method: "POST",
      headers: { authorization: `Bearer ${"x".repeat(32)}`, "x-supabase-access-token": "supabase-token", "content-type": "application/json" },
      body: JSON.stringify({ organisationId: "org-1", text: "Persist canonically" }),
    }, { commandPort, actorAuthenticator, readPort: offlineReadPort });
    expect(response.status).toBe(201);
    expect(calls).toHaveLength(1);
  });

  it("routes governed goal commands and ignores a spoofed requestedBy actor", async () => {
    const calls: unknown[] = [];
    const actor = { type: "HUMAN" as const, id: "human-goal" as never };
    const commandPort = {
      async createGoal(command: unknown) { calls.push(command); return { commandId: "goal-1" as never, canonicalVersion: 1, acceptedAt: "2026-01-01T00:00:00.000Z" }; },
      async updateGoal(command: unknown) { calls.push(command); return { commandId: "goal-1" as never, canonicalVersion: 2, acceptedAt: "2026-01-01T00:00:00.000Z" }; },
      async achieveGoal(command: unknown) { calls.push(command); return { commandId: "goal-1" as never, canonicalVersion: 3, acceptedAt: "2026-01-01T00:00:00.000Z" }; },
    } as unknown as MyceliumCommandPort;
    const actorAuthenticator: MyceliumActorAuthenticator = { async authenticate() { return actor; } };
    const response = await request("/v1/commands/goal/create", {
      method: "POST",
      headers: { authorization: `Bearer ${"x".repeat(32)}`, "x-supabase-access-token": "supabase-token", "content-type": "application/json" },
      body: JSON.stringify({ organisationId: "org-1", title: "Ship MVP", description: "Release it", scope: "ORGANISATION", ownerActor: { type: "AGENT", id: "owner-1" }, requestedBy: { type: "AGENT", id: "spoofed" } }),
    }, { commandPort, actorAuthenticator });
    expect(response.status).toBe(201);
    expect(calls[0]).toEqual({ organisationId: "org-1", requestedBy: actor, title: "Ship MVP", description: "Release it", scope: "ORGANISATION", ownerActor: { type: "AGENT", id: "owner-1" } });
  });

  it("routes bootstrap, worker registration, and work-unit creation with the authenticated actor", async () => {
    const calls: unknown[] = [];
    const actor = { type: "HUMAN" as const, id: "human-bootstrap" as never };
    const receipt = { commandId: "created-1" as never, canonicalVersion: 1, acceptedAt: "2026-01-01T00:00:00.000Z" };
    const commandPort = {
      async bootstrapMembership(command: unknown) { calls.push(command); return receipt; },
      async authorizeProvisioning(command: unknown) { calls.push(command); return receipt; },
      async registerWorker(command: unknown) { calls.push(command); return receipt; },
      async createWorkUnit(command: unknown) { calls.push(command); return receipt; },
    } as unknown as MyceliumCommandPort;
    const actorAuthenticator: MyceliumActorAuthenticator = { async authenticate() { return actor; } };
    const headers = { authorization: `Bearer ${"x".repeat(32)}`, "x-supabase-access-token": "supabase-token", "content-type": "application/json" };

    const membership = await request("/v1/commands/membership/bootstrap", { method: "POST", headers, body: JSON.stringify({ organisationId: "org-1" }) }, { commandPort, actorAuthenticator });
    expect(membership.status).toBe(201);
    const provisioning = await request("/v1/commands/provisioning/authorize", { method: "POST", headers, body: JSON.stringify({ organisationId: "org-1", approvalReference: "guardian-live-approval-2026-09-21" }) }, { commandPort, actorAuthenticator, provisioningApprovalReference: "guardian-live-approval-2026-09-21" });
    expect(provisioning.status).toBe(201);
    const worker = await request("/v1/commands/worker/register", { method: "POST", headers, body: JSON.stringify({ organisationId: "org-1", roleVersionId: "role-1", displayName: "Executor", purpose: "Execute governed work", runtimeProfileKey: "hermes", autonomyLevel: "GUIDED" }) }, { commandPort, actorAuthenticator });
    expect(worker.status).toBe(201);
    const workUnit = await request("/v1/commands/work-unit/create", { method: "POST", headers, body: JSON.stringify({ organisationId: "org-1", title: "Operational task", description: "Complete governed production work" }) }, { commandPort, actorAuthenticator });
    expect(workUnit.status).toBe(201);

    expect(calls).toEqual([
      { organisationId: "org-1", requestedBy: actor },
      { organisationId: "org-1", requestedBy: actor, approvalReference: "guardian-live-approval-2026-09-21" },
      { organisationId: "org-1", requestedBy: actor, roleVersionId: "role-1", displayName: "Executor", purpose: "Execute governed work", runtimeProfileKey: "hermes", autonomyLevel: "GUIDED" },
      { organisationId: "org-1", requestedBy: actor, title: "Operational task", description: "Complete governed production work" },
    ]);
  });

  it("routes run start and completion with the authenticated agent and evidence", async () => {
    const calls: unknown[] = [];
    const actor = { type: "AGENT" as const, id: "worker-1" as never };
    const receipt = { commandId: "run-1" as never, canonicalVersion: 1, acceptedAt: "2026-01-01T00:00:00.000Z" };
    const commandPort = {
      async startWorkUnitRun(command: unknown) { calls.push(command); return receipt; },
      async completeWorkUnitRun(command: unknown) { calls.push(command); return receipt; },
    } as unknown as MyceliumCommandPort;
    const actorAuthenticator: MyceliumActorAuthenticator = { async authenticate() { return actor; } };
    const headers = { authorization: `Bearer ${"x".repeat(32)}`, "x-supabase-access-token": "agent-token", "content-type": "application/json" };

    const started = await request("/v1/commands/run/start", { method: "POST", headers, body: JSON.stringify({ organisationId: "org-1", workUnitId: "wu-1" }) }, { commandPort, actorAuthenticator });
    expect(started.status).toBe(201);
    const completed = await request("/v1/commands/run/complete", { method: "POST", headers, body: JSON.stringify({ organisationId: "org-1", workUnitId: "wu-1", runId: "run-1", evidence: { kind: "TEST_RESULT", uri: "https://evidence.invalid/run-1", contentHash: "a".repeat(64) } }) }, { commandPort, actorAuthenticator });
    expect(completed.status).toBe(200);
    expect(calls).toEqual([
      { organisationId: "org-1", requestedBy: actor, workUnitId: "wu-1" },
      { organisationId: "org-1", requestedBy: actor, workUnitId: "wu-1", runId: "run-1", evidence: { kind: "TEST_RESULT", uri: "https://evidence.invalid/run-1", contentHash: "a".repeat(64) } },
    ]);
  });

  // ---- idempotency, two-tier rule (arbitration A) --------------------------

  it("requires an Idempotency-Key on the six harness commands and dedupes them when it is present", async () => {
    const calls: unknown[] = [];
    const receipt = { commandId: "run-1" as never, canonicalVersion: 2, acceptedAt: "2026-01-01T00:00:00.000Z" };
    const commandPort = {
      async failWorkUnitRun(command: unknown) { calls.push(command); return receipt; },
    } as unknown as MyceliumCommandPort;
    const actorAuthenticator: MyceliumActorAuthenticator = { async authenticate() { return { type: "AGENT", id: "worker-1" as never }; } };
    const headers = { authorization: `Bearer ${"x".repeat(32)}`, "x-supabase-access-token": "agent-token", "content-type": "application/json" };
    const body = JSON.stringify({ organisationId: "org-1", workUnitId: "wu-1", runId: "run-1", outcome: "FAILED", reasonCode: "provider_error", reason: "upstream 500" });
    const store = memoryIdempotencyStore();

    const missingKey = await request("/v1/commands/run/fail", { method: "POST", headers, body }, { commandPort, actorAuthenticator, idempotencyStore: store });
    expect(missingKey.status).toBe(400);
    await expect(missingKey.json()).resolves.toMatchObject({ error: "idempotency_key_required" });
    const missingBudgetKey = await request("/v1/commands/budget/reserve", { method: "POST", headers, body }, { commandPort, actorAuthenticator, idempotencyStore: store });
    expect(missingBudgetKey.status).toBe(400);
    expect(calls).toHaveLength(0);

    const keyed = { ...headers, "idempotency-key": "fail-run-1" };
    const accepted = await request("/v1/commands/run/fail", { method: "POST", headers: keyed, body }, { commandPort, actorAuthenticator, idempotencyStore: store });
    expect(accepted.status).toBe(200);
    const replayed = await request("/v1/commands/run/fail", { method: "POST", headers: keyed, body }, { commandPort, actorAuthenticator, idempotencyStore: store });
    expect(replayed.status).toBe(200);
    await expect(replayed.json()).resolves.toMatchObject({ commandId: "run-1", idempotentReplay: true });
    expect(calls).toHaveLength(1);
  });

  it("honours an Idempotency-Key on run/complete, so a double submit writes one evidence row", async () => {
    const calls: unknown[] = [];
    const receipt = { commandId: "run-1" as never, canonicalVersion: 1, acceptedAt: "2026-01-01T00:00:00.000Z" };
    const commandPort = {
      async completeWorkUnitRun(command: unknown) { calls.push(command); return receipt; },
    } as unknown as MyceliumCommandPort;
    const actorAuthenticator: MyceliumActorAuthenticator = { async authenticate() { return { type: "AGENT", id: "worker-1" as never }; } };
    const headers = { authorization: `Bearer ${"x".repeat(32)}`, "x-supabase-access-token": "agent-token", "content-type": "application/json", "idempotency-key": "complete-run-1" };
    const body = JSON.stringify({ organisationId: "org-1", workUnitId: "wu-1", runId: "run-1", evidence: { kind: "TEST_RESULT", uri: "https://evidence.invalid/run-1", contentHash: "a".repeat(64) } });
    const store = memoryIdempotencyStore();

    const first = await request("/v1/commands/run/complete", { method: "POST", headers, body }, { commandPort, actorAuthenticator, idempotencyStore: store });
    expect(first.status).toBe(200);
    const second = await request("/v1/commands/run/complete", { method: "POST", headers, body }, { commandPort, actorAuthenticator, idempotencyStore: store });
    expect(second.status).toBe(200);
    await expect(second.json()).resolves.toMatchObject({ idempotentReplay: true });
    expect(calls).toHaveLength(1);
  });

  it("never consults the idempotency store when a legacy command carries no key", async () => {
    const calls: unknown[] = [];
    const commandPort = {
      async completeWorkUnitRun(command: unknown) { calls.push(command); return { commandId: "run-1" as never, canonicalVersion: 1, acceptedAt: "2026-01-01T00:00:00.000Z" }; },
      async dispatchWorkUnit(command: unknown) { calls.push(command); return { commandId: "wu-1" as never, canonicalVersion: 2, acceptedAt: "2026-01-01T00:00:00.000Z" }; },
    } as unknown as MyceliumCommandPort;
    const actorAuthenticator: MyceliumActorAuthenticator = { async authenticate() { return { type: "AGENT", id: "worker-1" as never }; } };
    const headers = { authorization: `Bearer ${"x".repeat(32)}`, "x-supabase-access-token": "agent-token", "content-type": "application/json" };
    const consulted: string[] = [];
    const hostileStore: IdempotencyStore = {
      async claim() { consulted.push("claim"); throw new Error("the store must not be consulted without a key"); },
      async complete() { consulted.push("complete"); throw new Error("the store must not be consulted without a key"); },
      async release() { consulted.push("release"); throw new Error("the store must not be consulted without a key"); },
    };

    const completed = await request("/v1/commands/run/complete", { method: "POST", headers, body: JSON.stringify({ organisationId: "org-1", workUnitId: "wu-1", runId: "run-1", evidence: { kind: "TEST_RESULT", uri: "https://evidence.invalid/run-1", contentHash: "a".repeat(64) } }) }, { commandPort, actorAuthenticator, idempotencyStore: hostileStore });
    expect(completed.status).toBe(200);
    const dispatched = await request("/v1/commands/work-unit/dispatch", { method: "POST", headers, body: JSON.stringify({ organisationId: "org-1", workUnitId: "wu-1", workerId: "worker-1" }) }, { commandPort, actorAuthenticator, idempotencyStore: hostileStore });
    expect(dispatched.status).toBe(200);
    expect(calls).toHaveLength(2);
    expect(consulted).toHaveLength(0);
  });

  // ---- single-run read (arbitration B) -------------------------------------

  it("reads one run through the read port without listing the company's runs", async () => {
    const runPort: GaotReadPort = { ...readPort, async listRuns() { throw new Error("the single-run route must not scan the run list"); } };
    const headers = { authorization: `Bearer ${"x".repeat(32)}` };

    const found = await request(`/v1/companies/${companyId}/runs/run-1`, { headers }, { readPort: runPort });
    expect(found.status).toBe(200);
    await expect(found.json()).resolves.toMatchObject({ canonicalId: "run-1", workUnitId: "wu-1", status: "SUCCEEDED" });

    const missing = await request(`/v1/companies/${companyId}/runs/run-2`, { headers }, { readPort: runPort });
    expect(missing.status).toBe(404);
    await expect(missing.json()).resolves.toMatchObject({ error: "run_not_found" });
  });

  // ---- gate C6: idempotency, two-tier rule (arbitration A) -----------------

  /** The six harness commands whose duplicate execution canonical cannot undo. */
  const requiredTierCommands: Array<{ wire: string; method: string; body: Record<string, unknown> }> = [
    { wire: "work-unit/claim", method: "claimWorkUnit", body: { organisationId: "org-1", workUnitId: "wu-1" } },
    { wire: "run/fail", method: "failWorkUnitRun", body: { organisationId: "org-1", workUnitId: "wu-1", runId: "run-1", outcome: "FAILED", reasonCode: "provider_error", reason: "upstream 500" } },
    { wire: "escalation/open", method: "openEscalation", body: { organisationId: "org-1", workUnitId: "wu-1", runId: "run-1", question: "Which ledger is canonical?" } },
    { wire: "escalation/answer", method: "answerEscalation", body: { organisationId: "org-1", escalationId: "esc-1", answer: "The canonical ledger" } },
    { wire: "evidence/attach", method: "attachEvidence", body: { organisationId: "org-1", workUnitId: "wu-1", runId: "run-1", kind: "MANIFEST", uri: "https://evidence.invalid/manifest.json", contentHash: "b".repeat(64) } },
    { wire: "budget/reserve", method: "reserveBudget", body: { organisationId: "org-1", workUnitId: "wu-1", windowSeconds: 18000, units: 5 } },
  ];

  it.each(requiredTierCommands)("rejects $wire without an Idempotency-Key before any effect ($method)", async ({ wire, method, body }) => {
    const spy = commandSpy();
    const consulted: string[] = [];
    const response = await request(`/v1/commands/${wire}`, {
      method: "POST",
      headers: jsonHeaders,
      body: JSON.stringify(body),
    }, { commandPort: spy.port, actorAuthenticator: agentAuthenticator, idempotencyStore: hostileIdempotencyStore(consulted) });

    expect(response.status).toBe(400);
    await expect(response.json()).resolves.toMatchObject({ error: "idempotency_key_required" });
    // No effect: the command port was never reached, and the store was never consulted.
    expect(spy.calls.filter((call) => call.method === method)).toHaveLength(0);
    expect(spy.calls).toHaveLength(0);
    expect(consulted).toHaveLength(0);
  });

  it("runs optional-tier commands unchanged with no key and never consults the store", async () => {
    const spy = commandSpy(receiptFor("cmd-1"));
    const consulted: string[] = [];
    const composed = { commandPort: spy.port, actorAuthenticator: agentAuthenticator, idempotencyStore: hostileIdempotencyStore(consulted) };

    const started = await request("/v1/commands/run/start", {
      method: "POST",
      headers: jsonHeaders,
      body: JSON.stringify({ organisationId: "org-1", workUnitId: "wu-1" }),
    }, composed);
    expect(started.status).toBe(201);
    await expect(started.json()).resolves.toMatchObject({ commandId: "cmd-1" });

    const completed = await request("/v1/commands/run/complete", {
      method: "POST",
      headers: jsonHeaders,
      body: JSON.stringify({ organisationId: "org-1", workUnitId: "wu-1", runId: "run-1", evidence: { kind: "TEST_RESULT", uri: "https://evidence.invalid/run-1", contentHash: "a".repeat(64) } }),
    }, composed);
    expect(completed.status).toBe(200);
    await expect(completed.json()).resolves.toMatchObject({ commandId: "cmd-1" });

    expect(spy.calls.map((call) => call.method)).toEqual(["startWorkUnitRun", "completeWorkUnitRun"]);
    // The header is absent, so the store is not consulted at all — that is what
    // keeps a deployment without an idempotency store working.
    expect(consulted).toHaveLength(0);
  });

  it("replays the original receipt for a repeated key with an identical payload, effecting the command once", async () => {
    const spy = commandSpy(receiptFor("esc-1"));
    const store = memoryIdempotencyStore();
    const composed = { commandPort: spy.port, actorAuthenticator: agentAuthenticator, idempotencyStore: store };
    const headers = { ...jsonHeaders, "idempotency-key": "open-esc-1" };
    const body = JSON.stringify({ organisationId: "org-1", workUnitId: "wu-1", runId: "run-1", question: "Which ledger is canonical?" });

    const first = await request("/v1/commands/escalation/open", { method: "POST", headers, body }, composed);
    expect(first.status).toBe(201);
    const firstBody = await first.json() as { idempotentReplay?: boolean };
    expect(firstBody.idempotentReplay).toBeUndefined();

    const second = await request("/v1/commands/escalation/open", { method: "POST", headers, body }, composed);
    expect(second.status).toBe(200);
    await expect(second.json()).resolves.toMatchObject({ commandId: "esc-1", idempotentReplay: true });

    expect(spy.calls).toHaveLength(1);
    expect(store.calls.filter((call) => call.startsWith("complete"))).toHaveLength(1);
  });

  it("refuses a key reused with a different payload instead of replaying someone else's receipt", async () => {
    const spy = commandSpy(receiptFor("esc-1"));
    const store = memoryIdempotencyStore();
    const composed = { commandPort: spy.port, actorAuthenticator: agentAuthenticator, idempotencyStore: store };
    const headers = { ...jsonHeaders, "idempotency-key": "open-esc-reuse" };
    const body = (question: string): string => JSON.stringify({ organisationId: "org-1", workUnitId: "wu-1", runId: "run-1", question });

    const first = await request("/v1/commands/escalation/open", { method: "POST", headers, body: body("Which ledger is canonical?") }, composed);
    expect(first.status).toBe(201);

    const reused = await request("/v1/commands/escalation/open", { method: "POST", headers, body: body("Which ledger is canonical, though?") }, composed);
    expect(reused.status).toBe(409);
    await expect(reused.json()).resolves.toMatchObject({ error: "idempotency_key_reuse" });
    expect(spy.calls).toHaveLength(1);
    expect(store.calls.filter((call) => call.startsWith("complete"))).toHaveLength(1);
  });

  it("treats a blank or whitespace Idempotency-Key as absent on both tiers", async () => {
    const spy = commandSpy(receiptFor("cmd-1"));
    const consulted: string[] = [];
    const composed = { commandPort: spy.port, actorAuthenticator: agentAuthenticator, idempotencyStore: hostileIdempotencyStore(consulted) };

    const blankOnRequired = await request("/v1/commands/evidence/attach", {
      method: "POST",
      headers: { ...jsonHeaders, "idempotency-key": "   " },
      body: JSON.stringify({ organisationId: "org-1", workUnitId: "wu-1", runId: "run-1", kind: "MANIFEST", uri: "https://evidence.invalid/manifest.json", contentHash: "b".repeat(64) }),
    }, composed);
    expect(blankOnRequired.status).toBe(400);
    await expect(blankOnRequired.json()).resolves.toMatchObject({ error: "idempotency_key_required" });
    expect(spy.calls).toHaveLength(0);
    expect(consulted).toHaveLength(0);

    const blankOnOptional = await request("/v1/commands/run/start", {
      method: "POST",
      headers: { ...jsonHeaders, "idempotency-key": " \t " },
      body: JSON.stringify({ organisationId: "org-1", workUnitId: "wu-1" }),
    }, composed);
    expect(blankOnOptional.status).toBe(201);
    expect(spy.calls).toHaveLength(1);
    expect(consulted).toHaveLength(0);
  });

  it("never answers an optional-tier caller who asked for dedupe without a store", async () => {
    const spy = commandSpy();
    const response = await request("/v1/commands/run/start", {
      method: "POST",
      headers: { ...jsonHeaders, "idempotency-key": "start-1" },
      body: JSON.stringify({ organisationId: "org-1", workUnitId: "wu-1" }),
    }, { commandPort: spy.port, actorAuthenticator: agentAuthenticator });

    expect(response.status).toBe(503);
    await expect(response.json()).resolves.toMatchObject({ error: "idempotency_store_unavailable" });
    // A silent second write is the failure the header exists to prevent.
    expect(spy.calls).toHaveLength(0);
  });

  // ---- gate C7: shape fixes (PRD §5) ---------------------------------------

  it("carries runId in the startWorkUnitRun receipt as its own field, distinct from commandId", async () => {
    const spy = commandSpy(receiptFor("command-1", "run-77"));
    const response = await request("/v1/commands/run/start", {
      method: "POST",
      headers: jsonHeaders,
      body: JSON.stringify({ organisationId: "org-1", workUnitId: "wu-1" }),
    }, { commandPort: spy.port, actorAuthenticator: agentAuthenticator });

    expect(response.status).toBe(201);
    const body = await response.json() as Record<string, unknown>;
    expect(body.commandId).toBe("command-1");
    expect(body.runId).toBe("run-77");
    expect(body.runId).not.toBe(body.commandId);
  });

  it("passes the workUnitId filter to the run list and refuses a blank filter", async () => {
    const received = { runs: [] as unknown[][], evidence: [] as unknown[][] };
    const port = filterRecordingReadPort(received);

    const filtered = await request(`/v1/companies/${companyId}/runs?workUnitId=wu-7`, { headers: authHeaders }, { readPort: port });
    expect(filtered.status).toBe(200);
    expect(received.runs).toEqual([[companyId, "wu-7"]]);

    const unfiltered = await request(`/v1/companies/${companyId}/runs`, { headers: authHeaders }, { readPort: port });
    expect(unfiltered.status).toBe(200);
    expect(received.runs[1]).toEqual([companyId, undefined]);

    const blank = await request(`/v1/companies/${companyId}/runs?workUnitId=`, { headers: authHeaders }, { readPort: port });
    expect(blank.status).toBe(400);
    await expect(blank.json()).resolves.toMatchObject({ error: "invalid_query_parameter" });
    expect(received.runs).toHaveLength(2);
  });

  it("passes the workUnitId filter to the evidence list and refuses a blank filter", async () => {
    const received = { runs: [] as unknown[][], evidence: [] as unknown[][] };
    const port = filterRecordingReadPort(received);

    const filtered = await request(`/v1/companies/${companyId}/evidence?workUnitId=wu-7`, { headers: authHeaders }, { readPort: port });
    expect(filtered.status).toBe(200);
    expect(received.evidence).toEqual([[companyId, "wu-7"]]);

    const unfiltered = await request(`/v1/companies/${companyId}/evidence`, { headers: authHeaders }, { readPort: port });
    expect(unfiltered.status).toBe(200);
    expect(received.evidence[1]).toEqual([companyId, undefined]);

    const blank = await request(`/v1/companies/${companyId}/evidence?workUnitId=%20`, { headers: authHeaders }, { readPort: port });
    expect(blank.status).toBe(400);
    await expect(blank.json()).resolves.toMatchObject({ error: "invalid_query_parameter" });
    expect(received.evidence).toHaveLength(2);
  });

  it("reads one run by id for its company and reports an unknown id as run_not_found", async () => {
    const asked: unknown[][] = [];
    const port: GaotReadPort = {
      ...readPort,
      async getRun(organisationId, runId) { asked.push([organisationId, runId]); return readPort.getRun(organisationId, runId); },
      async listRuns() { throw new Error("a single-run read must not scan the run list"); },
    };

    const found = await request(`/v1/companies/${companyId}/runs/run-1`, { headers: authHeaders }, { readPort: port });
    expect(found.status).toBe(200);
    await expect(found.json()).resolves.toMatchObject({ canonicalId: "run-1", workUnitId: "wu-1", status: "SUCCEEDED" });
    expect(asked).toEqual([[companyId, "run-1"]]);

    const missing = await request(`/v1/companies/${companyId}/runs/run-404`, { headers: authHeaders }, { readPort: port });
    expect(missing.status).toBe(404);
    await expect(missing.json()).resolves.toMatchObject({ error: "run_not_found" });
    expect(asked).toEqual([[companyId, "run-1"], [companyId, "run-404"]]);
  });

  it("exposes exactly the health fields of PRD §5 and no licence register", async () => {
    const response = await request("/v1/health", { headers: authHeaders });
    expect(response.status).toBe(200);
    const body = await response.json() as Record<string, unknown>;

    expect(Object.keys(body).sort()).toEqual(["lastRunAt", "observedAt", "pendingEscalations", "status", "unreceiptedRuns", "version"]);
    expect(Object.keys(body).some((key) => /licen[cs]e/i.test(key))).toBe(false);
    expect(body.status).toBe("live");
    expect(body.version).toBe("test");
    expect(body.observedAt).toBe("2026-01-01T00:00:00.000Z");
    expect(body.lastRunAt).toBeNull();
    expect(body.pendingEscalations).toBe(0);
    expect(body.unreceiptedRuns).toBe(0);
  });

  it("reports degraded, never a false live, when the metrics behind health are unavailable", async () => {
    const metricsDown: MyceliumHealthPort = {
      async inspect() {
        return { status: "degraded", version: "0.1.0", observedAt: "2026-01-01T00:00:00.000Z", lastRunAt: null, pendingEscalations: 0, unreceiptedRuns: 0 };
      },
    };
    const degraded = await request("/v1/health", { headers: authHeaders }, { healthPort: metricsDown });
    expect(degraded.status).toBe(200);
    const degradedBody = await degraded.json() as Record<string, unknown>;
    expect(degradedBody.status).toBe("degraded");
    expect(Object.keys(degradedBody).sort()).toEqual(["lastRunAt", "observedAt", "pendingEscalations", "status", "unreceiptedRuns", "version"]);

    // A health port that cannot answer at all must not be reported as live.
    const broken: GaotHealthPort = { async inspect() { throw new Error("metrics store unavailable"); } };
    const silenced = vi.spyOn(console, "error").mockImplementation(() => {});
    try {
      const unavailable = await request("/v1/health", { headers: authHeaders }, { healthPort: broken });
      expect(unavailable.status).toBe(503);
      await expect(unavailable.json()).resolves.toMatchObject({ error: "canonical_state_unavailable" });
    } finally {
      silenced.mockRestore();
    }
  });

  // ---- lease token fencing (E1 attack 3) ----------------------------------

  const liveLeaseToken = "00000000-0000-4000-8000-00000000000a";
  const evidenceBody = { organisationId: "org-1", workUnitId: "wu-1", runId: "run-1", kind: "MANIFEST", uri: "https://evidence.invalid/manifest.json", contentHash: "b".repeat(64) };
  const failureBody = { organisationId: "org-1", workUnitId: "wu-1", runId: "run-1", outcome: "FAILED", reasonCode: "provider_error", reason: "upstream 500" };

  it("forwards leaseToken to run/start, run/fail, escalation/open and evidence/attach", async () => {
    const spy = commandSpy(receiptFor("cmd-1"));
    const composed = { commandPort: spy.port, actorAuthenticator: agentAuthenticator, idempotencyStore: memoryIdempotencyStore() };
    const keyed = (key: string) => ({ ...jsonHeaders, "idempotency-key": key });

    const started = await request("/v1/commands/run/start", {
      method: "POST", headers: jsonHeaders,
      body: JSON.stringify({ organisationId: "org-1", workUnitId: "wu-1", leaseToken: liveLeaseToken }),
    }, composed);
    expect(started.status).toBe(201);

    const failed = await request("/v1/commands/run/fail", {
      method: "POST", headers: keyed("fail-1"),
      body: JSON.stringify({ ...failureBody, leaseToken: liveLeaseToken }),
    }, composed);
    expect(failed.status).toBe(200);

    const escalated = await request("/v1/commands/escalation/open", {
      method: "POST", headers: keyed("open-1"),
      body: JSON.stringify({ organisationId: "org-1", workUnitId: "wu-1", runId: "run-1", question: "Which ledger is canonical?", leaseToken: liveLeaseToken }),
    }, composed);
    expect(escalated.status).toBe(201);

    const attached = await request("/v1/commands/evidence/attach", {
      method: "POST", headers: keyed("attach-1"),
      body: JSON.stringify({ ...evidenceBody, leaseToken: liveLeaseToken }),
    }, composed);
    expect(attached.status).toBe(201);

    expect(spy.calls.map((call) => call.method)).toEqual(["startWorkUnitRun", "failWorkUnitRun", "openEscalation", "attachEvidence"]);
    // The store fence compares the exact string, so the router must carry it
    // verbatim — a dropped or renamed field is a command no agent can ever make.
    for (const call of spy.calls) expect(call.command).toMatchObject({ leaseToken: liveLeaseToken });
  });

  it("leaves leaseToken off the command object when the body omits it, so a HUMAN stop needs none", async () => {
    const spy = commandSpy(receiptFor("cmd-1"));
    const human: MyceliumActorAuthenticator = { async authenticate() { return { type: "HUMAN", id: "operator-1" as never }; } };
    const response = await request("/v1/commands/run/fail", {
      method: "POST", headers: { ...jsonHeaders, "idempotency-key": "fail-human-1" },
      body: JSON.stringify(failureBody),
    }, { commandPort: spy.port, actorAuthenticator: human, idempotencyStore: memoryIdempotencyStore() });

    expect(response.status).toBe(200);
    // Absent, not `leaseToken: undefined`: the command the store receives must
    // be the one the caller sent, with no invented field.
    expect(spy.calls[0]?.command).not.toHaveProperty("leaseToken");
    expect(spy.calls[0]?.command).toMatchObject({ requestedBy: { type: "HUMAN", id: "operator-1" } });
  });

  it("refuses a leaseToken that is not a string before any effect", async () => {
    const spy = commandSpy();
    const response = await request("/v1/commands/run/start", {
      method: "POST", headers: jsonHeaders,
      body: JSON.stringify({ organisationId: "org-1", workUnitId: "wu-1", leaseToken: 42 }),
    }, { commandPort: spy.port, actorAuthenticator: agentAuthenticator });

    expect(response.status).toBe(400);
    await expect(response.json()).resolves.toMatchObject({ error: "invalid_command_body" });
    expect(spy.calls).toHaveLength(0);
  });

  it("surfaces the store-issued leaseToken on the work-unit/claim response", async () => {
    // End to end on purpose: the store issues the token, the service attaches it,
    // and this route serialises it. A spy port would only prove the route copies
    // whatever it was handed — and a harness cannot present a token it never sees.
    const issuedAt = new Date("2026-01-01T00:00:00.000Z");
    const expiresAt = new Date("2026-01-01T00:15:00.000Z");
    const claimSeen: Array<{ leaseSeconds?: number }> = [];
    const store = {
      async claimWorkUnit(command: { leaseSeconds?: number }) {
        claimSeen.push({ ...(command.leaseSeconds === undefined ? {} : { leaseSeconds: command.leaseSeconds }) });
        return {
          id: "wu-1" as never,
          version: 2,
          acceptedAt: issuedAt,
          leaseToken: liveLeaseToken as never,
          leaseExpiresAt: expiresAt,
          workUnitStatus: "LEASED" as const,
          idempotentReplay: false,
        };
      },
    } as unknown as MyceliumCommandStore;
    const allow: CommandAuthorizer = { async authorize() { return { outcome: "ALLOW" }; } };
    const service = new GovernedMyceliumCommandService(allow, store);
    const idempotency = memoryIdempotencyStore();

    const response = await request("/v1/commands/work-unit/claim", {
      method: "POST", headers: { ...jsonHeaders, "idempotency-key": "claim-1" },
      body: JSON.stringify({ organisationId: "org-1", workUnitId: "wu-1" }),
    }, { commandPort: service, actorAuthenticator: agentAuthenticator, idempotencyStore: idempotency });

    expect(response.status).toBe(201);
    await expect(response.json()).resolves.toMatchObject({
      leaseToken: liveLeaseToken,
      leaseExpiresAt: expiresAt.toISOString(),
      workUnitStatus: "LEASED",
      idempotentReplay: false,
      canonicalVersion: 2,
    });
    // The service, not the router, decides the default lease length.
    expect(claimSeen).toEqual([{ leaseSeconds: 900 }]);

    // A retried claim replays the stored receipt: the token the harness already
    // holds must come back with it, or a lost response would strand the lease.
    const replayed = await request("/v1/commands/work-unit/claim", {
      method: "POST", headers: { ...jsonHeaders, "idempotency-key": "claim-1" },
      body: JSON.stringify({ organisationId: "org-1", workUnitId: "wu-1" }),
    }, { commandPort: service, actorAuthenticator: agentAuthenticator, idempotencyStore: idempotency });
    expect(replayed.status).toBe(200);
    await expect(replayed.json()).resolves.toMatchObject({ leaseToken: liveLeaseToken, idempotentReplay: true });
    expect(claimSeen).toHaveLength(1);
  });

});

/**
 * `verifier/attest` (000027). The route's job is narrow and exact: map the
 * signed body onto one command, let the service normalise and authorise it, and
 * map the two trust-root refusals to 403 with their own code. Whether the
 * signature actually verifies is the store's decision, proven in
 * `packages/mycelium-control-plane/src/verifier-attestation.test.ts`; here the
 * port is a spy and the real service composes over a store that refuses.
 */
describe("verifier/attest", () => {
  const attestationBody = {
    organisationId: "org-1",
    runId: "run-1",
    workUnitId: "wu-1",
    artefactKind: "MANIFEST",
    contentHash: "a".repeat(64),
    // 64 bytes of base64: the shape the route forwards, not a real signature.
    signature: Buffer.alloc(64, 7).toString("base64"),
    signedAt: "2026-10-27T00:00:00.000Z",
  };

  it("forwards the signed body to the port, with the signer taken from the token and no verifier field", async () => {
    const spy = commandSpy(receiptFor("attestation-1", "run-1"));
    const response = await request("/v1/commands/verifier/attest", {
      method: "POST", headers: jsonHeaders, body: JSON.stringify(attestationBody),
    }, { commandPort: spy.port, actorAuthenticator: agentAuthenticator });

    expect(response.status).toBe(201);
    // No Idempotency-Key was sent: the row is idempotent by unique constraint,
    // so this command must not demand the header the harness surface requires.
    expect(spy.calls.map((call) => call.method)).toEqual(["attestEvidence"]);
    expect(spy.calls[0]?.command).toMatchObject({
      runId: "run-1",
      workUnitId: "wu-1",
      artefactKind: "MANIFEST",
      contentHash: "a".repeat(64),
      signature: attestationBody.signature,
      signedAt: attestationBody.signedAt,
      // The authenticated actor, never a body claim.
      requestedBy: { type: "AGENT", id: "worker-1" },
    });
    expect(spy.calls[0]?.command).not.toHaveProperty("verifierId");
  });

  it("answers 403 attestation_signature_invalid when the store refuses the signature", async () => {
    const store = {
      async attestEvidence() { throw new AttestationRefusedError("attestation_signature_invalid", "the signature does not verify"); },
    } as unknown as MyceliumCommandStore;
    const service = new GovernedMyceliumCommandService({ async authorize() { return { outcome: "ALLOW" }; } }, store);

    const response = await request("/v1/commands/verifier/attest", {
      method: "POST", headers: jsonHeaders, body: JSON.stringify(attestationBody),
    }, { commandPort: service, actorAuthenticator: agentAuthenticator });

    expect(response.status).toBe(403);
    await expect(response.json()).resolves.toMatchObject({ error: "attestation_signature_invalid" });
  });

  it("answers 403 verifier_not_registered for an unknown or revoked verifier", async () => {
    const store = {
      async attestEvidence() { throw new AttestationRefusedError("verifier_not_registered", "no verifier key is registered"); },
    } as unknown as MyceliumCommandStore;
    const service = new GovernedMyceliumCommandService({ async authorize() { return { outcome: "ALLOW" }; } }, store);

    const response = await request("/v1/commands/verifier/attest", {
      method: "POST", headers: jsonHeaders, body: JSON.stringify(attestationBody),
    }, { commandPort: service, actorAuthenticator: agentAuthenticator });

    expect(response.status).toBe(403);
    await expect(response.json()).resolves.toMatchObject({ error: "verifier_not_registered" });
  });

  it("refuses a malformed body before any effect", async () => {
    const spy = commandSpy();
    const badKind = await request("/v1/commands/verifier/attest", {
      method: "POST", headers: jsonHeaders,
      body: JSON.stringify({ ...attestationBody, artefactKind: "PASS" }),
    }, { commandPort: spy.port, actorAuthenticator: agentAuthenticator });
    expect(badKind.status).toBe(400);

    const extraField = await request("/v1/commands/verifier/attest", {
      method: "POST", headers: jsonHeaders,
      body: JSON.stringify({ ...attestationBody, verifierId: "somebody-else" }),
    }, { commandPort: spy.port, actorAuthenticator: agentAuthenticator });
    expect(extraField.status).toBe(400);
    await expect(extraField.json()).resolves.toMatchObject({ error: "invalid_command_body" });

    expect(spy.calls).toHaveLength(0);
  });

  it("refuses a HUMAN signer: a human holds no registered verification key", async () => {
    const human: MyceliumActorAuthenticator = { async authenticate() { return { type: "HUMAN", id: "operator-1" as never }; } };
    // Through the real service: the actor-type rule lives there, and a spy port
    // would happily answer 201 for a caller canonical must refuse.
    const calls: string[] = [];
    const store = {
      async attestEvidence() { calls.push("attestEvidence"); throw new Error("unreachable"); },
    } as unknown as MyceliumCommandStore;
    const service = new GovernedMyceliumCommandService({ async authorize() { return { outcome: "ALLOW" }; } }, store);

    const response = await request("/v1/commands/verifier/attest", {
      method: "POST", headers: jsonHeaders, body: JSON.stringify(attestationBody),
    }, { commandPort: service, actorAuthenticator: human });

    expect(response.status).toBe(409);
    await expect(response.json()).resolves.toMatchObject({ error: "command_precondition_failed" });
    expect(calls).toEqual([]);
  });

  it("authorises a replay against mycelium.verifier.attest, not against a default allow", async () => {
    const spy = commandSpy(receiptFor("attestation-1", "run-1"));
    const seen: string[] = [];
    const replayAuthorizer: CommandAuthorizer = {
      async authorize(request) { seen.push(request.commandType); return { outcome: "ALLOW" }; },
    };
    const composed = {
      commandPort: spy.port, actorAuthenticator: agentAuthenticator,
      idempotencyStore: memoryIdempotencyStore(), replayAuthorizer,
    };
    const headers = { ...jsonHeaders, "idempotency-key": "attest-1" };

    const first = await request("/v1/commands/verifier/attest", { method: "POST", headers, body: JSON.stringify(attestationBody) }, composed);
    expect(first.status).toBe(201);
    const second = await request("/v1/commands/verifier/attest", { method: "POST", headers, body: JSON.stringify(attestationBody) }, composed);

    expect(second.status).toBe(200);
    expect(seen).toEqual(["mycelium.verifier.attest"]);
    expect(spy.calls).toHaveLength(1);
  });
});

/**
 * GAP-ESCALATION-READ. Escalations could be written (`escalation/open`,
 * `escalation/answer`) but never read, so an asking worker could not fetch the
 * answer to its own question and the harness mirrored it into a local inbox
 * file — a second source of truth for a canonical fact. These tests pin the
 * read: its shape, its tenancy, its filters, and its refusal to answer unscoped
 * or across a tenant boundary.
 */
describe("escalation reads", () => {
  const pending: GaotEscalationView = {
    escalationId: "esc-1" as GaotCanonicalId,
    companyId,
    runId: "run-1" as GaotCanonicalId,
    workUnitId: "wu-1" as GaotCanonicalId,
    status: "PENDING",
    question: "Which ledger is canonical?",
    askedAt: "2026-01-01T00:00:00.000Z",
  };
  const answered: GaotEscalationView = {
    ...pending,
    escalationId: "esc-2" as GaotCanonicalId,
    workUnitId: "wu-2" as GaotCanonicalId,
    status: "ANSWERED",
    answer: "The canonical ledger — see ADR-14",
    answeredAt: "2026-01-01T00:05:00.000Z",
    answeredByActorType: "HUMAN",
  };
  const rows = [pending, answered];

  /** A read port that applies the filters it is handed, recording every call. */
  function escalationPort(received: { lists: Array<[string, GaotEscalationFilter | undefined]>; gets: string[] }): GaotReadPort {
    return {
      ...readPort,
      async listEscalations(company, filter) {
        received.lists.push([company, filter]);
        return rows.filter((row) =>
          (filter?.workUnitId === undefined || row.workUnitId === filter.workUnitId)
          && (filter?.runId === undefined || row.runId === filter.runId)
          && (filter?.status === undefined || row.status === filter.status));
      },
      async getEscalation(company, escalationId) {
        received.gets.push(`${company}:${escalationId}`);
        return rows.find((row) => row.escalationId === escalationId);
      },
    };
  }

  /** A token bound to `organisationIds` — the only thing that authorises a tenant. */
  const authenticatorFor = (organisationIds: string[]): MyceliumActorAuthenticator => ({
    async authenticate() { return { type: "HUMAN", id: "human-1" as never }; },
    async authenticateScoped() {
      return { actor: { type: "HUMAN", id: "human-1" as never }, organisationIds: organisationIds as never[] };
    },
  });
  const scopedHeaders = { ...authHeaders, "x-supabase-access-token": "human-token" };

  it("reads a PENDING escalation with the answer absent rather than empty", async () => {
    const received = { lists: [] as Array<[string, GaotEscalationFilter | undefined]>, gets: [] as string[] };
    const response = await request(`/v1/companies/${companyId}/escalations`, { headers: scopedHeaders }, {
      readPort: escalationPort(received), actorAuthenticator: authenticatorFor([companyId]),
    });

    expect(response.status).toBe(200);
    const body = await response.json() as Array<Record<string, unknown>>;
    const row = body.find((item) => item.escalationId === "esc-1");
    expect(row).toMatchObject({ status: "PENDING", question: "Which ledger is canonical?", workUnitId: "wu-1", runId: "run-1" });
    // Absent, not "": the harness must tell "still waiting" from "answered with nothing".
    expect(row).not.toHaveProperty("answer");
    expect(row).not.toHaveProperty("answeredAt");
    expect(row).not.toHaveProperty("answeredByActorType");
    // The tenant came from the token, and it is the company that was read.
    expect(received.lists).toEqual([[companyId, {}]]);
  });

  it("shows the answer, when it was answered, and only the answering actor type", async () => {
    const received = { lists: [] as Array<[string, GaotEscalationFilter | undefined]>, gets: [] as string[] };
    const response = await request(`/v1/companies/${companyId}/escalations/esc-2`, { headers: scopedHeaders }, {
      readPort: escalationPort(received), actorAuthenticator: authenticatorFor([companyId]),
    });

    expect(response.status).toBe(200);
    const body = await response.json() as Record<string, unknown>;
    expect(body).toMatchObject({
      escalationId: "esc-2",
      status: "ANSWERED",
      answer: "The canonical ledger — see ADR-14",
      answeredAt: "2026-01-01T00:05:00.000Z",
      answeredByActorType: "HUMAN",
    });
    // Identity stays out of the projection: a worker learns a human answered,
    // never which human.
    expect(body).not.toHaveProperty("answeredByActorId");
    expect(body).not.toHaveProperty("askedByActorId");
    expect(received.gets).toEqual([`${companyId}:esc-2`]);
  });

  it("refuses a caller from another tenant without consulting the read port", async () => {
    const received = { lists: [] as Array<[string, GaotEscalationFilter | undefined]>, gets: [] as string[] };
    const port = escalationPort(received);
    const composed = { readPort: port, actorAuthenticator: authenticatorFor(["company-2"]) };

    const listed = await request(`/v1/companies/${companyId}/escalations`, { headers: scopedHeaders }, composed);
    expect(listed.status).toBe(403);
    await expect(listed.json()).resolves.toMatchObject({ error: "tenant_forbidden" });

    const single = await request(`/v1/companies/${companyId}/escalations/esc-1`, { headers: scopedHeaders }, composed);
    expect(single.status).toBe(403);

    // Not a filtered list: nothing was read at all.
    expect(received.lists).toHaveLength(0);
    expect(received.gets).toHaveLength(0);
  });

  it("fails closed when no authenticator can scope the tenant", async () => {
    const received = { lists: [] as Array<[string, GaotEscalationFilter | undefined]>, gets: [] as string[] };
    const response = await request(`/v1/companies/${companyId}/escalations`, { headers: scopedHeaders }, { readPort: escalationPort(received) });

    expect(response.status).toBe(503);
    await expect(response.json()).resolves.toMatchObject({ error: "read_tenancy_unavailable" });
    expect(received.lists).toHaveLength(0);
  });

  it("requires an actor: a valid bearer token alone is not a tenant claim", async () => {
    const received = { lists: [] as Array<[string, GaotEscalationFilter | undefined]>, gets: [] as string[] };
    const unauthenticated: MyceliumActorAuthenticator = { async authenticate() { return undefined; }, async authenticateScoped() { return undefined; } };
    const response = await request(`/v1/companies/${companyId}/escalations`, { headers: scopedHeaders }, {
      readPort: escalationPort(received), actorAuthenticator: unauthenticated,
    });

    expect(response.status).toBe(401);
    await expect(response.json()).resolves.toMatchObject({ error: "actor_unauthorized" });
    expect(received.lists).toHaveLength(0);
  });

  it("filters by workUnitId and returns only that unit's escalations", async () => {
    const received = { lists: [] as Array<[string, GaotEscalationFilter | undefined]>, gets: [] as string[] };
    const composed = { readPort: escalationPort(received), actorAuthenticator: authenticatorFor([companyId]) };

    const filtered = await request(`/v1/companies/${companyId}/escalations?workUnitId=wu-2`, { headers: scopedHeaders }, composed);
    expect(filtered.status).toBe(200);
    const body = await filtered.json() as Array<Record<string, unknown>>;
    expect(body.map((row) => row.escalationId)).toEqual(["esc-2"]);
    expect(received.lists[0]?.[1]).toEqual({ workUnitId: "wu-2" });

    // The status and run filters narrow the same way.
    const byStatus = await request(`/v1/companies/${companyId}/escalations?status=PENDING`, { headers: scopedHeaders }, composed);
    const pendingBody = await byStatus.json() as Array<Record<string, unknown>>;
    expect(pendingBody.map((row) => row.escalationId)).toEqual(["esc-1"]);
    expect(received.lists[1]?.[1]).toEqual({ status: "PENDING" });

    const byRun = await request(`/v1/companies/${companyId}/escalations?runId=run-1`, { headers: scopedHeaders }, composed);
    expect(byRun.status).toBe(200);
    expect(received.lists[2]?.[1]).toEqual({ runId: "run-1" });
  });

  it("refuses an unknown status or a blank filter instead of returning an empty list", async () => {
    const received = { lists: [] as Array<[string, GaotEscalationFilter | undefined]>, gets: [] as string[] };
    const composed = { readPort: escalationPort(received), actorAuthenticator: authenticatorFor([companyId]) };

    const badStatus = await request(`/v1/companies/${companyId}/escalations?status=OPEN`, { headers: scopedHeaders }, composed);
    expect(badStatus.status).toBe(400);
    await expect(badStatus.json()).resolves.toMatchObject({ error: "invalid_query_parameter" });

    const blank = await request(`/v1/companies/${companyId}/escalations?workUnitId=%20`, { headers: scopedHeaders }, composed);
    expect(blank.status).toBe(400);
    expect(received.lists).toHaveLength(0);
  });

  it("answers 404 escalation_not_found for an unknown escalation id", async () => {
    const received = { lists: [] as Array<[string, GaotEscalationFilter | undefined]>, gets: [] as string[] };
    const response = await request(`/v1/companies/${companyId}/escalations/esc-404`, { headers: scopedHeaders }, {
      readPort: escalationPort(received), actorAuthenticator: authenticatorFor([companyId]),
    });

    expect(response.status).toBe(404);
    await expect(response.json()).resolves.toMatchObject({ error: "escalation_not_found" });
  });
});

