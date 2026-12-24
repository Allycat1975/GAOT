# GAOT — Security and Authority Baseline

**Document kind:** audit baseline (read-only inspection, no code changed)
**Repository:** `/home/hermes/gaot` (GAOT console, `@paperclipai/*`)
**Governing spec:** `/home/hermes/gipf-live/SPEC/GENESIS_GAOT_CONSOLIDATED_PRODUCTION_BUILD_PRD_v1.0.md` §8, §9 (NFR-001…020)
**Audit date:** 2026-12-07
**Commit reported by the running server:** `7e00fcbc93ba2759cd6a467856b12e0f1925d98a`
**Bytes actually running:** HEAD + ~700 uncommitted lines — see **F-01** (this is the headline defect)

---

## 1. Verdict

| # | Audit item | Verdict | Basis |
|---|---|---|---|
| 1 | Authentication | **PASS (deployment) / FAIL (defaults)** | Five credential classes verified; three unsafe defaults shipped (F-03, F-04, F-05) |
| 2 | Role and permission enforcement | **PASS** | 843 route registrations audited; 0 reachable without an authorisation decision or an explicit provider/service-token check |
| 3 | Agent execution boundaries, approval / refusal | **PASS with one absent control** | 24 wired refusal call sites plus the registration-time timer guard; tool-authorisation envelope verifier is unwired (F-06) |
| 4 | Single-writer enforcement | **PASS at runtime / FAIL as a committed property** | DB constraints + live 409s prove it; a clone of `7e00fcbc` does not enforce it (F-01) |
| 5 | This document | delivered | `GAOT-SECURITY-BASELINE.md` |

**Overall: BLOCKED.** No individual control failed under attack, but two P1 conditions make the
security posture unreportable as a production baseline:

- **F-01** — the deployment executes uncommitted code while `/api/health` reports a commit.
- **F-02** — the instance is reachable from the public internet over plain HTTP while reporting
  `deploymentExposure: "private"`.

Verdicts use only `PASS` / `FAIL` / `BLOCKED` / `NOT_RUN`. Any other word is void.

---

## 2. Method and evidence base

Everything below is from live inspection of the box and the running process, not from design prose.

| Evidence | How it was obtained |
|---|---|
| Route inventory | Static scan of `server/src/routes/*.ts`: 843 `router.<verb>()` registrations parsed with a balanced-paren reader; each registration's argument list matched against the authorisation primitives and guard-ish helper names used in this codebase; the residual 46 inspected by hand |
| Live authorisation probes | `curl` against `http://127.0.0.1:3100` (and off-host against `104.207.84.191`) with and without credentials, with the deployment's own `Host` header |
| Data layer | `psql "$DATABASE_URL"` against the live database (`lex_corpus`); index definitions read from `pg_indexes` |
| Enforcement proof | 15 test files / 199 tests run green; one deletion audit (mutation) to prove the green is not vacuous |
| Code claims | `file:line` against the working tree; where HEAD differs, `git show HEAD:<path>` was compared line by line |

**Runtime facts:** node v24.22.3, `NODE_ENV=production`, `PAPERCLIP_DEPLOYMENT_MODE=authenticated`,
`PAPERCLIP_DEPLOYMENT_EXPOSURE=private`, `HOST=0.0.0.0`, `PORT=3100`, `SERVE_UI=true`,
`PAPERCLIP_ALLOWED_HOSTNAMES=104.207.84.191`, Postgres 16.16 at `127.0.0.1:5432/lex_corpus`.

**Live posture:** 2 users, 1 instance admin, 1 company membership, 1 board API key, 0 agents,
0 agent API keys, 5 projection bindings (1 company, 2 issues, 2 runs), 1 active capability registry
version. `bootstrapStatus: ready`, `bootstrapInviteActive: false`.

---

## 3. Authentication

### 3.1 What exists

`actorMiddleware` (`server/src/middleware/auth.ts:217`) resolves exactly one actor per request from
five credential classes, then hands the request on. Nothing downstream trusts a caller-supplied
`actor`, role, timestamp or `answeredBy` field; identity is derived server-side and
`getActorInfo()` (`routes/authz.ts:197`) reads only `req.actor`.

| Credential | Resolution | Authority granted |
|---|---|---|
| Deployment mode `local_trusted` | `middleware/auth.ts:220-229` | Board actor, `isInstanceAdmin: true`, no credential at all |
| Better Auth session (cookie) | `middleware/auth.ts:272-305` | Board actor + company memberships + instance-admin row |
| Trusted Cloud tenant headers | `resolveCloudTenantActor` `middleware/auth.ts:585` | Board actor, constant-time server-token compare, tenant synced |
| Board API key (`boardAuth`) | `middleware/auth.ts:318-338` | Board actor, same access set as the owning user |
| Agent API key or signed agent JWT | `middleware/auth.ts:340-487` | Agent actor scoped to one company + one run |

Agent credentials are further narrowed: terminated and `pending_approval` agents are refused
(`auth.ts:365-372`, `448-455`); an agent key whose `responsibleUserId` is missing is refused with
`RESPONSIBLE_USER_UNAVAILABLE` (`auth.ts:457-470`); a JWT whose signed `run_id` disagrees with the
`X-Paperclip-Run-Id` header is refused `agent_jwt_run_id_mismatch` **and audited** (`auth.ts:374-392`).

Agent JWTs (`agent-auth-jwt.ts`) are HS256 signed with a key derived from
`HMAC(master, "jwt:<instanceId>:<companyId>")` (`agent-auth-jwt.ts:90`), so a token minted for one
company or one control-plane instance cannot authenticate against another. Signature comparison is
timing-safe (`:115-120`).

### 3.2 Live authentication probes

```
GET  /api/health                     (no creds)                200
GET  /api/companies                  (no creds)                403  {"error":"Board access required"}
GET  /api/companies                  (bad bearer)              401  {"error":"Agent token did not verify; …"}
GET  /api/agents/me                  (no creds)                401  {"error":"Agent authentication required"}
POST /api/mycelium/projections/reconcile (no auth)             401  {"error":"unauthorized"}
POST /api/mycelium/companies/<id>/work-units (no creds)        401  {"error":"Unauthorized"}
```

No unauthenticated request reached a handler that returned data. The middleware itself never
rejects an anonymous request — it leaves `actor.type = "none"` and each route's guard refuses
(`assertBoard` → 403, `assertAuthenticated` → 401). That is a per-route design, and §4 is the
evidence that it holds on all 843 routes.

### 3.3 Findings

**F-03 (P2) — `local_trusted` is the default deployment mode and grants full authority with no credential.**
`config.ts:173` — `const deploymentMode = deploymentModeFromEnv ?? fileConfig?.server.deploymentMode ?? "local_trusted";`
`middleware/auth.ts:220-229` — that mode assigns `{ type: "board", isInstanceAdmin: true, source: "local_implicit" }` to every request, including an anonymous one.
`services/authorization.ts:1644` — `local_implicit` is `allow` for every action.
Any deployment that omits `PAPERCLIP_DEPLOYMENT_MODE` — a fresh clone, a container that drops the
env file, a developer host on a non-loopback interface — is a full-authority open instance with no
credential check anywhere. The live deployment overrides the default correctly; the default itself is
the hazard. Mitigations present: `local_trusted` forces `deploymentExposure = "private"` (`config.ts:186`)
and the private-hostname guard refuses a foreign `Host`.

**F-04 (P2) — the master-secret JWT fallback is enabled in production.**
`agent-auth-jwt.ts:199-206` verifies against the per-instance/per-company derived key, then falls back
to the **raw** `PAPERCLIP_AGENT_JWT_SECRET ?? BETTER_AUTH_SECRET` unless
`PAPERCLIP_AGENT_JWT_DISABLE_LEGACY_FALLBACK=true`. That variable is **not** set on the box
(`.env` keys inspected). Consequence: anyone holding `BETTER_AUTH_SECRET` can mint an agent JWT for
any company and any instance and it will authenticate. The code documents this and names the operator
action; the action has not been taken. Fix is one env var plus one JWT TTL (~48 h).

**F-05 (P2) — self-registration is open on an internet-facing instance.**
`config.ts` `authDisableSignUp` defaults to `false`; wired at `auth/better-auth.ts:276`.
Live: `POST /api/auth/sign-up/email {}` → `400 VALIDATION_ERROR` (the route is live and validating,
not 404). `PAPERCLIP_AUTH_DISABLE_SIGN_UP` is unset. A registered account holds no company
membership and therefore reaches no data (§4), but the instance is not closed, and account creation
is a foothold for abuse and enumeration.

**F-09 (P3) — unauthenticated requests answer 403, not 401.**
`assertBoard` (`routes/authz.ts:32`) throws `forbidden` for `actor.type === "none"`, so "no
credentials" and "wrong role" are indistinguishable to a client. Correct for information hiding,
awkward for client behaviour and for any audit that counts 401s as unauthenticated traffic.

---

## 4. Authorisation and role enforcement

### 4.1 Route coverage

843 route registrations across `server/src/routes/*.ts`. The scan looked for an authorisation
decision inside each registration's own argument list — `assertAuthenticated`, `assertBoard`,
`assertBoardOrgAccess`, `assertBoardOrAgent`, `assertInstanceAdmin`, `assertCompanyAccess`,
`hasCompanyAccess`, `getAccessibleResource`, `getActorInfo`, `access.decide`, `assert*Permission`,
`require*`, plus local helpers whose names carry the same intent. 46 registrations carried none of
those tokens directly; all 46 were read in full:

| Group | Routes | Resolution |
|---|---|---|
| `access.ts` | board-claim, invites (`/invites/:token*`), `POST /cli-auth/challenges` | Public by design — the token *is* the credential; device-flow challenge creation is pre-auth |
| `tool-access.ts` | CIMD document, OAuth callbacks | Public by design, fixed content, no tenant data |
| `tool-gateway.ts` | `/mcp/gateways/:id` GET/POST, `/tool-gateway/gateways/:id/mcp` | Bearer required in-route (`tool-gateway.ts:61-66`), passed to the gateway service for every operation |
| `cases.ts` | 12 document/annotation routes | `resolveSharedPathCase` → `hasCompanyAccess` then `assertCompanyAccess` (`cases.ts:167-174`) |
| `email.ts` | 5 inbox routes | `manager()` → `assertBoard` + `hasCompanyAccess` + `assertCompanyAccess` + permission (`email.ts:29-41`) |
| `secrets.ts` | `/agents/me/*` ×4 | `proposalAgentContext` — requires `source === "agent_jwt"`, refuses bridge/test scopes, then `access.decide` (`secrets.ts:144-158`) |
| `connection-intents.ts` | 5 runtime-tool routes | `service.validate(runtimeClaims(req))` per request, revalidating the bound run |
| `mycelium-projections.ts` | 7 collection readers | `collectionRoute` → `companyScope` → `assertBoard` |
| `projects.ts`, `execution-workspaces.ts` | runtime start/stop/restart | `getAccessibleResource` + `assertRuntimeManageAllowed` + per-workspace permission |
| `agents.ts` | `/agents/:id/wakeup`, oauth status | `handleWakeupRoute` (self-or-manager), `resolveCompanySessionOwner` |
| `issues.ts`, `companies.ts` | `GET /issues` ×2 | 400 stub with the correct path in the message; reaches no data |
| `console-demotion.ts` | 2 | The refusal middleware itself |
| `chat-channels.ts` | webhook | Provider signature verified by the Chat SDK before any effect |
| `openapi.ts` | `/openapi.json` | Public document (see F-10) |

**Result: no route handler was found reachable without either an authorisation decision or an
explicit, fail-closed credential check of its own.**

### 4.2 Company scoping

`assertCompanyAccess` (`routes/authz.ts:75-121`) is the choke point:

- agent actor → its own `companyId` only (`:77`);
- agent acting for a human → the human must hold an **active** membership of that company (`:80-92`),
  and a `viewer` is refused on non-safe methods (`:95-102`);
- board actor → the company must be in `companyIds` (`:105-108`), and on non-safe methods the caller
  must hold an active, non-viewer membership (`:111-119`) — **instance admin does not bypass company
  membership for company data**.

`hasCompanyAccess` + `getAccessibleResource` (`authz.ts:157-195`) return an identical 404 for
"missing" and "exists in another tenant", closing the existence oracle. `authz-existence-oracle-guard.test.ts`
passes (2 tests), and the cross-company route suite (`companies-route-cross-company-authz.test.ts`)
rejects a company-A owner operating on company B.

### 4.3 Role table and separation of duties

Roles are data, not branches: `grantsForHumanRole` (`services/company-member-roles.ts:21-62`) —
`viewer` → none, `operator` → `tasks:assign` only, `admin`/`owner` → the administrative set. That is
least privilege, not an all-allow matrix. `access.decide` fails closed: `deny_unauthenticated` for
`type: "none"` (`authorization.ts:1634-1640`), `deny_missing_grant`, `deny_scope`.

**Separation of duties (PRD §8.1 — producer ≠ critic ≠ guardian) is not implemented in GAOT, by
design.** GAOT cannot mint a critic review, a guardian verdict or a work unit: every such method
refuses at entry (`mycelium/command-client.ts:131-204`, `console-authority-removed.ts:81`). The
consequence for this baseline is not "the rule is broken here" but "the rule is **out of GAOT's
enforcement surface** and is therefore unverified by this audit". It must be evidenced in Mycelium's
own authorisation path; nothing in this repository can demonstrate it.

**F-12 (P3) — default-open write on visible issues.**
`authorization.ts` `decideVisibleIssueWrite`: if the actor can *read* the issue, the write is allowed
(`allow_visible_issue_write`). Mitigated by the viewer read-only rule in `assertCompanyAccess` (runs
first) and by the projection guard for bound targets; still a permissive default for donor-native
issues held by a non-viewer member.

---

## 5. Agent execution boundaries, approval and refusal

### 5.1 Boundaries are refusals at entry, not dormant code

The console was demoted to a presentation surface. That is enforced by named exceptions thrown at the
entry of every capability that could mint, dispatch, wake or approve work — not by unmounting routes.
24 call sites across seven modules, plus one refusal at timer registration:

| Surface | Refusal site | Invariant |
|---|---|---|
| Canonical command client (9 methods) | `mycelium/command-client.ts:131-204` | 2, 5, 6, 9 |
| Run dispatch (4 capabilities) | `modules/run-dispatch/index.ts:76-100` | 5, 9 |
| Wake queue (2) | `modules/wake-queue/index.ts:104-110` | 5 |
| Active-run watchdog (2) | `modules/active-run-watchdog/index.ts:46-56` | 5 |
| Routine triggers (4) | `services/routines.ts:2828-3078` | 5 |
| Vendor paperclip-runner | `vendor/paperclip-runner/index.ts:116` | 9 |
| Reconciliation sweep wake | `index.ts:1190-1197` | 5 |
| Run-minting timer | `console-scheduler-guard.ts:39-55` | 5 |

The timer guard is the strongest form: it throws at **registration** inside `startRunMintingTimer`
(`index.ts:1242-1250`), so the interval is never created and the callback never runs — a guard inside
the callback would still leave a timer firing and failing every interval. The `try/catch` at the
registration boundary is deliberate; removing it fails the process loudly instead of silently
re-arming the scheduler.

Live confirmation that the floor is mounted:

```
POST /api/agents/X/wakeup          404  {"error":"API route not found"}
POST /api/routines/X/run           404  {"error":"API route not found"}
POST /api/issues/X/checkout        404  {"error":"API route not found"}
POST /api/companies/x/issues       404  {"error":"API route not found"}
POST /api/approvals/x/approve      404  {"error":"API route not found"}
```

### 5.2 Agent scheduling is not the console's to grant

An agent bound to a Mycelium worker is refused Paperclip scheduling by durable evidence, not by a
flag: `assertPaperclipWorkerSchedulingAllowed` (`mycelium/worker-control.ts:39-48`) looks up the
binding and throws `409 mycelium_worker_scheduler_denied`. It is called from `enqueueWakeup`
(`services/heartbeat.ts:25055`) **before** any donor queue record is created, and `enqueueWakeup` is
the single ingress for manual invokes, retries, timer wakes and follow-ups.

### 5.3 The two governed writes

**Work-unit handoff** (`routes/mycelium-work-unit-handoff.ts`) — the only GAOT-originated canonical
write:

- operator authority first, and deliberately **not** `assertBoardOrAgent` (which returns early for
  any agent): an agent must act for an identified human who is an active, non-viewer member
  (`:241-268`);
- every refusal happens before any canonical call and before any row, so a refusal cannot occupy the
  idempotency identity a retry needs (`:68-101`);
- correlation mismatch is refused, never repaired (`:69-73`);
- idempotency replay returns the **original** receipt and its `recordedAt` (`:88-96`); a same
  correlation under a different key is `409 correlation_already_dispatched`;
- `result: "succeeded"` is reachable only with a canonical `CommandReceipt` in hand (`:104-134`);
- contract major is pinned; unknown majors are refused by name (`:277-286`);
- a concurrent loser replays the winner's row rather than accepting twice (`:143-153`).

**Observation** (`routes/mycelium-observations.ts`) — requested, never assembled:

- body parsed `strict`: a caller sending `title`/`statusCode`/`artifacts` is refused by field name
  (`:31-33`, `:74`);
- linkage to an accepted dispatch with `result === "succeeded"` before anything else (`:76-82`);
- eligibility from the single **active** registry, decided **before** the idempotency replay so a
  retired capability cannot keep answering through old rows (`:85-88`) — this is the ordering the
  GENIE contract requires;
- no capture capability → `424 observation_capture_unconfigured` and **no row** (`:101-102`);
- SSRF: allowlist checked before the fetch and again per hop; `redirect: "manual"`; a redirect out of
  policy is a named refusal; hop limit (`mycelium/observation-capture.ts:77-112`);
- `capturedAt` is GAOT's clock, never the caller's `requestedAt` (`:123-126`).

`capability-registry.ts` refuses ambiguity rather than picking a winner: zero active rows →
`capability_registry_unavailable`, two → `capability_registry_ambiguous`, and
`observationEligible !== true` is a refusal — a missing field, `"yes"` or `false` all refuse.

### 5.4 Findings

**F-06 (P2) — the tool authorisation envelope is verified nowhere.**
`verifyToolAuthorisationEnvelope`, `signToolAuthorisationEnvelope` and
`createFileToolAuthorisationNonceStore` (`mycelium/tool-authorisation-envelope.ts`) are referenced
only from `tool-authorisation-envelope.test.ts`. A repository-wide search for a non-test caller
returns nothing. Tool execution is authorised by GAOT's own gateway session bearer
(`routes/tool-gateway.ts:61-66`, validated by `ToolGatewayService`), not by a Mycelium-signed
envelope carrying `payloadHash`, `riskClass`, `nonce` and expiry. The module's own docstring says it
answers "is this envelope current, unspent, bound to this action and really Mycelium's" — that
question is never asked on the execution path. The unit tests pass, which is exactly the shape the
enforcement discipline warns about: **a control nothing calls is not a control.** Either wire it into
the R2/R3 tool path or mark the criterion `NOT_RUN` and stop counting the tests as coverage.

**F-08 (P3) — the projection guard answers before authentication.**
`api.use(myceliumProjectionMutationGuard(db))` is mounted at `app.ts:662`, ahead of every router and
independent of the actor. Live: an **unauthenticated** `PATCH /api/issues/<bound id>` returns
`409 mycelium_projection_target_locked`, while the same request against an unbound id returns
`404 Issue not found`. Any anonymous caller who supplies an id learns whether it is a Mycelium
projection. Low severity (ids are not secret, nothing is mutated), but it is an oracle created by
control ordering, and it should either sit behind `assertAuthenticated` or answer 404 for anonymous
callers.

---

## 6. Single-writer enforcement

### 6.1 Property

One canonical writer per projection target, enforced at two independent layers so that neither a new
route nor a direct service call can bypass the other.

**Layer 1 — route shape.** `myceliumProjectionMutationGuard` (`app.ts:662`) refuses donor mutations
for any directly-addressable bound target with `409 mycelium_projection_target_locked`, *before*
route validation, storage or queueing (`mycelium/projection-mutation-guard.ts:16-48`). It maps
companies, agents, goals, issues (incl. `work_unit`/`work-unit` aliases), runs, documents and cost
events.

**Layer 2 — service.** `assertIssueMutationIsNotCanonicalProjection` (`mycelium/issue-projection-guard.ts:16-56`)
is called from the issue service on every write path (9 call sites in `services/issues.ts`:
`10743, 11178, 11595, 11665, 11869, 11913, 12004, 12581, 12880`, plus the import at `98`),
transaction-local so the decision and the mutation observe the same state.

**Layer 3 — the database.** `packages/db/src/schema/genesis_projection_bindings.ts:36-45` declares
both uniqueness rules, and both are **present in the live database**:

```
genesis_projection_bindings_canonical_uq     UNIQUE (canonical_system, canonical_id, projection_kind)
genesis_projection_bindings_local_target_uq  UNIQUE (company_id, local_target_kind, local_target_id)
genesis_command_receipts_idempotency_uq      UNIQUE (company_id, idempotency_key) WHERE idempotency_key IS NOT NULL
```

**Layer 4 — exactly one writer.** A search for insert/update/delete against
`genesisProjectionBindings` across non-test source returns exactly two statements, both in
`mycelium/projection-writer.ts:125,128`. Every other reference (7 files) is a read.

### 6.2 Live proof

```
PATCH /api/issues/<bound issue 2222…>         409  mycelium_projection_target_locked
PATCH /api/companies/<bound company 1111…>    409  mycelium_projection_target_locked
PATCH /api/issues/<unbound id>                404  Issue not found
PATCH /api/companies/<C>/issues/<bound id>    404  API route not found  (route does not exist)
```

The writer itself (`mycelium/projection-writer.ts:60-93`) also refuses re-pointing a binding
(`assertSameTarget`), refuses the same version with different content, refuses a non-decimal version,
and applies the presentation write **before** advancing binding metadata so a failed presentation
write stays retryable.

### 6.3 Findings

**F-01 (P1) — the enforced controls are uncommitted; the reported commit does not describe what runs.**

`/api/health` reports `commit: 7e00fcbc…`. At that commit:

| Control | Calls at HEAD | Calls in the running tree |
|---|---|---|
| `services/issues.ts` → projection guard | **0** | 10 |
| `app.ts` → demotion floor + projection mutation guard | **0** | 4 |
| `index.ts` → run-minting timer refusal | **0** | 3 |

`git diff --ignore-cr-at-eol --numstat HEAD -- server` = **31 files, ~717 insertions, ~82 deletions**,
covering `app.ts` (+116/−4), `index.ts` (+97/−4), `services/issues.ts` (+42), `services/heartbeat.ts`
(+40), `modules/run-dispatch` (+40), `routes/issues.ts` (+78), `middleware/auth.ts` (+11),
`vendor/paperclip-runner` (+23), and `services/documents.ts`, `services/routines.ts`,
`modules/wake-queue`, `modules/active-run-watchdog`.

Consequences, stated plainly:

- Every security property this document proves — the 409 lock, the 404 demotion floor, the timer
  refusal, the issue guard — is a property of bytes that exist only on this disk.
- A clone, a fresh deploy, or a `git archive` of `7e00fcbc` produces a materially less locked-down
  console. The `mycelium/*` guard modules *are* tracked at HEAD; nothing calls them there.
- A verdict pinned to that commit is a verdict about different code. This is the enforcement
  discipline's "guard nothing calls" defect, one level up: the guard exists, the caller does not.

Fix: commit the wiring, then re-run this baseline against the new commit. Until then, quote the
working-tree digest, not the commit, as the subject of any security claim.

**F-13 (P3) — `git status` cannot be used as a review signal on this box.**
6979 paths report as modified, of which 31 are real; the rest is CRLF/`.gitattributes` churn.
Everything reads as dirty, so a genuine uncommitted change (F-01) is invisible in the noise. Use
`git diff --ignore-cr-at-eol` for content, and fix the eol configuration before trusting any
"working tree is clean" statement.

**F-11 (P3) — the projection writer's failure mode is a 500, not a double write.**
`apply` runs before `create`/`updateMetadata` (`projection-writer.ts:81-92`). A crash between them
leaves the target written with no binding; the next reconcile re-applies, which is safe only because
the target write is idempotent by canonical version. Two concurrent first-time reconciles both see
`findCanonical` null; the loser hits the unique index and raises a raw Postgres error, surfacing as
500 rather than `202 duplicate`. Single-writer holds — the DB decides — but the refusal is unnamed,
which the discipline treats as a defect: rename it `projection_write_conflict`.

---

## 7. Additional findings

**F-02 (P1) — the deployment is internet-facing over plain HTTP while reporting `private`.**

```
ufw: 3100/tcp ALLOW Anywhere
ss:  0.0.0.0:3100   node
off-host: GET http://104.207.84.191:3100/api/health  →  200 (with Host: 104.207.84.191)
off-host: GET http://104.207.84.191:3100/api/companies → 403
```

`NFR-003` says loopback-only by default. `PAPERCLIP_DEPLOYMENT_EXPOSURE=private` is a **Host-header
allowlist**, not a network boundary: `private-hostname-guard` refuses a foreign `Host` (verified —
`Host: evil.example` → 403) and any client can send the right one. The only real control on this
surface is authentication, and it runs over **cleartext HTTP**: session cookies, bearer tokens and
agent JWTs cross the internet unencrypted. That is a bigger exposure than the Host allowlist implies,
and the health endpoint's `"deploymentExposure":"private"` reads as a claim the network does not
support.

**F-07 (P3) — two documented bypasses inside the auth layer.**
`middleware/auth.ts:239-243` — `POST /api/mycelium/projections/reconcile` skips actor resolution and
is authenticated by the route's own timing-safe service bearer
(`routes/mycelium-projection-ingest.ts:32`, fail-closed below 32 chars, `:59-65`).
`middleware/auth.ts:254-258` — an unguessable `/mcp/gateways/gw_<32 hex>` path with any bearer skips
the actor path; the gateway validates the bearer itself (`routes/tool-gateway.ts:61-66`).
Both were probed and refuse correctly (401). Recorded because an exemption in the auth layer is
invisible to any route-level audit — this document's own §4 scanner reads route files, not
middleware, and would have missed both had they not been commented.

**F-10 (P3) — `/openapi.json` returns the SPA.**
`GET /openapi.json` → `200` with `<html>`, not the specification. The route exists
(`routes/openapi.ts:10945`) but the static UI catch-all wins. Any client or gate that consumes the
documented machine-readable API contract gets HTML.

**F-14 (note) — `.env` handling.**
`.env` is mode `600` and git-ignored (`.gitignore:10`); `.env.example` and all tracked files carry
placeholders only (`BETTER_AUTH_SECRET=paperclip-dev-secret` in a comment, `<runtime-token>` in the
runbook, `openssl rand -hex 32` in CI). One stale backup, `.env.bak.20261123-182626`, sits beside it
with the same permissions. No secret was found in a tracked file, a log sample, a fixture or a test.

---

## 8. Test evidence

```
15 test files, 199 tests passed, EXIT=0  (vitest, server config, node v24.22.3)
  tool-authorisation-envelope … projection-writer … projection-mutation-guard
  issue-mutation-guard … worker-control … contract-conformance … command-client
  agent-auth-middleware … agent-auth-jwt … agent-cross-tenant-authz-routes
  authz-existence-oracle-guard … authz-company-access … board-mutation-guard
  authorization-service … companies-route-cross-company-authz
```

A green suite is a claim about the suite, so one deletion audit was run:

- **Mutation:** neutralise the guard import in `services/issues.ts`
  (`assertIssueMutationIsNotCanonicalProjection` → a no-op), run `issue-mutation-guard.test.ts`.
- **Result:** `1 failed` — `AssertionError: promise resolved {…} instead of rejecting`, i.e. the
  donor update succeeded once the guard was gone.
- **Restore:** file copied back; `sha256` before `98fc53ce…7d8a2` = after `98fc53ce…7d8a2`
  (`RESTORED_IDENTICAL`).

The guard's test bites. The same falsification was attempted in a detached worktree first and the
test *failed there while unmutated* — which is F-01 measured a different way: HEAD does not contain
the wiring, so HEAD cannot pass the test that proves it.

---

## 9. What this baseline does not cover

| Gap | Why | Where it must be closed |
|---|---|---|
| Producer ≠ Critic ≠ Guardian (PRD §8.1) | Refused by design in GAOT; no enforcement surface here | Mycelium canonical authorisation; needs its own audit |
| Accept / refuse verdict path with rationale and evidence digests | GAOT cannot mint a verdict (`command-client.ts:174-180`) | Mycelium |
| TLS / transport security | Plain HTTP on a public port; no certificate presented by this process | Reverse proxy or `PAPERCLIP_PUBLIC_URL` + TLS terminator; then re-run F-02 |
| Session-cookie attributes (`SameSite`, `Secure`, rotation) | Not read in this pass | `auth/better-auth.ts` review |
| Cloud trusted-header path | Requires a live cloud control plane; only read, not exercised | Exercised in the cloud harness (`cloud-tenant-*` tests) |
| Log redaction under load | Redaction modules exist (`middleware/redact-sensitive.ts`, `http-log-redaction.ts`); not adversarially probed | NFR-004/NFR-010 evidence row |

Every row above is `NOT_RUN`, not `PASS`. None of them is a licence to treat the whole as passed.

---

## 10. Remediation order

1. **F-01** — commit the working-tree wiring; re-run §6 against the new commit; stop quoting
   `7e00fcbc` as the deployment identity. Nothing else in this document is reproducible until this is
   done.
2. **F-02** — put TLS in front of `:3100`, then remove `3100/tcp` from `ufw`, or bind loopback and
   forward. The `"private"` claim must match the network.
3. **F-04** — set `PAPERCLIP_AGENT_JWT_DISABLE_LEGACY_FALLBACK=true` (after one JWT TTL) and stop
   reusing `BETTER_AUTH_SECRET` as the JWT secret.
4. **F-05** — set `PAPERCLIP_AUTH_DISABLE_SIGN_UP=true` on a provisioned instance.
5. **F-06** — wire `verifyToolAuthorisationEnvelope` into the R2/R3 tool path, or withdraw the claim
   and mark the criterion `NOT_RUN`.
6. **F-03** — make `authenticated` the default, or refuse to boot on `local_trusted` when
   `NODE_ENV=production`.
7. F-08, F-11, F-09, F-10, F-13 — small, local, each one test-first.

---

*Prepared by read-only inspection. No file in the repository was modified; the one mutation was
restored and hash-verified. Nothing was committed.*
