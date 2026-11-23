import express from "express";
import request from "supertest";
import { describe, expect, it, vi } from "vitest";
import type { GovernedWorkUnitCommandPort } from "../mycelium/work-unit-handoff-client.js";
import type {
  StoredWorkUnitHandoff,
  WorkUnitHandoffBody,
  WorkUnitHandoffReceiptStore,
} from "../mycelium/work-unit-handoff-receipts.js";
import { myceliumWorkUnitHandoffRoutes } from "../routes/mycelium-work-unit-handoff.js";

/**
 * The GENIE B5 handoff contract, asserted from GENIE's side.
 *
 * These tests are written against the two guards GENIE actually runs —
 * `gaot_handoff_adapter.handoff_work_unit` (adapter minimum) and
 * `receipt_validation.validate_execution_receipt` (execution evidence) — because
 * a response that satisfies only the first is the defect this route exists to
 * close. The transport is injected, so this is proof of the *contract*, not of a
 * live canonical acceptance.
 */

const ACTOR_TOKEN = "actor-token";
const LOCAL_COMPANY_ID = "gaot-company-id";
const CANONICAL_COMPANY_ID = "canonical-company-id";

type ActorOverrides = Record<string, unknown>;

const operator = {
  type: "board",
  source: "local_implicit",
  userId: "operator",
  companyIds: [LOCAL_COMPANY_ID],
  isInstanceAdmin: true,
} as const;

function packet(overrides: Record<string, unknown> = {}): Record<string, unknown> {
  return {
    contractVersions: { "genie.handoff_packet": "1:abc123", "gaot.receipt": "1:def456" },
    workUnit: {
      id: "wu-1",
      title: "Publish the approved page",
      objective: "Publish the approved TRUSTI page",
      acceptanceCriteria: "Page live",
      requestedAction: "publish",
    },
    route: { capability: "gaot-work-unit-dispatch", routeVersion: "1", capabilityRouteId: "cr-1" },
    approvedEffect: {
      action: "Publish the approved page",
      recipient: "Public TRUSTI site",
      costBudget: "No spend approved",
      reversibility: "Reversible by unpublishing",
      expectedEvidence: "Published URL and GAOT receipt",
    },
    companyId: LOCAL_COMPANY_ID,
    outcomeId: "oc-1",
    correlationId: "corr-1",
    idempotencyKey: "idem-1",
    authoritySnapshot: { status: "active", scope: { capabilities: ["gaot-work-unit-dispatch"], actions: ["publish"] } },
    criteria: [
      { key: "published", statement: "The page is live at the approved URL" },
      { key: "receipt_recorded", statement: "A canonical receipt exists" },
    ],
    requiredEvidence: [],
    approvalReference: "appr-1",
    ...overrides,
  };
}

function handoffBody(overrides: Record<string, unknown> = {}) {
  return {
    title: "Publish the approved page",
    description: "Publish the approved TRUSTI page",
    outputContract: packet(),
    ...overrides,
  };
}

/** In-memory store with the same uniqueness rule as the SQL partial index. */
function memoryStore() {
  const rows = new Map<string, StoredWorkUnitHandoff>();
  const store: WorkUnitHandoffReceiptStore & { rows: typeof rows } = {
    rows,
    async findByIdempotencyKey(companyId, idempotencyKey) {
      return rows.get(`${companyId}:${idempotencyKey}`) ?? null;
    },
    async findByCorrelation(companyId, correlationId) {
      for (const [key, row] of rows) {
        if (key.startsWith(`${companyId}:`) && row.correlationId === correlationId) return row;
      }
      return null;
    },
    async record(input) {
      const key = `${input.companyId}:${input.idempotencyKey}`;
      if (rows.has(key)) return false;
      rows.set(key, {
        body: input.body,
        correlationId: input.body.receipt.correlationId,
        recordedAt: new Date(input.body.receipt.recordedAt),
      });
      return true;
    },
  };
  return store;
}

function appFor(options: {
  actor?: ActorOverrides | null;
  store?: WorkUnitHandoffReceiptStore;
  commands?: GovernedWorkUnitCommandPort;
}) {
  const app = express();
  app.use(express.json());
  app.use((req, _res, next) => {
    (req as unknown as { actor: unknown }).actor = options.actor === null ? { type: "none" } : (options.actor ?? operator);
    next();
  });
  app.use("/api", myceliumWorkUnitHandoffRoutes({
    bindings: { canonicalCompanyId: async () => CANONICAL_COMPANY_ID },
    commands: options.commands ?? succeedingCommands(),
    receipts: options.store ?? memoryStore(),
    now: () => new Date("2026-10-27T10:00:01.000Z"),
  }));
  app.use((error: { status?: number; message?: string }, _req: express.Request, res: express.Response, _next: express.NextFunction) => {
    res.status(error.status ?? 500).json({ error: error.message });
  });
  return app;
}

function succeedingCommands(overrides: Partial<{ commandId: string; acceptedAt: string; correlationId: string }> = {}) {
  const createWorkUnit = vi.fn<GovernedWorkUnitCommandPort["createWorkUnit"]>(async () => ({
    commandId: overrides.commandId ?? "cmd-1",
    canonicalVersion: 1,
    acceptedAt: overrides.acceptedAt ?? "2026-10-27T10:00:02.000Z",
    ...(overrides.correlationId === undefined ? {} : { correlationId: overrides.correlationId }),
  }));
  return { createWorkUnit };
}

function post(app: express.Express, body: unknown, headers: Record<string, string> = {}) {
  return request(app)
    .post(`/api/mycelium/companies/${LOCAL_COMPANY_ID}/work-units`)
    .set("x-supabase-access-token", ACTOR_TOKEN)
    .set(headers)
    .send(body as object);
}

/** GENIE's adapter minimum, mirrored: the fields that make a handoff usable at all. */
function adapterAccepts(body: Record<string, unknown>): boolean {
  const receipt = body.receipt as Record<string, unknown> | undefined;
  return body.handoff === "gaot.mycelium.work-unit.create.v1"
    && typeof receipt === "object" && receipt !== null
    && typeof receipt.commandId === "string" && receipt.commandId.trim().length > 0
    && typeof receipt.canonicalVersion === "number" && receipt.canonicalVersion > 0
    && typeof receipt.acceptedAt === "string" && receipt.acceptedAt.trim().length > 0;
}

/** GENIE's receipt validator, mirrored field-for-field. */
function validatorAccepts(body: Record<string, unknown>, capability: string, correlationId: string, criterionKeys: string[]): string | null {
  const receipt = body.receipt as Record<string, unknown> | undefined;
  if (!receipt) return "RECEIPT_NOT_AN_OBJECT";
  for (const field of ["route", "correlationId", "result", "recordedAt", "evidence"]) {
    if (!(field in receipt)) return `MISSING_${field.toUpperCase()}`;
  }
  if (receipt.route !== capability) return "ROUTE_MISMATCH";
  if (receipt.correlationId !== correlationId) return "CORRELATION_MISMATCH";
  if (receipt.result !== "succeeded" && !["failed", "partial", "no_effect"].includes(String(receipt.result))) return "RESULT_INVALID";
  if (Number.isNaN(Date.parse(String(receipt.recordedAt)))) return "TIMESTAMP_INVALID";
  const evidence = receipt.evidence as unknown;
  if (!Array.isArray(evidence) || evidence.length === 0) return "EVIDENCE_MISSING";
  if (!evidence.every((item) => typeof item === "string" && item.trim())) return "EVIDENCE_INVALID";
  const linked = receipt.criterionKeys as unknown;
  if (!Array.isArray(linked)) return "CRITERION_LINKAGE_MISSING";
  const missing = criterionKeys.filter((key) => !linked.includes(key));
  if (missing.length > 0) return "CRITERION_LINKAGE_INCOMPLETE";
  return null;
}

describe("POST /api/mycelium/companies/:companyId/work-units — the receipt", () => {
  it("returns one object satisfying both GENIE guards, with all nine receipt fields", async () => {
    const commands = succeedingCommands();
    const response = await post(appFor({ commands }), handoffBody());

    expect(response.status).toBe(201);
    const body = response.body as Record<string, unknown>;
    expect(adapterAccepts(body)).toBe(true);
    expect(validatorAccepts(body, "gaot-work-unit-dispatch", "corr-1", ["published", "receipt_recorded"])).toBeNull();

    const receipt = (body as { receipt: Record<string, unknown> }).receipt;
    for (const field of ["commandId", "canonicalVersion", "acceptedAt", "route", "correlationId", "result", "recordedAt", "evidence", "criterionKeys"]) {
      expect(receipt, `receipt.${field}`).toHaveProperty(field);
    }
    expect(receipt).toMatchObject({
      commandId: "cmd-1",
      canonicalVersion: 1,
      acceptedAt: "2026-10-27T10:00:02.000Z",
      route: "gaot-work-unit-dispatch",
      correlationId: "corr-1",
      result: "succeeded",
    });
    // Every declared criterion key, in packet order — the linkage GENIE proves.
    expect(receipt.criterionKeys).toEqual(["published", "receipt_recorded"]);
    // References only: no payload, no recipient PII, no credential.
    expect(receipt.evidence).toEqual(["gaot:command:cmd-1", "gaot:correlation:corr-1"]);
    // One canonical call, carrying the canonical organisation, not the local id.
    expect(commands.createWorkUnit).toHaveBeenCalledTimes(1);
    expect(commands.createWorkUnit.mock.calls[0]![0]).toMatchObject({
      organisationId: CANONICAL_COMPANY_ID,
      title: "Publish the approved page",
    });
    // The packet is forwarded whole, byte-for-byte: nothing is dropped.
    expect(commands.createWorkUnit.mock.calls[0]![0].outputContract).toEqual(packet());
  });

  it("never reports a canonical failure as an execution", async () => {
    const commands: GovernedWorkUnitCommandPort = {
      createWorkUnit: async () => {
        throw new Error("canonical down");
      },
    };
    const response = await post(appFor({ commands }), handoffBody());
    expect(response.status).toBe(500);
    expect(response.body).not.toHaveProperty("receipt");
  });

  it("refuses a correlation the canonical service accepted under another id", async () => {
    // GAOT must never repair the echo; a receipt for a different correlation is
    // not evidence for this dispatch.
    const commands = succeedingCommands({ correlationId: "corr-other" });
    const response = await post(appFor({ commands }), handoffBody());
    expect(response.status).toBe(502);
    expect(response.body).toEqual({ error: "correlation_mismatch" });
  });
});

describe("POST /api/mycelium/companies/:companyId/work-units — refusals", () => {
  it("refuses a packet correlation that disagrees with the caller's", async () => {
    const commands = succeedingCommands();
    const response = await post(appFor({ commands }), handoffBody({ correlationId: "corr-supplied" }));
    expect(response.status).toBe(422);
    expect(response.body).toEqual({ error: "correlation_mismatch" });
    expect(commands.createWorkUnit).not.toHaveBeenCalled();
  });

  it("refuses an approved effect with no action — an undescribed approval is not authority", async () => {
    const commands = succeedingCommands();
    const response = await post(appFor({ commands }), handoffBody({
      outputContract: packet({
        approvedEffect: { action: "   ", recipient: "Public site" },
      }),
    }));
    expect(response.status).toBe(422);
    expect(response.body).toEqual({ error: "approved_effect_action_missing" });
    expect(commands.createWorkUnit).not.toHaveBeenCalled();
  });

  it("refuses a requested action the route does not support", async () => {
    const commands = succeedingCommands();
    const response = await post(appFor({ commands }), handoffBody({
      outputContract: packet({
        workUnit: { id: "wu-1", requestedAction: "intent_preview" },
      }),
    }));
    expect(response.status).toBe(422);
    expect(response.body).toEqual({ error: "unsupported_requested_action" });
    expect(commands.createWorkUnit).not.toHaveBeenCalled();
  });

  it("refuses a route that is not the capability this receipt names", async () => {
    const response = await post(appFor({}), handoffBody({
      outputContract: packet({ route: { capability: "gaot-mycelium-preview", routeVersion: "1", capabilityRouteId: "cr-1" } }),
    }));
    expect(response.status).toBe(422);
    expect(response.body).toEqual({ error: "route_capability_mismatch" });
  });

  it("refuses a contract version this build does not implement", async () => {
    const commands = succeedingCommands();
    const response = await post(appFor({ commands }), handoffBody({
      outputContract: packet({ contractVersions: { "gaot.receipt": "2:xyz" } }),
    }));
    expect(response.status).toBe(422);
    expect(response.body.error).toBe("contract_version_unsupported:gaot.receipt");
    expect(commands.createWorkUnit).not.toHaveBeenCalled();
  });

  it("refuses a malformed packet without touching the canonical service", async () => {
    const commands = succeedingCommands();
    const response = await post(appFor({ commands }), { title: "Publish", description: "Publish" });
    expect(response.status).toBe(400);
    expect(String(response.body.error)).toMatch(/^invalid_command_body/);
    expect(commands.createWorkUnit).not.toHaveBeenCalled();
  });

  it("refuses a company that is not bound to a canonical organisation", async () => {
    const app = express();
    app.use(express.json());
    app.use((req, _res, next) => {
      (req as unknown as { actor: unknown }).actor = operator;
      next();
    });
    app.use("/api", myceliumWorkUnitHandoffRoutes({
      bindings: { canonicalCompanyId: async () => null },
      commands: succeedingCommands(),
      receipts: memoryStore(),
    }));
    app.use((error: { status?: number; message?: string }, _req: express.Request, res: express.Response, _next: express.NextFunction) => {
      res.status(error.status ?? 500).json({ error: error.message });
    });
    const response = await post(app, handoffBody());
    expect(response.status).toBe(404);
    expect(response.body).toEqual({ error: "mycelium_projection_not_bound" });
  });

  it("refuses a caller with no authority for this company", async () => {
    const commands = succeedingCommands();
    // A viewer is a member, but a viewer cannot dispatch.
    const response = await post(appFor({
      commands,
      actor: {
        type: "board",
        source: "session",
        userId: "viewer",
        companyIds: [LOCAL_COMPANY_ID],
        memberships: [{ companyId: LOCAL_COMPANY_ID, status: "active", membershipRole: "viewer" }],
      },
    }), handoffBody());
    expect(response.status).toBe(403);
    expect(commands.createWorkUnit).not.toHaveBeenCalled();
  });

  it("refuses an agent key that does not act for an authorised human member", async () => {
    // `assertBoardOrAgent` would return early here; that is exactly why it is not
    // the authority check for a write.
    const commands = succeedingCommands();
    const response = await post(appFor({
      commands,
      actor: {
        type: "agent",
        source: "agent_key",
        agentId: "agent-1",
        companyId: LOCAL_COMPANY_ID,
      },
    }), handoffBody());
    expect(response.status).toBe(403);
    expect(response.body).toEqual({ error: "handoff_operator_required" });
    expect(commands.createWorkUnit).not.toHaveBeenCalled();
  });

  it("accepts an instance-admin board key that carries no company list", async () => {
    // GENIE's `GAOT_BEARER_TOKEN` is a board key; an instance-scoped key is an
    // operator for this deployment's single company.
    const commands = succeedingCommands();
    const response = await post(appFor({
      commands,
      actor: {
        type: "board",
        source: "board_key",
        userId: "board-key",
        companyIds: [],
        isInstanceAdmin: true,
      },
    }), handoffBody());
    expect(response.status).toBe(201);
    // Accepted *and* dispatched: the bypass admits the caller to the handler, it
    // does not manufacture a receipt.
    expect((response.body as { receipt: { commandId: string } }).receipt.commandId).toBe("cmd-1");
    expect(commands.createWorkUnit).toHaveBeenCalledTimes(1);
  });

  it("refuses a company-scoped board key with no company list", async () => {
    // The instance-admin rule is the only reason a key without `companyIds`
    // gets through; a session key with no company in it is still a refusal.
    const commands = succeedingCommands();
    const response = await post(appFor({
      commands,
      actor: {
        type: "board",
        source: "session",
        userId: "someone",
        companyIds: [],
      },
    }), handoffBody());
    expect(response.status).toBe(403);
    expect(commands.createWorkUnit).not.toHaveBeenCalled();
  });

  it("accepts an agent acting for an active non-viewer member", async () => {
    const commands = succeedingCommands();
    const response = await post(appFor({
      commands,
      actor: {
        type: "agent",
        source: "agent_key",
        agentId: "agent-1",
        companyId: LOCAL_COMPANY_ID,
        onBehalfOfUserId: "operator",
        onBehalfOfMemberships: [{ companyId: LOCAL_COMPANY_ID, status: "active", membershipRole: "member" }],
      },
    }), handoffBody());
    expect(response.status).toBe(201);
    expect((commands.createWorkUnit.mock.calls[0]![0].requestedBy)).toEqual({ type: "AGENT", id: "operator" });
  });
});

describe("POST /api/mycelium/companies/:companyId/work-units — idempotency", () => {
  it("replays the original receipt for a repeated key: same commandId, same recordedAt, one canonical call", async () => {
    const commands = succeedingCommands();
    const store = memoryStore();
    const app = appFor({ commands, store });

    const first = await post(app, handoffBody());
    const second = await post(app, handoffBody());

    expect(first.status).toBe(201);
    expect(second.status).toBe(200);
    const firstReceipt = first.body.receipt as { commandId: string; recordedAt: string };
    const secondReceipt = second.body.receipt as { commandId: string; recordedAt: string };
    // The observable consequence: one canonical execution and the identical
    // recordedAt. A fresh acceptance timestamp here would be the defect.
    expect(secondReceipt.commandId).toBe(firstReceipt.commandId);
    expect(secondReceipt.recordedAt).toBe(firstReceipt.recordedAt);
    expect(commands.createWorkUnit).toHaveBeenCalledTimes(1);
    // Nothing extra was persisted either.
    expect(store.rows.size).toBe(1);
  });

  it("survives a restart: a row written before the process started replays without a second call", async () => {
    const commands = succeedingCommands();
    const store = memoryStore();
    const recorded = await post(appFor({ commands, store }), handoffBody());
    expect(recorded.status).toBe(201);

    // A new app instance over the same durable rows — the restart.
    const afterRestart = await post(appFor({ commands, store }), handoffBody());
    expect(afterRestart.status).toBe(200);
    expect((afterRestart.body.receipt as { commandId: string }).commandId).toBe("cmd-1");
    expect(commands.createWorkUnit).toHaveBeenCalledTimes(1);
  });

  it("refuses the same idempotency key with a different correlation", async () => {
    const commands = succeedingCommands();
    const store = memoryStore();
    const app = appFor({ commands, store });
    await post(app, handoffBody());

    const reused = await post(app, handoffBody({
      outputContract: packet({ correlationId: "corr-2" }),
    }));
    expect(reused.status).toBe(409);
    expect(reused.body).toEqual({ error: "idempotency_key_already_used" });
    expect(commands.createWorkUnit).toHaveBeenCalledTimes(1);
  });

  it("refuses the same correlation under a different idempotency key", async () => {
    const commands = succeedingCommands();
    const store = memoryStore();
    const app = appFor({ commands, store });
    await post(app, handoffBody());

    const conflicting = await post(app, handoffBody({
      outputContract: packet({ idempotencyKey: "idem-2" }),
    }));
    expect(conflicting.status).toBe(409);
    expect(conflicting.body).toEqual({ error: "correlation_already_dispatched" });
    expect(commands.createWorkUnit).toHaveBeenCalledTimes(1);
  });

  it("does not occupy the success identity when it refuses", async () => {
    // The skill's pitfall: a refusal that writes the correlation id blocks every
    // later legitimate retry. Refuse, then retry correctly, and the retry must
    // dispatch.
    const commands = succeedingCommands();
    const store = memoryStore();
    const app = appFor({ commands, store });

    const refused = await post(app, handoffBody({
      outputContract: packet({ approvedEffect: { action: "" } }),
    }));
    expect(refused.status).toBe(422);
    expect(store.rows.size).toBe(0);

    const retried = await post(app, handoffBody());
    expect(retried.status).toBe(201);
    expect(commands.createWorkUnit).toHaveBeenCalledTimes(1);
  });
});

describe("the delivered body type stays the contract GENIE validates", () => {
  it("names the handoff GENIE's adapter requires", async () => {
    const response = await post(appFor({}), handoffBody());
    expect((response.body as WorkUnitHandoffBody).handoff).toBe("gaot.mycelium.work-unit.create.v1");
  });
});
