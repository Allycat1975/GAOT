/**
 * GAOT operator page.
 *
 * One loopback process, no framework. It is the operator's read/act surface:
 *
 *   - runs, chain, verification, trust tier and oracle record come from the GAOT harness
 *     service (source plane: harness);
 *   - escalations are answered through the harness inbox (source plane: harness);
 *   - acceptance and refusal are sent to the REAL Mycelium API as the canonical
 *     `guardian/verdict` command (source plane: Mycelium canonical), using an HS256 actor
 *     token minted from the signed-in console user's mapped canonical auth subject. The
 *     better-auth session token is never forwarded as a Mycelium token.
 *
 * Preconditions are enforced here and again in Mycelium: an ACCEPT is blocked unless the
 * canonical work unit is AWAITING_REVIEW, its exact run SUCCEEDED, an independent Critic
 * PASS is recorded for that run, and the cited evidence is present and verified.
 *
 *   tsx tools/gaot-operator/server.ts
 *   tsx tools/gaot-operator/server.ts --self-check
 */
import { createHmac, randomUUID } from "node:crypto";
import { existsSync, readFileSync } from "node:fs";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { createRequire } from "node:module";
import { join } from "node:path";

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
const CANONICAL_ORG = process.env.MYCELIUM_ORGANISATION_ID?.trim() || "ec827b54-ea61-4c3f-b0d9-9363d85f0c90";
const HARNESS_URL = (process.env.GAOT_HARNESS_URL?.trim() || "http://127.0.0.1:3230").replace(/\/+$/, "");
const HARNESS_TOKEN = process.env.GAOT_HARNESS_TOKEN?.trim() ?? "";
const JWT_SECRET = process.env.SUPABASE_JWT_SECRET?.trim() ?? "";
const ORACLE_DIR = process.env.GAOT_ORACLE_EVIDENCE_DIR?.trim() || "/home/hermes/gaot-evidence";
const LISTEN_PORT = Number(process.env.GAOT_OPERATOR_PORT?.trim() || 3214);
const MAX_BODY_BYTES = 128 * 1024;

const actorMap = (() => {
  try {
    const parsed = JSON.parse(process.env.GAOT_OPERATOR_ACTOR_MAP?.trim() || "{}") as unknown;
    return parsed && typeof parsed === "object" ? (parsed as Record<string, string>) : {};
  } catch {
    return {};
  }
})();

const sql: SqlFn | null = process.env.DATABASE_URL?.trim()
  ? postgres(process.env.DATABASE_URL.trim(), { max: 1, connect_timeout: 2, onnotice: () => {} })
  : null;
const sqlCanonical: SqlFn | null = (process.env.MYCELIUM_DATABASE_URL || process.env.DATABASE_URL)?.trim()
  ? postgres((process.env.MYCELIUM_DATABASE_URL || process.env.DATABASE_URL)!.trim(), {
      max: 1,
      connect_timeout: 2,
      onnotice: () => {},
    })
  : null;

interface Session {
  userId: string;
  name: string;
  actorSubject: string | null;
  actorToken: string | null;
}

type Json = Record<string, unknown>;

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

function b64url(data: Buffer): string {
  return data.toString("base64url");
}

/** Mint a short-lived HS256 actor token for a mapped canonical auth subject. Never logged. */
export function mintActorToken(authSubject: string, secret: string, nowSeconds = Math.floor(Date.now() / 1000)): string {
  const header = b64url(Buffer.from(JSON.stringify({ alg: "HS256", typ: "JWT" })));
  const payload = b64url(
    Buffer.from(JSON.stringify({ sub: authSubject, role: "authenticated", aud: "authenticated", iat: nowSeconds, exp: nowSeconds + 300 })),
  );
  const signature = createHmac("sha256", secret).update(`${header}.${payload}`).digest("base64url");
  return `${header}.${payload}.${signature}`;
}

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

async function resolveSession(cookieHeader: string | undefined): Promise<Session | "signed_out" | "console_down"> {
  if (!cookieHeader || !actorTokenFromCookies(cookieHeader)) return "signed_out";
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
  const name = body?.user?.name?.trim() || userId;
  const actorSubject = actorMap[userId] ?? null;
  const actorToken = actorSubject && JWT_SECRET.length >= 32 ? mintActorToken(actorSubject, JWT_SECRET) : null;
  return { userId, name, actorSubject, actorToken };
}

async function harnessGet(path: string): Promise<{ ok: boolean; status: number; data: unknown }> {
  if (!HARNESS_TOKEN) return { ok: false, status: 503, data: { error: "harness_token_missing" } };
  try {
    const response = await fetch(`${HARNESS_URL}${path}`, {
      headers: { accept: "application/json", authorization: `Bearer ${HARNESS_TOKEN}` },
      signal: AbortSignal.timeout(10_000),
    });
    const text = await response.text();
    let data: unknown = text;
    try { data = JSON.parse(text); } catch { /* NDJSON or plain text */ }
    return { ok: response.ok, status: response.status, data };
  } catch (error) {
    return { ok: false, status: 503, data: { error: error instanceof Error ? error.message : "harness_unavailable" } };
  }
}

async function harnessPost(path: string, body: Json): Promise<{ ok: boolean; status: number; data: unknown }> {
  if (!HARNESS_TOKEN) return { ok: false, status: 503, data: { error: "harness_token_missing" } };
  try {
    const response = await fetch(`${HARNESS_URL}${path}`, {
      method: "POST",
      headers: { accept: "application/json", authorization: `Bearer ${HARNESS_TOKEN}`, "content-type": "application/json" },
      body: JSON.stringify(body),
      signal: AbortSignal.timeout(15_000),
    });
    const text = await response.text();
    let data: unknown = text;
    try { data = JSON.parse(text); } catch { /* plain */ }
    return { ok: response.ok, status: response.status, data };
  } catch (error) {
    return { ok: false, status: 503, data: { error: error instanceof Error ? error.message : "harness_unavailable" } };
  }
}

async function canonicalGet(path: string, actorToken: string | null): Promise<{ ok: boolean; status: number; data: unknown }> {
  if (!SERVICE_TOKEN || !actorToken) return { ok: false, status: 503, data: { error: "canonical_actor_unavailable" } };
  try {
    const response = await fetch(`${CANONICAL_URL}${path}`, {
      headers: {
        accept: "application/json",
        authorization: `Bearer ${SERVICE_TOKEN}`,
        "x-supabase-access-token": actorToken,
      },
      signal: AbortSignal.timeout(10_000),
    });
    const text = await response.text();
    let data: unknown = text;
    try { data = JSON.parse(text); } catch { /* plain */ }
    return { ok: response.ok, status: response.status, data };
  } catch (error) {
    return { ok: false, status: 503, data: { error: error instanceof Error ? error.message : "canonical_unavailable" } };
  }
}

async function canonicalCommand(wire: string, body: Json, actorToken: string | null): Promise<{ status: number; body: Json }> {
  if (!SERVICE_TOKEN) return { status: 503, body: { error: "service_token_missing" } };
  if (!actorToken) return { status: 403, body: { error: "actor_not_provisioned", detail: "the signed-in console user has no mapped canonical actor" } };
  try {
    const response = await fetch(`${CANONICAL_URL}/v1/commands/${wire}`, {
      method: "POST",
      headers: {
        accept: "application/json",
        authorization: `Bearer ${SERVICE_TOKEN}`,
        "content-type": "application/json",
        "x-supabase-access-token": actorToken,
        "idempotency-key": randomUUID(),
      },
      body: JSON.stringify(body),
      signal: AbortSignal.timeout(15_000),
    });
    const parsed = (await response.json().catch(() => ({}))) as Json;
    return { status: response.status, body: parsed };
  } catch {
    return { status: 503, body: { error: "canonical_command_unavailable" } };
  }
}

async function canonicalPreconditions(workUnitId: string, runId: string, outcome: string, evidenceIds: string[]) {
  if (!sqlCanonical) return ["canonical database is not configured; preconditions cannot be checked"];
  const problems: string[] = [];
  const unit = await sqlCanonical`select status from mycelium.work_units where id = ${workUnitId} and organisation_id = ${CANONICAL_ORG} limit 1`;
  if (unit.length === 0) return ["canonical work unit not found in this organisation"];
  const unitStatus = String(unit[0]!.status);
  if (outcome === "ACCEPT" && unitStatus !== "AWAITING_REVIEW") {
    problems.push(`ACCEPT requires AWAITING_REVIEW work; work unit is ${unitStatus}`);
  }
  if (outcome === "ACCEPT" && !runId) problems.push("ACCEPT requires the exact canonical run id");
  if (runId) {
    const run = await sqlCanonical`select status, work_unit_id from mycelium.runs where id = ${runId} and organisation_id = ${CANONICAL_ORG} limit 1`;
    if (run.length === 0) problems.push("canonical run not found in this organisation");
    else {
      if (String(run[0]!.work_unit_id) !== workUnitId) problems.push("canonical run does not belong to this work unit");
      if (outcome === "ACCEPT" && String(run[0]!.status) !== "SUCCEEDED") problems.push(`ACCEPT requires a SUCCEEDED run; run is ${String(run[0]!.status)}`);
    }
  }
  if (outcome === "ACCEPT") {
    if (evidenceIds.length === 0) problems.push("ACCEPT requires at least one bound evidence id");
    else {
      const rows = await sqlCanonical`select id, verified from mycelium.evidence where id = any(${evidenceIds}::uuid[]) and work_unit_id = ${workUnitId} and organisation_id = ${CANONICAL_ORG}`;
      if (rows.length !== evidenceIds.length) problems.push("one or more cited evidence ids do not belong to this work unit");
      const unverified = rows.filter((row) => row.verified !== true).map((row) => String(row.id));
      if (unverified.length > 0) problems.push(`ACCEPT requires verified evidence; unverified: ${unverified.join(", ")}`);
    }
    if (runId) {
      const critic = await sqlCanonical`select outcome from mycelium.critic_reviews where work_unit_id = ${workUnitId} and run_id = ${runId} and organisation_id = ${CANONICAL_ORG} order by created_at desc limit 1`;
      if (critic.length === 0) problems.push("ACCEPT requires an independent Critic review for the exact run");
      else if (String(critic[0]!.outcome) !== "PASS") problems.push(`ACCEPT requires Critic PASS; latest review is ${String(critic[0]!.outcome)}`);
    }
  }
  return problems;
}

function readOracleBundle(runId: string): Json | null {
  if (!/^[A-Za-z0-9][A-Za-z0-9._-]{0,119}$/.test(runId)) return null;
  const path = join(ORACLE_DIR, `oracle-${runId}`, "verdict_bundle.json");
  if (!existsSync(path)) return null;
  try {
    const parsed = JSON.parse(readFileSync(path, "utf8")) as Json;
    return parsed && typeof parsed === "object" ? parsed : null;
  } catch {
    return null;
  }
}

async function consoleSnapshot(): Promise<{ companies: Array<{ id: string; name: string }>; error?: string }> {
  if (!sql) return { companies: [], error: "DATABASE_URL is not set" };
  try {
    const rows = await sql`select id, name from public.companies order by name limit 200`;
    return { companies: rows.map((row) => ({ id: String(row.id), name: String(row.name) })) };
  } catch (error) {
    return { companies: [], error: error instanceof Error ? error.message : "unknown error" };
  }
}

function page(input: {
  session?: Session;
  message?: string;
  result?: { status: number; body: Json; heading?: string };
  runs?: { status: number; body: Json };
  selectedRun?: string;
  runDetail?: Json | null;
  chain?: Json | null;
  verification?: Json | null;
  oracle?: Json | null;
  inbox?: Json | null;
  canonicalUnits?: unknown[];
  canonicalEvidence?: unknown[];
  canonicalReadError?: string;
  canonicalRuns?: unknown[];
  criticReviews?: Array<Record<string, unknown>>;
  companies?: Array<{ id: string; name: string }>;
  freshness?: string;
}): string {
  const {
    session, message, result, runs, selectedRun, runDetail, chain, verification, oracle,
    inbox, canonicalUnits = [], canonicalEvidence = [], canonicalReadError, canonicalRuns = [],
    criticReviews = [], companies = [], freshness,
  } = input;
  const runRows = Array.isArray((runs?.body as Json | undefined)?.runs) ? ((runs!.body as Json).runs as Json[]) : [];
  const pending = Array.isArray((inbox as Json | null)?.items) ? ((inbox as Json | null)!.items as Json[]) : [];
  const artefacts = Array.isArray((verification as Json | null)?.artefacts) ? ((verification as Json | null)!.artefacts as Json[]) : [];
  const trust = (verification as Json | null)?.trust_tier as Json | undefined;
  const evidenceOptions = canonicalEvidence as Array<Json>;
  const oracleVerdicts = Array.isArray((oracle as Json | null)?.verdicts) ? ((oracle as Json | null)!.verdicts as Json[]) : [];
  return `<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>GAOT operator</title>
<style>
body{font:14px/1.45 system-ui,sans-serif;max-width:72rem;margin:2rem auto;padding:0 1rem;color:#111}
table{border-collapse:collapse;width:100%;margin:.5rem 0 1.5rem}
th,td{border-bottom:1px solid #ddd;text-align:left;padding:.3rem .5rem;font-family:ui-monospace,monospace;font-size:12px;vertical-align:top}
form{display:grid;gap:.5rem;max-width:44rem;margin:.5rem 0 2rem}
input,select,textarea,button{font:inherit;padding:.35rem}
pre{background:#f4f4f4;padding:.75rem;white-space:pre-wrap;word-break:break-all}
.note{color:#555}.plane{font-size:12px;color:#555}.ok{color:#0a6b2d}.bad{color:#a11}.block{border-left:4px solid #a11;padding-left:.75rem}
</style></head><body>
<h1>GAOT operator</h1>
${session ? `<p>Signed in as <strong>${esc(session.name)}</strong> (${esc(session.userId)}). Canonical actor: ${session.actorSubject ? "mapped" : "<strong>not provisioned</strong>"}.</p>` : ""}
${freshness ? `<p class="note">Snapshot read at ${esc(freshness)}. Every section names its source plane and freshness.</p>` : ""}
${message ? `<pre>${esc(message)}</pre>` : ""}
${result ? `<h2>Result — ${esc(result.heading ?? "")}</h2><pre>${esc(JSON.stringify({ status: result.status, ...result.body }, null, 2))}</pre>` : ""}
${!session ? `<p>No session. Sign in through the console (${esc(CONSOLE_URL)}), then reload this page.</p>` : `
<h2>Runs <span class="plane">[source: GAOT harness service · ${esc(freshness ?? "")}]</span></h2>
${runs && !runs.body?.error ? `<p class="note">${runRows.length} run(s) listed from ${esc(HARNESS_URL)}.</p>` : `<p class="bad">Harness read failed: ${esc(JSON.stringify(runs?.body ?? {}))}</p>`}
${runRows.length > 0 ? `<table><tr><th>run</th><th>state</th><th>status</th><th>dry</th><th>started</th></tr>${runRows
    .map((row) => `<tr><td><a href="/?run=${encodeURIComponent(String(row.runId))}">${esc(row.runId)}</a></td><td>${esc(row.state)}</td><td>${esc(row.status)}</td><td>${esc(row.dryRun)}</td><td>${esc(row.startedAt)}</td></tr>`)
    .join("")}</table>` : ""}

${selectedRun ? `<h2>Run ${esc(selectedRun)} <span class="plane">[source: GAOT harness service + stored oracle record · ${esc(freshness ?? "")}]</span></h2>
${runDetail ? `<table>
<tr><th>state</th><td>${esc(runDetail.state)}</td><th>status</th><td>${esc(runDetail.status)}</td></tr>
<tr><th>runEndPresent</th><td>${esc(runDetail.runEndPresent)}</td><th>ledger entries</th><td>${esc((chain as Json | null)?.entryCount)}</td></tr>
<tr><th>chain valid</th><td class="${(chain as Json | null)?.chainValid ? "ok" : "bad"}">${esc((chain as Json | null)?.chainValid)}</td><th>kinds</th><td>${esc(JSON.stringify((chain as Json | null)?.kinds ?? []))}</td></tr>
</table>
<h3>Verification <span class="plane">[source: harness contract verifier]</span></h3>
${verification ? `<table>
<tr><th>complete</th><td class="${verification.complete ? "ok" : "bad"}">${esc(verification.complete)}</td><th>contract</th><td>${esc(verification.contract_version)}</td></tr>
<tr><th>failed</th><td>${esc(JSON.stringify(verification.failed ?? []))}</td><th>warnings</th><td>${esc(JSON.stringify(verification.warnings ?? []))}</td></tr>
<tr><th>trust tier</th><td><strong>${esc(trust?.tier)}</strong> (${esc(trust?.label)}) — ${esc(trust?.description)}</td><th>anchor matches head</th><td>${esc((trust?.anchor as Json | undefined)?.matches_ledger_head)}</td></tr>
</table>
<table><tr><th>id</th><th>name</th><th>status</th><th>detail</th></tr>${artefacts.map((a) => `<tr><td>${esc(a.id)}</td><td>${esc(a.name)}</td><td class="${a.status === "PASS" ? "ok" : "bad"}">${esc(a.status)}</td><td>${esc(String(a.detail ?? "").slice(0, 220))}</td></tr>`).join("")}</table>
${verification.acceptance_note ? `<p class="note">${esc(verification.acceptance_note)}</p>` : ""}` : `<p class="bad">Verification unavailable.</p>`}
<h3>Oracle panel <span class="plane">[source: signed oracle bundle]</span></h3>
${oracle ? `<p>decision <strong class="${oracle.admitted ? "ok" : "bad"}">${esc(oracle.decision)}</strong> · admitted ${esc(oracle.admitted)} · run ${esc(oracle.run_id)}</p>
<table><tr><th>oracle</th><th>verdict</th><th>identity</th><th>blocking findings</th></tr>${oracleVerdicts.map((v) => `<tr><td>${esc(v.oracle)}</td><td>${esc(v.verdict)}</td><td>${esc((v.identity as Json | undefined)?.mode)}</td><td>${esc(((v.findings as Json[] | undefined) ?? []).filter((f) => f.severity === "CRITICAL" || f.severity === "HIGH").length)}</td></tr>`).join("")}</table>` : `<p class="note">No signed oracle bundle is stored for this run at ${esc(ORACLE_DIR)}.</p>`}
` : `<p class="bad">Run detail unavailable.</p>`}` : ""}

<h2>Escalation queue <span class="plane">[source: GAOT harness inbox · ${esc(freshness ?? "")}]</span></h2>
${pending.length === 0 ? `<p class="note">No open escalations.</p>` : `<table><tr><th>escalation id</th><th>run</th><th>work unit</th><th>question</th><th>raised</th></tr>${pending.map((item) => `<tr><td>${esc(item.escalationId)}</td><td>${esc(item.runId)}</td><td>${esc(item.workUnitId)}</td><td>${esc(item.question)}</td><td>${esc(item.raisedAt)}</td></tr>`).join("")}</table>
<form method="post" action="/answer">
  <label>Escalation id <select name="escalationId" required>${pending.map((item) => `<option value="${esc(item.escalationId)}">${esc(item.escalationId)}</option>`).join("")}</select></label>
  <label>Answer <textarea name="answer" rows="3" required></textarea></label>
  <button type="submit">Record answer (does not resume the run)</button>
</form>`}

<h2>Canonical state <span class="plane">[source: real Mycelium API · ${esc(freshness ?? "")}]</span></h2>
${canonicalReadError ? `<p class="bad">${esc(canonicalReadError)}</p>` : ""}
<h3>Work units</h3>
${canonicalUnits && canonicalUnits.length > 0 ? `<table><tr><th>id</th><th>title</th><th>status</th></tr>${(canonicalUnits as Array<Json>).map((u) => `<tr><td>${esc(u.canonicalId)}</td><td>${esc(u.title)}</td><td>${esc(u.status)}</td></tr>`).join("")}</table>` : `<p class="note">No canonical work units readable.</p>`}
<h3>Runs</h3>
${canonicalRuns && canonicalRuns.length > 0 ? `<table><tr><th>id</th><th>work unit</th><th>status</th></tr>${(canonicalRuns as Array<Json>).map((r) => `<tr><td>${esc(r.canonicalId)}</td><td>${esc(r.workUnitId)}</td><td>${esc(r.status)}</td></tr>`).join("")}</table>` : `<p class="note">No canonical runs readable.</p>`}
<h3>Evidence</h3>
${evidenceOptions.length > 0 ? `<table><tr><th>id</th><th>work unit</th><th>kind</th><th>verified</th><th>uri</th></tr>${evidenceOptions.map((e) => `<tr><td>${esc(e.canonicalId ?? e.id)}</td><td>${esc(e.workUnitId)}</td><td>${esc(e.kind)}</td><td>${esc(e.verified)}</td><td>${esc(e.uri)}</td></tr>`).join("")}</table>` : `<p class="note">No evidence readable.</p>`}
<h3>Critic reviews (latest)</h3>
${criticReviews.length > 0 ? `<table><tr><th>work unit</th><th>run</th><th>outcome</th><th>rationale</th></tr>${criticReviews.map((c) => `<tr><td>${esc(c.work_unit_id)}</td><td>${esc(c.run_id)}</td><td>${esc(c.outcome)}</td><td>${esc(String(c.rationale ?? "").slice(0, 140))}</td></tr>`).join("")}</table>` : `<p class="note">No critic reviews recorded.</p>`}

<h2>Guardian verdict <span class="plane">[source: real Mycelium canonical command · preconditions checked before send]</span></h2>
<form method="post" action="/verdict">
  <label>Canonical work unit id <input name="workUnitId" required value="${esc((canonicalUnits as Array<Json>)[0]?.canonicalId ?? "")}"></label>
  <label>Canonical run id <input name="runId" value="${esc((canonicalRuns as Array<Json>)[0]?.canonicalId ?? "")}"></label>
  <label>Outcome <select name="outcome"><option value="ACCEPT">ACCEPT</option><option value="REVISE">REVISE</option><option value="ESCALATE">ESCALATE</option><option value="REJECT">REJECT</option></select></label>
  <label>Evidence ids (comma separated) <input name="evidenceIds" value="${esc(evidenceOptions.map((e) => e.canonicalId ?? e.id).filter(Boolean).join(","))}"></label>
  <label>Rationale <textarea name="rationale" rows="3" required></textarea></label>
  <button type="submit">Send guardian verdict</button>
</form>
<p class="note">ACCEPT is blocked unless the work unit is AWAITING_REVIEW, its exact run SUCCEEDED, a Critic PASS exists for that run, and every cited evidence id is verified.</p>
<p class="plane">Console companies bound in the console store: ${companies.length}. Console company creation is not exposed here because the real Mycelium command surface has no company-create command.</p>
`}
</body></html>`;
}

function reply(req: IncomingMessage, res: ServerResponse, outcome: { status: number; body: Json; heading?: string }, html: string): void {
  if ((req.headers.accept ?? "").includes("application/json")) {
    send(res, outcome.status, JSON.stringify(outcome.body), "application/json");
  } else {
    send(res, outcome.status, html);
  }
}

async function buildPage(session: Session, options: { selectedRun?: string; message?: string; result?: { status: number; body: Json; heading?: string } } = {}) {
  const freshness = new Date().toISOString();
  const runsResult = await harnessGet("/v1/runs?limit=25");
  const runs = { status: runsResult.status, body: runsResult.data as Json };
  const inboxResult = await harnessGet("/v1/inbox");
  const inbox = inboxResult.ok ? (inboxResult.data as Json) : { error: "inbox_unavailable", detail: inboxResult.data };
  const selectedRun = options.selectedRun;
  let runDetail: Json | null = null;
  let chain: Json | null = null;
  let verification: Json | null = null;
  let oracle: Json | null = null;
  if (selectedRun) {
    const detail = await harnessGet(`/v1/runs/${encodeURIComponent(selectedRun)}`);
    runDetail = detail.ok ? (detail.data as Json) : null;
    const chainRes = await harnessGet(`/v1/runs/${encodeURIComponent(selectedRun)}/chain`);
    chain = chainRes.ok ? (chainRes.data as Json) : null;
    const verRes = await harnessGet(`/v1/runs/${encodeURIComponent(selectedRun)}/verification`);
    verification = verRes.ok ? (verRes.data as Json) : null;
    oracle = readOracleBundle(selectedRun);
  }
  let canonicalUnits: unknown[] = [];
  let canonicalRuns: unknown[] = [];
  let canonicalEvidence: unknown[] = [];
  let canonicalReadError: string | undefined;
  if (session.actorToken) {
    const [unitsRes, runsRes, evidenceRes] = await Promise.all([
      canonicalGet(`/v1/companies/${CANONICAL_ORG}/work-units`, session.actorToken),
      canonicalGet(`/v1/companies/${CANONICAL_ORG}/runs`, session.actorToken),
      canonicalGet(`/v1/companies/${CANONICAL_ORG}/evidence`, session.actorToken),
    ]);
    if (unitsRes.ok && Array.isArray(unitsRes.data)) canonicalUnits = unitsRes.data;
    else canonicalReadError = `Canonical reads failed: ${JSON.stringify(unitsRes.data)}`;
    if (runsRes.ok && Array.isArray(runsRes.data)) canonicalRuns = runsRes.data;
    if (evidenceRes.ok && Array.isArray(evidenceRes.data)) canonicalEvidence = evidenceRes.data;
  } else {
    canonicalReadError = "The signed-in console user has no mapped canonical actor, so Mycelium reads are unavailable.";
  }
  let criticReviews: Array<Record<string, unknown>> = [];
  if (sqlCanonical) {
    try {
      criticReviews = await sqlCanonical`select work_unit_id, run_id, outcome, rationale, created_at from mycelium.critic_reviews where organisation_id = ${CANONICAL_ORG} order by created_at desc limit 10`;
    } catch { /* view only */ }
  }
  const { companies } = await consoleSnapshot();
  return page({ session, message: options.message, result: options.result, runs, selectedRun, runDetail, chain, verification, oracle, inbox, canonicalUnits, canonicalRuns, canonicalEvidence, canonicalReadError, criticReviews, companies, freshness });
}

async function route(req: IncomingMessage, res: ServerResponse): Promise<void> {
  const url = new URL(req.url ?? "/", "http://127.0.0.1");
  const cookie = req.headers.cookie;
  if (req.method === "GET" && url.pathname === "/") {
    const who = await resolveSession(cookie);
    if (who === "signed_out") { send(res, 401, page({ message: "No session: sign in through the console first." })); return; }
    if (who === "console_down") { send(res, 503, page({ message: `The console sign-in service at ${CONSOLE_URL} could not be asked.` })); return; }
    const selectedRun = url.searchParams.get("run")?.trim() || undefined;
    send(res, 200, await buildPage(who, { selectedRun }));
    return;
  }
  if (req.method !== "POST" || !["/verdict", "/answer"].includes(url.pathname)) {
    send(res, 404, page({ message: "Not here." }));
    return;
  }
  const who = await resolveSession(cookie);
  if (who === "signed_out" || who === "console_down") {
    reply(req, res, { status: who === "signed_out" ? 401 : 503, body: { error: who } }, page({ message: "No session: no command was sent." }));
    return;
  }
  const form = new URLSearchParams(await readBody(req).catch(() => ""));
  if (url.pathname === "/answer") {
    const escalationId = form.get("escalationId")?.trim() ?? "";
    const answer = form.get("answer")?.trim() ?? "";
    if (!escalationId || !answer) {
      reply(req, res, { status: 400, body: { error: "escalation_id_and_answer_required" }, heading: "Escalation answer" },
        await buildPage(who, { message: "Escalation id and answer are required." }));
      return;
    }
    const outcome = await harnessPost(`/v1/inbox/${encodeURIComponent(escalationId)}/answer`, { answer, answeredBy: who.name, rationale: "Recorded from the GAOT operator page" });
    reply(req, res, { status: outcome.status, body: outcome.data as Json, heading: "Escalation answer" },
      await buildPage(who, { result: { status: outcome.status, body: outcome.data as Json, heading: "Escalation answer recorded" } }));
    return;
  }
  const workUnitId = form.get("workUnitId")?.trim() ?? "";
  const runId = form.get("runId")?.trim() ?? "";
  const outcome = (form.get("outcome")?.trim() ?? "").toUpperCase();
  const rationale = form.get("rationale")?.trim() ?? "";
  const evidenceIds = (form.get("evidenceIds") ?? "").split(",").map((value) => value.trim()).filter(Boolean);
  if (!["ACCEPT", "REVISE", "ESCALATE", "REJECT"].includes(outcome) || !workUnitId || !rationale) {
    reply(req, res, { status: 400, body: { error: "invalid_verdict_form" }, heading: "Guardian verdict" },
      await buildPage(who, { message: "Work unit, outcome and rationale are required." }));
    return;
  }
  const problems = await canonicalPreconditions(workUnitId, runId, outcome, evidenceIds);
  if (problems.length > 0) {
    const body = { error: "preconditions_failed", blocked: true, problems };
    reply(req, res, { status: 409, body, heading: "Guardian verdict blocked" },
      await buildPage(who, { result: { status: 409, body, heading: "Guardian verdict blocked — preconditions failed" } }));
    return;
  }
  const verdict: Json = { workUnitId, outcome, rationale, evidenceIds };
  if (runId) verdict.runId = runId;
  if (outcome === "ACCEPT") verdict.requireVerifiedEvidence = true;
  const result = await canonicalCommand("guardian/verdict", { organisationId: CANONICAL_ORG, verdict }, who.actorToken);
  reply(req, res, { status: result.status, body: result.body, heading: "Guardian verdict" },
    await buildPage(who, { result: { status: result.status, body: result.body, heading: "Guardian verdict" } }));
}

function selfCheck(): void {
  const assert = (condition: unknown, label: string): void => {
    if (!condition) throw new Error(`self-check failed: ${label}`);
  };
  assert(actorTokenFromCookies(undefined) === null, "no cookie is no token");
  assert(actorTokenFromCookies("theme=dark; paperclip-default.session_token=abc123.sig%2Bx") === "abc123", "session token parsed");
  assert(actorTokenFromCookies("paperclip-default.session_token=unsigned") === null, "unsigned cookie refused");
  const token = mintActorToken("subject-1", "s".repeat(32), 1000);
  const parts = token.split(".");
  assert(parts.length === 3, "actor token has three JWT parts");
  const payload = JSON.parse(Buffer.from(parts[1]!, "base64url").toString("utf8")) as { sub?: string; exp?: number };
  assert(payload.sub === "subject-1" && payload.exp === 1300, "actor token carries the mapped subject and short expiry");
  console.log("self-check: ok");
}

const invokedDirectly = process.argv[1]?.includes("gaot-operator");
if (invokedDirectly) {
  if (process.argv.includes("--self-check")) {
    try { selfCheck(); } catch (error) { console.error(error instanceof Error ? error.message : error); process.exitCode = 1; }
  } else {
    const server = createServer((req, res) => {
      void route(req, res).catch((error: unknown) => {
        const reason = error instanceof Error ? error.message : "unknown error";
        send(res, 500, page({ message: `The operator failed: ${reason}` }));
      });
    });
    server.listen(LISTEN_PORT, "127.0.0.1", () => {
      console.log(JSON.stringify({ service: "gaot-operator", listening: `127.0.0.1:${LISTEN_PORT}`, console: CONSOLE_URL, harness: HARNESS_URL, canonical: CANONICAL_URL }));
    });
    for (const signal of ["SIGTERM", "SIGINT"] as const) {
      process.on(signal, () => server.close(() => void Promise.allSettled([sql?.end({ timeout: 5 }), sqlCanonical?.end({ timeout: 5 })]).then(() => process.exit(0))));
    }
  }
}
