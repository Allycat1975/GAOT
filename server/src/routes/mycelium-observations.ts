import { Router, type NextFunction, type Request, type Response } from "express";
import { z } from "zod";
import { HttpError } from "../errors.js";
import type { StoredWorkUnitHandoff, WorkUnitHandoffReceiptStore } from "../mycelium/work-unit-handoff-receipts.js";
import {
  observationEligibility,
  type CapabilityRegistryPort,
} from "../mycelium/capability-registry.js";
import {
  ObservationCaptureRefusal,
  type CapturedObservation,
  type ObservationArtifact,
  type ObservationCapturePort,
} from "../mycelium/observation-capture.js";
import type { ObservationStore } from "../mycelium/observation-store.js";
import { checkObservationUrl, redactObservationUrl } from "../mycelium/observation-url.js";
import { assertAuthenticated, assertBoard, assertCompanyAccess } from "./authz.js";
import type { MyceliumCompanyBindingLookup } from "./mycelium-projections.js";

/**
 * The observation surface GENIE's B6 gate calls — and the capture surface every
 * GAOT bot uses, so it is built as infrastructure rather than a one-off route.
 *
 *   POST /api/mycelium/companies/:companyId/observations
 *   { correlationId, idempotencyKey, url, requestedAt }
 *
 * The request carries **a URL to look at**, never an observation. Five rules
 * hold on every branch, each one a defect the skill records as already shipped
 * somewhere:
 *
 *  1. **Requested, not assembled.** The body is parsed `strict`: a caller that
 *     sends `title`, `statusCode` or `artifacts` is refused by field name. Only
 *     the captured fields and GAOT's own `capturedAt` are stored.
 *  2. **No fetch capability, no observation.** `capture === null` refuses with
 *     `observation_capture_unconfigured` and writes nothing. Silence is not an
 *     observation, so there is no "store what the caller said" fallback.
 *  3. **Attached to validated execution.** The correlation must already have an
 *     accepted dispatch receipt whose `result` is `succeeded`; otherwise
 *     `observation_unlinked`. An observation of nothing is not evidence.
 *  4. **Eligibility is the active registry's declaration**, checked by name
 *     (`observation_capability_not_eligible:<cap>`), never inferred from the
 *     route existing.
 *  5. **One fetch per (company, idempotencyKey).** A repeat replays the stored
 *     observation with its original `capturedAt`.
 *
 * Actor identity comes from the session (`req.actor`), never from the body.
 */
export const OBSERVATION_ROUTE = "gaot-browser-observation";

export type MyceliumObservationDeps = {
  bindings: MyceliumCompanyBindingLookup;
  receipts: WorkUnitHandoffReceiptStore;
  observations: ObservationStore;
  registry: CapabilityRegistryPort;
  /**
   * The fetch capability. `null` means none is configured, which is a refusal —
   * not a degraded mode.
   */
  capture: ObservationCapturePort | null;
  /** Hosts GAOT may observe beyond loopback. Enforced again inside the capture port. */
  allowedHosts?: readonly string[];
  /** Injectable clock; production uses the system clock. */
  now?: () => Date;
};

export function myceliumObservationRoutes(deps: MyceliumObservationDeps): Router {
  const router = Router();
  const clock = deps.now ?? (() => new Date());

  router.post("/mycelium/companies/:companyId/observations", asyncRoute(async (req, res) => {
    const scope = await companyScope(req, deps.bindings);
    assertObservationOperator(req, scope.localCompanyId);

    const body = parseObservationBody(req.body);

    // 3. Linkage first: an observation is evidence *for* an execution.
    const dispatch: StoredWorkUnitHandoff | null =
      await deps.receipts.findByCorrelation(scope.localCompanyId, body.correlationId);
    if (!dispatch) throw new HttpError(409, "observation_unlinked");
    if (dispatch.body.receipt.result !== "succeeded") {
      throw new HttpError(409, `observation_unlinked_result:${dispatch.body.receipt.result}`);
    }
    const capability = dispatch.body.receipt.route;

    // 4. The active registry decides eligibility, by name — before any replay is
    // served, so a retired capability cannot keep answering through its old rows.
    const eligibility = observationEligibility(await deps.registry.read(), capability);
    if (!eligibility.ok) throw new HttpError(409, eligibility.code);

    // 5. Idempotency before any fetch work: the stored row is the observation,
    // including its capturedAt, and a repeat performs no fetch.
    const replay = await deps.observations.findByIdempotencyKey(scope.localCompanyId, body.idempotencyKey);
    if (replay) {
      if (replay.correlationId !== body.correlationId) {
        throw new HttpError(409, "idempotency_key_already_used");
      }
      res.status(200).json(observationResponse(capability, replay, eligibility.ok));
      return;
    }

    // 2. No fetch capability configured → refuse, write nothing.
    if (!deps.capture) throw new HttpError(424, "observation_capture_unconfigured");

    // The URL is validated before the fetch and again inside the port for every
    // hop, so a redirect cannot walk out of the allowlist.
    const urlCheck = checkObservationUrl(body.url, { allowedHosts: deps.allowedHosts });
    if (!urlCheck.ok) throw new HttpError(422, urlCheck.code);

    let captured: CapturedObservation;
    try {
      captured = await deps.capture.capture({ url: urlCheck.url.toString() });
    } catch (error) {
      if (error instanceof ObservationCaptureRefusal) {
        throw new HttpError(502, error.code);
      }
      throw error;
    }

    // Only what came back is admissible. A capture that reports nothing it saw
    // is a refusal, not an empty observation.
    assertCapturedObservation(captured);

    // GAOT's clock, taken when the observation was captured — not the caller's
    // `requestedAt`, which is accepted for correlation only and never stored as
    // the capture time.
    const capturedAt = clock();

    const stored = await deps.observations.record({
      companyId: scope.localCompanyId,
      correlationId: body.correlationId,
      idempotencyKey: body.idempotencyKey,
      capturedAt,
      url: redactObservationUrl(captured.url),
      title: captured.title,
      statusCode: captured.statusCode,
      artifacts: captured.artifacts,
    });
    if (!stored) {
      // A concurrent repeat won the unique key: replay that row rather than
      // returning our own second capture.
      const winner = await deps.observations.findByIdempotencyKey(scope.localCompanyId, body.idempotencyKey);
      if (winner) {
        res.status(200).json(observationResponse(capability, winner, eligibility.ok));
        return;
      }
      throw new HttpError(409, "idempotency_conflict");
    }

    res.status(201).json(observationResponse(capability, {
      correlationId: body.correlationId,
      capturedAt: capturedAt.toISOString(),
      url: redactObservationUrl(captured.url),
      title: captured.title,
      statusCode: captured.statusCode,
      artifacts: captured.artifacts,
    }, eligibility.ok));
  }));

  return router;
}

function observationResponse(
  capability: string,
  observation: {
    correlationId: string;
    capturedAt: string;
    url: string;
    title: string | null;
    statusCode: number | null;
    artifacts: ObservationArtifact[];
  },
  eligible: boolean,
): Record<string, unknown> {
  return {
    route: OBSERVATION_ROUTE,
    /** The dispatch capability this observation is evidence for, named. */
    capability,
    /** The active registry's own declaration, reported not asserted. */
    observation_eligible: eligible,
    correlationId: observation.correlationId,
    capturedAt: observation.capturedAt,
    url: observation.url,
    title: observation.title,
    statusCode: observation.statusCode,
    artifacts: observation.artifacts,
  };
}

/**
 * `strict()` is the structural half of "requested, never assembled": a caller
 * that sends a pre-built observation is refused at the field, not silently
 * ignored.
 */
const observationBodySchema = z.object({
  correlationId: z.string().trim().min(1).max(300),
  idempotencyKey: z.string().trim().min(1).max(300),
  url: z.string().trim().min(1).max(2_000),
  /** Advisory only: the time the caller asked, never GAOT's capture time. */
  requestedAt: z.string().trim().min(1).max(100).optional(),
}).strict();

type ObservationBody = z.infer<typeof observationBodySchema>;

function parseObservationBody(body: unknown): ObservationBody {
  const result = observationBodySchema.safeParse(body ?? {});
  if (!result.success) {
    const fields = result.error.issues.map((issue) => issue.path.join(".") || "body").join(", ");
    throw new HttpError(400, `invalid_observation_body: ${fields}`);
  }
  return result.data;
}

/** A capture with no URL, no status code or no artefact reference is not an observation. */
function assertCapturedObservation(captured: CapturedObservation): void {
  if (typeof captured.url !== "string" || captured.url.trim() === "") {
    throw new HttpError(502, "observation_capture_incomplete:url");
  }
  if (!Number.isInteger(captured.statusCode)) {
    throw new HttpError(502, "observation_capture_incomplete:statusCode");
  }
  if (!Array.isArray(captured.artifacts) || captured.artifacts.length === 0) {
    throw new HttpError(502, "observation_capture_incomplete:artifacts");
  }
  for (const artifact of captured.artifacts) {
    if (!artifact || typeof artifact.kind !== "string" || typeof artifact.uri !== "string" || artifact.uri === "") {
      throw new HttpError(502, "observation_capture_incomplete:artifacts");
    }
  }
  if (captured.title !== null && typeof captured.title !== "string") {
    throw new HttpError(502, "observation_capture_incomplete:title");
  }
}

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
 * See the handoff route: `assertCompanyAccess` demands a `companyIds` list that
 * GENIE's instance-scoped board key does not carry. Admitted here; the operator
 * check below still decides whether this caller may observe.
 */
function assertCompanyScopeAccess(req: Request, companyId: string): void {
  if (req.actor.type === "board" && (req.actor.source === "local_implicit" || req.actor.isInstanceAdmin)) {
    return;
  }
  assertCompanyAccess(req, companyId);
}

/**
 * An observation is read-only against the world but it is still an operator act
 * with cost (it drives outbound traffic), so the same authority as the dispatch
 * applies: an agent must act for an identified human member, and a viewer
 * cannot ask.
 */
function assertObservationOperator(req: Request, companyId: string): void {
  if (req.actor.type === "agent") {
    const onBehalfOf = req.actor.onBehalfOfUserId?.trim();
    if (!onBehalfOf) throw new HttpError(403, "observation_operator_required");
    const membership = req.actor.onBehalfOfMemberships?.find(
      (item) => item.companyId === companyId && item.status === "active",
    );
    if (!membership || membership.membershipRole === "viewer") {
      throw new HttpError(403, "observation_operator_required");
    }
    assertCompanyAccess(req, companyId);
    return;
  }
  if (req.actor.type === "board") {
    assertBoard(req);
    assertCompanyScopeAccess(req, companyId);
    return;
  }
  throw new HttpError(403, "observation_operator_required");
}

function asyncRoute(handler: (req: Request, res: Response) => Promise<void>) {
  return (req: Request, res: Response, next: NextFunction): void => {
    void handler(req, res).catch((error: unknown) => {
      next(error);
    });
  };
}

/** Exported for the schema tests: the exact body GENIE sends. */
export type { ObservationBody };
