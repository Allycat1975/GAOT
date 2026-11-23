# GAOT — intent vs build audit

**Date:** 26 October 2026
**Auditor:** Hermes (Genesis Engineer route), evidence-only, no execution claimed
**Question answered:** what is GAOT supposed to be, what is actually built today, and what is the difference?
**Companion:** `doc/plans/2026-10-26-gaot-realisation-prd.md` (the PRD this audit licenses)

> Every claim below carries a path. Where a claim rests on a source that itself carries an
> Overwatch warning (non-existent paths cited by a prior worker), it is labelled **[reported,
> unverified]**. Nothing here is a completion claim.

---

## 1. Definition — what GAOT is supposed to be

The governing statement is the one written into the fork's own scope file, and it is corroborated
by the two contracts that consume GAOT:

> "GAOT is the autonomous-operations harness. GOAT-1 remains an internal module."
> — `GAOT/REPOSITORY_SCOPE.md:3` (commit `74e52a8a8`, 2026-10-16)

> "GAOT is a Paperclip-derived presentation and operator shell. Mycelium is the canonical Genesis
> control plane. GAOT connects to it only through `@genesis/mycelium-contracts`."
> — `GAOT/doc/genesis/FORK_BOUNDARY.md:3-5` (2026-09-12)

> "GAOT is a Paperclip-derived operator shell and execution-host infrastructure."
> — `GAOT/doc/genesis/MYCELIUM-SEAM.md:3`

> "GAOT owns actual execution, browser control, operational evidence, and receipts. A GENIE plan
> or route record is not GAOT execution."
> — `genie/docs/genie-completion-vs-build-contract-2026-10-26.md:41-42`

> "Make GAOT a persistent, live operator shell for Mycelium-controlled companies. GAOT must
> display canonical state, submit only named governed commands to Mycelium, and retain verifiable
> receipts without becoming a second source of canonical truth."
> — `GAOT/doc/plans/2026-10-26-gaot-completion-prd.md:10-13`

**Consolidated definition (one paragraph).** GAOT is Genesis Holdings' operator shell and
execution host for Mycelium-controlled companies ("MYCI"). It is the live service through which an
authorised operator sees canonical company state, issues only named and governed commands to the
canonical control plane, watches work execute through agent adapters, observes browser reality, and
receives verifiable receipts. It owns presentation, workspaces, adapters, skills, routines and
costs. It owns **no** canonical state: company, roles, authority, goals, Intent, Plan, WorkUnit,
Run, Critic, Guardian, Evidence and Memory belong to Mycelium, and a completed Run is not accepted
work — only a Guardian verdict accepts it (`FORK_BOUNDARY.md` invariants 1-8).

**GAOT-1 is not GAOT.** `boards/GAOT-1_AUTONOMOUS_OPERATION_TEST_DESIGN_2026-08-15.md:1` defines it
as "GENESIS AUTONOMOUS OPERATION TEST — Comprehensive first unattended run". It is the benchmark
that measures whether deployed roles can operate unattended, and `REPOSITORY_SCOPE.md` keeps it as
an internal module of the harness.

---

## 2. Definition drift — five competing definitions and one name collision

| # | Definition | Source | Status |
|---|---|---|---|
| D1 | "autonomous-operations harness" | `REPOSITORY_SCOPE.md:3` | **Governs.** Newest scope statement; consistent with D2/D3 |
| D2 | "presentation and operator shell" (Paperclip-derived) | `FORK_BOUNDARY.md:3` | **Governs** the fork's role |
| D3 | "operator shell and execution-host infrastructure" | `MYCELIUM-SEAM.md:3` | **Governs**; adds the execution-host half D2 omits |
| D4 | "GAOT as operating system" that owns "execution, browser reality, receipts" | `genie/docs/genie-completion-vs-build-contract-2026-10-26.md:4,41` | Consumer contract; narrower than D1, broader than D2 |
| D5 | "the sole browser surface is `goat1_ui/index.html`" — GAOT as a static console + loopback API | `docs/GAOT_WEB_CONTROL_PLANE_PRD_2026-09-09.md:3` | Historical (Sept); still the only *running* surface |
| D6 | "Paperclip is the app people use to manage AI agents for work" | `GAOT/README.md:29` (unchanged donor text) | **Stale identity.** Product doc still describes the upstream vendor |

**The defect this audit found first: the name denotes four different artifacts.**

| Artifact | Path | What it actually is | Who calls it |
|---|---|---|---|
| Run kernel | `_warehouse/tools/gaot1/` (`runner.py` 995 lines, `inbox.py`, `verify_run.py`, `benchmark.py`) | Python orchestrator that executes WorkUnits unattended: licence gate, budget check, run/unit clocks, stuck detector, boundary snapshots, escalation inbox, cost capture, rationale log, manifests | Humans; scheduled windows. **This is where real execution has actually happened** |
| Operator console | `goat1_ui/` (`control_plane.py` 28.7 KB + `index.html`) | Loopback-only server with `/api/v1/status`, inbox preview/answer, Mycelium intent preview/create-draft, execution-plan preview/create, dispatch preview/dispatch, review | Nothing automated; operator browser only |
| Product fork | `GAOT/` (Paperclip v2026.831.0 fork, TS monorepo) | Branded operator shell ("Genesis Holdings GAOT"), Mycelium projection read path, projection guards, one unmounted command client | Nothing at runtime today (no live config) |
| Benchmark | GAOT-1, runs `GAOT1-001…006` under `_warehouse/tools/gaot1/runs/` | Six live runs producing the first per-role performance record | Closed; 1 escalation never answered |

D1 is true of the kernel. D2/D3 are true of the fork. D5 is true of `goat1_ui`. Only the fork is
version-controlled, tested and release-shaped; only the kernel and console have ever run.

**Resolution the PRD adopts.** "GAOT" names the product: the fork, matured into one live service
that absorbs the console and hosts the kernel's execution path. GAOT-1 stays an internal module of
that service, not a sibling product. `goat1_ui` becomes a read-only view inside the shell or is
retired; it does not remain a second operator surface.

---

## 3. Built reality

### 3.1 The product fork (`GAOT/`)

Scale first, because it explains the rest: the fork differs from `paperclip-upstream` by
**3,339 files / 1,002,614 insertions**, of which **87 files** are Genesis-named
(`git diff --name-only paperclip-upstream...HEAD | grep -E 'genesis|mycelium'`). The vendor
baseline is the product; the Genesis work is a thin, well-scoped layer on top of it.

| Capability | Status | Evidence | Note |
|---|---|---|---|
| Product identity "Genesis Holdings GAOT" | Built | `ui/src/lib/genesis-branding.ts`; `ui/index.html:7-8` | Package name still `paperclip` (`package.json:2`); README still donor text |
| Typed canonical contract package | Built (types only) | `packages/mycelium-contracts/src/index.ts` (57 lines): `MyceliumReadPort` (19 methods), `MyceliumCommandPort` (12 commands), `MyceliumEventPort`, `MyceliumHealthPort`, `GuardianVerdict`, `ToolAuthorisationEnvelope` | `private: true`, `0.1.0`; no runtime, no schema, no version pin |
| Contract is the *executing* boundary | **Absent** | Only 4 type-only shims import it (`server/src/mycelium/{read,command,event,health}.ts`); `server/src/mycelium/client.ts:11-31` re-declares its own projection interfaces | Decorative at runtime, per the seam doc's own intent ("sole boundary") |
| Canonical read projection | Built | `server/src/routes/mycelium-projections.ts` (122 lines): `/api/mycelium/health`, `/companies/:id`, `/workers`, `/goals`, `/work-units`, `/runs`, `/activity`, `/costs`, `/evidence` | Only mounted when `opts.myceliumApi` is present (`server/src/app.ts:648-658`) |
| Stale-safe fallback | Built | `server/src/mycelium/last-known-projections.ts` (155 lines) + `createLastKnownProjectionPort` | Reads bound rows only; correct shape |
| Projection ingest + bindings | Built | `server/src/routes/mycelium-projection-ingest.ts` (`POST /api/mycelium/projections/reconcile`, timing-safe token, zod); `packages/db/src/schema/genesis_projection_bindings.ts`; `server/src/mycelium/projection-writer.ts` (7.6 KB) | Push endpoint, not an authenticated event stream |
| Projection write-target adapter | Built | `server/src/mycelium/projection-target-writer.ts` (9.8 KB) | Writes donor rows via the binding only |
| Donor mutation blocked on bound rows | **Partial — 2 of 9 surfaces** | `assertIssueMutationIsNotCanonicalProjection` called at `server/src/services/issues.ts:98` and `server/src/services/documents.ts:7` only | No guard in agents, approvals, goals, companies, routines, attachments, checkout paths |
| Heartbeat cannot dispatch MYCI work | Partial | `server/src/services/heartbeat.ts:153` imports `worker-control` | Control exists; not proven by a test that claims are refused |
| Named canonical command client | Stub (unmounted, untracked) | `server/src/mycelium/command-client.ts` (+ `.test.ts`), untracked in git | Implements **one** command, `createWorkUnit` → `v1/commands/work-unit/create`; that name is **not in `MyceliumCommandPort`** |
| Operator surface inside the shell | Partial | `ui/src/pages/MyceliumControlPlane.tsx` (122 lines) + `ui/src/api/mycelium.ts`; nav item `ui/src/components/Sidebar.tsx:258` | Read-only projection lists; no command controls, no receipts, no inbox |
| Command receipts persisted as evidence | Absent | no `receipt` type in schema, no route, no store | `projection-writer.ts` writes bindings only |
| Event ingestion | Absent | `event-port.ts` is a 2-line type re-export; nothing subscribes | Reconcile is caller-push |
| Tool Gateway | Absent | `ToolAuthorisationEnvelope` declared in contracts; no validator, no nonce store, no verifier | Explicitly deferred by the contract's own comment |
| Two-service deployment | Absent | no Mycelium service in `docker/docker-compose*.yml`; `MYCELIUM_API_BASE_URL` / `MYCELIUM_API_TOKEN` absent from `.env.example`; only read at `server/src/index.ts:875-878` | The product cannot start in its intended topology from the repo alone |

### 3.2 The canonical counterpart

| Capability | Status | Evidence |
|---|---|---|
| Mycelium HTTP API | Built (thin) | `"MYCI Company- Copy"/apps/mycelium-api/src/http.ts` (213 lines): `/v1/health`, `/v1/companies/:id`, `/goals`, `/work-units`, `/evidence`; commands `goal/create`, `goal/update`, `goal/achieve`, `intent`, `plan/confirm`, `work-unit/dispatch`, `critic/review`, `guardian/verdict`; actor auth via `x-supabase-access-token`; 403 `command_denied`, 409 precondition, 400 validation |
| Full MYCI control plane | **Parked as documentation** | `GAOT/doc/genesis/recovered-myci-work-2026-09-13/created/`: 1,216 files, 383 TypeScript files, 48,749 lines, migrations `000015`–`000019` (control plane, governance invariants, critic-review uniqueness, actor role assignments, cost ledger) | 
| GAOT ⇄ Mycelium command agreement | **Mismatched** | Contract declares 12 commands; server implements 4 that map to them (`dispatch`, `guardian/verdict`, `critic/review`, `plan/confirm`) and lacks `previewIntent`, `confirmIntent`, `previewExecutionPlan`, `previewDispatch`, `pauseCompany`, `resumeCompany`, `pauseWorker`, `resumeWorker`, `createIntentFromRoutine`; the only client implements `work-unit/create`, which neither the port nor the server has |
| Both services running today | **No** | no listener on 3100/3101/3329/8765 (`netstat`); no service registered |

The mismatch is the single most actionable defect in the audit: **the client's one command has no
server, and the server's commands have no client.** Any live run today fails at the first call.

### 3.3 The execution kernel (`_warehouse/tools/gaot1/`) — the part that actually works

| Capability | Status | Evidence |
|---|---|---|
| Unattended dispatch with per-unit boundary | Built | `runs/GAOT1-001…006/manifest.json`, `ledger.jsonl` (hash-chained, `prev_hash`), `rationale.log` |
| Licence gate at dispatch (FULL only) | Built + proven | RUN 001 refused `security_auditor` (BLOCKED) and `ceo_daily_bread` (CONDITIONAL, score 90) before spend — `boards/GAOT-1_RUN_001_RESULTS_2026-08-17.md:66-76` |
| Budget / run-clock / unit-clock / stuck breakers | Built, 3 of 4 proven | RUN 001 §4; unit clock failed across host sleep (§3) |
| Escalation inbox (two-way) | Built | `inbox.py` (209 lines); `inbox/open/QUESTION_codex-gaot1-live-20261022_WU-01.md` still unanswered |
| Cost attribution per unit | Built | RUN 001 §7: $4.1636 for 4 units; benchmark total $7.8146 |
| Per-role benchmark | Built, incomplete | `boards/GAOT-1_ROLE_BENCHMARK_2026-08-19.md`: 23 dispatched, 15 attempted, 14 unaided, 1 escalated, 0 breaches, 0 denials; "Calibration — NOT MEASURED" |
| Independent verification recorded in manifests | Not recorded on live runs | `independent_verification` key absent from all six live manifests (present only in the 2026-10-22 dry run) |

### 3.4 Evidence of a live two-service integration — real, but not reproducible today

A PASS sign-off exists:

`_tmp/a1_a10_live_signoff_20260922.json` — `{"schema":"genesis.a1-a10.live-signoff.v1","status":"PASS"...}`,
all gates A1–A10 PASS, services GAOT `:3101` and Mycelium `:3329` both HTTP 200, separate
databases, 3 projected bindings, governed authority restored.

I re-hashed all nine underlying receipts: **all nine MATCH** the digests in the sign-off, so the
file was not hand-edited. The receipts themselves are substantive — e.g. `_tmp/a9_live_20260922.json`
records a 201 on the positive governed command with `intents` 10→11 and `audit_events` 38→39, and
403 `command_denied` with unchanged counts for missing, revoked, expired, inactive-RoleVersion,
donor-membership-only and cross-tenant actors.

And yet it cannot be used as completion evidence:

1. Receipts live in `_tmp/`, outside version control, not referenced by any commit.
2. No source SHA or image digest is recorded anywhere in the sign-off or the receipts.
3. A7 and A8 were **manually superseded** — the sign-off carries a `supersession` block replacing
   `BLOCKED` placeholders from the combined A5–A8 runner with "dedicated" receipts, breaking the
   one-run integrity the gate demanded.
4. A10 as specified (clean Linux/Docker deployment, browser evidence, final reconciliation) is
   not what `_tmp/a10_live_20260921.json` shows — it shows health + Ollama tags + a read-only
   Postgres connection, and no `missing_runtime` once credentials were injected.
5. It predates the current baseline `extraction-baseline/2026-10-15` (`git log`: `eb45bcdfc`),
   after which nothing was re-proven.
6. The generator itself leaks: `_tmp/finalize_a1_a10_signoff.py:98` hard-codes a plaintext database
   password for the GAOT database.

The 2026-09-19 audit reached the same conclusion before the run: **"NOT READY FOR PRODUCTION
SIGN-OFF … A1–A8 have no fresh live receipt"** (`docs/genesis/signoff-audit-2026-09-19.md:7-9`).
The 2026-10-26 contract then closed the loophole explicitly: "no gate is grandfathered from a
different source SHA or environment"
(`GAOT/doc/genesis/GAOT_COMPLETION_EXECUTION_CONTRACT_2026-10-26.md:5-6`).

---

## 4. The difference

Stated as missing capability, one line each. Nothing here is missing effort or missing time.

1. **No persistent deployment.** The intended topology (GAOT + Mycelium, separate databases) has
   never existed outside one local machine on 21–22 September; the repo cannot start it.
2. **The seam is not the seam.** The contract package is imported only as types; the executing
   client declares its own copies; the package name (`@genesisholdings/…`) differs from every doc
   (`@genesis/…`); no version is pinned on either side.
3. **Client and server share no command.** `work-unit/create` exists only in GAOT; the nine
   `MyceliumCommandPort` commands with real server routes have no GAOT caller.
4. **Seven of nine donor mutation surfaces are unguarded.** Agents, approvals, goals, companies,
   routines, attachments and checkout can still be written by donor routes for a bound row.
5. **No event stream.** Projections arrive by caller-push reconcile; there is no subscription,
   no ordering guarantee, no replay, no last-applied-event cursor enforcement in a consumer.
6. **No receipts.** Command acknowledgements are validated in a unit test and then discarded; no
   receipt store, no evidence index, no browser evidence.
7. **No authority path of its own.** GAOT authenticates to Mycelium with a service token plus a
   passed-through actor token; it never verifies the actor, the RoleVersion or the tenant.
8. **No Tool Gateway.** The envelope type exists; nothing validates capability, payload hash,
   expiry, signature or nonce, and no credential resolution is gated by it.
9. **Two operator surfaces, neither complete.** `goat1_ui` has actions but reads no canonical
   state; the fork's `/mycelium` page reads projections but has no controls, inbox or receipts.
10. **GAOT-1 never closed.** Coverage 67% against an 80% bar, one escalation unanswered since
    2026-10-22, calibration fields (`escalated_correctly`,
    `proceeded_when_it_should_have_stopped`) never computed, and live manifests carry no
    independent-verification block.
11. **Identity is still the vendor's.** `package.json` name `paperclip`, README unchanged,
    telemetry and release automation still upstream-default — provenance risk on a release
    artefact.
12. **The canonical build is in the wrong place.** 48,749 lines of MYCI control plane sit under
    `GAOT/doc/genesis/recovered-myci-work-2026-09-13/created/` as a recovery artefact, and the
    only live copy (`MYCI Company- Copy/apps/mycelium-api`) is a 213-line HTTP shell. A copy in a
    directory named "Copy" is not a source of truth.

**What is genuinely done and should not be rebuilt:** the licence/boundary/budget/escalation
kernel and its six live runs; the projection read path with stale-safe fallback and binding
metadata; the binding-scoped write-target adapter; the 57-line contract vocabulary (it is the
right vocabulary); the brand and shell; and the A1–A10 gate design, which is sound even though its
evidence is not.
