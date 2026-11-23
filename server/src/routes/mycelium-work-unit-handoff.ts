import { Router, type NextFunction, type Request, type Response } from "express";
import { z } from "zod";
import { HttpError } from "../errors.js";
import { MyceliumApiError } from "../mycelium/client.js";
import {
  HANDOFF_CAPABILITY,
  HANDOFF_SUPPORTED_ACTIONS,
  type GovernedWorkUnitActor,
  type GovernedWorkUnitCommandPort,
} from "../mycelium/work-unit-handoff-client.js";
import type {
  StoredWorkUnitHandoff,
  WorkUnitHandoffBody,
  WorkUnitHandoffReceiptStore,
} from "../mycelium/work-unit-handoff-receipts.js";
import { assertAuthenticated, assertBoard, assertCompanyAccess } from "./authz.js";
import type { MyceliumCompanyBindingLookup } from "./mycelium-projections.js";

/**
 * The governed GENIE → GAOT WorkUnit handoff (B5), restored after the console
 * demotion removed the donor command proxy.
 *
 * This is not the demoted surface and it is not a revert. `myceliumCommandRoutes`
 * took a caller-chosen goal and posted it; this route accepts **one** immutable
 * packet, refuses it by name unless every field is dispatchable, and can produce
 * `result: "succeeded"` only from a real canonical acceptance. Its receipt is the
 * object GENIE's adapter *and* receipt validator both require:
 *
 *     { handoff: "gaot.mycelium.work-unit.create.v1", receipt: { … } }
 *
 * Two rules drive every branch, both from `genie/docs/gaot-genie-interface-
 * requirements-2026-10-27.md` and the skill's pitfalls:
 *
 *  - A refusal never becomes a receipt. It answers 4xx with a named code, makes
 *    no canonical call and writes no row, so a refusal cannot occupy the
 *    idempotency identity a legitimate retry needs.
 *  - `succeeded` is never inferred. A preview, a plan or a route record is not
 *    execution evidence; only a canonical `CommandReceipt` produces it.
 */
export const HANDOFF_NAME = "gaot.mycelium.work-unit.create.v1";

/** Contract versions this route implements. Anything else is a version refusal. */
const SUPPORTED_CONTRACT_MAJOR = "1";

export type MyceliumWorkUnitHandoffDeps = {
  bindings: MyceliumCompanyBindingLookup;
  commands: GovernedWorkUnitCommandPort;
  receipts: WorkUnitHandoffReceiptStore;
  /** Injectable clock; production uses the system clock. */
  now?: () => Date;
};

export function myceliumWorkUnitHandoffRoutes(deps: MyceliumWorkUnitHandoffDeps): Router {
  const router = Router();
  const clock = deps.now ?? (() => new Date());

  router.post("/mycelium/companies/:companyId/work-units", asyncRoute(async (req, res) => {
    const scope = await companyScope(req, deps.bindings);

    // Authority: an authorised board/operator for *this* company. Checked here,
    // not through `assertBoardOrAgent`, which returns early for agent actors and
    // would let any agent key of the company originate a dispatch.
    assertHandoffOperator(req, scope.localCompanyId);

    const body = parseHandoffBody(req.body);
    const packet = body.outputContract;

    // Every refusal below happens before any canonical call and before any row.
    if (body.correlationId !== undefined && body.correlationId !== packet.correlationId) {
      // Never corrected: a receipt that repairs the caller's correlation is a
      // receipt for a different dispatch.
      throw new HttpError(422, "correlation_mismatch");
    }
    if (!packet.approvedEffect.action?.trim()) {
      // An approval that describes no effect is not authority.
      throw new HttpError(422, "approved_effect_action_missing");
    }
    if (packet.route.capability !== HANDOFF_CAPABILITY) {
      throw new HttpError(422, "route_capability_mismatch");
    }
    if (!HANDOFF_SUPPORTED_ACTIONS.includes(packet.workUnit.requestedAction)) {
      throw new HttpError(422, "unsupported_requested_action");
    }
    assertContractVersions(packet.contractVersions ?? {});
    const criterionKeys = criterionKeysOf(packet.criteria);

    // Idempotency, before the canonical call: a repeat executes nothing.
    const replay = await deps.receipts.findByIdempotencyKey(scope.localCompanyId, packet.idempotencyKey);
    if (replay) {
      if (replay.correlationId !== packet.correlationId) {
        throw new HttpError(409, "idempotency_key_already_used");
      }
      // Same key, same packet: the ORIGINAL receipt, including its recordedAt.
      res.status(200).json(replay.body);
      return;
    }
    const correlationTaken = await deps.receipts.findByCorrelation(scope.localCompanyId, packet.correlationId);
    if (correlationTaken) {
      // Same correlation under a different key is a conflict, not a second execution.
      throw new HttpError(409, "correlation_already_dispatched");
    }

    const actorToken = actorAccessToken(req);
    const receipt = await deps.commands.createWorkUnit({
      organisationId: scope.canonicalCompanyId,
      requestedBy: requestedBy(req),
      title: body.title,
      description: body.description,
      outputContract: packet,
    }, actorToken);

    if (receipt.correlationId !== undefined && receipt.correlationId !== packet.correlationId) {
      // The canonical service accepted something under another correlation. That
      // is not this dispatch, so no receipt is produced and nothing is recorded.
      throw new HttpError(502, "correlation_mismatch");
    }

    const recordedAt = clock().toISOString();
    const record: WorkUnitHandoffBody = {
      handoff: HANDOFF_NAME,
      receipt: {
        commandId: receipt.commandId,
        canonicalVersion: receipt.canonicalVersion,
        acceptedAt: receipt.acceptedAt,
        route: HANDOFF_CAPABILITY,
        correlationId: packet.correlationId,
        // Only reachable with a canonical CommandReceipt in hand.
        result: "succeeded",
        recordedAt,
        // References to the canonical record — never a payload, never a secret.
        evidence: [`gaot:command:${receipt.commandId}`, `gaot:correlation:${packet.correlationId}`],
        criterionKeys,
      },
    };

    const stored = await deps.receipts.record({
      companyId: scope.localCompanyId,
      idempotencyKey: packet.idempotencyKey,
      body: record,
      actorType: req.actor.type,
      actorId: actorIdOf(req),
    });
    if (!stored) {
      // A concurrent repeat won the unique key: replay that row, never a second
      // acceptance of our own.
      const winner: StoredWorkUnitHandoff | null =
        await deps.receipts.findByIdempotencyKey(scope.localCompanyId, packet.idempotencyKey);
      if (winner) {
        res.status(200).json(winner.body);
        return;
      }
      throw new HttpError(409, "idempotency_conflict");
    }

    res.status(201).json(record);
  }));

  return router;
}

const criterionSchema = z.object({
  key: z.string().trim().min(1).max(200),
  statement: z.string().optional(),
}).passthrough();

/**
 * The packet is accepted as data and re-parsed, not reshaped: GAOT persists it
 * byte-for-byte, so any unknown field survives untouched (`.passthrough()`).
 */
const packetSchema = z.object({
  correlationId: z.string().trim().min(1).max(300),
  idempotencyKey: z.string().trim().min(1).max(300),
  route: z.object({ capability: z.string().trim().min(1) }).passthrough(),
  workUnit: z.object({
    id: z.string().optional(),
    title: z.string().optional(),
    objective: z.string().optional(),
    acceptanceCriteria: z.unknown().optional(),
    requestedAction: z.string().trim().min(1),
  }).passthrough(),
  approvedEffect: z.object({
    action: z.string().nullable().optional(),
    recipient: z.unknown().optional(),
    costBudget: z.unknown().optional(),
    reversibility: z.unknown().optional(),
    expectedEvidence: z.unknown().optional(),
  }).passthrough(),
  criteria: z.array(criterionSchema).max(200),
  authoritySnapshot: z.record(z.string(), z.unknown()).optional(),
  contractVersions: z.record(z.string(), z.string()).optional(),
}).passthrough();

const handoffBodySchema = z.object({
  title: z.string().trim().min(1).max(300),
  description: z.string().trim().min(1).max(5_000),
  outputContract: packetSchema,
  /** Not sent by GENIE; if supplied it must equal the packet's correlation. */
  correlationId: z.string().trim().min(1).optional(),
}).strict();

type HandoffBody = z.infer<typeof handoffBodySchema>;
type Packet = HandoffBody["outputContract"];

type CompanyScope = { localCompanyId: string; canonicalCompanyId: string };

async function companyScope(req: Request, bindings: MyceliumCompanyBindingLookup): Promise<CompanyScope> {
  assertAuthenticated(req);
  const localCompanyId = typeof req.params.companyId === "string" ? req.params.companyId : req.params.companyId?.[0];
  if (!localCompanyId) throw new HttpError(400, "company_id_required");
  assertCompanyScopeAccess(req, localCompanyId);
  const canonicalCompanyId = await bindings.canonicalCompanyId(localCompanyId);
  if (!canonicalCompanyId) throw new HttpError(404, "mycelium_projection_not_bound");
  return { localCompanyId, canonicalCompanyId };
}

/**
 * Scope check for reaching *any* handler below.
 *
 * `assertCompanyAccess` only accepts a board actor whose `companyIds` list names
 * the company — a session-scoped key. The instance-scoped key GENIE is issued
 * (`GAOT_BEARER_TOKEN`) carries no company list and is an operator for every
 * company in this single-deployment fork, so checking the list first would 403
 * the only caller the surface exists for. Instance admin / local-implicit is
 * admitted here and still has to pass `assertHandoffOperator`.
 */
function assertCompanyScopeAccess(req: Request, companyId: string): void {
  if (req.actor.type === "board" && (req.actor.source === "local_implicit" || req.actor.isInstanceAdmin)) {
    return;
  }
  assertCompanyAccess(req, companyId);
}

/**
 * Authority for a consequential handoff.
 *
 * `assertBoardOrAgent` is deliberately not used: it returns for any agent actor
 * before checking anything, so an agent key could originate a dispatch. Here an
 * agent must act for an identified human who is an active, non-viewer member of
 * the company; a board caller goes through the company write checks.
 */
function assertHandoffOperator(req: Request, companyId: string): void {
  if (req.actor.type === "agent") {
    const onBehalfOf = req.actor.onBehalfOfUserId?.trim();
    if (!onBehalfOf) {
      throw new HttpError(403, "handoff_operator_required");
    }
    const membership = req.actor.onBehalfOfMemberships?.find(
      (item) => item.companyId === companyId && item.status === "active",
    );
    if (!membership || membership.membershipRole === "viewer") {
      throw new HttpError(403, "handoff_operator_required");
    }
    assertCompanyAccess(req, companyId);
    return;
  }
  if (req.actor.type === "board") {
    assertBoard(req);
    // An instance admin (or the local trusted operator) is an operator for
    // every company in this deployment — the same rule `assertBoardOrgAccess`
    // applies elsewhere. Everything else must hold an active, non-viewer
    // membership of *this* company, which `assertCompanyAccess` enforces for
    // write methods.
    if (req.actor.source === "local_implicit" || req.actor.isInstanceAdmin) return;
    assertCompanyAccess(req, companyId);
    return;
  }
  throw new HttpError(403, "handoff_operator_required");
}

function requestedBy(req: Request): GovernedWorkUnitActor {
  if (req.actor.type === "agent") {
    return { type: "AGENT", id: req.actor.onBehalfOfUserId?.trim() || req.actor.agentId || "unknown-agent" };
  }
  return { type: "HUMAN", id: req.actor.userId ?? "board" };
}

function assertContractVersions(versions: Record<string, string>): void {
  for (const [key, value] of Object.entries(versions)) {
    const major = value.split(":")[0]?.trim();
    if (major !== SUPPORTED_CONTRACT_MAJOR) {
      // Proceeding against a contract this build does not implement is the
      // failure mode the pin exists to prevent.
      throw new HttpError(422, `contract_version_unsupported:${key}`);
    }
  }
}

function criterionKeysOf(criteria: ReadonlyArray<{ key: string }>): string[] {
  const keys = criteria.map((criterion) => criterion.key);
  if (new Set(keys).size !== keys.length) throw new HttpError(422, "duplicate_criterion_key");
  return keys;
}

function parseHandoffBody(body: unknown): HandoffBody {
  const result = handoffBodySchema.safeParse(body ?? {});
  if (!result.success) {
    const fields = result.error.issues.map((issue) => issue.path.join(".") || "body").join(", ");
    throw new HttpError(400, `invalid_command_body: ${fields}`);
  }
  return result.data;
}

function actorAccessToken(req: Request): string {
  const token = req.header("x-supabase-access-token")?.trim();
  if (!token) throw new HttpError(401, "actor_unauthorized");
  return token;
}

function actorIdOf(req: Request): string | undefined {
  const actor = req.actor as { id?: string; userId?: string; agentId?: string };
  return actor.id ?? actor.userId ?? actor.agentId;
}

function asyncRoute(handler: (req: Request, res: Response) => Promise<void>) {
  return (req: Request, res: Response, next: NextFunction): void => {
    void handler(req, res).catch((error: unknown) => {
      if (error instanceof MyceliumApiError) {
        // A canonical refusal keeps its own code so GENIE names the real cause
        // instead of reading a GAOT-side guess.
        next(new HttpError(error.status, error.code));
        return;
      }
      next(error);
    });
  };
}

/** Exported for the packet schema tests: the type GENIE's adapter sends. */
export type { Packet };
