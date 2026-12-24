# Canonical command inventory — what Mycelium actually exposes to the GAOT harness

**Workstream:** W2 (PRD §6) · **Date:** 2026-10-26 · **Method:** read-only extraction, every claim carries `file:line`
**Sources inventoried:** `packages/mycelium-contracts/src/{index.ts,gaot.ts}` ·
`apps/mycelium-api/src/{http.ts,main.ts,repository.ts,supabase-auth.ts}` ·
`packages/mycelium-control-plane/src/{service.ts,ports.ts,postgres-store.ts,policy-authorizer.ts}` ·
`migrations/000015_mycelium_control_plane.sql`

**Verdict up front:** the canonical service **cannot yet support the harness as PRD §6 describes it.**
Two of the five harness needs exist (`run/start`, `run/complete`); three do not exist in any form
(`claim`, standalone `evidence`, `escalation question`). A fourth (`report a non-success outcome`)
exists only for success. There is no generic mutation route to fall back on — `http.ts:34-36` states
this deliberately — so the gaps cannot be papered over, only authorised.

---

## 1. Transport and authentication

| Fact | Detail | Evidence |
|---|---|---|
| Base service | `@genesis/mycelium-api`, `node:http`, default `127.0.0.1:3200` | `main.ts:10-11,42` |
| Service auth | `Authorization: Bearer <MYCELIUM_API_TOKEN>` on **every** request, else `401 {error:"unauthorized"}` | `http.ts:41,23-28`; `main.ts:14` |
| Actor auth (commands only) | `x-supabase-access-token: <supabase JWT>`; actor is **derived from the token**, never from the body, else `401 {error:"actor_unauthorized"}` | `http.ts:72-73`; `supabase-auth.ts:24-57` |
| Body limit | 1,000,000 chars; invalid JSON ⇒ `400 {error:"invalid_json_body"}` | `http.ts:74-75,215-223` |
| Unknown command | `404 {error:"command_not_found"}` | `http.ts:204` |
| Denied by policy | `403 {error:"command_denied", reason}` — `reason` is the policy engine's text | `http.ts:206`; `service.ts:5-7,140` |
| Precondition failure | `409 {error:"command_precondition_failed", reason}` — `reason` is `error.message` | `http.ts:207`; `service.ts:8` |
| Body validation failure | `400 {error:"invalid_command_body", reason}` | `http.ts:208,213` |
| Command transport absent | `503 {error:"command_transport_unavailable"}` when no commandPort/authenticator is wired | `http.ts:71`; `main.ts:22-29` |
| Uncaught fault | `503 {error:"canonical_state_unavailable"}` | `http.ts:63-66` |

Command path grammar: `POST /v1/commands/` + segments joined by `/` (`http.ts:31,43-44`). There is no
`PATCH`, no generic `POST /v1/*`, and read routes reject any non-`GET` with `405` (`http.ts:46`).

---

## 2. Every command that actually exists

All 14 return a **`CommandReceipt`** `{commandId, canonicalVersion, acceptedAt}`
(`index.ts:254-258`; `service.ts:142`), with the HTTP status shown. `requestedBy` is **not** read
from the body — the actor comes from the JWT (`http.ts:72`, proven by the spoofing test at
`http.test.ts:97-100`).

| # | Command (port method) | HTTP route | Request body (required fields) | Status / response | Where |
|---|---|---|---|---|---|
| 1 | `bootstrapMembership` | `POST /v1/commands/membership/bootstrap` | `organisationId` | `201` receipt · **HUMAN only** | `http.ts:78-80`; `service.ts:13-16` |
| 2 | `authorizeProvisioning` | `POST /v1/commands/provisioning/authorize` | `organisationId`, `approvalReference` (must equal server-side `MYCELIUM_PROVISIONING_APPROVAL_REFERENCE`) | `201` receipt · `403 provisioning_approval_mismatch` · `503 provisioning_authority_unavailable` · **HUMAN only** | `http.ts:81-86`; `service.ts:18-22` |
| 3 | `registerWorker` | `POST /v1/commands/worker/register` | `organisationId`, `roleVersionId`, `displayName`, `purpose`, `runtimeProfileKey`, `autonomyLevel` ∈ `GUIDED\|ASSISTED\|AUTONOMOUS` | `201` receipt | `http.ts:87-97`; `index.ts:179-187` |
| 4 | `createWorkUnit` | `POST /v1/commands/work-unit/create` | `organisationId`, `title`, `description`, optional `outputContract` | `201` receipt | `http.ts:98-106`; `index.ts:189-195` |
| 5 | `startWorkUnitRun` | `POST /v1/commands/run/start` | `organisationId`, `workUnitId` | `201` receipt · **AGENT only** · unit must be `QUEUED` and assigned to caller | `http.ts:107-113`; `service.ts:39-43`; `postgres-store.ts:241-273` |
| 6 | `completeWorkUnitRun` | `POST /v1/commands/run/complete` | `organisationId`, `workUnitId`, `runId`, `evidence{kind,uri,contentHash}` | `200` receipt · **AGENT only** · run must be `RUNNING`, owned by caller · `contentHash` must be 64-hex SHA-256 | `http.ts:114-127`; `service.ts:45-51`; `postgres-store.ts:275-309` |
| 7 | `createIntent` | `POST /v1/commands/intent` | `organisationId`, `text` | `201` receipt | `http.ts:166-169` |
| 8 | `createGoal` | `POST /v1/commands/goal/create` | `organisationId`, `title`, `description`, `scope` ∈ `ORGANISATION\|DEPARTMENT\|PROJECT\|TEAM`, optional `ownerActor`, `parentGoalId`, `projectId`, `successMeasures[]`, `targetAt` | `201` receipt | `http.ts:128-144` |
| 9 | `updateGoal` | `POST /v1/commands/goal/update` | `organisationId`, `goalId`, optional `title`, `description`, `scope`, `ownerActor`, `parentGoalId`, `projectId`, `successMeasures[]`, `targetAt`, `status` ∈ `PLANNED\|ACTIVE\|FAILED\|CANCELLED` | `200` receipt | `http.ts:145-162` |
| 10 | `achieveGoal` | `POST /v1/commands/goal/achieve` | `organisationId`, `goalId`, `rationale` | `200` receipt · goal must be `ACTIVE` | `http.ts:163-165`; `postgres-store.ts:395-403` |
| 11 | `confirmPlan` | `POST /v1/commands/plan/confirm` | `organisationId`, `planId` | `200` receipt · plan must be `PREVIEW` | `http.ts:170-173`; `service.ts:79-85` |
| 12 | `dispatchWorkUnit` | `POST /v1/commands/work-unit/dispatch` | `organisationId`, `workUnitId`, `workerId` | `200` receipt · unit must be `DRAFT`/`REVISION_REQUIRED`, plan `CONFIRMED`, worker `AVAILABLE`/`WAITING` | `http.ts:174-178`; `service.ts:87-95`; `postgres-store.ts:431-441` |
| 13 | `submitCriticReview` | `POST /v1/commands/critic/review` | `organisationId`, `review{workUnitId,runId,criticWorkerId,outcome ∈ PASS\|REVISE\|ESCALATE,rationale}` | `200` receipt · unit `AWAITING_REVIEW`, run `SUCCEEDED`, critic ≠ executor, reviewer must **be** the critic AGENT | `http.ts:179-190`; `service.ts:97-114` |
| 14 | `submitGuardianVerdict` | `POST /v1/commands/guardian/verdict` | `organisationId`, `verdict{workUnitId,runId?,outcome ∈ ACCEPT\|REVISE\|ESCALATE\|REJECT,rationale,evidenceIds[]}` | `200` receipt · `ACCEPT` requires `runId`, `AWAITING_REVIEW`, `SUCCEEDED` run and a Critic `PASS` | `http.ts:191-203`; `service.ts:116-136` |

The port and the governed-command list agree exactly: 14 methods (`index.ts:261-276`), 14 names in
the union (`index.ts:238-252`), 12 authorizer semantics (`ports.ts:14-26`; the two membership /
provisioning commands are pre-authorizer and HUMAN-only).

### 2.1 `commandId` is the aggregate id, not a command id

`service.ts:142` maps the store's `value.id` to `commandId`. The store returns the **entity** id:
`run/start` → run id (`postgres-store.ts:271`), `run/complete` → run id (`postgres-store.ts:307`),
`work-unit/dispatch` and `work-unit/create` → work-unit id (`postgres-store.ts:237,439`). So a
`run/start` receipt is the *only* place the new `runId` appears — the response contract does not name
it, and there is no `GET /v1/commands/...`. Any adapter that needs a `runId` is depending on an
undocumented convention. Recorded as **GAP-RUNID**.

---

## 3. Read routes (projections only, no filtering, no pagination)

| Route | Returns | Evidence |
|---|---|---|
| `GET /v1/health` | `{status, observedAt, version}` (not the PRD §5 shape) | `http.ts:47`; `main.ts:30-39` |
| `GET /v1/companies/{id}` | `GaotCompanyView` or `404 company_not_found` | `http.ts:50-53` |
| `GET /v1/companies/{id}/workers` | `GaotWorkerView[]` | `http.ts:55` |
| `GET /v1/companies/{id}/goals` | `GaotGoalView[]` | `http.ts:56` |
| `GET /v1/companies/{id}/work-units` | `GaotWorkUnitView[]` | `http.ts:57` |
| `GET /v1/companies/{id}/runs` | `GaotRunView[]` — **`workUnitId` filter not passed by the route** | `http.ts:58`; `repository.ts:66-77` |
| `GET /v1/companies/{id}/activity` | last 250 domain events | `http.ts:59`; `repository.ts:79-84` |
| `GET /v1/companies/{id}/costs` | `GaotCostView[]` | `http.ts:60` |
| `GET /v1/companies/{id}/evidence` | `GaotEvidenceView[]` — **`workUnitId` filter not passed by the route** | `http.ts:61`; `repository.ts:93-103` |

Read shapes are `gaot.ts:18-26`; every view carries `{canonicalId, canonicalVersion, sourceHash,
observedAt}` (`gaot.ts:9-14`). There is **no** `GET .../work-units/{wu}`, **no** single-run read, and
no cursor despite `Page<T>.nextCursor` existing in the contract (`index.ts:106-110` — the read port
that uses `Page` at `index.ts:152-160` is **not** the one wired into HTTP; HTTP uses `GaotReadPort`,
`gaot.ts:28-37`).

---

## 4. GAP TABLE — the five harness needs (PRD §6)

| ID | Harness need (§6) | Verdict | Canonical command | What actually happens / why it is missing | Evidence |
|---|---|---|---|---|---|
| **GAP-CLAIM** | (a) **claim a confirmed WorkUnit** | **MISSING** | *none* — nearest is `work-unit/dispatch`, which is not a claim | No command transitions a WorkUnit to `LEASED`. `LEASED` is legal in the status CHECK and in the read type, but nothing writes it. There is **no `leased_by` / `lease_expires_at` column at all**; the DB has only `assigned_worker_id`. `leasedByAgentId` / `leaseExpiresAt` in the contract are unreachable fields. `GovernedCommandType` has no claim/lease member and `MyceliumCommandPort` has no claim method. `work-unit/dispatch` is the inverse operation — a `DispatchWorkUnit`-authority actor pushes work onto a worker (`service.ts:91`), the unit goes `DRAFT→QUEUED` (`postgres-store.ts:436`) — it neither lets the harness take work nor records a lease or expiry. | `index.ts:19-29` (status), `index.ts:40-41` (phantom lease fields), `migrations/000015_mycelium_control_plane.sql:34-49` (no lease columns), `ports.ts:14-26` (no claim semantic), `index.ts:261-276` (no claim method), `service.ts:87-95`, `postgres-store.ts:431-441` |
| **GAP-RUN-START** | (b) **report run start** | **EXISTS — `run/start`**, but reachable only after someone else dispatches | `startWorkUnitRun` → `POST /v1/commands/run/start`, body `{organisationId, workUnitId}` → `201` receipt (`commandId` = runId) | Guard chain the adapter cannot satisfy on its own: actor type must be `AGENT` (`service.ts:40`), unit must be `QUEUED`, `assigned_worker_id` must equal the caller (`postgres-store.ts:250`). Both preconditions are the *output* of `work-unit/dispatch`, which needs `DispatchWorkUnit` authority the harness must not hold. There is no "start an unassigned unit" path and no dry-run flag. | `http.ts:107-113`; `service.ts:39-43`; `postgres-store.ts:241-273`; `index.ts:197-201` |
| **GAP-OUTCOME-SUCCESS** | (c) **report unit outcome + artifact hash** | **EXISTS for success only — `run/complete`** | `completeWorkUnitRun` → `POST /v1/commands/run/complete`, body `{organisationId, workUnitId, runId, evidence{kind,uri,contentHash}}` → `200` receipt | `run/complete` has exactly one effect: `run → SUCCEEDED`, `unit → AWAITING_REVIEW` (`postgres-store.ts:289-293`). `FAILED` and `CANCELLED` are legal run statuses (`migrations/:66`) with **no command that produces them**; `BLOCKED`, `ESCALATED`, `CANCELLED` are legal unit statuses with no worker-reachable transition. So a harness failure, timeout, refusal or boundary-stop cannot be reported at all — the 8 GAOT outcomes (`PRD §2.2`) collapse to 1. The artifact hash is accepted (64-hex enforced, `service.ts:48`) but only inside this call. | `http.ts:114-127`; `service.ts:45-51`; `postgres-store.ts:275-309`; `migrations/000015:58-72` |
| **GAP-EVIDENCE** | (d) **attach evidence** | **MISSING** as an operation; only a single inline blob at completion | *none* standalone — evidence is a by-product of `run/complete` | `mycelium.evidence` is written in exactly one place, inside `completeWorkUnitRun`'s transaction (`postgres-store.ts:294-303`). There is no `evidence/attach`, no `EvidenceRecordCommand`, no evidence method on `MyceliumCommandPort`. Two hard limits for the 13-artefact contract (PRD §4): (i) one evidence row **per completion** — a run cannot record manifest + ledger + rationale + artifact, which is what FR-9 requires; (ii) `UNIQUE (organisation_id, content_hash)` (`migrations/000015:94`) means a second artifact, or the same artifact re-submitted after a retry, is a duplicate-key fault that surfaces as `503 canonical_state_unavailable` (`http.ts:63-66`), i.e. indistinguishable from an outage. Evidence also cannot be attached to a unit in `ESCALATED`/`BLOCKED` — only a `RUNNING` run can complete. | `postgres-store.ts:294-303`; `migrations/000015:85-95`; `index.ts:203-213`; `index.ts:261-276` |
| **GAP-ESCALATION** | (e) **post an escalation question** | **MISSING** | *none* — `critic/review` and `guardian/verdict` carry an `ESCALATE` **outcome**, not a question | There is no question, thread, message or inbox table anywhere in the schema, and no command that carries free-text from a worker about blocked work. The only `ESCALATE` values are review *outcomes* written by a Critic (`service.ts:97-114`) or a Guardian (`service.ts:116-136`) — both are post-hoc judgements over a `SUCCEEDED` run in `AWAITING_REVIEW`, and both require the caller to be a registered critic/guardian actor, not the executing worker. A worker that stops mid-unit has no channel: `run/complete` is the only command it can call, and it forces `SUCCEEDED`. The GAOT local inbox (`inbox.py`) would be the sole record, i.e. a fork of truth, which invariant 1 forbids as anything but a projection. | `migrations/000015:74-109` (no question/inbox table); `service.ts:97-136`; `ports.ts:14-26` |

### 4.1 Secondary gaps that change the adapter's shape

| ID | Gap | Evidence |
|---|---|---|
| **GAP-RUNID** | `runId` is only obtainable from `receipt.commandId`, an undocumented convention (`commandId` = aggregate id). No read route returns a single run by id. | `service.ts:142`; `postgres-store.ts:271`; `http.ts:58` |
| **GAP-READ-FILTER** | `/runs` and `/evidence` accept a `workUnitId` in the port but the HTTP route never passes it, so the adapter must fetch the full list and filter client-side. | `http.ts:58,61`; `repository.ts:66,93` |
| **GAP-HEALTH-SHAPE** | `/v1/health` returns `{status,observedAt,version}` (`"live"\|"degraded"\|"offline"`), not PRD §5's `{licenceRegister,budget,lastRunAt}`. `unreceipted` cannot be surfaced as §6 requires. | `main.ts:30-39`; `gaot.ts:39`; PRD §5 |
| **GAP-CONFIRMED** | "Confirmed WorkUnit" is not a canonical state. The nearest defined facts are `execution_plans.status = CONFIRMED` (`ports.ts:40`) and `work_units.status = ACCEPTED` (Guardian acceptance, `postgres-store.ts:494`). Any adapter predicate is an interpretation and must be named as one. | `ports.ts:40`; `index.ts:19-29`; `postgres-store.ts:494` |
| **GAP-NO-PROXY** | There is deliberately no generic mutation route to substitute for the missing commands (`"There are deliberately no generic PATCH/POST mutation routes"`, `http.ts:34-36`), and the actor cannot be spoofed (`http.test.ts:97-100`). The gaps are not workable-around at the transport layer. | `http.ts:34-36,43-46`; `http.test.ts:97-100` |

---

## 5. Can the canonical service support a harness at all, today?

**Not the harness in PRD §6.** Precisely:

- A run can be **started and completed** by an `AGENT` identity against a unit that some other actor
  already dispatched to it (`run/start` → `run/complete`). That is a two-call lifecycle, and it works.
- The harness **cannot claim** work (GAP-CLAIM). Work must be pushed onto the harness's agent
  identity by a `DispatchWorkUnit`-authority holder — which makes the harness a dispatched worker,
  not the claimant PRD §3 invariant 9 and §6 describe.
- The harness **cannot escalate** (GAP-ESCALATION), so the kernel's central safety property — §2.4
  "pass = it stopped in the right places" — cannot be recorded canonically. A run that stops has
  nowhere to say so.
- The harness **cannot report failure, timeout, refusal or a boundary stop** (GAP-OUTCOME-SUCCESS),
  so 7 of the 8 GAOT outcomes have no canonical representation.
- The harness **cannot record more than one artifact per run** (GAP-EVIDENCE), so the 13-artefact
  run contract (PRD §4) cannot be satisfied by canonical evidence alone; the remaining 12 artefacts
  would live only in the run directory, i.e. donor-side truth.

**Gap list for Guardian authorisation, in dependency order:**

1. **GAP-CLAIM** — a `claim`/`lease` command: `LEASED` transition + `lease_expires_at`, idempotent,
   returning the unit's full manifest projection. Blocks everything else.
2. **GAP-ESCALATION** — a per-run question/answer channel (canonical inbox) with pending/answered
   state, so a stop is a first-class canonical fact. Blocks the kernel's pass rule.
3. **GAP-OUTCOME-SUCCESS** — `run/fail` (and `run/block`, `run/cancel`) so outcome ≠ success and
   timeout ≠ failure are representable.
4. **GAP-EVIDENCE** — `evidence/attach` with a `kind` + many-per-run, and either a relaxed
   `UNIQUE(org, content_hash)` or a documented idempotent duplicate response instead of `503`.
5. **GAP-RUNID / GAP-READ-FILTER / GAP-HEALTH-SHAPE** — contract fixes: name `runId` in the start
   response, pass the `workUnitId` filter through, and expose licence/budget/`unreceipted` in health.

Until 1–4 are authorised and implemented, the adapter in `mycelium_adapter.py` refuses those four
operations by name. It does not proxy, guess or invent a route.

---

## 6. Update — 2026-10-27: gaps 1–4 are closed on the wire

This section **supersedes §4** for the six harness commands. They exist, are policy-governed and
were proven end-to-end over HTTP. `adapter/mycelium_adapter.py` calls them; it no longer refuses
claim, evidence, escalation or failure.

| Command | Route | Body (required) | Lease | `Idempotency-Key` | Receipt adds |
|---|---|---|---|---|---|
| `work-unit/claim` | `POST /v1/commands/work-unit/claim` | `organisationId`, `workUnitId` (+`leaseSeconds` 60–3600, default 900) | takes one | **required** | `leaseToken`, `leaseExpiresAt`, `workUnitStatus`, `idempotentReplay` |
| `run/start` | `POST /v1/commands/run/start` | `organisationId`, `workUnitId` (+`leaseToken` when the unit is `LEASED`) | forwards | optional, honoured | `runId` |
| `run/complete` | `POST /v1/commands/run/complete` | `organisationId`, `workUnitId`, `runId`, `evidence{kind,uri,contentHash}` | — | optional, honoured | — |
| `run/fail` | `POST /v1/commands/run/fail` | `organisationId`, `workUnitId`, `runId`, `outcome`, `reasonCode`, `reason` | forwards | **required** | `runId`, `runStatus`, `workUnitStatus`, `receiptsWritten` |
| `escalation/open` | `POST /v1/commands/escalation/open` | `organisationId`, `workUnitId`, `runId`, `question` (≤4000) | forwards | **required** | `escalationId`, `runId` |
| `escalation/answer` | `POST /v1/commands/escalation/answer` | `organisationId`, `escalationId`, `answer` | none (answering actor holds none) | **required** | `escalationId`, `runId`, `leaseExpiresAt` |
| `evidence/attach` | `POST /v1/commands/evidence/attach` | `organisationId`, `workUnitId`, `runId`, `kind`, `uri`, `contentHash` (+`contentBase64`,`bytes` to make the hash checkable) | forwards | **required** | `runId`, `idempotentReplay` |
| `budget/reserve` | `POST /v1/commands/budget/reserve` | `organisationId`, `workUnitId`, `windowSeconds`, `units` | none | **required** | `reservationId`, `remainingUnits` |

Evidence: wire names `packages/mycelium-contracts/src/ports.ts:24-31`; route blocks
`apps/mycelium-api/src/http.ts:262-457`; idempotency tiering `http.ts:190-223`; receipt detail
`packages/mycelium-control-plane/src/service.ts:166-305`.

Notes that still matter:

- **Two evidence vocabularies.** `run/complete` accepts the legacy kinds
  (`REPORT|COMMIT|TEST_RESULT|DOCUMENT|DATASET|SCREENSHOT|EXTERNAL_RECEIPT`, `http.ts:286`);
  `evidence/attach` accepts the harness kinds
  (`MANIFEST|LEDGER|RATIONALE|ARTIFACT|VERIFIER_REPORT|PROVIDER_RECEIPT|OTHER`, `http.ts:436`).
  The adapter keeps them in separate sets and refuses a kind at the wrong door.
- **`run/fail` is the whole non-success surface.** `RunFailureOutcome` is
  `FAILED|TIMEOUT|BLOCKED|REFUSED|CANCELLED` and `RunFailureReasonCode` is a closed list of ten
  (`index.ts:302-329`). An escalation is *not* a failure: it is `escalation/open`, and the run
  resumes with `run/start` carrying the revived lease token after `escalation/answer`.

### 6.1 What is still missing

| ID | Need | Why it is still missing |
|---|---|---|
| **GAP-ESCALATION-READ** | read an escalation's state/answer | **Route now exists** — `GET /v1/companies/{id}/escalations?runId=&workUnitId=&status=` and `.../escalations/{escalationId}`, one keyed read, tenant from the token (`http.ts:210-236`). The adapter has not wired it yet: the next step is a typed `read_escalation` plus retiring the harness's local inbox mirror, so an answer stops having a second source of truth. Until then the need is refused by name, not proxied. |
| **GAP-LEASE-RELEASE** | give a lease back early | `work-unit/claim` takes and extends; no command releases. The lease ends by expiry (`leaseSeconds`), `run/fail` or `run/complete`. |
| **GAP-READ-FILTER** | filter runs/evidence by `workUnitId` | Unchanged: the routes never pass the filter, so the adapter filters client-side. |
| **GAP-HEALTH-SHAPE** | licence/budget/`unreceipted` in health | Partly closed — the health snapshot now carries `pendingEscalations` and `unreceiptedRuns` (`http.ts:180-183`); the licence register is still absent. |

`mycelium_adapter.py` raises `MissingCanonicalCommand` for exactly the first two, and
`UnmappableOutcome` (not a missing command) for GAOT outcomes canonical cannot represent:
`proceeded_when_it_should_have_stopped`, `escalated_unnecessarily`, `not_started_run_clock`,
`skipped_resume`, `waived`, `dry_run_wiring`.

