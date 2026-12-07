/**
 * The operator page: the two acts the demoted screens no longer perform.
 *
 * One process, no framework. It serves a page that lists the runs awaiting a
 * verdict and posts the two commands the master-record service implements
 * (`tools/mycelium-canonical/server.ts`, `createVerdict` / `createCompany`).
 * It sends them the way the repo already does (`server/src/mycelium/command-client.ts:221-230`):
 * the service bearer plus the actor's own token in `x-supabase-access-token`.
 *
 * It is deliberately outside the screens app: invariant 2 (PRD §7.1) is that the
 * screens may not send commands, and this page is not a screen.
 *
 *   tsx tools/gaot-operator/server.ts
 *   tsx tools/gaot-operator/server.ts --self-check
 */
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { createRequire } from "node:module";

// `tools/` carries no node_modules: borrow the driver `@paperclipai/db` uses,
// exactly as `tools/mycelium-canonical/server.ts:29` does.
const requireFromDb = createRequire(new URL("../../packages/db/package.json", import.meta.url));
const postgres = requireFromDb("postgres") as (
  url: string,
  options?: Record<string, unknown>,
) => SqlFn;

type SqlFn = ((strings: TemplateStringsArray, ...args: unknown[]) => Promise<Record<string, unknown>[]>) & {
  end(options?: { timeout?: number }): Promise<void>;
};

const CONSOLE_URL = (process.env.GAOT_CONSOLE_URL?.trim() || "http://127.0.0.1:3100").replace(/\/+$/, "");
const CANONICAL_URL = (process.env.MYCELIUM_API_BASE_URL?.trim() || "http://127.0.0.1:3200").replace(/\/+$/, "");
const SERVICE_TOKEN = process.env.MYCELIUM_API_TOKEN?.trim() ?? "";
const DATABASE_URL = process.env.DATABASE_URL?.trim();
const LISTEN_PORT = Number(process.env.GAOT_OPERATOR_PORT?.trim() || 3214);
const MAX_BODY_BYTES = 64 * 1024;

interface Session {
  userId: string;
  name: string;
  actorToken: string;
}

interface PendingRun {
  companyId: string;
  companyName: string;
  runId: string;
}

interface BoundUnit {
  companyId: string;
  workUnitId: string;
}

interface Company {
  id: string;
  name: string;
}

type Snapshot = {
  runs: PendingRun[];
  units: BoundUnit[];
  companies: Company[];
  error?: string;
};

const sql: SqlFn | null = DATABASE_URL
  ? postgres(DATABASE_URL, { max: 1, connect_timeout: 2, onnotice: () => {} })
  : null;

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

function send(res: ServerResponse, status: number, body: string, type = "text/html; charset=utf-8"): void {
  res.writeHead(status, {
    "content-type": type,
    "content-length": Buffer.byteLength(body),
    "cache-control": "no-store",
  });
  res.end(body);
}

const esc = (value: unknown): string =>
  String(value).replace(/[&<>"']/g, (char) => `&#${char.charCodeAt(0)};`);

/**
 * The actor's own token, from the credential the sign-in issued.
 *
 * The screens' session route returns ids only (`server/src/routes/auth.ts:47-58`)
 * and GAOT never mints an actor token (`server/src/routes/mycelium-commands.ts:17`).
 * The one credential a session produces is better-auth's cookie
 * (`server/src/auth/better-auth.ts:52`), whose value is `<session token>.<signature>`;
 * the first segment is `session.token`, which this forwards unchanged.
 *
 * shortcut: this is a session token, not a Supabase access token, so it only
 * satisfies a canonical service that treats the actor token as opaque (the
 * loopback one does: `tools/mycelium-canonical/server.ts:453`). Replace it when
 * a path that mints an access token from a session exists.
 */
export function actorTokenFromCookies(cookieHeader: string | undefined): string | null {
  if (!cookieHeader) return null;
  for (const pair of cookieHeader.split(";")) {
    const index = pair.indexOf("=");
    if (index < 0) continue;
    if (!pair.slice(0, index).trim().endsWith(".session_token")) continue;
    let value: string;
    try {
      value = decodeURIComponent(pair.slice(index + 1).trim());
    } catch {
      return null;
    }
    const dot = value.lastIndexOf(".");
    return dot > 0 ? value.slice(0, dot) : null;
  }
  return null;
}

/** Who is asking, straight from the screens' own sign-in. No session, no action. */
async function resolveSession(cookieHeader: string | undefined): Promise<Session | "signed_out" | "console_down"> {
  const actorToken = actorTokenFromCookies(cookieHeader);
  if (!cookieHeader || !actorToken) return "signed_out";
  let response: Response;
  try {
    response = await fetch(`${CONSOLE_URL}/api/auth/get-session`, {
      headers: { accept: "application/json", cookie: cookieHeader },
      signal: AbortSignal.timeout(5_000),
    });
  } catch {
    return "console_down";
  }
  if (response.status === 401 || response.status === 403) return "signed_out";
  if (!response.ok) return "console_down";
  const body = (await response.json().catch(() => null)) as
    | { session?: { userId?: string } | null; user?: { id?: string; name?: string | null } | null }
    | null;
  const userId = body?.session?.userId ?? body?.user?.id;
  if (!userId) return "signed_out";
  return { userId, name: body?.user?.name?.trim() || userId, actorToken };
}

/**
 * What is waiting: a bound run with no guardian verdict naming it. Both facts
 * live only in the console's store — the master-record service serves no read
 * for them (`tools/mycelium-canonical/server.ts:407-419`).
 */
async function snapshot(): Promise<Snapshot> {
  if (!sql) {
    return { runs: [], units: [], companies: [], error: "DATABASE_URL is not set, so nothing can be listed." };
  }
  try {
    const [runs, units, companies] = await Promise.all([
      sql`select b.company_id, b.canonical_id, c.name
          from public.genesis_projection_bindings b
          join public.companies c on c.id = b.company_id
          where b.canonical_system = 'mycelium'
            and b.projection_kind in ('run', 'heartbeat_run', 'heartbeat-run')
            and not exists (
              select 1 from public.approvals a
              where a.company_id = b.company_id
                and a.type = 'guardian_verdict'
                and a.payload->>'runId' = b.canonical_id)
          order by b.observed_at desc limit 100`,
      sql`select company_id, canonical_id
          from public.genesis_projection_bindings
          where canonical_system = 'mycelium'
            and projection_kind in ('issue', 'work_unit', 'work-unit')
          order by canonical_id limit 200`,
      sql`select id, name from public.companies order by name limit 200`,
    ]);
    return {
      runs: runs.map((row) => ({
        companyId: String(row.company_id),
        companyName: String(row.name),
        runId: String(row.canonical_id),
      })),
      units: units.map((row) => ({ companyId: String(row.company_id), workUnitId: String(row.canonical_id) })),
      companies: companies.map((row) => ({ id: String(row.id), name: String(row.name) })),
    };
  } catch (error) {
    const reason = error instanceof Error ? error.message : "unknown error";
    return { runs: [], units: [], companies: [], error: `The store could not be read: ${reason}` };
  }
}

type CommandResult = { status: number; body: Record<string, unknown> };

/** One named command. Same headers and body the canonical service validates. */
async function command(path: string, body: Record<string, unknown>, actorToken: string): Promise<CommandResult> {
  if (!SERVICE_TOKEN) return { status: 503, body: { error: "service_token_missing" } };
  let response: Response;
  try {
    response = await fetch(`${CANONICAL_URL}/v1/commands/${path}`, {
      method: "POST",
      headers: {
        accept: "application/json",
        authorization: `Bearer ${SERVICE_TOKEN}`,
        "content-type": "application/json",
        "x-supabase-access-token": actorToken,
      },
      body: JSON.stringify(body),
      signal: AbortSignal.timeout(10_000),
    });
  } catch {
    return { status: 503, body: { error: "canonical_command_unavailable" } };
  }
  const parsed = (await response.json().catch(() => ({}))) as Record<string, unknown>;
  return { status: response.status, body: parsed };
}

const optionList = (id: string, values: Array<{ value: string; label: string }>): string =>
  `<datalist id="${id}">${values.map((item) => `<option value="${esc(item.value)}">${esc(item.label)}</option>`).join("")}</datalist>`;

function page(input: {
  session?: Session;
  snapshot?: Snapshot;
  message?: string;
  result?: CommandResult;
}): string {
  const { session, snapshot: data, message, result } = input;
  const runs = data?.runs ?? [];
  const units = data?.units ?? [];
  const companies = data?.companies ?? [];
  return `<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>GAOT operator</title>
<style>
body{font:14px/1.45 system-ui,sans-serif;max-width:60rem;margin:2rem auto;padding:0 1rem;color:#111}
table{border-collapse:collapse;width:100%;margin:.5rem 0 1.5rem}
th,td{border-bottom:1px solid #ddd;text-align:left;padding:.3rem .5rem;font-family:ui-monospace,monospace;font-size:12px}
form{display:grid;gap:.5rem;max-width:34rem;margin:.5rem 0 2rem}
input,select,textarea,button{font:inherit;padding:.35rem}
pre{background:#f4f4f4;padding:.75rem;white-space:pre-wrap;word-break:break-all}
.note{color:#555}
</style></head><body>
<h1>GAOT operator</h1>
${session ? `<p>Signed in as <strong>${esc(session.name)}</strong> (${esc(session.userId)}).</p>` : ""}
${message ? `<pre>${esc(message)}</pre>` : ""}
${result ? `<h2>Result</h2><pre>${esc(JSON.stringify({ status: result.status, ...result.body }, null, 2))}</pre>` : ""}
${session ? `<h2>Runs awaiting a verdict</h2>
${data?.error ? `<p class="note">${esc(data.error)}</p>` : ""}
${runs.length === 0 && !data?.error ? `<p class="note">Nothing is waiting.</p>` : ""}
${runs.length > 0 ? `<table><tr><th>company</th><th>run</th></tr>${runs
    .map((row) => `<tr><td>${esc(row.companyName)}<br>${esc(row.companyId)}</td><td>${esc(row.runId)}</td></tr>`)
    .join("")}</table>` : ""}
<p class="note">A run with a guardian verdict is not listed. The work units bound to each company are offered in the form below.</p>
<h2>Accept or refuse a run</h2>
<form method="post" action="/verdict">
  <label>Company id <input name="companyId" list="companies" required></label>
  <label>Run id <input name="runId" list="runs" required></label>
  <label>Work unit id <input name="workUnitId" list="units" required></label>
  <label>Decision <select name="decision"><option value="accepted">accepted</option><option value="refused">refused</option></select></label>
  <label>Note <textarea name="note" rows="3"></textarea></label>
  <button type="submit">Send verdict</button>
</form>
${optionList("companies", companies.map((c) => ({ value: c.id, label: c.name })))}
${optionList("runs", runs.map((r) => ({ value: r.runId, label: `${r.companyName} — ${r.runId}` })))}
${optionList("units", units.map((u) => ({ value: u.workUnitId, label: u.companyId })))}
<h2>Create a company</h2>
<form method="post" action="/company">
  <label>Name <input name="name" required></label>
  <label>Prefix <input name="issuePrefix" required></label>
  <button type="submit">Create company</button>
</form>`
    : `<p>No session. Sign in through the screens, then reload this page.</p>`}
</body></html>`;
}

function reply(
  req: IncomingMessage,
  res: ServerResponse,
  outcome: CommandResult,
  html: string,
): void {
  if ((req.headers.accept ?? "").includes("application/json")) {
    send(res, outcome.status, JSON.stringify(outcome.body), "application/json");
  } else {
    send(res, outcome.status, html);
  }
}

async function route(req: IncomingMessage, res: ServerResponse): Promise<void> {
  const url = new URL(req.url ?? "/", "http://127.0.0.1");
  const cookie = req.headers.cookie;

  if (req.method === "GET" && url.pathname === "/") {
    const who = await resolveSession(cookie);
    if (who === "signed_out") {
      send(res, 401, page({ message: "No session: the sign-in check refused this request." }));
      return;
    }
    if (who === "console_down") {
      send(res, 503, page({ message: `The sign-in service at ${CONSOLE_URL} could not be asked.` }));
      return;
    }
    send(res, 200, page({ session: who, snapshot: await snapshot() }));
    return;
  }

  if (req.method !== "POST" || (url.pathname !== "/verdict" && url.pathname !== "/company")) {
    send(res, 404, page({ message: "Not here." }));
    return;
  }

  const who = await resolveSession(cookie);
  if (who === "signed_out" || who === "console_down") {
    const message = who === "signed_out"
      ? "No session: no command was sent."
      : `The sign-in service at ${CONSOLE_URL} could not be asked; no command was sent.`;
    reply(req, res, { status: who === "signed_out" ? 401 : 503, body: { error: who } }, page({ message }));
    return;
  }

  const form = new URLSearchParams(await readBody(req).catch(() => ""));
  let outcome: CommandResult;
  if (url.pathname === "/verdict") {
    const note = form.get("note")?.trim();
    outcome = await command("verdict/create", {
      companyId: form.get("companyId")?.trim() ?? "",
      runId: form.get("runId")?.trim() ?? "",
      workUnitId: form.get("workUnitId")?.trim() ?? "",
      decision: form.get("decision")?.trim() ?? "",
      actor: who.userId,
      ...(note ? { note } : {}),
    }, who.actorToken);
    reply(req, res, outcome, page({ session: who, snapshot: await snapshot(), result: outcome }));
    return;
  }
  outcome = await command("company/create", {
    name: form.get("name")?.trim() ?? "",
    issuePrefix: form.get("issuePrefix")?.trim() ?? "",
    actor: who.userId,
  }, who.actorToken);
  reply(req, res, outcome, page({ session: who, snapshot: await snapshot(), result: outcome }));
}

function selfCheck(): void {
  const assert = (condition: unknown, label: string): void => {
    if (!condition) throw new Error(`self-check failed: ${label}`);
  };
  assert(actorTokenFromCookies(undefined) === null, "no cookie is no token");
  assert(
    actorTokenFromCookies("theme=dark; paperclip-default.session_token=abc123.sig%2Bx") === "abc123",
    "the session token is the part before the signature",
  );
  assert(
    actorTokenFromCookies("paperclip-default.session_token=unsigned") === null,
    "an unsigned value is not a session token",
  );
  console.log("self-check: ok");
}

const invokedDirectly = process.argv[1]?.includes("gaot-operator");
if (invokedDirectly) {
  if (process.argv.includes("--self-check")) {
    try {
      selfCheck();
    } catch (error) {
      console.error(error instanceof Error ? error.message : error);
      process.exitCode = 1;
    }
  } else {
    const server = createServer((req, res) => {
      void route(req, res).catch((error: unknown) => {
        const reason = error instanceof Error ? error.message : "unknown error";
        send(res, 500, page({ message: `The operator failed: ${reason}` }));
      });
    });
    server.listen(LISTEN_PORT, "127.0.0.1", () => {
      console.log(JSON.stringify({
        service: "gaot-operator",
        listening: `127.0.0.1:${LISTEN_PORT}`,
        console: CONSOLE_URL,
        canonical: CANONICAL_URL,
      }));
    });
    for (const signal of ["SIGTERM", "SIGINT"] as const) {
      process.on(signal, () => server.close(() => void sql?.end({ timeout: 5 }).then(() => process.exit(0))));
    }
  }
}
