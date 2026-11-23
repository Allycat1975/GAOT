import express from "express";
import request from "supertest";
import { describe, expect, it, vi } from "vitest";
import type { StoredWorkUnitHandoff, WorkUnitHandoffBody, WorkUnitHandoffReceiptStore } from "../mycelium/work-unit-handoff-receipts.js";
import type { CapabilityRegistryPort } from "../mycelium/capability-registry.js";
import { ObservationCaptureRefusal, type CapturedObservation, type ObservationCapturePort } from "../mycelium/observation-capture.js";
import type { ObservationRecord, ObservationStore } from "../mycelium/observation-store.js";
import { myceliumObservationRoutes } from "../routes/mycelium-observations.js";

/**
 * GENIE's B6 contract, asserted against what GAOT does rather than what it
 * returns.
 *
 * Every test here asserts an *observable consequence* — a fetch count, a stored
 * value, an absent row — because the defects this route exists to prevent were
 * each a green suite over the wrong assertion:
 *
 *  - "stores only fetched fields" counts the fetches and reads the row, instead
 *    of asserting that the response is well-formed.
 *  - "unconfigured refuses" asserts zero rows written, not just a 4xx.
 *  - "repeat key, one fetch" asserts the second `capturedAt` equals the first
 *    and the fetch count is still one.
 */

const LOCAL_COMPANY_ID = "gaot-company-id";
const CANONICAL_COMPANY_ID = "canonical-company-id";
const CAPABILITY = "gaot-work-unit-dispatch";

const operator = {
  type: "board",
  source: "local_implicit",
  userId: "operator",
  companyIds: [LOCAL_COMPANY_ID],
  isInstanceAdmin: true,
} as const;

function dispatchReceipt(overrides: { correlationId?: string; route?: string; result?: string } = {}): StoredWorkUnitHandoff {
  const body: WorkUnitHandoffBody = {
    handoff: "gaot.mycelium.work-unit.create.v1",
    receipt: {
      commandId: "cmd-1",
      canonicalVersion: 1,
      acceptedAt: "2026-10-27T10:00:02.000Z",
      route: overrides.route ?? CAPABILITY,
      correlationId: overrides.correlationId ?? "corr-1",
      result: (overrides.result ?? "succeeded") as WorkUnitHandoffBody["receipt"]["result"],
      recordedAt: "2026-10-27T10:00:03.000Z",
      evidence: ["gaot:command:cmd-1"],
      criterionKeys: ["published"],
    },
  };
  return { body, correlationId: body.receipt.correlationId, recordedAt: new Date(body.receipt.recordedAt) };
}

/** Only the correlations a dispatch actually accepted are readable here. */
function receiptsWith(...rows: StoredWorkUnitHandoff[]): WorkUnitHandoffReceiptStore {
  return {
    async findByIdempotencyKey() {
      return null;
    },
    async findByCorrelation(_companyId, correlationId) {
      return rows.find((row) => row.correlationId === correlationId) ?? null;
    },
    async record() {
      return true;
    },
  };
}

function memoryStore() {
  const rows = new Map<string, ObservationRecord>();
  const store: ObservationStore & { rows: typeof rows } = {
    rows,
    async findByIdempotencyKey(companyId, idempotencyKey) {
      return rows.get(`${companyId}:${idempotencyKey}`) ?? null;
    },
    async record(input) {
      const key = `${input.companyId}:${input.idempotencyKey}`;
      if (rows.has(key)) return false;
      rows.set(key, {
        correlationId: input.correlationId,
        capturedAt: input.capturedAt.toISOString(),
        url: input.url,
        title: input.title,
        statusCode: input.statusCode,
        artifacts: input.artifacts,
      });
      return true;
    },
    async count(companyId) {
      return [...rows.keys()].filter((key) => key.startsWith(`${companyId}:`)).length;
    },
  };
  return store;
}

function registry(
  declarations: Array<{ capability: string; observationEligible: boolean }> = [
    { capability: CAPABILITY, observationEligible: true },
    { capability: "gaot-browser-observation", observationEligible: true },
  ],
  overrides: Partial<{ problem: "zero_active" | "multiple_active"; inactive: Array<{ capability: string; status: string; version: number; observationEligible: boolean }> }> = {},
): CapabilityRegistryPort {
  return {
    async read() {
      if (overrides.problem) {
        return { active: null, problem: overrides.problem, inactive: overrides.inactive ?? [] };
      }
      return {
        active: { version: 1, capabilities: declarations },
        inactive: overrides.inactive ?? [],
      };
    },
  };
}

/** A capture port that returns whatever GAOT "saw", and counts calls. */
function capturePort(overrides: Partial<CapturedObservation> = {}) {
  const capture = vi.fn<ObservationCapturePort["capture"]>(async () => ({
    url: "http://127.0.0.1:3200/run/abc",
    title: "Publish report",
    statusCode: 200,
    artifacts: [{ kind: "document", uri: "gaot:artifact:1", contentHash: "sha256:aaa" }],
    ...overrides,
  }));
  return { capture };
}

function appFor(options: {
  capture?: ObservationCapturePort | null;
  store?: ObservationStore;
  receipts?: WorkUnitHandoffReceiptStore;
  registry?: CapabilityRegistryPort;
  actor?: Record<string, unknown> | null;
  now?: () => Date;
  allowedHosts?: string[];
}) {
  const app = express();
  app.use(express.json());
  app.use((req, _res, next) => {
    (req as unknown as { actor: unknown }).actor = options.actor === null ? { type: "none" } : (options.actor ?? operator);
    next();
  });
  app.use("/api", myceliumObservationRoutes({
    bindings: { canonicalCompanyId: async () => CANONICAL_COMPANY_ID },
    receipts: options.receipts ?? receiptsWith(dispatchReceipt()),
    observations: options.store ?? memoryStore(),
    registry: options.registry ?? registry(),
    capture: options.capture === undefined ? capturePort() : options.capture,
    ...(options.allowedHosts ? { allowedHosts: options.allowedHosts } : {}),
    now: options.now ?? (() => new Date("2026-10-27T10:03:11.000Z")),
  }));
  app.use((error: { status?: number; message?: string }, _req: express.Request, res: express.Response, _next: express.NextFunction) => {
    res.status(error.status ?? 500).json({ error: error.message });
  });
  return app;
}

function post(app: express.Express, body: unknown) {
  return request(app)
    .post(`/api/mycelium/companies/${LOCAL_COMPANY_ID}/observations`)
    .set("x-supabase-access-token", "actor-token")
    .send(body as object);
}

const validBody = {
  correlationId: "corr-1",
  idempotencyKey: "obs-1",
  url: "http://127.0.0.1:3200/run/abc",
  requestedAt: "2026-10-27T10:03:00.000Z",
};

describe("POST /api/mycelium/companies/:companyId/observations — the observation GAOT made", () => {
  it("stores and returns only what the fetch returned, with GAOT's capturedAt", async () => {
    const store = memoryStore();
    const capture = capturePort();
    const response = await post(appFor({ capture, store }), validBody);

    expect(response.status).toBe(201);
    // One outbound fetch, for the URL that was asked for.
    expect(capture.capture).toHaveBeenCalledTimes(1);
    expect(capture.capture.mock.calls[0]![0]).toEqual({ url: "http://127.0.0.1:3200/run/abc" });

    const body = response.body as Record<string, unknown>;
    expect(body).toMatchObject({
      route: "gaot-browser-observation",
      capability: CAPABILITY,
      observation_eligible: true,
      correlationId: "corr-1",
      url: "http://127.0.0.1:3200/run/abc",
      title: "Publish report",
      statusCode: 200,
      // GAOT's clock, not the caller's requestedAt.
      capturedAt: "2026-10-27T10:03:11.000Z",
    });
    expect(body.artifacts).toEqual([{ kind: "document", uri: "gaot:artifact:1", contentHash: "sha256:aaa" }]);

    // The row holds the captured values, and the caller's requestedAt is not the
    // capture time anywhere.
    const row = store.rows.get(`${LOCAL_COMPANY_ID}:obs-1`)!;
    expect(row).toMatchObject({
      capturedAt: "2026-10-27T10:03:11.000Z",
      title: "Publish report",
      statusCode: 200,
      url: "http://127.0.0.1:3200/run/abc",
    });
    expect(row.capturedAt).not.toBe(validBody.requestedAt);
  });

  it("refuses a pre-assembled observation instead of storing the caller's claim", async () => {
    const store = memoryStore();
    const capture = capturePort();
    // A caller sending its own title/statusCode is the defect the skill records
    // as having shipped once already on the GENIE side.
    const response = await post(appFor({ capture, store }), {
      ...validBody,
      title: "Everything is fine",
      statusCode: 200,
      artifacts: [],
    });

    expect(response.status).toBe(400);
    expect(String((response.body as { error: string }).error)).toMatch(/^invalid_observation_body:/);
    expect(capture.capture).not.toHaveBeenCalled();
    expect(await store.count(LOCAL_COMPANY_ID)).toBe(0);
  });

  it("returns the original capturedAt on a repeat key and performs no second fetch", async () => {
    const store = memoryStore();
    const capture = capturePort();
    let tick = 0;
    // A clock that advances on every read: if the repeat re-stamped capturedAt,
    // the two values would differ.
    const now = () => new Date(`2026-10-27T10:03:${String(11 + tick++).padStart(2, "0")}.000Z`);
    const app = appFor({ capture, store, now });

    const first = await post(app, validBody);
    const second = await post(app, validBody);

    expect(first.status).toBe(201);
    expect(second.status).toBe(200);
    expect(capture.capture).toHaveBeenCalledTimes(1);
    expect((second.body as { capturedAt: string }).capturedAt)
      .toBe((first.body as { capturedAt: string }).capturedAt);
    expect(await store.count(LOCAL_COMPANY_ID)).toBe(1);
  });

  it("redacts credentials that appear in the fetched URL before storing it", async () => {
    const store = memoryStore();
    const capture = capturePort({
      url: "http://127.0.0.1:3200/run/abc?access_token=super-secret&page=2",
    });
    const response = await post(appFor({ capture, store }), validBody);

    expect(response.status).toBe(201);
    const stored = store.rows.get(`${LOCAL_COMPANY_ID}:obs-1`)!;
    expect(stored.url).not.toContain("super-secret");
    expect(stored.url).toContain("access_token=REDACTED");
    expect(stored.url).toContain("page=2");
  });
});

describe("POST /api/mycelium/companies/:companyId/observations — refusals", () => {
  it("refuses with no fetch capability configured and writes no row", async () => {
    const store = memoryStore();
    const response = await post(appFor({ capture: null, store }), validBody);

    expect(response.status).toBe(424);
    expect(response.body).toEqual({ error: "observation_capture_unconfigured" });
    expect(await store.count(LOCAL_COMPANY_ID)).toBe(0);
    expect(response.body).not.toHaveProperty("capturedAt");
  });

  it("refuses a correlation with no accepted dispatch receipt", async () => {
    const store = memoryStore();
    const capture = capturePort();
    const response = await post(appFor({
      capture,
      store,
      receipts: receiptsWith(dispatchReceipt({ correlationId: "some-other-correlation" })),
    }), validBody);

    expect(response.status).toBe(409);
    expect(response.body).toEqual({ error: "observation_unlinked" });
    expect(capture.capture).not.toHaveBeenCalled();
    expect(await store.count(LOCAL_COMPANY_ID)).toBe(0);
  });

  it("refuses a correlation whose dispatch did not succeed", async () => {
    const store = memoryStore();
    const capture = capturePort();
    const response = await post(appFor({
      capture,
      store,
      receipts: receiptsWith(dispatchReceipt({ result: "failed" })),
    }), validBody);

    expect(response.status).toBe(409);
    expect(response.body).toEqual({ error: "observation_unlinked_result:failed" });
    expect(capture.capture).not.toHaveBeenCalled();
    expect(await store.count(LOCAL_COMPANY_ID)).toBe(0);
  });

  it("refuses a capability the active registry does not declare observation-eligible, by name", async () => {
    const store = memoryStore();
    const capture = capturePort();
    const response = await post(appFor({
      capture,
      store,
      registry: registry([{ capability: CAPABILITY, observationEligible: false }]),
    }), validBody);

    expect(response.status).toBe(409);
    expect(response.body).toEqual({ error: `observation_capability_not_eligible:${CAPABILITY}` });
    expect(capture.capture).not.toHaveBeenCalled();
    expect(await store.count(LOCAL_COMPANY_ID)).toBe(0);
  });

  it("refuses a capability whose only declaration sits in a retired registry version, by name", async () => {
    // The retired row still says `observationEligible: true`; that declaration
    // must not grant anything because it is not in the ACTIVE registry.
    const response = await post(appFor({
      registry: registry([], {
        inactive: [{ capability: CAPABILITY, status: "retired", version: 0, observationEligible: true }],
      }),
    }), validBody);

    expect(response.status).toBe(409);
    expect(response.body).toEqual({ error: `observation_capability_retired:${CAPABILITY}` });
  });

  it("refuses when no registry version is active, rather than inventing eligibility", async () => {
    const capture = capturePort();
    const response = await post(appFor({ capture, registry: registry([], { problem: "zero_active" }) }), validBody);

    expect(response.status).toBe(409);
    expect(response.body).toEqual({ error: "capability_registry_unavailable" });
    expect(capture.capture).not.toHaveBeenCalled();
  });

  it("refuses a URL carrying credentials, without fetching it", async () => {
    const store = memoryStore();
    const capture = capturePort();
    const response = await post(appFor({ capture, store }), {
      ...validBody,
      url: "http://user:pass@127.0.0.1:3200/run/abc",
    });

    expect(capture.capture).not.toHaveBeenCalled();
    expect(await store.count(LOCAL_COMPANY_ID)).toBe(0);
    if (response.status === 201) {
      // Unreachable if the guard holds; stated so a regression fails loudly
      // rather than silently storing a credential.
      throw new Error("credentials in a URL must not be fetched");
    }
    expect(response.status).toBe(422);
    expect(response.body).toEqual({ error: "observation_url_credentials_refused" });
  });

  it("refuses a host that is neither loopback nor allowlisted", async () => {
    const capture = capturePort();
    const response = await post(appFor({ capture }), { ...validBody, url: "https://example.com/page" });

    expect(capture.capture).not.toHaveBeenCalled();
    expect(response.status).toBe(422);
    expect(response.body).toEqual({ error: "observation_url_host_not_allowlisted:example.com" });
  });

  it("refuses a capture that reports nothing it saw, and stores nothing", async () => {
    const store = memoryStore();
    const capture = capturePort({ artifacts: [] });
    const response = await post(appFor({ capture, store }), validBody);

    expect(response.status).toBe(502);
    expect(response.body).toEqual({ error: "observation_capture_incomplete:artifacts" });
    expect(await store.count(LOCAL_COMPANY_ID)).toBe(0);
  });

  it("maps a redirect out of the allowlist to a named refusal", async () => {
    const store = memoryStore();
    const capture: ObservationCapturePort = {
      capture: async () => {
        throw new ObservationCaptureRefusal("observation_redirect_not_allowed:example.com");
      },
    };
    const response = await post(appFor({ capture, store }), validBody);

    expect(response.status).toBe(502);
    expect(response.body).toEqual({ error: "observation_redirect_not_allowed:example.com" });
    expect(await store.count(LOCAL_COMPANY_ID)).toBe(0);
  });

  it("refuses a caller with no authority for this company, and takes no identity from the body", async () => {
    const capture = capturePort();
    const response = await post(appFor({
      capture,
      actor: {
        type: "board",
        source: "session",
        userId: "viewer",
        companyIds: [LOCAL_COMPANY_ID],
        memberships: [{ companyId: LOCAL_COMPANY_ID, status: "active", membershipRole: "viewer" }],
      },
    }), { ...validBody, actorId: "someone-important" });

    expect(response.status).toBe(403);
    expect(capture.capture).not.toHaveBeenCalled();
  });
});
