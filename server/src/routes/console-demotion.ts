import { Router, type NextFunction, type Request, type Response } from "express";

/**
 * Console demotion floor (PRD `docs/2026-10-26-gaot-harness-prd.md` §7.1/§7.3).
 *
 * The GAOT fork is a presentation app. These paths are the donor authority it
 * must not expose: heartbeat dispatch, approval acceptance, agent runtime
 * spawn, donor issue/worktree creation, canonical commands, and donor company
 * creation. The handler modules still exist in the tree — deleting them is a
 * separate, reviewed change (see
 * `doc/genesis/CONSOLE_DEMOTION_INVENTORY_2026-10-26.md` §3) — but the console
 * must not route to them.
 *
 * This router is mounted ahead of every retained router that still contains
 * one of these handlers. It answers with the app's own `/api` fallback body so
 * a caller cannot tell "removed" from "never existed", and it is deliberately
 * unconditional: no feature flag, no environment variable, no database read.
 * "Disabled by config" does not satisfy §7.3.
 *
 * When a handler is deleted, delete its entry here in the same commit.
 */
export type ConsoleDemotedRoute = {
  readonly method: "GET" | "POST";
  /** Express path, relative to the `/api` mount. */
  readonly path: string;
  /** The demotion group from PRD §7.1. */
  readonly group:
    | "heartbeat-dispatch"
    | "approvals"
    | "issue-worktree-creation"
    | "mycelium-commands"
    | "company-onboarding";
  /** Where the handler lived before deletion; cited so the follow-up can find it. */
  readonly surface: string;
  /** The invariant this surface violates (`FORK_BOUNDARY.md:19-26`, PRD §3.1). */
  readonly invariant: string;
};

export const CONSOLE_DEMOTED_ROUTES: readonly ConsoleDemotedRoute[] = [
  // Invariant 5 — heartbeat processing cannot dispatch Mycelium work.
  {
    method: "POST",
    path: "/agents/:id/wakeup",
    group: "heartbeat-dispatch",
    surface: "routes/agents.ts:5611",
    invariant: "5",
  },
  {
    method: "POST",
    path: "/agents/:id/heartbeat/invoke",
    group: "heartbeat-dispatch",
    surface: "routes/agents.ts:5618",
    invariant: "5",
  },
  {
    method: "POST",
    path: "/routines/:id/run",
    group: "heartbeat-dispatch",
    surface: "routes/routines.ts:629",
    invariant: "5, 9",
  },
  {
    method: "POST",
    path: "/routine-triggers/public/:publicId/fire",
    group: "heartbeat-dispatch",
    surface: "routes/routines.ts:656",
    invariant: "5, 9",
  },
  {
    method: "POST",
    path: "/issues/:id/checkout",
    group: "heartbeat-dispatch",
    surface: "routes/issues.ts:14883",
    invariant: "5, 9",
  },

  // Invariant 6 — approval cannot substitute for Guardian acceptance.
  {
    method: "GET",
    path: "/companies/:companyId/approvals",
    group: "approvals",
    surface: "routes/approvals.ts:205",
    invariant: "6",
  },
  {
    method: "POST",
    path: "/companies/:companyId/approvals",
    group: "approvals",
    surface: "routes/approvals.ts:222",
    invariant: "6",
  },
  {
    method: "GET",
    path: "/approvals/:id",
    group: "approvals",
    surface: "routes/approvals.ts:214",
    invariant: "6",
  },
  {
    method: "GET",
    path: "/approvals/:id/issues",
    group: "approvals",
    surface: "routes/approvals.ts:277",
    invariant: "6",
  },
  {
    method: "POST",
    path: "/approvals/:id/approve",
    group: "approvals",
    surface: "routes/approvals.ts:286",
    invariant: "6, 3",
  },
  {
    method: "POST",
    path: "/approvals/:id/reject",
    group: "approvals",
    surface: "routes/approvals.ts:402",
    invariant: "6",
  },
  {
    method: "POST",
    path: "/approvals/:id/request-revision",
    group: "approvals",
    surface: "routes/approvals.ts:437",
    invariant: "6",
  },
  {
    method: "POST",
    path: "/approvals/:id/resubmit",
    group: "approvals",
    surface: "routes/approvals.ts:464",
    invariant: "6",
  },
  {
    method: "GET",
    path: "/approvals/:id/comments",
    group: "approvals",
    surface: "routes/approvals.ts:499",
    invariant: "6",
  },
  {
    method: "POST",
    path: "/approvals/:id/comments",
    group: "approvals",
    surface: "routes/approvals.ts:507",
    invariant: "6",
  },

  // Invariant 9 / PRD §7.1 — work originates in Mycelium, not the console.
  {
    method: "POST",
    path: "/companies/:companyId/issues",
    group: "issue-worktree-creation",
    surface: "routes/issues.ts:11459",
    invariant: "1, 9",
  },
  {
    method: "POST",
    path: "/execution-workspaces/:id/runtime-services/:action",
    group: "issue-worktree-creation",
    surface: "routes/execution-workspaces.ts:1046",
    invariant: "3 (runtime authority)",
  },
  {
    method: "POST",
    path: "/execution-workspaces/:id/runtime-commands/:action",
    group: "issue-worktree-creation",
    surface: "routes/execution-workspaces.ts:1047",
    invariant: "3 (runtime authority)",
  },
  {
    method: "POST",
    path: "/companies/:companyId/onboarding-seed",
    group: "company-onboarding",
    surface: "routes/onboarding-seed.ts:36",
    invariant: "1, 2, 9",
  },

  // Invariant 2 / PRD §7.1 — commands belong to the harness, not the console.
  {
    method: "POST",
    path: "/mycelium/companies/:companyId/goals/preview",
    group: "mycelium-commands",
    surface: "routes/mycelium-commands.ts:39",
    invariant: "2",
  },
  {
    method: "POST",
    path: "/mycelium/companies/:companyId/goals",
    group: "mycelium-commands",
    surface: "routes/mycelium-commands.ts:57",
    invariant: "2, 9",
  },
  {
    method: "GET",
    path: "/mycelium/companies/:companyId/receipts",
    group: "mycelium-commands",
    surface: "routes/mycelium-commands.ts:83",
    invariant: "2",
  },

  // Invariant 1/2 / PRD §7.1 — companies are canonical.
  {
    method: "POST",
    path: "/companies",
    group: "company-onboarding",
    surface: "routes/companies.ts:1193",
    invariant: "1, 2",
  },
];

/**
 * The governed surfaces that were restored *through* a named contract rather
 * than re-exposed for the console.
 *
 * The demotion removed donor authority; it did not remove GAOT's obligation to
 * answer GENIE's completion gate B5, which calls one path the donor command
 * router happened to also serve. That path is not an exception to the floor's
 * reasoning — it is a different handler, in a different router, that refuses
 * anything the packet contract does not name. It is listed here so the floor and
 * the restoration stay legible together: a path may only leave the floor by
 * appearing here with the contract it now answers.
 *
 * Nothing else in `CONSOLE_DEMOTED_ROUTES` may be relaxed by adding an entry.
 */
export type ConsoleGovernedSurface = {
  readonly method: "GET" | "POST";
  readonly path: string;
  /** The router that serves it after this change. */
  readonly surface: string;
  /** The contract that governs it, so a reader can audit the authority it holds. */
  readonly contract: string;
};

export const CONSOLE_GOVERNED_SURFACES: readonly ConsoleGovernedSurface[] = [
  {
    method: "POST",
    path: "/mycelium/companies/:companyId/work-units",
    surface: "routes/mycelium-work-unit-handoff.ts",
    contract: "gaot.mycelium.work-unit.create.v1 (genie/docs/gaot-genie-interface-requirements-2026-10-27.md)",
  },
];

/**
 * Answers `404` for every demoted donor-authority path and passes everything
 * else through untouched. Mount with `api.use(consoleDemotedAuthorityRoutes())`
 * before the routers that still carry these handlers.
 */
export function consoleDemotedAuthorityRoutes(): Router {
  const router = Router();

  const refuse = (_req: Request, res: Response, _next: NextFunction): void => {
    res.status(404).json({ error: "API route not found" });
  };

  for (const route of CONSOLE_DEMOTED_ROUTES) {
    if (route.method === "GET") router.get(route.path, refuse);
    else router.post(route.path, refuse);
  }

  return router;
}
