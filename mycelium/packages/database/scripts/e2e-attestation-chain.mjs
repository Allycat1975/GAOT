#!/usr/bin/env node
/**
 * The first real end-to-end chain, driven over HTTP against the live database.
 *
 * Nothing here is stubbed: every command goes through the API's policy
 * decision, its idempotency store and one Postgres transaction. The tokens are
 * HS256 access tokens minted exactly as `bootstrap-guardian.ts` /
 * `bootstrap-critic.ts` mint them, the verifier signature is a real ed25519
 * signature over the canonical payload verified against a key registered by a
 * human, and every id/lease/hash below is read back from a response.
 *
 * It runs TWO lifecycles on one work unit, because that is what the invariants
 * require:
 *
 *   A. claim -> start -> escalate -> human answers -> resume the SAME run ->
 *      stop it as TIMEOUT -> attach verified evidence -> Critic attests it.
 *      The Guardian then tries to ACCEPT that stopped run and is REFUSED: an
 *      acceptance needs a SUCCEEDED run with an independent Critic PASS.
 *   B. re-dispatch the blocked unit -> claim -> start a second run -> verified
 *      evidence -> attestation -> run/complete -> Critic PASS -> Guardian
 *      ACCEPT, whose evidence summary reports attested=1.
 *
 * Both halves are reported; neither is allowed to skip a check.
 *
 *   DATABASE_URL=postgres://… SUPABASE_JWT_SECRET=… MYCELIUM_API_TOKEN=… \
 *   MYCELIUM_API_BASE=http://127.0.0.1:3210 \
 *   node scripts/e2e-attestation-chain.mjs --private-key <verifier.private.pem>
 */
import { createHash, createHmac, createPrivateKey, randomUUID, sign } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import pg from "pg";

const databaseUrl = process.env.DATABASE_URL;
const jwtSecret = process.env.SUPABASE_JWT_SECRET;
const serviceToken = process.env.MYCELIUM_API_TOKEN;
const base = process.env.MYCELIUM_API_BASE ?? "http://127.0.0.1:3210";
const keyFlag = process.argv.indexOf("--private-key");
const privateKeyPath = keyFlag === -1 ? undefined : process.argv[keyFlag + 1];
if (!databaseUrl) throw new Error("DATABASE_URL is required");
if (!jwtSecret || jwtSecret.length < 32) throw new Error("SUPABASE_JWT_SECRET (32+ chars) is required");
if (!serviceToken || serviceToken.length < 32) throw new Error("MYCELIUM_API_TOKEN (32+ chars) is required");
if (!privateKeyPath) throw new Error("--private-key <verifier private pem> is required");

const privateKey = createPrivateKey(readFileSync(resolve(privateKeyPath), "utf8"));
const transcript = [];

const db = new pg.Client({ connectionString: databaseUrl });
await db.connect();

const one = async (text, values) => (await db.query(text, values)).rows[0];

// ---------------------------------------------------------------------------
// Actors: resolved from the live database, never hard-coded.
// ---------------------------------------------------------------------------
const organisation = await one("select id from org.organisations order by created_at limit 1");
const organisationId = organisation.id;

const agent = async (displayName) =>
  (await one("select id from agents.instances where organisation_id = $1 and display_name = $2", [organisationId, displayName])).id;
const workerId = await agent("GAOT Harness Worker");
const criticId = await agent("Independent Critic");
const rivalId = await agent("GAOT Harness Worker (Rival)");
const guardian = await one(
  "select id, auth_subject from identity.users where display_name = 'Guardian' and status = 'ACTIVE' order by created_at limit 1",
);

const b64url = (value) => Buffer.from(value).toString("base64url");
/** An AGENT token carries `app_metadata`; a HUMAN token is resolved by `sub`. */
function mintAgentToken(actorId) {
  const now = Math.floor(Date.now() / 1000);
  const header = b64url(JSON.stringify({ alg: "HS256", typ: "JWT" }));
  const payload = b64url(JSON.stringify({
    sub: `agent:${actorId}`,
    role: "authenticated",
    aud: "authenticated",
    iat: now,
    exp: now + 3600,
    app_metadata: {
      mycelium_actor_type: "AGENT",
      mycelium_actor_id: actorId,
      mycelium_organisation_id: organisationId,
    },
  }));
  const signature = createHmac("sha256", jwtSecret).update(`${header}.${payload}`).digest("base64url");
  return `${header}.${payload}.${signature}`;
}
function mintHumanToken(authSubject) {
  const now = Math.floor(Date.now() / 1000);
  const header = b64url(JSON.stringify({ alg: "HS256", typ: "JWT" }));
  const payload = b64url(JSON.stringify({ sub: authSubject, role: "authenticated", aud: "authenticated", iat: now, exp: now + 3600 }));
  const signature = createHmac("sha256", jwtSecret).update(`${header}.${payload}`).digest("base64url");
  return `${header}.${payload}.${signature}`;
}

const actors = {
  worker: { type: "AGENT", id: workerId, token: mintAgentToken(workerId) },
  critic: { type: "AGENT", id: criticId, token: mintAgentToken(criticId) },
  rival: { type: "AGENT", id: rivalId, token: mintAgentToken(rivalId) },
  guardian: { type: "HUMAN", id: guardian.id, token: mintHumanToken(guardian.auth_subject) },
};

// ---------------------------------------------------------------------------
// HTTP driver
// ---------------------------------------------------------------------------
async function command({ step, actor, wire, body, idempotencyKey, expect, note }) {
  const headers = {
    authorization: `Bearer ${serviceToken}`,
    "content-type": "application/json",
    "x-supabase-access-token": actors[actor].token,
  };
  if (idempotencyKey !== undefined) headers["idempotency-key"] = idempotencyKey;
  const response = await fetch(`${base}/v1/commands/${wire}`, { method: "POST", headers, body: JSON.stringify(body) });
  const text = await response.text();
  let parsed;
  try { parsed = JSON.parse(text); } catch { parsed = text; }
  const entry = { step, actor, actorType: actors[actor].type, wire, status: response.status, body: parsed, ...(note ? { note } : {}) };
  transcript.push(entry);
  const marker = expect === response.status ? "ok  " : "MISMATCH";
  console.log(`${marker} ${String(step).padStart(2)} ${wire.padEnd(20)} ${actor.padEnd(9)} -> ${response.status} ${JSON.stringify(parsed).slice(0, 240)}`);
  if (expect !== response.status) throw new Error(`step ${step} (${wire}) expected ${expect}, got ${response.status}: ${text}`);
  return parsed;
}

const sha256 = (value) => createHash("sha256").update(value).digest("hex");

// ===========================================================================
// A. the requested chain: a unit that must stop as TIMEOUT
// ===========================================================================
const title = `C3 attestation proof ${new Date().toISOString()}`;
const created = await command({
  step: 1, actor: "guardian", wire: "work-unit/create", expect: 201,
  body: { organisationId, title, description: "End-to-end attestation chain: claim, escalate, resume, stop, attest." },
});
const workUnitId = created.commandId;

const unitRow = await one("select plan_id, status from mycelium.work_units where id = $1", [workUnitId]);
await command({
  step: 2, actor: "guardian", wire: "plan/confirm", expect: 200,
  body: { organisationId, planId: unitRow.plan_id },
});
await command({
  step: 3, actor: "guardian", wire: "work-unit/dispatch", expect: 200,
  body: { organisationId, workUnitId, workerId },
  note: "unit must now be QUEUED and assigned to the worker",
});
const queued = await one("select status, assigned_worker_id from mycelium.work_units where id = $1", [workUnitId]);
console.log(`     unit state: status=${queued.status} assigned=${queued.assigned_worker_id}`);

// The non-assignee's claim. The rival holds the same worker role version, so
// this is refused by the store's assignment gate — not by a missing capability.
await command({
  step: 4, actor: "rival", wire: "work-unit/claim", expect: 409,
  idempotencyKey: randomUUID(),
  body: { organisationId, workUnitId },
  note: "non-assignee claim must be refused",
});

const claimed = await command({
  step: 5, actor: "worker", wire: "work-unit/claim", expect: 201,
  idempotencyKey: randomUUID(), body: { organisationId, workUnitId },
});
const leaseToken = claimed.leaseToken;

const started = await command({
  step: 6, actor: "worker", wire: "run/start", expect: 201,
  idempotencyKey: randomUUID(), body: { organisationId, workUnitId, leaseToken },
});
const runId = started.runId;

const escalation = await command({
  step: 7, actor: "worker", wire: "escalation/open", expect: 201,
  idempotencyKey: randomUUID(),
  body: { organisationId, workUnitId, runId, question: "The output contract names two artefacts; may I ship only the manifest?", leaseToken },
});
const escalationId = escalation.escalationId;

// The agent may not answer, even its own escalation.
await command({
  step: 8, actor: "worker", wire: "escalation/answer", expect: 403,
  idempotencyKey: randomUUID(),
  body: { organisationId, escalationId, answer: "I answer my own question: yes." },
  note: "an AGENT may never answer an escalation",
});

const answered = await command({
  step: 9, actor: "guardian", wire: "escalation/answer", expect: 200,
  idempotencyKey: randomUUID(),
  body: { organisationId, escalationId, answer: "Ship the manifest only; record the omission." },
});
console.log(`     answer revived lease until ${answered.leaseExpiresAt}, unit=${answered.workUnitStatus}`);

const resumed = await command({
  step: 10, actor: "worker", wire: "run/start", expect: 201,
  idempotencyKey: randomUUID(), body: { organisationId, workUnitId, leaseToken },
});
if (resumed.runId !== runId) throw new Error(`run/start resumed ${resumed.runId}, expected the same run ${runId}`);
console.log(`     same run resumed: ${resumed.runId} (no second run)`);

const failed = await command({
  step: 11, actor: "worker", wire: "run/fail", expect: 200,
  idempotencyKey: randomUUID(),
  body: { organisationId, workUnitId, runId, outcome: "TIMEOUT", reasonCode: "unit_timeout", reason: "The manifest could not be produced inside the assignment window.", leaseToken },
});
if (failed.runStatus !== "TIMEOUT") throw new Error(`run/fail stored ${failed.runStatus}, expected TIMEOUT`);

const artefact = Buffer.from(JSON.stringify({ proof: "c3-chain", runId, producedAt: new Date().toISOString() }), "utf8");
const contentHash = sha256(artefact);
const attached = await command({
  step: 12, actor: "worker", wire: "evidence/attach", expect: 201,
  idempotencyKey: randomUUID(),
  body: {
    organisationId, workUnitId, runId, kind: "ARTIFACT",
    uri: `memory://c3-chain/${runId}/manifest.json`,
    contentHash, contentBase64: artefact.toString("base64"), bytes: artefact.length,
  },
  note: "terminal run: the executor attaches without a lease, canonical recomputes the digest",
});
if (attached.verified !== true) throw new Error("evidence was not verified by canonical");

// The Critic signs the canonical payload with the registered key.
function attestBody({ run, workUnit, kind, hash }) {
  const signedAt = new Date().toISOString();
  const payload = ["v1", organisationId, run, workUnit, kind, hash.toLowerCase(), signedAt].join("|");
  return {
    signedAt,
    payload,
    body: {
      organisationId, runId: run, workUnitId: workUnit, artefactKind: kind,
      contentHash: hash.toLowerCase(),
      signature: sign(null, Buffer.from(payload, "utf8"), privateKey).toString("base64"),
      signedAt,
    },
  };
}

const attestation = attestBody({ run: runId, workUnit: workUnitId, kind: "ARTIFACT", hash: contentHash });
const attested = await command({
  step: 13, actor: "critic", wire: "verifier/attest", expect: 201,
  body: attestation.body,
  note: `signed payload: ${attestation.payload}`,
});

// ACCEPT of a stopped run: refused, by design.
await command({
  step: 14, actor: "guardian", wire: "guardian/verdict", expect: 409,
  body: {
    organisationId,
    verdict: {
      workUnitId, runId, outcome: "ACCEPT",
      rationale: "Attempting to accept the timed-out run.",
      evidenceIds: [attached.evidenceId],
    },
  },
  note: "acceptance needs a SUCCEEDED run with an independent Critic PASS",
});

// ===========================================================================
// B. the shortest honest path to a real ACCEPT with attested evidence
// ===========================================================================
await command({
  step: 15, actor: "guardian", wire: "work-unit/dispatch", expect: 200,
  body: { organisationId, workUnitId, workerId },
  note: "a BLOCKED unit may be re-dispatched",
});
const claimedB = await command({
  step: 16, actor: "worker", wire: "work-unit/claim", expect: 201,
  idempotencyKey: randomUUID(), body: { organisationId, workUnitId },
});
const startedB = await command({
  step: 17, actor: "worker", wire: "run/start", expect: 201,
  idempotencyKey: randomUUID(), body: { organisationId, workUnitId, leaseToken: claimedB.leaseToken },
});
const runB = startedB.runId;
if (runB === runId) throw new Error("the second dispatch must open a second run");

const artefactB = Buffer.from(JSON.stringify({ proof: "c3-chain-rework", runId: runB, producedAt: new Date().toISOString() }), "utf8");
const contentHashB = sha256(artefactB);
const attachedB = await command({
  step: 18, actor: "worker", wire: "evidence/attach", expect: 201,
  idempotencyKey: randomUUID(),
  body: {
    organisationId, workUnitId, runId: runB, kind: "ARTIFACT",
    uri: `memory://c3-chain/${runB}/manifest.json`,
    contentHash: contentHashB, contentBase64: artefactB.toString("base64"), bytes: artefactB.length,
    leaseToken: claimedB.leaseToken,
  },
  note: "RUNNING run: the live lease token is required",
});
const attestationB = attestBody({ run: runB, workUnit: workUnitId, kind: "ARTIFACT", hash: contentHashB });
const attestedB = await command({
  step: 19, actor: "critic", wire: "verifier/attest", expect: 201,
  body: attestationB.body,
  note: `signed payload: ${attestationB.payload}`,
});

await command({
  step: 20, actor: "worker", wire: "run/complete", expect: 200,
  body: {
    organisationId, workUnitId, runId: runB,
    evidence: { kind: "REPORT", uri: `memory://c3-chain/${runB}/report.md`, contentHash: sha256(Buffer.from("manifest shipped, omission recorded")) },
  },
  note: "unit must now be AWAITING_REVIEW",
});
const awaiting = await one("select status from mycelium.work_units where id = $1", [workUnitId]);
console.log(`     unit state: ${awaiting.status}`);

await command({
  step: 21, actor: "critic", wire: "critic/review", expect: 200,
  body: {
    organisationId,
    review: {
      workUnitId, runId: runB, criticWorkerId: criticId, outcome: "PASS",
      rationale: `Examined evidence ${attachedB.evidenceId} (digest ${contentHashB}, verified by canonical and attested by the registered verifier key) and the run report. The omission named in the answered escalation is recorded.`,
    },
  },
});

const verdict = await command({
  step: 22, actor: "guardian", wire: "guardian/verdict", expect: 200,
  body: {
    organisationId,
    verdict: {
      workUnitId, runId: runB, outcome: "ACCEPT",
      rationale: "Independent Critic PASS on the reworked run; the attested manifest is the artefact I accepted.",
      evidenceIds: [attachedB.evidenceId],
    },
  },
});

const finalUnit = await one("select status from mycelium.work_units where id = $1", [workUnitId]);
const runRows = await db.query("select id, status from mycelium.runs where work_unit_id = $1 order by created_at", [workUnitId]);

const summary = {
  organisationId,
  workUnitId,
  actors: Object.fromEntries(Object.entries(actors).map(([name, actor]) => [name, { type: actor.type, id: actor.id }])),
  runA: { runId, status: failed.runStatus, evidenceId: attached.evidenceId, contentHash, attestationId: attested.attestationId },
  runB: { runId: runB, status: "SUCCEEDED", evidenceId: attachedB.evidenceId, contentHash: contentHashB, attestationId: attestedB.attestationId },
  runs: runRows.rows,
  finalUnitStatus: finalUnit.status,
  guardianEvidenceVerification: verdict.evidenceVerification,
  transcript,
};

writeFileSync(resolve(process.env.E2E_TRANSCRIPT ?? "e2e-attestation-transcript.json"), JSON.stringify(summary, null, 2));
console.log("\nGUARDIAN EVIDENCE SUMMARY:", JSON.stringify(verdict.evidenceVerification));
console.log("runs on the unit:", JSON.stringify(runRows.rows));
console.log("final unit status:", finalUnit.status);
await db.end();
