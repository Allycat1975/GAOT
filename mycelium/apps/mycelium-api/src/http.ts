import { timingSafeEqual } from "node:crypto";
import { createServer, type IncomingMessage, type Server, type ServerResponse } from "node:http";
import {
  ATTESTATION_COMMAND_WIRE_NAME,
  EVIDENCE_KINDS,
  MYCELIUM_COMMAND_NAMES,
  RUN_FAILURE_REASON_CODES,
  type CanonicalId,
  type AttachEvidenceCommand,
  type CommandReceipt,
  type GaotCanonicalId,
  type GaotEscalationFilter,
  type GaotEscalationStatus,
  type GaotReadPort,
  type MyceliumActor,
  type MyceliumCommandPort,
  type RunReceiptInput,
} from "@genesis/mycelium-contracts";
import {
  AttestationRefusedError,
  CommandDeniedError,
  CommandPreconditionError,
  type CommandAuthorizer,
  type GovernedCommandType,
} from "@genesis/mycelium-control-plane";
import {
  IDEMPOTENCY_HEADER,
  IdempotencyInProgressError,
  IdempotencyKeyMissingError,
  IdempotencyKeyReuseError,
  beginIdempotentCommand,
  type IdempotencyStore,
  type IdempotentCommand,
} from "./idempotency.js";
import type { MyceliumActorAuthenticator } from "./supabase-auth.js";

/**
 * Health snapshot, PRD §5 (GAP-HEALTH-SHAPE).
 *
 * The licence register is deliberately absent: licences are the harness's
 * certification register, not canonical state.
 */
export interface MyceliumHealthSnapshot {
  status: "live" | "degraded" | "offline";
  version?: string;
  observedAt: string;
  lastRunAt?: string | null;
  pendingEscalations?: number;
  unreceiptedRuns?: number;
}

/**
 * A superset of `GaotHealthPort`: a health port that only reports
 * status/version/observedAt is still assignable, and the route fills the
 * harness fields with explicit nulls and zeroes.
 */
export interface MyceliumHealthPort {
  inspect(): Promise<MyceliumHealthSnapshot>;
}

export interface MyceliumApiOptions {
  readPort: GaotReadPort;
  healthPort: MyceliumHealthPort;
  bearerToken: string;
  commandPort?: MyceliumCommandPort;
  actorAuthenticator?: MyceliumActorAuthenticator;
  /**
   * Command dedupe. `Idempotency-Key` is required on the six harness commands
   * and optional but honoured on every other command, so the store is only
   * needed where a retry could duplicate a canonical effect.
   */
  idempotencyStore?: IdempotencyStore;
  /**
   * The policy decision a *replay* must still pass. `createPostgresReplayAuthorizer`
   * composes the same `PolicyEngineCommandAuthorizer` the command service uses,
   * so a stored receipt is only served to a caller who could still make the
   * call. Without it a replay is answered from the actor-bound record alone —
   * which already proves the caller is the actor who made the original call,
   * but cannot notice a role revoked since.
   */
  replayAuthorizer?: CommandAuthorizer;
  provisioningApprovalReference?: string;
}

const json = (response: ServerResponse, status: number, body: unknown): void => {
  response.writeHead(status, { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" });
  response.end(JSON.stringify(body));
};

const id = (value: string): GaotCanonicalId => value as GaotCanonicalId;

const matchesToken = (provided: string | undefined, expected: string): boolean => {
  if (!provided?.startsWith("Bearer ")) return false;
  const candidate = Buffer.from(provided.slice(7));
  const secret = Buffer.from(expected);
  return candidate.length === secret.length && timingSafeEqual(candidate, secret);
};

function requestUrl(request: IncomingMessage): URL {
  return new URL(request.url ?? "/", "http://mycelium.local");
}

function pathSegments(request: IncomingMessage): string[] {
  return requestUrl(request).pathname.split("/").filter(Boolean);
}

/** `GET /v1/runs?workUnitId=` and `GET /v1/evidence?workUnitId=` (GAP-READ-FILTER). */
function workUnitIdFilter(query: URLSearchParams): GaotCanonicalId | undefined {
  const provided = query.get("workUnitId");
  if (provided === null) return undefined;
  const trimmed = provided.trim();
  if (!trimmed) throw new BodyValidationError("workUnitId filter must not be empty");
  return id(trimmed);
}

/** `GET /v1/companies/:id/escalations?runId=`. */
function runIdFilter(query: URLSearchParams): GaotCanonicalId | undefined {
  const provided = query.get("runId");
  if (provided === null) return undefined;
  const trimmed = provided.trim();
  if (!trimmed) throw new BodyValidationError("runId filter must not be empty");
  return id(trimmed);
}

/** The closed set of escalation states (000023), so a typo is a 400, not a silent empty list. */
const ESCALATION_STATUSES = ["PENDING", "ANSWERED", "CLOSED"] as const;

function escalationStatusFilter(query: URLSearchParams): GaotEscalationStatus | undefined {
  const provided = query.get("status");
  if (provided === null) return undefined;
  const trimmed = provided.trim();
  if (!trimmed) throw new BodyValidationError("status filter must not be empty");
  if (!(ESCALATION_STATUSES as readonly string[]).includes(trimmed)) {
    throw new BodyValidationError(`status must be one of ${ESCALATION_STATUSES.join(", ")}`);
  }
  return trimmed as GaotEscalationStatus;
}

type TenantDecision = { kind: "allowed" } | { kind: "refused"; status: number; body: unknown };

/**
 * The tenant a scoped read is answered in, derived from the caller.
 *
 * Escalations are the one read surface this router refuses to scope by the
 * URL: `:companyId` is a claim, not an authorisation. The caller authenticates,
 * and the company it names must be one its token is bound to. Three refusals,
 * each deliberate:
 *  - no authenticator that can answer → 503, because an unscoped escalation
 *    list is the leak this exists to prevent, not a degraded answer;
 *  - no valid actor → 401;
 *  - a company the token holds no membership in → 403 `tenant_forbidden`, so
 *    another tenant's escalations are indistinguishable from a wall.
 *
 * Ids are compared case-insensitively because a uuid is case-insensitive in
 * PostgreSQL: `:companyId` arrives exactly as the caller wrote it, and a
 * stricter comparison here would 403 a caller on its own tenant (a false deny,
 * not a leak) while the query behind it would have matched.
 */
async function escalationTenant(
  request: IncomingMessage,
  companyId: GaotCanonicalId,
  options: MyceliumApiOptions,
): Promise<TenantDecision> {
  const authenticator = options.actorAuthenticator;
  if (!authenticator?.authenticateScoped) return { kind: "refused", status: 503, body: { error: "read_tenancy_unavailable" } };
  const scope = await authenticator.authenticateScoped(firstHeader(request.headers["x-supabase-access-token"]));
  if (!scope) return { kind: "refused", status: 401, body: { error: "actor_unauthorized" } };
  const claimed = String(companyId).toLowerCase();
  if (!scope.organisationIds.some((tenant) => String(tenant).toLowerCase() === claimed)) {
    return { kind: "refused", status: 403, body: { error: "tenant_forbidden" } };
  }
  return { kind: "allowed" };
}

/**
 * Read API plus named governed command routes. There are deliberately no
 * generic PATCH/POST mutation routes.
 */
export function createMyceliumApi(options: MyceliumApiOptions): Server {
  return createServer(async (request, response) => {
    try {
      if (!matchesToken(request.headers.authorization, options.bearerToken)) return json(response, 401, { error: "unauthorized" });
      const segments = pathSegments(request);
      if (request.method === "POST" && segments[0] === "v1" && segments[1] === "commands") {
        return await handleCommand(request, response, segments.slice(2), options);
      }
      if (request.method !== "GET") return json(response, 405, { error: "method_not_allowed" });
      if (segments.length === 2 && segments[0] === "v1" && segments[1] === "health") {
        return json(response, 200, healthView(await options.healthPort.inspect()));
      }
      if (segments.length < 3 || segments[0] !== "v1" || segments[1] !== "companies") return json(response, 404, { error: "not_found" });
      const companyId = id(segments[2] ?? "");
      const query = requestUrl(request).searchParams;
      if (segments.length === 3) {
        const company = await options.readPort.getCompany(companyId);
        return company ? json(response, 200, company) : json(response, 404, { error: "company_not_found" });
      }
      const resource = segments[3];
      if (resource === "workers") return json(response, 200, await options.readPort.listWorkers(companyId));
      if (resource === "goals") return json(response, 200, await options.readPort.listGoals(companyId));
      if (resource === "work-units") return json(response, 200, await options.readPort.listWorkUnits(companyId));
      if (resource === "activity") return json(response, 200, await options.readPort.listActivity(companyId));
      if (resource === "costs") return json(response, 200, await options.readPort.listCosts(companyId));
      if (resource === "runs") {
        // GAP-RUNID: a run is readable on its own, not only as one row of a list.
        const runId = segments[4];
        if (runId !== undefined) {
          if (segments.length !== 5) return json(response, 404, { error: "not_found" });
          // Arbitration B: one run is one keyed read; no list scan, no filter.
          const run = await options.readPort.getRun(companyId, id(runId));
          return run ? json(response, 200, run) : json(response, 404, { error: "run_not_found" });
        }
        return json(response, 200, await options.readPort.listRuns(companyId, workUnitIdFilter(query)));
      }
      if (resource === "evidence") return json(response, 200, await options.readPort.listEvidence(companyId, workUnitIdFilter(query)));
      if (resource === "escalations") {
        // GAP-ESCALATION-READ. `escalation/open` and `escalation/answer` could
        // be written but never read, so the asking worker had no way to fetch
        // its own answer and the harness mirrored it into a local inbox file —
        // a second source of truth for a canonical fact. This is the read that
        // retires that mirror; it is read-only, and there is deliberately no
        // matching mutation route.
        const tenant = await escalationTenant(request, companyId, options);
        if (tenant.kind === "refused") return json(response, tenant.status, tenant.body);
        const escalationId = segments[4];
        if (escalationId !== undefined) {
          if (segments.length !== 5) return json(response, 404, { error: "not_found" });
          // One keyed read, not a list scan: another tenant's id is a 404.
          const escalation = await options.readPort.getEscalation(companyId, id(escalationId));
          return escalation ? json(response, 200, escalation) : json(response, 404, { error: "escalation_not_found" });
        }
        // Every filter narrows; none of them can widen the tenant, which is the
        // authenticated one above.
        const filter: GaotEscalationFilter = {};
        const workUnitId = workUnitIdFilter(query);
        if (workUnitId !== undefined) filter.workUnitId = workUnitId;
        const runId = runIdFilter(query);
        if (runId !== undefined) filter.runId = runId;
        const status = escalationStatusFilter(query);
        if (status !== undefined) filter.status = status;
        return json(response, 200, await options.readPort.listEscalations(companyId, filter));
      }
      return json(response, 404, { error: "not_found" });
    } catch (error) {
      if (error instanceof BodyValidationError) {
        return json(response, 400, request.method === "GET"
          ? { error: "invalid_query_parameter", reason: error.message }
          : { error: "invalid_command_body", reason: error.message });
      }
      console.error("Mycelium API request failed", error);
      return json(response, 503, { error: "canonical_state_unavailable" });
    }
  });
}

function healthView(snapshot: MyceliumHealthSnapshot): {
  status: MyceliumHealthSnapshot["status"];
  version: string;
  observedAt: string;
  lastRunAt: string | null;
  pendingEscalations: number;
  unreceiptedRuns: number;
} {
  return {
    status: snapshot.status,
    version: snapshot.version ?? "unknown",
    observedAt: snapshot.observedAt,
    lastRunAt: snapshot.lastRunAt ?? null,
    pendingEscalations: snapshot.pendingEscalations ?? 0,
    unreceiptedRuns: snapshot.unreceiptedRuns ?? 0,
  };
}

type CommandOutcome = { kind: "receipt"; status: number; receipt: CommandReceipt } | { kind: "error"; status: number; body: unknown };

const receiptOutcome = (status: number, receipt: CommandReceipt): CommandOutcome => ({ kind: "receipt", status, receipt });

/**
 * Arbitration A: the two-tier idempotency rule.
 *
 * The six harness commands are the ones whose duplicate execution the harness
 * cannot undo — a second claim takes a second lease, a second `run/fail`
 * rewrites a terminal run, a second `evidence/attach` adds a second artefact,
 * a second `budget/reserve` reserves twice. For those a missing key is a 400
 * before any effect.
 *
 * Every other command (including `run/start`, `run/complete` and
 * `work-unit/dispatch`, which the harness and the existing callers both use)
 * treats the header as optional: present, it dedupes and replays exactly as
 * above; absent, the command runs once and the store is never consulted, so a
 * deployment without an idempotency store keeps working.
 */
const IDEMPOTENCY_REQUIRED_COMMANDS: ReadonlySet<string> = new Set<string>(Object.values(MYCELIUM_COMMAND_NAMES));

async function handleCommand(request: IncomingMessage, response: ServerResponse, command: string[], options: MyceliumApiOptions): Promise<void> {
  const port = options.commandPort;
  const authenticator = options.actorAuthenticator;
  const store = options.idempotencyStore;
  if (!port || !authenticator) return json(response, 503, { error: "command_transport_unavailable" });

  // Arbitration A. `run/start`, `run/complete` and `work-unit/dispatch` are
  // optional-but-honoured rather than required, because the existing callers
  // never send the header and must keep working unchanged.
  const wire = command.join("/");
  const idempotencyKey = firstHeader(request.headers[IDEMPOTENCY_HEADER])?.trim() || undefined;
  if (idempotencyKey === undefined && IDEMPOTENCY_REQUIRED_COMMANDS.has(wire)) {
    return json(response, 400, { error: "idempotency_key_required", reason: `Idempotency-Key is required on ${wire}` });
  }
  // A caller that asked for dedupe is never answered without it: a silent
  // second write is the failure this header exists to prevent.
  if (idempotencyKey !== undefined && !store) return json(response, 503, { error: "idempotency_store_unavailable" });

  const actor = await authenticator.authenticate(firstHeader(request.headers["x-supabase-access-token"]));
  if (!actor) return json(response, 401, { error: "actor_unauthorized" });
  try {
    const body = await readJson(request);
    if (!isRecord(body)) return json(response, 400, { error: "invalid_json_body" });
    const organisationId = requiredBodyString(body, "organisationId") as never;

    const dispatch = async (): Promise<CommandOutcome | undefined> => {
      if (command.length === 2 && command[0] === "membership" && command[1] === "bootstrap") {
        return receiptOutcome(201, await port.bootstrapMembership({ organisationId, requestedBy: actor }));
      }
      if (command.length === 2 && command[0] === "provisioning" && command[1] === "authorize") {
        const approvalReference = requiredBodyString(body, "approvalReference");
        if (!options.provisioningApprovalReference) return { kind: "error", status: 503, body: { error: "provisioning_authority_unavailable" } };
        if (!matchesExact(approvalReference, options.provisioningApprovalReference)) return { kind: "error", status: 403, body: { error: "provisioning_approval_mismatch" } };
        return receiptOutcome(201, await port.authorizeProvisioning({ organisationId, requestedBy: actor, approvalReference }));
      }
      if (command.length === 2 && command[0] === "worker" && command[1] === "register") {
        return receiptOutcome(201, await port.registerWorker({
          organisationId,
          requestedBy: actor,
          roleVersionId: requiredBodyString(body, "roleVersionId") as never,
          displayName: requiredBodyString(body, "displayName"),
          purpose: requiredBodyString(body, "purpose"),
          runtimeProfileKey: requiredBodyString(body, "runtimeProfileKey"),
          autonomyLevel: requiredEnum(body, "autonomyLevel", ["GUIDED", "ASSISTED", "AUTONOMOUS"]),
        }));
      }
      if (command.length === 2 && command[0] === "work-unit" && command[1] === "create") {
        return receiptOutcome(201, await port.createWorkUnit({
          organisationId,
          requestedBy: actor,
          title: requiredBodyString(body, "title"),
          description: requiredBodyString(body, "description"),
          ...(body.outputContract === undefined ? {} : { outputContract: body.outputContract }),
        }));
      }
      if (command.length === 2 && command[0] === "run" && command[1] === "start") {
        // GAP-RUNID: the receipt may carry `runId`; the router passes through
        // whatever the command port attached rather than re-deriving it from the
        // `commandId == runId` convention. (The shipped service attaches only
        // `{commandId, canonicalVersion, acceptedAt}`, so today the field is
        // absent on this route — a port that attaches it needs no HTTP change.)
        // `leaseToken` is optional *here*: a `QUEUED` unit has no lease, and the
        // store refuses a `LEASED` one without the token. This route has no
        // field allowlist of its own, so the token needs only forwarding.
        return receiptOutcome(201, await port.startWorkUnitRun({
          organisationId,
          requestedBy: actor,
          workUnitId: requiredBodyString(body, "workUnitId") as never,
          ...optionalLeaseToken(body),
        }));
      }
      if (command.length === 2 && command[0] === "run" && command[1] === "complete") {
        const evidence = requiredRecord(body, "evidence");
        return receiptOutcome(200, await port.completeWorkUnitRun({
          organisationId,
          requestedBy: actor,
          workUnitId: requiredBodyString(body, "workUnitId") as never,
          runId: requiredBodyString(body, "runId") as never,
          evidence: {
            kind: requiredEnum(evidence, "kind", ["REPORT", "COMMIT", "TEST_RESULT", "DOCUMENT", "DATASET", "SCREENSHOT", "EXTERNAL_RECEIPT"]),
            uri: requiredBodyString(evidence, "uri"),
            contentHash: requiredBodyString(evidence, "contentHash"),
          },
        }));
      }
      if (command.length === 2 && command[0] === "goal" && command[1] === "create") {
        const parentGoalId = optionalBodyString(body, "parentGoalId");
        const projectId = optionalBodyString(body, "projectId");
        const targetAt = optionalBodyString(body, "targetAt");
        return receiptOutcome(201, await port.createGoal({
          organisationId,
          requestedBy: actor,
          title: requiredBodyString(body, "title"),
          description: requiredBodyString(body, "description"),
          scope: requiredEnum(body, "scope", ["ORGANISATION", "DEPARTMENT", "PROJECT", "TEAM"]),
          ownerActor: optionalActor(body, "ownerActor") ?? actor,
          ...(parentGoalId === undefined ? {} : { parentGoalId: parentGoalId as never }),
          ...(projectId === undefined ? {} : { projectId: projectId as never }),
          ...(body.successMeasures !== undefined ? { successMeasures: requiredStringArray(body, "successMeasures") } : {}),
          ...(targetAt === undefined ? {} : { targetAt }),
        }));
      }
      if (command.length === 2 && command[0] === "goal" && command[1] === "update") {
        const goalId = requiredBodyString(body, "goalId") as never;
        const parentGoalId = body.parentGoalId === undefined ? undefined : optionalBodyString(body, "parentGoalId");
        const projectId = body.projectId === undefined ? undefined : optionalBodyString(body, "projectId");
        const targetAt = body.targetAt === undefined ? undefined : optionalBodyString(body, "targetAt");
        return receiptOutcome(200, await port.updateGoal({
          organisationId, requestedBy: actor, goalId,
          ...(body.title !== undefined ? { title: requiredBodyString(body, "title") } : {}),
          ...(body.description !== undefined ? { description: requiredBodyString(body, "description") } : {}),
          ...(body.scope !== undefined ? { scope: requiredEnum(body, "scope", ["ORGANISATION", "DEPARTMENT", "PROJECT", "TEAM"]) } : {}),
          ...(body.ownerActor !== undefined ? { ownerActor: requiredActor(body, "ownerActor") } : {}),
          ...(parentGoalId === undefined ? {} : { parentGoalId: parentGoalId as never }),
          ...(projectId === undefined ? {} : { projectId: projectId as never }),
          ...(body.successMeasures !== undefined ? { successMeasures: requiredStringArray(body, "successMeasures") } : {}),
          ...(targetAt === undefined ? {} : { targetAt }),
          ...(body.status !== undefined ? { status: requiredEnum(body, "status", ["PLANNED", "ACTIVE", "FAILED", "CANCELLED"]) } : {}),
        }));
      }
      if (command.length === 2 && command[0] === "goal" && command[1] === "achieve") {
        return receiptOutcome(200, await port.achieveGoal({ organisationId, requestedBy: actor, goalId: requiredBodyString(body, "goalId") as never, rationale: requiredBodyString(body, "rationale") }));
      }
      if (command.length === 1 && command[0] === "intent") {
        const text = requiredBodyString(body, "text");
        return receiptOutcome(201, await port.createIntent({ organisationId, requestedBy: actor, text }));
      }
      if (command.length === 2 && command[0] === "plan" && command[1] === "confirm") {
        const planId = requiredBodyString(body, "planId") as never;
        return receiptOutcome(200, await port.confirmPlan({ organisationId, planId, confirmedBy: actor }));
      }
      if (command.length === 2 && command[0] === "work-unit" && command[1] === "dispatch") {
        const workUnitId = requiredBodyString(body, "workUnitId") as never;
        const workerId = requiredBodyString(body, "workerId") as never;
        return receiptOutcome(200, await port.dispatchWorkUnit({ organisationId, workUnitId, workerId, requestedBy: actor }));
      }
      if (command.length === 2 && command[0] === "critic" && command[1] === "review") {
        const review = requiredRecord(body, "review");
        const criticWorkerId = requiredBodyString(review, "criticWorkerId") as never;
        return receiptOutcome(200, await port.submitCriticReview({ organisationId, review: {
          workUnitId: requiredBodyString(review, "workUnitId") as never,
          runId: requiredBodyString(review, "runId") as never,
          criticWorkerId,
          reviewedBy: actor,
          outcome: requiredOutcome(review, ["PASS", "REVISE", "ESCALATE"]),
          rationale: requiredBodyString(review, "rationale"),
        } }));
      }
      if (command.length === 2 && command[0] === "guardian" && command[1] === "verdict") {
        const verdict = requiredRecord(body, "verdict");
        const evidenceIds = requiredStringArray(verdict, "evidenceIds");
        const runId = optionalBodyString(verdict, "runId");
        const requireVerifiedEvidence = optionalBoolean(verdict, "requireVerifiedEvidence");
        return receiptOutcome(200, await port.submitGuardianVerdict({ organisationId, verdict: {
          workUnitId: requiredBodyString(verdict, "workUnitId") as never,
          ...(runId ? { runId: runId as never } : {}),
          outcome: requiredOutcome(verdict, ["ACCEPT", "REVISE", "ESCALATE", "REJECT"]),
          decidedBy: actor,
          rationale: requiredBodyString(verdict, "rationale"),
          evidenceIds: evidenceIds as never[],
          ...(requireVerifiedEvidence === undefined ? {} : { requireVerifiedEvidence }),
        } }));
      }

      // ---- harness command surface, PRD §3 --------------------------------
      // `requestedBy` is accepted but never trusted: the actor always comes from
      // the access token, exactly as on the commands above.
      if (wire === MYCELIUM_COMMAND_NAMES.WORK_UNIT_CLAIM) {
        assertOnlyFields(body, ["organisationId", "workUnitId", "requestedBy", "leaseSeconds", "correlationId"]);
        const leaseSeconds = optionalInteger(body, "leaseSeconds", 60, 3600);
        return receiptOutcome(201, await port.claimWorkUnit({
          organisationId,
          workUnitId: requiredBodyString(body, "workUnitId") as never,
          requestedBy: actor,
          ...(leaseSeconds === undefined ? {} : { leaseSeconds }),
          ...optionalCorrelation(body),
        }));
      }
      if (wire === MYCELIUM_COMMAND_NAMES.RUN_FAIL) {
        assertOnlyFields(body, ["organisationId", "workUnitId", "runId", "outcome", "reasonCode", "reason", "receipts", "leaseToken", "requestedBy", "correlationId"]);
        return receiptOutcome(200, await port.failWorkUnitRun({
          organisationId,
          workUnitId: requiredBodyString(body, "workUnitId") as never,
          runId: requiredBodyString(body, "runId") as never,
          outcome: requiredEnum(body, "outcome", RUN_FAILURE_OUTCOMES),
          reasonCode: requiredEnum(body, "reasonCode", RUN_FAILURE_REASON_CODES),
          reason: requiredBodyString(body, "reason"),
          requestedBy: actor,
          ...(body.receipts === undefined ? {} : { receipts: requiredReceipts(body, "receipts") }),
          ...optionalLeaseToken(body),
          ...optionalCorrelation(body),
        }));
      }
      if (wire === MYCELIUM_COMMAND_NAMES.ESCALATION_OPEN) {
        assertOnlyFields(body, ["organisationId", "workUnitId", "runId", "question", "leaseToken", "requestedBy", "correlationId"]);
        return receiptOutcome(201, await port.openEscalation({
          organisationId,
          workUnitId: requiredBodyString(body, "workUnitId") as never,
          runId: requiredBodyString(body, "runId") as never,
          question: requiredText(body, "question", 4000),
          requestedBy: actor,
          ...optionalLeaseToken(body),
          ...optionalCorrelation(body),
        }));
      }
      if (wire === MYCELIUM_COMMAND_NAMES.ESCALATION_ANSWER) {
        assertOnlyFields(body, ["organisationId", "escalationId", "answer", "requestedBy", "correlationId"]);
        return receiptOutcome(200, await port.answerEscalation({
          organisationId,
          escalationId: requiredBodyString(body, "escalationId") as never,
          answer: requiredBodyString(body, "answer"),
          requestedBy: actor,
          ...optionalCorrelation(body),
        }));
      }
      if (wire === MYCELIUM_COMMAND_NAMES.EVIDENCE_ATTACH) {
        // The lease token is enforced by the store (`assertEvidenceAttachmentAuthority`
        // -> `assertLeaseToken`) for an AGENT on a RUNNING run, so the harness can
        // send one uniform body on every leased command. A terminal run needs no
        // token: the executor owns the account of what it produced.
        assertOnlyFields(body, ["organisationId", "workUnitId", "runId", "kind", "uri", "contentHash", "contentBase64", "bytes", "leaseToken", "requestedBy", "correlationId"]);
        const bytes = optionalInteger(body, "bytes", 0);
        // Optional on purpose: without it canonical records an unverified claim,
        // with it canonical recomputes the digest and refuses a mismatch.
        const contentBase64 = optionalBodyString(body, "contentBase64");
        const attach: AttachEvidenceCommand = {
          organisationId,
          workUnitId: requiredBodyString(body, "workUnitId") as never,
          runId: requiredBodyString(body, "runId") as never,
          kind: requiredEnum(body, "kind", EVIDENCE_KINDS),
          uri: requiredBodyString(body, "uri"),
          contentHash: requiredHex64(body, "contentHash"),
          requestedBy: actor,
          ...(contentBase64 === undefined ? {} : { contentBase64 }),
          ...(bytes === undefined ? {} : { bytes }),
          ...optionalLeaseToken(body),
          ...optionalCorrelation(body),
        };
        return receiptOutcome(201, await port.attachEvidence(attach));
      }
      if (wire === MYCELIUM_COMMAND_NAMES.BUDGET_RESERVE) {
        assertOnlyFields(body, ["organisationId", "workUnitId", "windowSeconds", "units", "requestedBy", "correlationId"]);
        return receiptOutcome(201, await port.reserveBudget({
          organisationId,
          workUnitId: requiredBodyString(body, "workUnitId") as never,
          windowSeconds: requiredInteger(body, "windowSeconds", 1),
          units: requiredInteger(body, "units", 0),
          requestedBy: actor,
          ...optionalCorrelation(body),
        }));
      }
      if (wire === ATTESTATION_COMMAND_WIRE_NAME) {
        // `verifier/attest` (000027). The body carries no verifier: the signer is
        // the authenticated actor, and canonical files the attestation under that
        // actor's registered key. `signature` is base64 and `signedAt` an ISO-8601
        // instant; both are validated strictly in the service so that a malformed
        // signature is the same 403 a wrong one gets, not a 400 about shape.
        assertOnlyFields(body, ["organisationId", "runId", "workUnitId", "artefactKind", "contentHash", "signature", "signedAt", "requestedBy", "correlationId"]);
        return receiptOutcome(201, await port.attestEvidence({
          organisationId,
          runId: requiredBodyString(body, "runId") as never,
          workUnitId: requiredBodyString(body, "workUnitId") as never,
          artefactKind: requiredEnum(body, "artefactKind", EVIDENCE_KINDS),
          contentHash: requiredHex64(body, "contentHash"),
          signature: requiredBodyString(body, "signature"),
          signedAt: requiredBodyString(body, "signedAt"),
          requestedBy: actor,
          ...optionalCorrelation(body),
        }));
      }
      return undefined;
    };

    // Only consult the store when the caller supplied a key: an absent header
    // means "run once", with no lookup and no ordering dependency on the store.
    // With a key the scope is claimed *before* the command runs: the claim is a
    // single atomic statement, so a concurrent duplicate cannot slip between a
    // lookup and a write and execute the effect twice.
    const idempotent = idempotencyKey === undefined || store === undefined
      ? undefined
      : await beginIdempotentCommand({ store, actor, organisationId, idempotencyKey, commandType: wire, payload: body });

    if (idempotent?.replay) {
      // A replay returns a receipt without executing anything, so it passes the
      // same policy decision the command would have passed. The tenant comes
      // from the record — the tenant the effect actually happened in — and the
      // decision proves this actor holds this command there now.
      await assertReplayAuthorized({ options, wire, organisationId: idempotent.replay.organisationId, actor, payload: body });
      return json(response, 200, idempotent.replay.receipt);
    }

    let outcome: CommandOutcome | undefined;
    try {
      outcome = await dispatch();
    } catch (error) {
      // Nothing was effected, so the claim is given back and a genuine retry of
      // the same key is free to run.
      await releaseClaim(idempotent);
      throw error;
    }
    if (!outcome) {
      await releaseClaim(idempotent);
      return json(response, 404, { error: "command_not_found" });
    }
    if (outcome.kind === "error") {
      await releaseClaim(idempotent);
      return json(response, outcome.status, outcome.body);
    }

    if (!idempotent) return json(response, outcome.status, outcome.receipt);

    await idempotent.record(outcome.receipt);
    // A receipt that reports an idempotent replay is a 200 whatever its create-status would be.
    return json(response, outcome.receipt.idempotentReplay === true ? 200 : outcome.status, outcome.receipt);
  } catch (error) {
    if (error instanceof IdempotencyKeyMissingError) return json(response, 400, { error: "idempotency_key_required", reason: error.message });
    if (error instanceof IdempotencyKeyReuseError) return json(response, 409, { error: "idempotency_key_reuse", reason: error.message });
    if (error instanceof IdempotencyInProgressError) return json(response, 409, { error: "idempotency_in_progress", reason: error.message });
    if (error instanceof CommandDeniedError) return json(response, 403, { error: "command_denied", reason: error.reason });
    // A signed assertion canonical will not record. 403 because the caller asked
    // to speak as a verifier canonical does not trust, and retrying the same body
    // can never succeed: the code says which half failed.
    if (error instanceof AttestationRefusedError) return json(response, 403, { error: error.code, reason: error.detail });
    if (error instanceof CommandPreconditionError) return json(response, 409, { error: "command_precondition_failed", reason: error.message });
    if (error instanceof BodyValidationError) return json(response, 400, { error: "invalid_command_body", reason: error.message });
    throw error;
  }
}

const RUN_FAILURE_OUTCOMES = ["FAILED", "TIMEOUT", "BLOCKED", "REFUSED", "CANCELLED"] as const;

/**
 * The governed command type a replay is authorised against, per wire name.
 *
 * This mirrors the `authorize()` calls inside the command service. It must stay
 * explicit: deriving the type from the wire name would silently authorise a
 * replay against the wrong policy, and a missing entry is a refusal, never a
 * default allow. `membership/bootstrap` and `provisioning/authorize` are absent
 * because the service makes no policy decision for them — bootstrap is a
 * tenant's first command and provisioning is gated by the approval reference,
 * which is re-checked on every request.
 */
const REPLAY_GOVERNED_COMMAND_TYPES: Readonly<Partial<Record<string, GovernedCommandType>>> = {
  "worker/register": "mycelium.worker.register",
  "work-unit/create": "mycelium.work-unit.create",
  "run/start": "mycelium.run.start",
  "run/complete": "mycelium.run.complete",
  intent: "mycelium.intent.create",
  "goal/create": "mycelium.goal.create",
  "goal/update": "mycelium.goal.update",
  "goal/achieve": "mycelium.goal.achieve",
  "plan/confirm": "mycelium.plan.confirm",
  "work-unit/dispatch": "mycelium.work-unit.dispatch",
  "critic/review": "mycelium.critic.review",
  "guardian/verdict": "mycelium.guardian.verdict",
  [MYCELIUM_COMMAND_NAMES.WORK_UNIT_CLAIM]: "mycelium.work-unit.claim",
  [MYCELIUM_COMMAND_NAMES.RUN_FAIL]: "mycelium.run.fail",
  [MYCELIUM_COMMAND_NAMES.ESCALATION_OPEN]: "mycelium.escalation.open",
  [MYCELIUM_COMMAND_NAMES.ESCALATION_ANSWER]: "mycelium.escalation.answer",
  [MYCELIUM_COMMAND_NAMES.EVIDENCE_ATTACH]: "mycelium.evidence.attach",
  [MYCELIUM_COMMAND_NAMES.BUDGET_RESERVE]: "mycelium.budget.reserve",
  [ATTESTATION_COMMAND_WIRE_NAME]: "mycelium.verifier.attest",
};

/**
 * Arbitration A, second half: a stored receipt is only served to a caller who
 * could still make the call.
 *
 * The receipt is returned before `dispatch()` runs, so this is the only place
 * the policy is consulted on a replay. The tenant is the one recorded against
 * the effect — never the request's claim about it — and the decision proves the
 * authenticated actor holds this command in that tenant, so a guessed key plus
 * a guessed organisation answers nothing.
 */
async function assertReplayAuthorized(input: {
  options: MyceliumApiOptions;
  wire: string;
  organisationId: string;
  actor: MyceliumActor;
  payload: unknown;
}): Promise<void> {
  const commandType = REPLAY_GOVERNED_COMMAND_TYPES[input.wire];
  // No policy decision exists for this command to replay (bootstrap and
  // provisioning); the actor-bound record and the approval reference are what
  // the original call was authorised by.
  if (commandType === undefined) return;
  const authorizer = input.options.replayAuthorizer;
  // Without an authorizer the actor-bound record is the proof: the key cannot
  // be found under any other actor, so only the caller who made the original,
  // already-authorised call can reach this row. Production composes
  // `createPostgresReplayAuthorizer` so the decision is re-run as well.
  if (!authorizer) return;
  const decision = await authorizer.authorize({
    commandType,
    organisationId: id(input.organisationId) as unknown as CanonicalId,
    actor: input.actor,
    payload: input.payload,
  });
  if (decision.outcome === "ALLOW") return;
  throw new CommandDeniedError(commandType, decision.reason ?? "the caller may not replay this command");
}

/** Give a claim back after a failure, without masking the failure itself. */
async function releaseClaim(idempotent: IdempotentCommand | undefined): Promise<void> {
  if (!idempotent) return;
  try {
    await idempotent.release();
  } catch (error) {
    // The claim lease expires on its own; the caller's error is what matters.
    console.error("Idempotency-Key release failed", error);
  }
}

class BodyValidationError extends Error {}

function readJson(request: IncomingMessage): Promise<unknown> {
  return new Promise((resolve, reject) => {
    let value = "";
    request.setEncoding("utf8");
    request.on("data", (chunk: string) => { value += chunk; if (value.length > 1_000_000) reject(new BodyValidationError("request body is too large")); });
    request.on("end", () => { try { resolve(value ? JSON.parse(value) as unknown : {}); } catch { reject(new BodyValidationError("request body is not valid JSON")); } });
    request.on("error", reject);
  });
}

function requiredBodyString(record: Record<string, unknown>, field: string): string {
  const value = record[field];
  if (typeof value !== "string" || !value.trim()) throw new BodyValidationError(`${field} is required`);
  return value.trim();
}
function optionalBodyString(record: Record<string, unknown>, field: string): string | undefined {
  const value = record[field];
  if (value === undefined || value === null) return undefined;
  return requiredBodyString(record, field);
}
function requiredText(record: Record<string, unknown>, field: string, maxLength: number): string {
  const value = requiredBodyString(record, field);
  if (value.length > maxLength) throw new BodyValidationError(`${field} must be at most ${maxLength} characters`);
  return value;
}
function requiredHex64(record: Record<string, unknown>, field: string): string {
  const value = requiredBodyString(record, field);
  if (!/^[a-f0-9]{64}$/i.test(value)) throw new BodyValidationError(`${field} must be a 64-character hexadecimal SHA-256 digest`);
  return value;
}
function optionalBoolean(record: Record<string, unknown>, field: string): boolean | undefined {
  const value = record[field];
  if (value === undefined || value === null) return undefined;
  if (typeof value !== "boolean") throw new BodyValidationError(`${field} must be a boolean`);
  return value;
}
function optionalInteger(record: Record<string, unknown>, field: string, min: number, max?: number): number | undefined {
  const value = record[field];
  if (value === undefined || value === null) return undefined;
  if (typeof value !== "number" || !Number.isInteger(value)) throw new BodyValidationError(`${field} must be an integer`);
  if (value < min) throw new BodyValidationError(`${field} must be at least ${min}`);
  if (max !== undefined && value > max) throw new BodyValidationError(`${field} must be at most ${max}`);
  return value;
}
function requiredInteger(record: Record<string, unknown>, field: string, min: number, max?: number): number {
  const value = optionalInteger(record, field, min, max);
  if (value === undefined) throw new BodyValidationError(`${field} is required`);
  return value;
}
function requiredRecord(record: Record<string, unknown>, field: string): Record<string, unknown> {
  const value = record[field];
  if (!isRecord(value)) throw new BodyValidationError(`${field} must be an object`);
  return value;
}
function requiredActor(record: Record<string, unknown>, field: string): { type: "HUMAN" | "AGENT" | "SYSTEM"; id: never } {
  const value = requiredRecord(record, field);
  const type = requiredEnum(value, "type", ["HUMAN", "AGENT", "SYSTEM"]);
  return { type, id: requiredBodyString(value, "id") as never };
}
function optionalActor(record: Record<string, unknown>, field: string): { type: "HUMAN" | "AGENT" | "SYSTEM"; id: never } | undefined {
  return record[field] === undefined || record[field] === null ? undefined : requiredActor(record, field);
}
function requiredStringArray(record: Record<string, unknown>, field: string): string[] {
  const value = record[field];
  if (!Array.isArray(value) || value.some((item) => typeof item !== "string" || !item.trim())) throw new BodyValidationError(`${field} must be a string array`);
  return value.map((item) => (item as string).trim());
}
function requiredOutcome<T extends string>(record: Record<string, unknown>, allowed: readonly T[]): T {
  const value = record.outcome;
  if (typeof value !== "string" || !allowed.includes(value as T)) throw new BodyValidationError(`outcome must be one of ${allowed.join(", ")}`);
  return value as T;
}
function requiredEnum<T extends string>(record: Record<string, unknown>, field: string, allowed: readonly T[]): T {
  const value = record[field];
  if (typeof value !== "string" || !allowed.includes(value as T)) throw new BodyValidationError(`${field} must be one of ${allowed.join(", ")}`);
  return value as T;
}
function requiredReceipts(record: Record<string, unknown>, field: string): RunReceiptInput[] {
  const value = record[field];
  if (!Array.isArray(value)) throw new BodyValidationError(`${field} must be an array`);
  return value.map((item, index) => {
    const path = `${field}[${index}]`;
    if (!isRecord(item)) throw new BodyValidationError(`${path} must be an object`);
    assertOnlyFields(item, ["kind", "status", "payload"], path);
    const payload = item.payload;
    if (payload !== undefined && !isRecord(payload)) throw new BodyValidationError(`${path}.payload must be an object`);
    return {
      kind: requiredEnum(item, "kind", ["LICENCE", "BUDGET", "TIMEOUT", "ROLLBACK"]),
      status: requiredBodyString(item, "status"),
      ...(payload === undefined ? {} : { payload: payload as Record<string, unknown> }),
    };
  });
}
/** Rejects unknown fields, so a typo cannot silently become a default. */
function assertOnlyFields(record: Record<string, unknown>, allowed: readonly string[], path?: string): void {
  const prefix = path ? `${path}.` : "";
  for (const field of Object.keys(record)) {
    if (!allowed.includes(field)) throw new BodyValidationError(`${prefix}${field} is not a recognised field`);
  }
}
function optionalCorrelation(record: Record<string, unknown>): { correlationId?: string } {
  const value = optionalBodyString(record, "correlationId");
  return value === undefined ? {} : { correlationId: value };
}
/**
 * The lease token a leased command presents, forwarded verbatim.
 *
 * Optional in the body by design: whether a token is required is the store's
 * decision, not the router's. `run/start` needs none on a `QUEUED` unit, and
 * `run/fail` is deliberately open to a `HUMAN` operator who holds no lease, so
 * a body without one is forwarded as no field at all and the store's own
 * `lease_token_required` is the refusal the caller sees. A non-string value is
 * a 400 here, before any effect.
 */
function optionalLeaseToken(record: Record<string, unknown>): { leaseToken?: CanonicalId } {
  const value = optionalBodyString(record, "leaseToken");
  return value === undefined ? {} : { leaseToken: value as CanonicalId };
}
function firstHeader(value: string | string[] | undefined): string | undefined { return Array.isArray(value) ? value[0] : value; }
function isRecord(value: unknown): value is Record<string, unknown> { return typeof value === "object" && value !== null && !Array.isArray(value); }
function matchesExact(provided: string, expected: string): boolean {
  const candidate = Buffer.from(provided);
  const configured = Buffer.from(expected);
  return candidate.length === configured.length && timingSafeEqual(candidate, configured);
}
