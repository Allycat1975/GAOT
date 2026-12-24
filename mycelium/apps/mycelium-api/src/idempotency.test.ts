import type { AddressInfo } from "node:net";
import type { Server } from "node:http";
import { afterEach, describe, expect, it } from "vitest";
import type { CommandAuthorizer } from "@genesis/mycelium-control-plane";
import type { CommandReceipt, GaotHealthPort, GaotReadPort, MyceliumCommandPort } from "@genesis/mycelium-contracts";
import { createMyceliumApi, type MyceliumApiOptions } from "./http.js";
import {
  commandHash,
  type IdempotencyClaimRequest,
  type IdempotencyRecord,
  type IdempotencyScope,
  type IdempotencyStore,
} from "./idempotency.js";
import type { MyceliumActorAuthenticator } from "./supabase-auth.js";

/**
 * The two defects these tests exist for:
 *
 * 1. the receipt used to be recorded *after* `dispatch()`, so two overlapping
 *    calls with one key both executed and the loser was then answered with the
 *    winner's receipt;
 * 2. the replay path returned that receipt before `authorize()` ran, with a
 *    hash that covered only the body, so two actors could share a key and a
 *    guessed key plus a guessed organisation answered another tenant's receipt.
 */

const API_TOKEN = "x".repeat(32);
const authHeaders = { authorization: `Bearer ${API_TOKEN}`, "x-supabase-access-token": "agent-token", "content-type": "application/json" };

const readPort: GaotReadPort = {
  async getCompany() { return undefined; },
  async listWorkers() { return []; },
  async listGoals() { return []; },
  async listWorkUnits() { return []; },
  async getRun() { return undefined; },
  async listRuns() { return []; },
  async listActivity() { return []; },
  async listCosts() { return []; },
  async listEvidence() { return []; },
  async listEscalations() { return []; },
  async getEscalation() { return undefined; },
};
const healthPort: GaotHealthPort = { async inspect() { return { status: "live", observedAt: "2026-01-01T00:00:00.000Z", version: "test" }; } };

const receiptFor = (commandId: string): CommandReceipt => ({
  commandId: commandId as never,
  canonicalVersion: 1,
  acceptedAt: "2026-01-01T00:00:00.000Z",
});

/** An in-memory `mycelium.command_idempotency`, keyed like the table's primary key. */
function memoryStore(seed: IdempotencyRecord[] = []): IdempotencyStore & { readonly calls: string[] } {
  const rows = new Map<string, IdempotencyRecord>();
  const calls: string[] = [];
  const keyOf = (scope: IdempotencyScope): string => `${scope.organisationId}:${scope.actorType}:${scope.actorId}:${scope.idempotencyKey}`;
  for (const record of seed) rows.set(keyOf(record), record);
  return {
    calls,
    async claim(scope) {
      calls.push(`claim ${scope.idempotencyKey}`);
      const existing = rows.get(keyOf(scope));
      if (existing) {
        return existing.state === "COMPLETED"
          ? { outcome: "COMPLETED", record: existing }
          : { outcome: "IN_PROGRESS", record: existing };
      }
      rows.set(keyOf(scope), { ...scope, state: "IN_PROGRESS", claimedAt: new Date().toISOString() });
      return { outcome: "CLAIMED" };
    },
    async complete(scope: IdempotencyClaimRequest & { receipt: CommandReceipt }) {
      calls.push(`complete ${scope.idempotencyKey}`);
      const existing = rows.get(keyOf(scope));
      if (existing) rows.set(keyOf(scope), { ...existing, state: "COMPLETED", receipt: scope.receipt, completedAt: new Date().toISOString() });
    },
    async release(scope) {
      calls.push(`release ${scope.idempotencyKey}`);
      rows.delete(keyOf(scope));
    },
  };
}

/** A command port whose `openEscalation` records the call and answers per actor. */
function escalationPort(answer: (command: unknown) => Promise<CommandReceipt>): { port: MyceliumCommandPort; calls: unknown[] } {
  const calls: unknown[] = [];
  const port = {
    async openEscalation(command: unknown) { calls.push(command); return answer(command); },
    async answerEscalation(command: unknown) { calls.push(command); return answer(command); },
  } as unknown as MyceliumCommandPort;
  return { port, calls };
}

/** An authorizer that records what it was asked and answers with a fixed decision. */
function recordingAuthorizer(decision: { outcome: "ALLOW" } | { outcome: "DENY"; reason: string }): CommandAuthorizer & { seen: unknown[] } {
  const seen: unknown[] = [];
  return {
    seen,
    async authorize(request) { seen.push(request); return decision; },
  };
}

const agentAuthenticator: MyceliumActorAuthenticator = { async authenticate() { return { type: "AGENT", id: "worker-1" as never }; } };

/** Resolves authenticator tokens to distinct actors, to prove keys cannot be shared. */
const perTokenAuthenticator: MyceliumActorAuthenticator = {
  async authenticate(token) {
    if (token === "token-a") return { type: "AGENT", id: "worker-a" as never };
    if (token === "token-b") return { type: "AGENT", id: "worker-b" as never };
    return undefined;
  },
};

let server: Server | undefined;

async function start(options: Partial<MyceliumApiOptions> & { commandPort: MyceliumCommandPort; actorAuthenticator: MyceliumActorAuthenticator }): Promise<string> {
  server = createMyceliumApi({ readPort, healthPort, bearerToken: API_TOKEN, ...options });
  await new Promise<void>((resolve) => server?.listen(0, "127.0.0.1", () => resolve()));
  return `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
}

afterEach(async () => {
  if (!server) return;
  const closing = server;
  server = undefined;
  closing.closeAllConnections?.();
  await new Promise<void>((resolve) => closing.close(() => resolve()));
});

function deferred<T = void>(): { promise: Promise<T>; resolve: (value: T) => void } {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((settle) => { resolve = settle; });
  return { promise, resolve };
}

const escalationBody = (question = "Which ledger is canonical?"): string =>
  JSON.stringify({ organisationId: "org-1", workUnitId: "wu-1", runId: "run-1", question });

describe("idempotency key composition", () => {
  it("binds the hash to the actor identity and the command type, not just the body", () => {
    const payload = { organisationId: "org-1", workUnitId: "wu-1", question: "Which ledger?" };
    const agentA = { type: "AGENT" as const, id: "worker-a" as never };
    const agentB = { type: "AGENT" as const, id: "worker-b" as never };

    const base = commandHash({ actor: agentA, commandType: "escalation/open", payload });
    expect(commandHash({ actor: agentA, commandType: "escalation/open", payload })).toBe(base);
    // Key order is not part of the request's identity.
    expect(commandHash({ actor: agentA, commandType: "escalation/open", payload: { question: "Which ledger?", workUnitId: "wu-1", organisationId: "org-1" } })).toBe(base);
    // Another actor, or another command, is another request even with a byte-identical body.
    expect(commandHash({ actor: agentB, commandType: "escalation/open", payload })).not.toBe(base);
    expect(commandHash({ actor: agentA, commandType: "escalation/answer", payload })).not.toBe(base);
  });
});

describe("idempotency under concurrency", () => {
  it("executes once when two identical calls overlap on one key, refusing the duplicate while in flight", async () => {
    const gate = deferred();
    const entered = deferred();
    const { port, calls } = escalationPort(async (command) => {
      entered.resolve();
      await gate.promise;
      return receiptFor((command as { workUnitId: string }).workUnitId ? "esc-1" : "esc-1");
    });
    const store = memoryStore();
    const base = await start({ commandPort: port, actorAuthenticator: agentAuthenticator, idempotencyStore: store });
    const keyed = { ...authHeaders, "idempotency-key": "open-esc-concurrent" };

    // The first call claims the key and is held mid-dispatch.
    const first = fetch(`${base}/v1/commands/escalation/open`, { method: "POST", headers: keyed, body: escalationBody() });
    await entered.promise;

    // The duplicate arrives while the key is claimed: it must not execute.
    const duplicate = await fetch(`${base}/v1/commands/escalation/open`, { method: "POST", headers: keyed, body: escalationBody() });
    expect(duplicate.status).toBe(409);
    await expect(duplicate.json()).resolves.toMatchObject({ error: "idempotency_in_progress" });
    expect(calls).toHaveLength(1);

    gate.resolve();
    const accepted = await first;
    expect(accepted.status).toBe(201);
    await expect(accepted.json()).resolves.toMatchObject({ commandId: "esc-1" });
    // The effect happened exactly once, and the duplicate was never answered
    // with the winner's receipt.
    expect(calls).toHaveLength(1);
  });

  it("serves the stored receipt once the first call has completed", async () => {
    const { port, calls } = escalationPort(async () => receiptFor("esc-1"));
    const store = memoryStore();
    const base = await start({ commandPort: port, actorAuthenticator: agentAuthenticator, idempotencyStore: store });
    const keyed = { ...authHeaders, "idempotency-key": "open-esc-sequential" };

    const first = await fetch(`${base}/v1/commands/escalation/open`, { method: "POST", headers: keyed, body: escalationBody() });
    expect(first.status).toBe(201);

    const replay = await fetch(`${base}/v1/commands/escalation/open`, { method: "POST", headers: keyed, body: escalationBody() });
    expect(replay.status).toBe(200);
    await expect(replay.json()).resolves.toMatchObject({ commandId: "esc-1", idempotentReplay: true });
    expect(calls).toHaveLength(1);
  });
});

describe("idempotency is actor-scoped", () => {
  it("keeps two actors' identical keys independent, so neither replays the other's receipt", async () => {
    const { port, calls } = escalationPort(async (command) => receiptFor((command as { requestedBy: { id: string } }).requestedBy.id));
    const store = memoryStore();
    const base = await start({ commandPort: port, actorAuthenticator: perTokenAuthenticator, idempotencyStore: store });
    const key = "shared-key";
    const asActorA = { ...authHeaders, "x-supabase-access-token": "token-a", "idempotency-key": key };
    const asActorB = { ...authHeaders, "x-supabase-access-token": "token-b", "idempotency-key": key };

    const fromA = await fetch(`${base}/v1/commands/escalation/open`, { method: "POST", headers: asActorA, body: escalationBody() });
    expect(fromA.status).toBe(201);
    await expect(fromA.json()).resolves.toMatchObject({ commandId: "worker-a" });

    // The same key from another actor is another command, not a replay.
    const fromB = await fetch(`${base}/v1/commands/escalation/open`, { method: "POST", headers: asActorB, body: escalationBody() });
    expect(fromB.status).toBe(201);
    const bodyB = await fromB.json() as { commandId?: unknown; idempotentReplay?: unknown };
    expect(bodyB.commandId).toBe("worker-b");
    expect(bodyB.idempotentReplay).toBeUndefined();
    expect(calls).toHaveLength(2);

    // Each actor replays its own receipt.
    const replayB = await fetch(`${base}/v1/commands/escalation/open`, { method: "POST", headers: asActorB, body: escalationBody() });
    expect(replayB.status).toBe(200);
    await expect(replayB.json()).resolves.toMatchObject({ commandId: "worker-b", idempotentReplay: true });
    expect(calls).toHaveLength(2);
  });

  it("compares the stored command type, so a key cannot be carried to another command with a matching hash", async () => {
    const actor = { type: "AGENT" as const, id: "worker-1" as never };
    const answerPayload = { organisationId: "org-1", escalationId: "esc-1", answer: "The canonical ledger" };
    const store = memoryStore([{
      organisationId: "org-1",
      actorType: actor.type,
      actorId: actor.id,
      idempotencyKey: "carried-key",
      commandType: "escalation/open",
      // The hash of the *answer* request: the only thing separating the two is
      // the command, which the key match must therefore compare itself.
      payloadHash: commandHash({ actor, commandType: "escalation/answer", payload: answerPayload }),
      state: "COMPLETED",
      receipt: receiptFor("esc-1"),
      claimedAt: "2026-01-01T00:00:00.000Z",
      completedAt: "2026-01-01T00:00:00.000Z",
    }]);
    const { port, calls } = escalationPort(async () => receiptFor("esc-1"));
    const base = await start({ commandPort: port, actorAuthenticator: agentAuthenticator, idempotencyStore: store });

    const response = await fetch(`${base}/v1/commands/escalation/answer`, {
      method: "POST",
      headers: { ...authHeaders, "idempotency-key": "carried-key" },
      body: JSON.stringify(answerPayload),
    });

    expect(response.status).toBe(409);
    await expect(response.json()).resolves.toMatchObject({ error: "idempotency_key_reuse" });
    expect(calls).toHaveLength(0);
  });
});

describe("a replay is still authorized", () => {
  it("refuses a replay the caller could no longer make, without leaking the receipt", async () => {
    const { port, calls } = escalationPort(async () => receiptFor("esc-1"));
    const store = memoryStore();
    const denier = recordingAuthorizer({ outcome: "DENY", reason: "actor has no proven role authority in this organisation" });
    const base = await start({ commandPort: port, actorAuthenticator: agentAuthenticator, idempotencyStore: store, replayAuthorizer: denier });
    const keyed = { ...authHeaders, "idempotency-key": "open-esc-denied" };

    const first = await fetch(`${base}/v1/commands/escalation/open`, { method: "POST", headers: keyed, body: escalationBody() });
    expect(first.status).toBe(201);

    const replay = await fetch(`${base}/v1/commands/escalation/open`, { method: "POST", headers: keyed, body: escalationBody() });
    expect(replay.status).toBe(403);
    const body = await replay.json() as Record<string, unknown>;
    expect(body.error).toBe("command_denied");
    expect(body.commandId).toBeUndefined();
    expect(calls).toHaveLength(1);

    // The decision was asked about the recorded tenant, the authenticated actor
    // and the command's own policy semantics.
    expect(denier.seen).toHaveLength(1);
    expect(denier.seen[0]).toMatchObject({
      commandType: "mycelium.escalation.open",
      organisationId: "org-1",
      actor: { type: "AGENT", id: "worker-1" },
    });
  });

  it("serves the receipt when the same decision allows it", async () => {
    const { port } = escalationPort(async () => receiptFor("esc-1"));
    const store = memoryStore();
    const allower = recordingAuthorizer({ outcome: "ALLOW" });
    const base = await start({ commandPort: port, actorAuthenticator: agentAuthenticator, idempotencyStore: store, replayAuthorizer: allower });
    const keyed = { ...authHeaders, "idempotency-key": "open-esc-allowed" };

    await fetch(`${base}/v1/commands/escalation/open`, { method: "POST", headers: keyed, body: escalationBody() });
    const replay = await fetch(`${base}/v1/commands/escalation/open`, { method: "POST", headers: keyed, body: escalationBody() });

    expect(replay.status).toBe(200);
    await expect(replay.json()).resolves.toMatchObject({ commandId: "esc-1", idempotentReplay: true });
    // The command itself is never re-authorized on a replay: nothing executes,
    // so only the replay decision is asked for.
    expect(allower.seen).toHaveLength(1);
  });
});

describe("a failed command releases its claim", () => {
  it("gives the key back when the effect fails, so a genuine retry runs", async () => {
    let attempt = 0;
    const { port, calls } = escalationPort(async () => {
      attempt += 1;
      if (attempt === 1) throw new Error("canonical store unavailable");
      return receiptFor("esc-1");
    });
    const store = memoryStore();
    const base = await start({ commandPort: port, actorAuthenticator: agentAuthenticator, idempotencyStore: store });
    const keyed = { ...authHeaders, "idempotency-key": "open-esc-retry" };

    const failed = await fetch(`${base}/v1/commands/escalation/open`, { method: "POST", headers: keyed, body: escalationBody() });
    expect(failed.status).toBe(503);
    expect(store.calls).toContain("release open-esc-retry");

    const retried = await fetch(`${base}/v1/commands/escalation/open`, { method: "POST", headers: keyed, body: escalationBody() });
    expect(retried.status).toBe(201);
    await expect(retried.json()).resolves.toMatchObject({ commandId: "esc-1" });
    expect(calls).toHaveLength(2);
    expect(store.calls).toContain("complete open-esc-retry");
  });
});
