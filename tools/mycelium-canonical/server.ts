/**
 * A stand-in for the canonical Mycelium API — the counterpart GAOT's B5 handoff
 * calls and the thing `MYCELIUM_API_BASE_URL` must point at.
 *
 * GAOT must never mint the receipt that proves a work unit was accepted, so this
 * runs as its own process on its own port (default 127.0.0.1:3200) rather than
 * inside the console. It implements exactly the one command GAOT's governed
 * client calls, `POST /v1/commands/work-unit/create`, plus `/v1/health` — the
 * two routes the A1–A10 rehearsal probe and the handoff proofs need.
 *
 * What it is not: a policy engine. It refuses a packet it cannot dispatch by
 * name and records the acknowledgement it issued; it never infers approval from
 * the caller's say-so and never repairs a caller's correlation id.
 *
 *   node_modules/.bin/tsx tools/mycelium-canonical/server.ts
 *   node_modules/.bin/tsx tools/mycelium-canonical/server.ts --self-check
 */
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { randomUUID, timingSafeEqual } from "node:crypto";
import { appendFileSync, mkdirSync, readFileSync, existsSync } from "node:fs";
import path from "node:path";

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
}

interface StoredCommand {
  receipt: Receipt;
  correlationId: string;
}

function envOrThrow(name: string): string {
  const value = process.env[name]?.trim();
  if (!value) throw new Error(`${name} must be set.`);
  return value;
}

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

  constructor(private readonly file: string) {
    if (!existsSync(file)) return;
    for (const line of readFileSync(file, "utf8").split("\n")) {
      if (!line.trim()) continue;
      const entry = JSON.parse(line) as { idempotencyKey: string } & StoredCommand;
      this.remember(entry.idempotencyKey, entry);
    }
  }

  find(idempotencyKey: string): StoredCommand | undefined {
    return this.byIdempotencyKey.get(idempotencyKey);
  }

  correlationTaken(correlationId: string): boolean {
    return this.byCorrelation.has(correlationId);
  }

  record(idempotencyKey: string, command: StoredCommand): void {
    appendFileSync(
      this.file,
      `${JSON.stringify({ idempotencyKey, ...command })}\n`,
      { mode: 0o600 },
    );
    this.remember(idempotencyKey, command);
  }

  private remember(idempotencyKey: string, command: StoredCommand): void {
    this.byIdempotencyKey.set(idempotencyKey, command);
    this.byCorrelation.set(command.correlationId, idempotencyKey);
  }
}

export interface CanonicalServiceOptions {
  serviceToken: string;
  stateDirectory: string;
  now?: () => Date;
}

export function createMyceliumCanonicalService(options: CanonicalServiceOptions) {
  if (options.serviceToken.length < MIN_TOKEN_LENGTH) {
    throw new Error(`MYCELIUM_API_TOKEN must be at least ${MIN_TOKEN_LENGTH} characters.`);
  }
  const now = options.now ?? (() => new Date());
  mkdirSync(options.stateDirectory, { recursive: true, mode: 0o700 });
  const ledger = new CommandLedger(path.join(options.stateDirectory, "receipts.jsonl"));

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

  const server = createServer(async (req, res) => {
    const url = new URL(req.url ?? "/", "http://127.0.0.1");

    if (req.method === "GET" && url.pathname === "/v1/health") {
      // `live`/`observedAt` is the shape `MyceliumHealthPort` declares and the
      // one GAOT's read client validates; anything else reads as offline.
      send(res, 200, { status: "live", observedAt: now().toISOString(), version: VERSION });
      return;
    }
    if (req.method !== "POST" || url.pathname !== "/v1/commands/work-unit/create") {
      send(res, 404, { error: "canonical_command_route_missing" });
      return;
    }

    const serviceToken = req.headers.authorization?.replace(/^Bearer\s+/i, "").trim();
    if (!serviceToken) {
      send(res, 401, { error: "service_token_required" });
      return;
    }
    if (!tokenMatches(serviceToken, options.serviceToken)) {
      send(res, 403, { error: "service_token_invalid" });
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

    const outcome = createWorkUnit(body);
    send(res, outcome.status, outcome.payload);
  });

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

    const { server } = createMyceliumCanonicalService({ serviceToken, stateDirectory });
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
