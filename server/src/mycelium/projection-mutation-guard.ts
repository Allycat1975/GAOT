import { and, eq, inArray } from "drizzle-orm";
import type { NextFunction, Request, RequestHandler, Response } from "express";
import { genesisProjectionBindings, type Db } from "@paperclipai/db";

export type ProjectionMutationTarget = {
  localTargetKind: string;
  localTargetId: string;
};

/**
 * Blocks donor mutations for every directly-addressable GAOT presentation
 * target that Mycelium can bind.  This is deliberately a route-shape guard in
 * addition to service guards: it runs before a child route can perform
 * validation, storage, or queue work.
 */
export function myceliumProjectionMutationGuard(db: Db): RequestHandler {
  return async (req: Request, res: Response, next: NextFunction) => {
    if (["GET", "HEAD", "OPTIONS"].includes(req.method)) {
      next();
      return;
    }
    const target = resolveProjectionMutationTarget(req.path, req.method);
    if (!target) {
      next();
      return;
    }
    const targetKinds = target.localTargetKind === "issue"
      ? ["issue", "work_unit", "work-unit"]
      : [target.localTargetKind];
    const [binding] = await db
      .select({ id: genesisProjectionBindings.id })
      .from(genesisProjectionBindings)
      .where(and(
        eq(genesisProjectionBindings.canonicalSystem, "mycelium"),
        inArray(genesisProjectionBindings.localTargetKind, targetKinds),
        eq(genesisProjectionBindings.localTargetId, target.localTargetId),
      ))
      .limit(1);
    if (!binding) {
      next();
      return;
    }
    res.status(409).json({
      error: "mycelium_projection_target_locked",
      reason: "Mycelium is the sole writer for this bound projection target",
      target,
    });
  };
}

/** Pure route mapping exported for focused coverage without a database. */
export function projectionMutationTarget(path: string, method: string): ProjectionMutationTarget | null {
  return resolveProjectionMutationTarget(path, method);
}

function resolveProjectionMutationTarget(path: string, method: string): ProjectionMutationTarget | null {
  if (!["POST", "PATCH", "PUT", "DELETE"].includes(method)) return null;

  // Heartbeat scheduling has its own worker-control guard. Let that guard
  // return the contracted `mycelium_worker_scheduler_denied` response before
  // any queue/run is created instead of masking it with the generic target
  // mutation response.
  if (/^\/agents\/[^/]+\/heartbeat\/invoke\/?$/.test(path) && method === "POST") {
    return null;
  }

  // Company mutation routes are mounted under /companies. Creation and
  // collection operations have no existing target and therefore do not match.
  const company = path.match(/^\/companies\/([^/]+)(?:\/archive)?\/?$/);
  if (company?.[1]) return { localTargetKind: "company", localTargetId: company[1] };

  const agent = path.match(/^\/agents\/([^/]+)(?:\/|$)/);
  if (agent?.[1]) return { localTargetKind: "agent", localTargetId: agent[1] };

  const goal = path.match(/^\/goals\/([^/]+)\/?$/);
  if (goal?.[1]) return { localTargetKind: "goal", localTargetId: goal[1] };

  // WorkUnits are presented by the donor issue surface. Keep the alias
  // here so the database lookup can fail closed for either binding spelling;
  // the issue route also resolves human-readable identifiers before its
  // service-level child-resource guard runs.
  const issue = path.match(/^\/issues\/([^/]+)(?:\/|$)/);
  if (issue?.[1]) return { localTargetKind: "issue", localTargetId: issue[1] };

  const run = path.match(/^\/heartbeat-runs\/([^/]+)(?:\/|$)/);
  if (run?.[1]) return { localTargetKind: "heartbeat-run", localTargetId: run[1] };

  const document = path.match(/^\/documents\/([^/]+)(?:\/|$)/);
  if (document?.[1]) return { localTargetKind: "document", localTargetId: document[1] };

  const cost = path.match(/^\/cost-events\/([^/]+)(?:\/|$)/);
  if (cost?.[1]) return { localTargetKind: "cost-event", localTargetId: cost[1] };

  return null;
}
