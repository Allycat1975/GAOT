/**
 * A stand-in for the canonical Mycelium API — the counterpart GAOT's B5 handoff
 * calls and the thing `MYCELIUM_API_BASE_URL` must point at.
 *
 * GAOT must never mint the receipt that proves a work unit was accepted, so this
 * runs as its own process on its own port (default 127.0.0.1:3200) rather than
 * inside the console. It implements the commands GAOT's governed client and the
 * Guardian's own acts need — `POST /v1/commands/work-unit/create`,
 * `POST /v1/commands/verdict/create` (accept or refuse a run's result) and
 * `POST /v1/commands/company/create` — the company projection read
 * `GET /v1/companies/:id`, the acknowledgement read
 * `GET /v1/commands/receipts/:id`, and `/v1/health`.
 *
 * What it is not: a policy engine. It refuses a packet it cannot dispatch by
 * name and records the acknowledgement it issued; it never infers approval from
 * the caller's say-so and never repairs a caller's correlation id.
 *
 *   node_modules/.bin/tsx tools/mycelium-canonical/server.ts
 *   node_modules/.bin/tsx tools/mycelium-canonical/server.ts --self-check
 */
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { createHash, randomUUID, timingSafeEqual } from "node:crypto";
import { appendFileSync, mkdirSync, readFileSync, existsSync } from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";

// `tools/` carries no node_modules of its own, so borrow the driver the
// `@paperclipai/db` package already resolves and uses (`postgres.js`).
const requireFromDb = createRequire(new URL("../../packages/db/package.json", import.meta.url));
const postgres = requireFromDb("postgres");

const SERVICE = "mycelium-canonical";
const VERSION = "1.0.0";
const CANONICAL_VERSION = 1;
const DISPATCH_CAPABILITY = "gaot-work-unit-dispatch";
const DISPATCHABLE_ACTIONS = ["publish", "create_work_unit"];
const MIN_TOKEN_LENGTH = 32;
const MAX_BODY_BYTES = 1_048_576;

interface Receipt {
  commandId: string;
  acceptedAt: string;
  canonicalVersion: number;
  correlationId?: string;
  /** The state a command without a correlation id wrote, so the receipt names it. */
  verdictId?: string;
  companyId?: string;
}

interface StoredCommand {
  receipt: Receipt;
  correlationId?: string;
}

type Outcome = { status: number; payload: unknown };

/** The two decisions a Guardian may give, and the approval status each records. */
const VERDICT_STATUS: Record<string, string> = { accepted: "approved", refused: "rejected" };
/** Projection kinds a canonical run and work unit are bound under, as GAOT writes them. */
const RUN_KINDS = ["run", "heartbeat_run", "heartbeat-run"];
const WORK_UNIT_KINDS = ["issue", "work_unit", "work-unit"];

function envOrThrow(name: string): string {
  const value = process.env[name]?.trim();
  if (!value) throw new Error(`${name} must be set.`);
  return value;
}

const bearerToken = (req: IncomingMessage): string | undefined =>
  req.headers.authorization?.replace(/^Bearer\s+/i, "").trim() || undefined;

function tokenMatches(actual: string | undefined, expected: string): boolean {
  if (!actual) return false;
  const a = Buffer.from(actual);
  const b = Buffer.from(expected);
  return a.length === b.length && timingSafeEqual(a, b);
}

function readBody(req: IncomingMessage): Promise<string> {
  return new Promise((resolve, reject) => {
    let size = 0;
    const chunks: Buffer[] = [];
    req.on("data", (chunk: Buffer) => {
      size += chunk.length;
      if (size > MAX_BODY_BYTES) {
        reject(new Error("body_too_large"));
        req.destroy();
        return;
      }
      chunks.push(chunk);
    });
    req.on("end", () => resolve(Buffer.concat(chunks).toString("utf8")));
    req.on("error", reject);
  });
}

function send(res: ServerResponse, status: number, body: unknown): void {
  const payload = JSON.stringify(body);
  res.writeHead(status, {
    "content-type": "application/json",
    "content-length": Buffer.byteLength(payload),
    "cache-control": "no-store",
  });
  res.end(payload);
}

const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);

const str = (value: unknown): string | undefined =>
  typeof value === "string" && value.trim() !== "" ? value : undefined;

/** The durable record of accepted commands, keyed by idempotency key. */
class CommandLedger {
  private readonly byIdempotencyKey = new Map<string, StoredCommand>();
  private readonly byCorrelation = new Map<string, string>();
  private readonly byCommandId = new Map<string, Receipt>();

  constructor(private readonly file: string) {
    if (!existsSync(file)) return;
    for (const line of readFileSync(file, "utf8").split("\n")) {
      if (!line.trim()) continue;
      const entry = JSON.parse(line) as { idempotencyKey?: string } & StoredCommand;
      if (!entry.idempotencyKey) {
        this.byCommandId.set(entry.receipt.commandId, entry.receipt);
        continue;
      }
      this.remember(entry.idempotencyKey, entry);
    }
  }

  find(idempotencyKey: string): StoredCommand | undefined {
    return this.byIdempotencyKey.get(idempotencyKey);
  }

  correlationTaken(correlationId: string): boolean {
    return this.byCorrelation.has(correlationId);
  }

  findReceipt(commandId: string): Receipt | undefined {
    return this.byCommandId.get(commandId);
  }

  record(idempotencyKey: string, command: StoredCommand): void {
    appendFileSync(
      this.file,
      `${JSON.stringify({ idempotencyKey, ...command })}\n`,
      { mode: 0o600 },
    );
    this.remember(idempotencyKey, command);
  }

  /** A command that carries no idempotency key: the receipt is the whole record. */
  recordReceipt(receipt: Receipt): void {
    appendFileSync(this.file, `${JSON.stringify({ receipt })}\n`, { mode: 0o600 });
    this.byCommandId.set(receipt.commandId, receipt);
  }

  private remember(idempotencyKey: string, command: StoredCommand): void {
    this.byIdempotencyKey.set(idempotencyKey, command);
    if (command.correlationId) this.byCorrelation.set(command.correlationId, idempotencyKey);
    this.byCommandId.set(command.receipt.commandId, command.receipt);
  }
}

export interface CanonicalServiceOptions {
  serviceToken: string;
  stateDirectory: string;
  /** Where the company projection is read from. Absent: reads answer 503. */
  databaseUrl?: string;
  now?: () => Date;
}

export function createMyceliumCanonicalService(options: CanonicalServiceOptions) {
  if (options.serviceToken.length < MIN_TOKEN_LENGTH) {
    throw new Error(`MYCELIUM_API_TOKEN must be at least ${MIN_TOKEN_LENGTH} characters.`);
  }
  const now = options.now ?? (() => new Date());
  mkdirSync(options.stateDirectory, { recursive: true, mode: 0o700 });
  const ledger = new CommandLedger(path.join(options.stateDirectory, "receipts.jsonl"));
  // Lazy by nature: postgres.js connects on the first query, so a database that
  // is down is a 503 on the read, not a crash at boot.
  const sql = options.databaseUrl
    ? postgres(options.databaseUrl, { max: 2, connect_timeout: 2, onnotice: () => {} })
    : undefined;

  const COMPANY_STATUS: Record<string, string> = {
    active: "ACTIVE",
    paused: "PAUSED",
    suspended: "SUSPENDED",
    archived: "ARCHIVED",
  };
  const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

  async function readCompany(companyId: string): Promise<{ status: number; payload: unknown }> {
    if (!sql) return { status: 503, payload: { error: "canonical_state_unavailable" } };
    if (!UUID.test(companyId)) {
      return { status: 404, payload: { error: "canonical_company_not_found" } };
    }
    let rows: Array<{ id: string; name: string; status: string; updated_at: Date }>;
    try {
      rows = await sql`select id, name, status, updated_at
        from public.companies where id = ${companyId}::uuid limit 1`;
    } catch {
      // A database that is down or unmigrated is unavailable, never "not found".
      return { status: 503, payload: { error: "canonical_state_unavailable" } };
    }
    const row = rows[0];
    if (!row) return { status: 404, payload: { error: "canonical_company_not_found" } };
    const status = COMPANY_STATUS[row.status.toLowerCase()];
    if (!status) {
      // A status the client's union cannot carry is not silently reshaped.
      return { status: 503, payload: { error: "canonical_company_status_unsupported" } };
    }
    const updatedAt = new Date(row.updated_at);
    const observedAt = updatedAt.toISOString();
    return {
      status: 200,
      payload: {
        canonicalId: row.id,
        // shortcut: the row's own revision clock stands in for a canonical
        // version column; replace it when lifecycle tables exist.
        canonicalVersion: Math.floor(updatedAt.getTime() / 1000),
        sourceHash: createHash("sha256")
          .update(`${row.id}|${row.name}|${row.status}|${observedAt}`)
          .digest("hex"),
        observedAt,
        name: row.name,
        status,
      },
    };
  }

  function readReceipt(receiptId: string): { status: number; payload: unknown } {
    const receipt = ledger.findReceipt(receiptId);
    if (!receipt) return { status: 404, payload: { error: "canonical_receipt_not_found" } };
    return { status: 200, payload: receipt };
  }

  /** One immutable command. Everything below refuses before a row is written. */
  function createWorkUnit(body: Record<string, unknown>): { status: number; payload: unknown } {
    const organisationId = str(body.organisationId);
    const requestedBy = isRecord(body.requestedBy) ? body.requestedBy : undefined;
    const title = str(body.title);
    const description = str(body.description);
    const packet = isRecord(body.outputContract) ? body.outputContract : undefined;

    if (!organisationId || !requestedBy || !str(requestedBy.id) || !title || !description || !packet) {
      return { status: 400, payload: { error: "invalid_command" } };
    }
    if (requestedBy.type !== "HUMAN" && requestedBy.type !== "AGENT" && requestedBy.type !== "SYSTEM") {
      return { status: 400, payload: { error: "invalid_command" } };
    }

    const idempotencyKey = str(packet.idempotencyKey);
    const correlationId = str(packet.correlationId);
    if (!idempotencyKey || !correlationId) {
      return { status: 400, payload: { error: "invalid_command" } };
    }

    const route = isRecord(packet.route) ? packet.route : undefined;
    const approvedEffect = isRecord(packet.approvedEffect) ? packet.approvedEffect : undefined;
    const workUnit = isRecord(packet.workUnit) ? packet.workUnit : undefined;

    // Named refusals, in the order GAOT itself applies them.
    if (!str(approvedEffect?.action)) {
      return { status: 422, payload: { error: "approved_effect_action_missing" } };
    }
    if (str(route?.capability) !== DISPATCH_CAPABILITY) {
      return { status: 422, payload: { error: "route_capability_mismatch" } };
    }
    if (!DISPATCHABLE_ACTIONS.includes(str(workUnit?.requestedAction) ?? "")) {
      return { status: 422, payload: { error: "unsupported_requested_action" } };
    }

    const replay = ledger.find(idempotencyKey);
    if (replay) {
      if (replay.correlationId !== correlationId) {
        return { status: 409, payload: { error: "idempotency_key_already_used" } };
      }
      // Same key, same packet: the original acknowledgement, unchanged.
      return { status: 200, payload: replay.receipt };
    }
    if (ledger.correlationTaken(correlationId)) {
      return { status: 409, payload: { error: "correlation_already_dispatched" } };
    }

    const receipt: Receipt = {
      commandId: randomUUID(),
      acceptedAt: now().toISOString(),
      canonicalVersion: CANONICAL_VERSION,
      correlationId,
    };
    ledger.record(idempotencyKey, { receipt, correlationId });
    return { status: 201, payload: receipt };
  }

  /**
   * A Guardian verdict on a run's result. Canonical state is the approvals row
   * the console's demoted "accept a result" screen used to write; the run and
   * unit are known only through the projection bindings GAOT maintains.
   */
  async function createVerdict(body: Record<string, unknown>): Promise<Outcome> {
    const companyId = str(body.companyId);
    const runId = str(body.runId);
    const workUnitId = str(body.workUnitId);
    const decision = str(body.decision);
    const actor = str(body.actor);
    const note = body.note === undefined || body.note === null
      ? undefined
      : typeof body.note === "string"
        ? body.note
        : null;

    if (!companyId || !runId || !workUnitId || note === null) {
      return { status: 400, payload: { error: "invalid_command" } };
    }
    if (!decision || !VERDICT_STATUS[decision]) {
      return { status: 422, payload: { error: "verdict_decision_invalid" } };
    }
    if (!actor) return { status: 400, payload: { error: "verdict_actor_required" } };
    if (!UUID.test(companyId)) return { status: 404, payload: { error: "canonical_company_not_found" } };
    if (!sql) return { status: 503, payload: { error: "canonical_state_unavailable" } };

    const acceptedAt = now();
    let verdictId: string;
    try {
      const company = await sql`select 1 from public.companies where id = ${companyId}::uuid limit 1`;
      if (!company[0]) return { status: 404, payload: { error: "canonical_company_not_found" } };
      const bindings = await sql`select canonical_id, projection_kind from public.genesis_projection_bindings
        where company_id = ${companyId}::uuid and canonical_id in (${runId}, ${workUnitId})`;
      const isKnown = (id: string, kinds: string[]): boolean =>
        bindings.some(
          (row: { canonical_id: string; projection_kind: string }) =>
            row.canonical_id === id && kinds.includes(row.projection_kind),
        );
      if (!isKnown(workUnitId, WORK_UNIT_KINDS)) {
        return { status: 422, payload: { error: "verdict_work_unit_unknown" } };
      }
      if (!isKnown(runId, RUN_KINDS)) return { status: 422, payload: { error: "verdict_run_unknown" } };

      // The actor and the note go in verbatim: a verdict names who decided and why.
      const rows = await sql`insert into public.approvals
          (company_id, type, status, payload, decision_note, decided_by_user_id, decided_at)
        values (${companyId}::uuid, 'guardian_verdict', ${VERDICT_STATUS[decision]},
          ${sql.json({ decision, runId, workUnitId })}, ${note ?? null}, ${actor}, ${acceptedAt})
        returning id`;
      verdictId = rows[0].id as string;
    } catch {
      return { status: 503, payload: { error: "canonical_state_unavailable" } };
    }

    const receipt: Receipt = {
      commandId: randomUUID(),
      acceptedAt: acceptedAt.toISOString(),
      canonicalVersion: CANONICAL_VERSION,
      verdictId,
    };
    // shortcut: no idempotency key, so a repeated verdict writes a second row;
    // add one when GAOT starts retrying verdicts.
    ledger.recordReceipt(receipt);
    return { status: 201, payload: { receiptId: receipt.commandId, verdictId, acceptedAt: receipt.acceptedAt } };
  }

  /** A company is a row in `public.companies`; its prefix is unique by index. */
  async function createCompany(body: Record<string, unknown>): Promise<Outcome> {
    const name = str(body.name)?.trim();
    const issuePrefix = str(body.issuePrefix)?.trim();
    const actor = str(body.actor);

    if (!name) return { status: 400, payload: { error: "company_name_required" } };
    if (!issuePrefix) return { status: 400, payload: { error: "company_issue_prefix_required" } };
    if (!actor) return { status: 400, payload: { error: "company_actor_required" } };
    if (!sql) return { status: 503, payload: { error: "canonical_state_unavailable" } };

    let companyId: string;
    let storedPrefix: string;
    try {
      const rows = await sql`insert into public.companies (name, issue_prefix)
        values (${name}, ${issuePrefix}) returning id, issue_prefix`;
      companyId = rows[0].id as string;
      storedPrefix = rows[0].issue_prefix as string;
    } catch (error) {
      // 23505 is the unique index on issue_prefix; anything else is the store.
      if ((error as { code?: string }).code === "23505") {
        return { status: 409, payload: { error: "company_issue_prefix_taken" } };
      }
      return { status: 503, payload: { error: "canonical_state_unavailable" } };
    }

    const receipt: Receipt = {
      commandId: randomUUID(),
      acceptedAt: now().toISOString(),
      canonicalVersion: CANONICAL_VERSION,
      companyId,
    };
    ledger.recordReceipt(receipt);
    return {
      status: 201,
      payload: { receiptId: receipt.commandId, companyId, issuePrefix: storedPrefix },
    };
  }

  const server = createServer(async (req, res) => {
    const url = new URL(req.url ?? "/", "http://127.0.0.1");

    if (req.method === "GET" && url.pathname === "/v1/health") {
      // `live`/`observedAt` is the shape `MyceliumHealthPort` declares and the
      // one GAOT's read client validates; anything else reads as offline.
      send(res, 200, { status: "live", observedAt: now().toISOString(), version: VERSION });
      return;
    }
    const companyRoute = req.method === "GET" ? /^\/v1\/companies\/([^/]+)$/.exec(url.pathname) : null;
    const receiptRoute = req.method === "GET" ? /^\/v1\/commands\/receipts\/([^/]+)$/.exec(url.pathname) : null;
    const commands: Record<string, (body: Record<string, unknown>) => Outcome | Promise<Outcome>> = {
      "/v1/commands/work-unit/create": createWorkUnit,
      "/v1/commands/verdict/create": createVerdict,
      "/v1/commands/company/create": createCompany,
    };
    const handler = req.method === "POST" ? commands[url.pathname] : undefined;

    if (!companyRoute && !receiptRoute && !handler) {
      send(res, 404, { error: "canonical_command_route_missing" });
      return;
    }

    const serviceToken = bearerToken(req);
    if (!serviceToken) {
      send(res, 401, { error: "service_token_required" });
      return;
    }
    if (!tokenMatches(serviceToken, options.serviceToken)) {
      send(res, 403, { error: "service_token_invalid" });
      return;
    }
    if (companyRoute || receiptRoute) {
      // A read carries the service token only: GAOT's read client sends no actor
      // token, and serving a projection is not an authority decision.
      const outcome = receiptRoute
        ? readReceipt(decodeURIComponent(receiptRoute[1]))
        : await readCompany(decodeURIComponent((companyRoute as RegExpExecArray)[1]));
      send(res, outcome.status, outcome.payload);
      return;
    }
    // Not a read, so a command: the gate above already refused an unknown one.
    if (!handler) {
      send(res, 404, { error: "canonical_command_route_missing" });
      return;
    }

    // The actor's own token, passed through by GAOT; the canonical service is
    // the only thing that decides whether that actor may dispatch.
    if (!str(req.headers["x-supabase-access-token"])) {
      send(res, 401, { error: "actor_unauthorized" });
      return;
    }

    let body: Record<string, unknown>;
    try {
      const parsed: unknown = JSON.parse(await readBody(req));
      if (!isRecord(parsed)) throw new Error("body_must_be_an_object");
      body = parsed;
    } catch {
      send(res, 400, { error: "invalid_command" });
      return;
    }

    const outcome = await handler(body);
    send(res, outcome.status, outcome.payload);
  });

  server.on("close", () => void sql?.end({ timeout: 5 }));
  return { server, createWorkUnit };
}

async function selfCheck(): Promise<void> {
  const assert = (condition: unknown, label: string): void => {
    if (!condition) throw new Error(`self-check failed: ${label}`);
  };
  const token = "self-check-service-token-0123456789";
  const stateDirectory = path.join(process.env.TMPDIR ?? "/tmp", `mycelium-self-check-${process.pid}`);
  const { server } = createMyceliumCanonicalService({
    serviceToken: token,
    stateDirectory,
    now: () => new Date("2026-11-23T12:00:00.000Z"),
  });
  await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
  const address = server.address();
  const port = typeof address === "object" && address ? address.port : 0;
  const base = `http://127.0.0.1:${port}`;

  const packet = {
    organisationId: "org-1",
    requestedBy: { type: "HUMAN", id: "operator-1" },
    title: "Ship the seam",
    description: "Dispatch exactly one governed work unit.",
    outputContract: {
      idempotencyKey: "idem-1",
      correlationId: "corr-1",
      approvedEffect: { action: "publish" },
      route: { capability: "gaot-work-unit-dispatch" },
      workUnit: { requestedAction: "publish" },
    },
  };

  const call = (body: unknown, headers: Record<string, string> = {}) =>
    fetch(`${base}/v1/commands/work-unit/create`, {
      method: "POST",
      headers: { "content-type": "application/json", ...headers },
      body: JSON.stringify(body),
    });

  try {
    const health = await fetch(`${base}/v1/health`);
    assert(health.status === 200, "health answers 200");
    const healthBody = (await health.json()) as { status: string; observedAt: string };
    assert(healthBody.status === "live", "health reports live");
    assert(!Number.isNaN(Date.parse(healthBody.observedAt)), "health carries an observedAt timestamp");

    assert((await call(packet)).status === 401, "no service token is refused");
    assert(
      (await call(packet, { authorization: "Bearer wrong-wrong-wrong-wrong-wrong" })).status === 403,
      "a wrong service token is refused",
    );
    assert(
      (await call(packet, { authorization: `Bearer ${token}` })).status === 401,
      "a missing actor token is refused",
    );

    const auth = { authorization: `Bearer ${token}`, "x-supabase-access-token": "actor-1" };
    const accepted = await call(packet, auth);
    const receipt = (await accepted.json()) as Receipt;
    assert(accepted.status === 201, "a dispatchable packet is accepted");
    assert(receipt.correlationId === "corr-1", "the receipt echoes the correlation it accepted");
    assert(receipt.canonicalVersion === 1, "the receipt carries a canonical version");

    const replay = await call(packet, auth);
    assert(replay.status === 200, "the same packet replays as 200");
    assert(((await replay.json()) as Receipt).commandId === receipt.commandId, "the replay returns the original receipt");

    const reused = await call(
      { ...packet, outputContract: { ...packet.outputContract, correlationId: "corr-2" } },
      auth,
    );
    assert(reused.status === 409, "a reused key with another correlation conflicts");

    const wrongCapability = await call(
      {
        ...packet,
        outputContract: {
          ...packet.outputContract,
          idempotencyKey: "idem-2",
          correlationId: "corr-3",
          route: { capability: "something-else" },
        },
      },
      auth,
    );
    assert(wrongCapability.status === 422, "a foreign capability is refused by name");
    assert(
      ((await wrongCapability.json()) as { error: string }).error === "route_capability_mismatch",
      "the refusal names the mismatch",
    );

    const withToken = { authorization: `Bearer ${token}` };
    const stored = await fetch(`${base}/v1/commands/receipts/${receipt.commandId}`, { headers: withToken });
    assert(stored.status === 200, "a receipt is readable by its command id");
    assert(((await stored.json()) as Receipt).commandId === receipt.commandId, "the receipt keeps its command id");
    assert(
      (await fetch(`${base}/v1/commands/receipts/unknown-command`, { headers: withToken })).status === 404,
      "an unknown receipt is not found",
    );
    assert(
      (await fetch(`${base}/v1/commands/receipts/${receipt.commandId}`)).status === 401,
      "a receipt read needs the service token",
    );

    // No databaseUrl here: the read must say unavailable, never "no companies".
    const company = `${base}/v1/companies/11111111-1111-4111-8111-111111111111`;
    assert((await fetch(company, { headers: withToken })).status === 503, "a company read without a database is 503");
    assert((await fetch(company)).status === 401, "a company read needs the service token");

    // The two commands refuse before they reach a store they do not have.
    const command = (route: string, body: unknown) =>
      fetch(`${base}/v1/commands/${route}/create`, {
        method: "POST",
        headers: { "content-type": "application/json", ...auth },
        body: JSON.stringify(body),
      });
    const verdict = {
      companyId: "11111111-1111-4111-8111-111111111111",
      runId: "run-1",
      workUnitId: "wu-1",
      actor: "guardian-1",
    };
    const badDecision = await command("verdict", { ...verdict, decision: "maybe" });
    assert(badDecision.status === 422, "a verdict decision outside the two is refused");
    assert(
      ((await badDecision.json()) as { error: string }).error === "verdict_decision_invalid",
      "the refusal names the decision",
    );
    const noActor = await command("verdict", { ...verdict, decision: "accepted", actor: "  " });
    assert(noActor.status === 400, "a verdict without an actor is refused");
    assert(
      ((await noActor.json()) as { error: string }).error === "verdict_actor_required",
      "the refusal names the actor",
    );
    const noStore = await command("verdict", { ...verdict, decision: "accepted" });
    assert(noStore.status === 503, "a verdict without a store is unavailable, not accepted");

    assert((await command("company", { name: "  ", issuePrefix: "X", actor: "guardian-1" })).status === 400,
      "a company without a name is refused");
    assert((await command("company", { name: "Acme", issuePrefix: "", actor: "guardian-1" })).status === 400,
      "a company without a prefix is refused");
    assert((await command("company", { name: "Acme", issuePrefix: "ACME" })).status === 400,
      "a company without an actor is refused");
    assert((await command("company", { name: "Acme", issuePrefix: "ACME", actor: "guardian-1" })).status === 503,
      "a company without a store is unavailable, not created");
    assert((await command("verdict", {})).status === 400, "an empty verdict body is refused");
    assert((await fetch(`${base}/v1/commands/nothing/create`, { method: "POST" })).status === 404,
      "an unknown command route is 404");

    console.log("self-check: ok");
  } finally {
    await new Promise<void>((resolve) => server.close(() => resolve()));
  }
}

const invokedDirectly = process.argv[1]?.includes("mycelium-canonical");
if (invokedDirectly) {
  if (process.argv.includes("--self-check")) {
    selfCheck().catch((error: unknown) => {
      console.error(error instanceof Error ? error.message : error);
      process.exitCode = 1;
    });
  } else {
    const serviceToken = envOrThrow("MYCELIUM_API_TOKEN");
    const port = Number(process.env.MYCELIUM_CANONICAL_PORT?.trim() || 3200);
    const stateDirectory =
      process.env.MYCELIUM_CANONICAL_STATE?.trim() ||
      path.join(process.env.HOME ?? ".", ".mycelium-canonical");

    const { server } = createMyceliumCanonicalService({
      serviceToken,
      stateDirectory,
      databaseUrl: process.env.DATABASE_URL?.trim(),
    });
    server.listen(port, "127.0.0.1", () => {
      console.log(
        JSON.stringify({ service: SERVICE, version: VERSION, listening: `127.0.0.1:${port}`, stateDirectory }),
      );
    });
    for (const signal of ["SIGTERM", "SIGINT"] as const) {
      process.on(signal, () => server.close(() => process.exit(0)));
    }
  }
}
