import { Router, type NextFunction, type Request, type Response } from "express";
import { z } from "zod";
import { HttpError } from "../errors.js";
import { HttpMyceliumCommandClient } from "../mycelium/command-client.js";
import { MyceliumApiError } from "../mycelium/client.js";
import type { CommandReceiptStore } from "../mycelium/command-receipts.js";
import type { MyceliumCompanyBindingLookup } from "./mycelium-projections.js";
import { assertBoard, assertCompanyAccess } from "./authz.js";

/**
 * The first operator command surface (PRD R4, gate G4).
 *
 * Exactly one command is exposed, and it follows preview → confirm:
 *   POST /mycelium/companies/:companyId/goals/preview   nothing is sent
 *   POST /mycelium/companies/:companyId/goals           one named command
 *
 * The actor token travels in `x-supabase-access-token`; GAOT never mints or
 * stores it, and the canonical service remains the only authority that decides
 * whether the command is accepted. A refusal is returned as-is and is not
 * recorded as a receipt.
 */
const goalScope = z.enum(["ORGANISATION", "DEPARTMENT", "PROJECT", "TEAM"]);

const createGoalBody = z.object({
  title: z.string().trim().min(1).max(300),
  description: z.string().trim().min(1).max(5_000),
  scope: goalScope,
}).strict();

type ParsedGoal = z.infer<typeof createGoalBody>;

export function myceliumCommandRoutes(
  client: HttpMyceliumCommandClient,
  bindings: MyceliumCompanyBindingLookup,
  receipts: CommandReceiptStore,
): Router {
  const router = Router();

  router.post("/mycelium/companies/:companyId/goals/preview", asyncRoute(async (req, res) => {
    const scope = await companyScope(req, bindings);
    const body = parse(createGoalBody, req.body);
    res.json({
      preview: true,
      command: "createGoal",
      route: "goal/create",
      canonicalOrganisationId: scope.canonicalCompanyId,
      wouldSend: {
        organisationId: scope.canonicalCompanyId,
        title: body.title,
        description: body.description,
        scope: body.scope,
      },
      note: "No canonical state was changed by this request.",
    });
  }));

  router.post("/mycelium/companies/:companyId/goals", asyncRoute(async (req, res) => {
    const scope = await companyScope(req, bindings);
    const body = parse(createGoalBody, req.body);
    const actorToken = actorAccessToken(req);
    const correlationId = correlation(req);

    const receipt = await client.createGoal({
      organisationId: scope.canonicalCompanyId,
      title: body.title,
      description: body.description,
      scope: body.scope,
    }, actorToken);

    await receipts.record({
      companyId: scope.localCompanyId,
      commandName: "createGoal",
      commandRoute: "goal/create",
      receipt,
      actorType: req.actor.type,
      actorId: actorIdOf(req),
      correlationId,
    });

    res.status(201).json({ receipt, correlationId });
  }));

  router.get("/mycelium/companies/:companyId/receipts", asyncRoute(async (req, res) => {
    const scope = await companyScope(req, bindings);
    const limit = Math.min(Number(req.query.limit ?? 50) || 50, 200);
    res.json({ receipts: await receipts.list(scope.localCompanyId, limit) });
  }));

  return router;
}

type CompanyScope = { localCompanyId: string; canonicalCompanyId: string };

async function companyScope(req: Request, bindings: MyceliumCompanyBindingLookup): Promise<CompanyScope> {
  assertBoard(req);
  const localCompanyId = typeof req.params.companyId === "string" ? req.params.companyId : req.params.companyId?.[0];
  if (!localCompanyId) throw new HttpError(400, "Company ID is required");
  assertCompanyAccess(req, localCompanyId);
  const canonicalCompanyId = await bindings.canonicalCompanyId(localCompanyId);
  if (!canonicalCompanyId) throw new HttpError(404, "mycelium_projection_not_bound");
  return { localCompanyId, canonicalCompanyId };
}

function parse<T>(schema: z.ZodType<T>, body: unknown): T {
  const result = schema.safeParse(body ?? {});
  if (!result.success) {
    throw new HttpError(400, `invalid_command_body: ${result.error.issues.map((i) => i.path.join(".") || "body").join(", ")}`);
  }
  return result.data;
}

function actorAccessToken(req: Request): string {
  const token = req.header("x-supabase-access-token")?.trim();
  if (!token) throw new HttpError(401, "actor_unauthorized");
  return token;
}

function actorIdOf(req: Request): string | undefined {
  const actor = req.actor as { id?: string; userId?: string };
  return actor.id ?? actor.userId;
}

function correlation(req: Request): string | undefined {
  return req.header("x-correlation-id")?.trim() || undefined;
}

function asyncRoute(handler: (req: Request, res: Response) => Promise<void>) {
  return (req: Request, res: Response, next: NextFunction): void => {
    void handler(req, res).catch((error: unknown) => {
      if (error instanceof MyceliumApiError) {
        next(new HttpError(error.status, error.code));
        return;
      }
      next(error);
    });
  };
}
