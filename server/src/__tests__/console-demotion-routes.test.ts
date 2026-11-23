import { readFileSync } from "node:fs";
import express from "express";
import request from "supertest";
import { describe, expect, it, vi } from "vitest";
import type { Db } from "@paperclipai/db";
import { HttpMyceliumReadClient } from "../mycelium/client.js";
import { approvalRoutes } from "../routes/approvals.js";
import {
  CONSOLE_DEMOTED_ROUTES,
  CONSOLE_GOVERNED_SURFACES,
  consoleDemotedAuthorityRoutes,
} from "../routes/console-demotion.js";
import { myceliumCommandRoutes } from "../routes/mycelium-commands.js";
import { myceliumProjectionRoutes } from "../routes/mycelium-projections.js";
import { myceliumWorkUnitHandoffRoutes } from "../routes/mycelium-work-unit-handoff.js";
import { onboardingSeedRoutes } from "../routes/onboarding-seed.js";

/**
 * W5 console demotion guard (PRD `docs/2026-10-26-gaot-harness-prd.md` §7.3, gate G6).
 *
 * "Disabled by config does not satisfy this gate — the route must not exist."
 * So these tests do not flip an environment variable: they ask the console's own
 * demotion floor, with the legacy donor routers mounted *beneath* it, and require
 * a 404 for every removed path and a 200 for the projection reads that must survive.
 */

const token = "x".repeat(32);

const boardActor = {
  type: "board",
  source: "local_implicit",
  userId: "operator",
  companyIds: [],
  isInstanceAdmin: true,
} as const;

/**
 * The floor is mounted first, then the real donor routers — approvals,
 * mycelium commands and the onboarding seed — exactly as `app.ts` used to mount
 * them. A 404 here therefore proves precedence (the path is unreachable through
 * the console), not merely that the handler file is unused by the test.
 */
function appWithDemotedFloor() {
  const app = express();
  app.use(express.json());
  app.use((req, _res, next) => {
    (req as unknown as { actor: unknown }).actor = boardActor;
    next();
  });
  app.use("/api", consoleDemotedAuthorityRoutes());
  // Legacy donor groups that are no longer mounted by app.ts. They are mounted
  // here on purpose: if the floor ever regresses, these respond instead of 404.
  const db = {} as Db;
  app.use(
    "/api",
    approvalRoutes(db),
    myceliumCommandRoutes(
      {
        createGoal: async () => {
          throw new Error("the console must not send a canonical command");
        },
      } as never,
      { canonicalCompanyId: async () => "myci" },
      {
        record: async () => {
          throw new Error("the console must not record a command receipt");
        },
        list: async () => {
          throw new Error("the console must not list command receipts");
        },
      } as never,
    ),
    onboardingSeedRoutes(db),
  );
  app.use("/api", (_req, res) => {
    res.status(404).json({ error: "API route not found" });
  });
  return app;
}

function appWithProjectionReads() {
  const app = express();
  app.use(express.json());
  app.use((req, _res, next) => {
    (req as unknown as { actor: unknown }).actor = boardActor;
    next();
  });
  // The floor comes first, exactly as in app.ts: it must not swallow a projection.
  app.use("/api", consoleDemotedAuthorityRoutes());
  const fetchImplementation = vi.fn<typeof fetch>().mockImplementation(async (input) => {
    const url = input instanceof URL ? input : new URL(String(input));
    const path = url.pathname;
    // Collections are arrays on the canonical wire; the company projection is an
    // object. Returning the right shape proves the route is served, not the guard.
    if (/\/v1\/companies\/[^/]+\/[^/]+$/.test(path)) {
      return new Response(JSON.stringify([]), { status: 200 });
    }
    return new Response(
      JSON.stringify({
        canonicalId: "myci",
        canonicalVersion: 3,
        sourceHash: "hash",
        observedAt: "2026-10-26T00:00:00.000Z",
        name: "MYCI",
        status: "ACTIVE",
      }),
      { status: 200 },
    );
  });
  const client = new HttpMyceliumReadClient({
    baseUrl: "http://127.0.0.1:3200",
    bearerToken: token,
    fetchImplementation,
  });
  app.use(
    "/api",
    myceliumProjectionRoutes(client, {
      canonicalCompanyId: async () => "myci",
    }),
  );
  app.use(
    (error: { status?: number; message?: string }, _req: express.Request, res: express.Response, _next: express.NextFunction) => {
      res.status(error.status ?? 500).json({ error: error.message });
    },
  );
  return app;
}

/** Express 5 path params are inert for a 404 assertion; any value works. */
function concretePath(path: string) {
  return path
    .replace(":companyId", "gaot-company-id")
    .replace(":publicId", "public-trigger")
    .replace(":holdId", "hold-id")
    .replace(":id", "00000000-0000-4000-8000-000000000000")
    .replace(":action", "start");
}

describe("console demotion — donor authority paths are gone", () => {
  it.each(CONSOLE_DEMOTED_ROUTES.map((route) => [`${route.method} ${route.path}`, route] as const))(
    "%s returns 404 even with the legacy handler mounted beneath the floor",
    async (_label, route) => {
      const app = appWithDemotedFloor();
      const call =
        route.method === "GET"
          ? request(app).get(`/api${concretePath(route.path)}`)
          : request(app).post(`/api${concretePath(route.path)}`).send({});
      const response = await call;
      expect(response.status).toBe(404);
      // Same body as the app's `/api` fallback: an absent surface, not a
      // "forbidden" surface that advertises what used to be here.
      expect(response.body).toEqual({ error: "API route not found" });
    },
  );

  it("has no duplicate method+path entries, so every removed path is enumerated once", () => {
    const signatures = CONSOLE_DEMOTED_ROUTES.map((route) => `${route.method} ${route.path}`);
    expect(new Set(signatures).size).toBe(signatures.length);
  });

  it("cites an invariant and the handler line it removes for every entry", () => {
    for (const route of CONSOLE_DEMOTED_ROUTES) {
      expect(route.invariant.length).toBeGreaterThan(0);
      expect(route.surface).toMatch(/^routes\/[\w-]+\.ts:\d+$/);
    }
  });
});

describe("console demotion — projection reads still answer", () => {
  it("serves the canonical company projection", async () => {
    const response = await request(appWithProjectionReads())
      .get("/api/mycelium/companies/gaot-company-id");
    expect(response.status).toBe(200);
    expect(response.body).toMatchObject({ canonicalId: "myci", name: "MYCI" });
  });

  it("serves a collection projection (work units)", async () => {
    const response = await request(appWithProjectionReads())
      .get("/api/mycelium/companies/gaot-company-id/work-units");
    expect(response.status).toBe(200);
  });

  it("does not demote the projection namespace as a whole", async () => {
    const response = await request(appWithProjectionReads())
      .get("/api/mycelium/companies/gaot-company-id/runs");
    expect(response.status).toBe(200);
  });
});

describe("console demotion — the governed handoff is served, the rest stays removed", () => {
  /** Floor first, then the governed handoff, then the donor router it replaced. */
  function appWithGovernedHandoff() {
    const app = express();
    app.use(express.json());
    app.use((req, _res, next) => {
      (req as unknown as { actor: unknown }).actor = boardActor;
      next();
    });
    app.use("/api", consoleDemotedAuthorityRoutes());
    app.use("/api", myceliumWorkUnitHandoffRoutes({
      bindings: { canonicalCompanyId: async () => "myci" },
      commands: {
        createWorkUnit: async () => {
          throw new Error("the test must not reach the canonical service");
        },
      },
      receipts: {
        findByIdempotencyKey: async () => null,
        findByCorrelation: async () => null,
        record: async () => false,
      },
    }));
    app.use("/api", myceliumCommandRoutes(
      {
        createGoal: async () => {
          throw new Error("the console must not send a canonical command");
        },
      } as never,
      { canonicalCompanyId: async () => "myci" },
      {
        record: async () => {
          throw new Error("the console must not record a command receipt");
        },
        list: async () => {
          throw new Error("the console must not list command receipts");
        },
      } as never,
    ));
    app.use("/api", (_req, res) => {
      res.status(404).json({ error: "API route not found" });
    });
    app.use((error: { status?: number; message?: string }, _req: express.Request, res: express.Response, _next: express.NextFunction) => {
      res.status(error.status ?? 500).json({ error: error.message });
    });
    return app;
  }

  it("keeps every governed surface out of the demoted list", () => {
    const demoted = new Set(CONSOLE_DEMOTED_ROUTES.map((route) => `${route.method} ${route.path}`));
    for (const surface of CONSOLE_GOVERNED_SURFACES) {
      // A path may only leave the floor by appearing here. If it were still
      // demoted, the floor would answer the 404 before the handler ran.
      expect(demoted.has(`${surface.method} ${surface.path}`)).toBe(false);
      expect(surface.contract.length).toBeGreaterThan(0);
      expect(surface.surface).toMatch(/^routes\/[\w-]+\.ts$/);
    }
  });

  it("reaches the governed handler instead of the floor's 404 body", async () => {
    const response = await request(appWithGovernedHandoff())
      .post("/api/mycelium/companies/gaot-company-id/work-units")
      .set("x-supabase-access-token", token)
      .send({ title: "Publish", description: "Publish the approved page", outputContract: {} });
    // It answered from the governed route: a named packet refusal, not the
    // app's absence body. 404 here would mean the floor swallowed it again.
    expect(response.status).not.toBe(404);
    expect(response.body).not.toEqual({ error: "API route not found" });
    expect(String(response.body.error)).toMatch(/^invalid_command_body/);
  });

  it("still 404s the sibling command paths in the same namespace", async () => {
    for (const path of [
      "/api/mycelium/companies/gaot-company-id/goals",
      "/api/mycelium/companies/gaot-company-id/goals/preview",
      "/api/mycelium/companies/gaot-company-id/receipts",
    ]) {
      const response = await request(appWithGovernedHandoff()).post(path).send({});
      expect(response.status, path).toBe(404);
      expect(response.body).toEqual({ error: "API route not found" });
    }
  });
});

describe("console demotion — app.ts mount surface", () => {
  const source = readFileSync(new URL("../app.ts", import.meta.url), "utf8");

  it.each([
    "approvalRoutes(",
    "onboardingSeedRoutes(",
    "myceliumCommandRoutes(",
    "HttpMyceliumCommandClient(",
    "createCommandReceiptStore(",
  ])("does not mount or construct %s", (token) => {
    expect(source).not.toContain(token);
  });

  it.each([
    "consoleDemotedAuthorityRoutes()",
    "myceliumProjectionRoutes(",
    "myceliumProjectionIngestRoutes(",
    // Restored through a governed contract, not through the donor router: the
    // floor answers 404 for the demoted paths, this router answers the one
    // path GENIE's B5 gate calls.
    "myceliumWorkUnitHandoffRoutes(",
    "healthRoutes(",
    "/companies",
    "issueRoutes(",
  ])("still wires %s", (token) => {
    expect(source).toContain(token);
  });

  it("mounts the demotion floor before the first donor-bearing router", () => {
    const floor = source.indexOf("api.use(consoleDemotedAuthorityRoutes());");
    expect(floor).toBeGreaterThan(-1);
    // Mount identifiers, not `import { x }` lines: some mounts are multi-line.
    for (const mount of [
      '"/companies", companyRoutes(',
      "agentRoutes(db",
      "routineRoutes(db",
      "issueRoutes(db",
      "executionWorkspaceRoutes(db",
    ]) {
      const at = source.indexOf(mount);
      expect(at, `${mount} should be mounted after the floor`).toBeGreaterThan(floor);
    }
  });

  it("keeps the 404 floor ahead of the retained projection router", () => {
    const floor = source.indexOf("api.use(consoleDemotedAuthorityRoutes());");
    const projection = source.indexOf("api.use(myceliumProjectionRoutes(");
    expect(floor).toBeGreaterThan(-1);
    expect(projection).toBeGreaterThan(floor);
  });
});
