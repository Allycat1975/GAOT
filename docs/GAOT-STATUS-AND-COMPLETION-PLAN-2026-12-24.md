# GAOT — independent status audit and completion plan

**Date:** 24 December 2026 (UTC)  
**Audited host:** `server1.forest.digital` (`104.207.84.191`), user `hermes`, tree `/home/hermes/gaot` and `/home/hermes/gaot-verify`.  
**Method:** read the contracts, read the last GAOT sessions, then re-measured the live services, repository, database, tests and latest run. I did not edit product code.

---

## 1. Bottom line

**GAOT is not complete. It is not production-ready. It is not beta-ready. It is not truthfully “deployed and verified”.**

What is real today:

- The screens at `:3100` run in `authenticated` mode at commit `a3da9f482`.
- The authority demotion is mounted and its 45 route tests pass.
- The GENIE handoff and observation code exists and its 36 tests pass.
- The harness contract suite passes 66/66 at version 1.4.0.
- The adapter tests pass 55/55 and benchmark tests 23/23.
- Legal attribution files are tracked and the rescue branch is on GitHub.
- Port 3100 is blocked from the public internet by the firewall.

What is not true or not working:

- **The live “Mycelium” process is stale.** It started on 23 November, before the 7 December commands existed. Live calls to `verdict/create` and `company/create` return **404**. The acceptance page at `:3214` therefore has no working accept/refuse/create buttons.
- **The Mycelium canonical product is not deployed.** The only service on `:3200` is a 657-line stand-in (`tools/mycelium-canonical/server.ts`). The VPS copy of the real source is empty (only `package.json` + `tsconfig.json`), **but the real, clean source does exist on the laptop** at `C:\Users\Laurien\Downloads\MYCI Company` (commit `fc86b57`, 27 Oct 2026, 28 migrations, harness commands, verifier attestations, escalation reads). It has never been copied to the VPS or connected to GAOT.
- **All three GAOT processes share one database, `lex_corpus`.** There is no separate Mycelium database and no `mycelium`, `org` or `roles` schema. This fails the completion contract before any A1–A10 gate can pass.
- **Live credentials are committed to git.** `.env.bak.20261123-182626` is tracked in `HEAD` and contains values identical to the live `DATABASE_URL`, `BETTER_AUTH_SECRET`, `PAPERCLIP_TOOL_ACTION_SIGNING_SECRET` and `MYCELIUM_API_TOKEN`. They must be treated as compromised.
- **The newest real run fails the verifier.** `VERIFYTEST-20261210-133152` fails A2 (`ledger_keys_invalid`: extra `key_id`, `scheme`) and A4 (`vars_unresolved`: `governance_0`). The run is not complete.
- **The harness gate is red.** My fresh run: exit 2 in 388 seconds — 436 tests, **57 failures/timeouts**, 1 missing kernel suite. `test_api.py` times out at 180 s.
- **The required operator screens are missing or broken.** Latest sweep on the same commit: 6 screens show “Not Found” (including `/runs`), and 37 of 121 click attempts fail across 7 routes.
- **The “35/35 live” claim is not GAOT evidence.** The suite boots an isolated copy of GENIE (`~/rr2/genie`, SQLite) on localhost, not GAOT. Port 8021 is now a GIPF proxy and returns 404 at `/health`.
- **There is no oracle panel, no ruling checker, no stop helper, no anchored verifier, and no fresh A1–A10 evidence.** The only A1–A10 file is a partial November JSON with six of ten rows and no verdicts.
- **`GAOT-PRODUCTION-READINESS.md` and `GAOT-DEPLOYMENT-GAP-REGISTER.csv` are false or stale** and should be withdrawn or corrected.

**Answer to “can it be deployed for beta today?” — No.** The shortest truthful description is: a presentation console with a demoted authority boundary and some tested integration code, attached to a loopback stand-in and a partially working harness. The governed product is not finished.

---

## 2. What the project is actually meant to achieve

### 2.1 The trust path

The contracts describe one governed chain:

```text
Guardian / Operator
        |
        v
GAOT operator screens (read views + named commands only)
        |
        v
GAOT harness service (API, auth, idempotency, audit, run index)
        |                                   |
        | invokes                           | reads projections
        v                                   v
GAOT kernel / work runner              Mycelium (master record)
licence -> budget -> boundary ->       intent -> plan -> WorkUnit ->
dispatch -> evidence -> ledger ->      run -> critic -> Guardian verdict
escalate -> capture                    sole writer of canonical state
        |
        v
Run evidence bundle (manifest, ledger, artefacts, verification, oracle panel, anchor/receipts)
        |
        v
Guardian acceptance verdict
```

### 2.2 The binding rules

From the harness PRD, fork boundary and completion contract:

1. Mycelium owns canonical state and is the only writer of it.
2. Only a named Mycelium command may change canonical state.
3. A finished run is not accepted work; only a Guardian verdict accepts it.
4. Workers receive explicit WorkUnits and cannot choose their own work.
5. The heartbeat/scheduler cannot dispatch Mycelium work.
6. Approval cannot substitute for Guardian acceptance.
7. Credentials stay behind the Tool Gateway.
8. A stale projection may be read but not used to approve or execute.
9. The harness may not invent work.
10. A run is not complete until all 13 artefacts pass the independent verifier.
11. The ledger is append-only and is never rewritten.

### 2.3 The contracts and what each governs

| Document | Date | What it binds |
|---|---|---|
| `GENESIS_GAOT_CONSOLIDATED_PRODUCTION_BUILD_PRD_v1.0.md` | 28 Oct 2026 | Primary build/release contract for the governed factory and operator platform: FR-K/F/R/A/S/U, INT, NFR, AT-001–AT-028, gates G-00–G-08, decisions D-001–D-012, release profiles L and T |
| `2026-10-26-final-gaot-genie-completion-prd.md` | 26 Oct 2026 | GAOT must reach A1–A10 first, then GENIE B1–B9, then TRUSTI; no historical receipts, mocks or other-environment evidence |
| `2026-10-26-gaot-harness-prd.md` | 26 Oct 2026 | The kernel is the product; the fork is demoted to a presentation console; workstreams W1–W8, gates G1–G12, 13-artefact run contract |
| `GAOT_COMPLETION_EXECUTION_CONTRACT_2026-10-26.md` | 26 Oct 2026 | A1–A10 seam acceptance, command receipt shape, authority and evidence rules, Guardian sign-off rule |
| `GAOT_WHAT_IT_IS_RECORD_2026-10-26.md` | 26 Oct 2026 | What “GAOT” historically denoted; why the kernel and the fork are different systems |
| `FORK_BOUNDARY.md`, `STATE_OWNERSHIP.md`, `MYCELIUM-SEAM.md`, `CANONICAL-OWNERSHIP.md` | Sep–Oct 2026 | Eight invariants, ownership of state, projection direction, command seam |
| `GAOT_A1-A10_EXECUTION_CONTRACT_2026-11-23.md` + P01–P35 execution contracts | 23 Nov 2026 | Gate-to-code maps and execution contracts. A mapping, not a result; no gate was executed by those documents |
| `genie-gaot-interface.md` | 27 Oct 2026 | The three calls GENIE makes (health, WorkUnit handoff, observation) and the exact receipt fields it accepts |
| `GAOT-REQUIREMENTS-BASELINE.md` / `GAOT-REQUIREMENTS-TRACEABILITY.csv` | 7 Dec 2026 | 244-row register. At that date: 34 PASS (all GENIE-seam P02–P35), 9 FAIL, 7 IMPLEMENTED_UNVERIFIED, 20 NOT_STARTED, 174 BLOCKED; 185 of 244 unassessed |
| `GAOT-IMPLEMENTATION-BASELINE.md` | 7 Dec 2026 | Deep implementation audit of the console at commit `7e00fcbc9`; defect register and single-writer review |

### 2.4 What “complete” means

GAOT is complete only when **all** of these are true:

- A fixed, clean, pin-able GAOT build and a separate live Mycelium deployment run with **separate persistent databases**, authenticated binding, tenant/company isolation, actor and RoleVersion authority.
- Fresh **A1–A10** evidence from that exact deployment all passes, with a final evidence index mapping every criterion to fresh artefacts, source SHAs/image digests, deployment/database labels, actor class, command/correlation IDs, before/after counts and PASS/FAIL/BLOCKED verdicts.
- The Guardian explicitly accepts that A1–A10 index.
- The harness PRD definition of done: `make verify` green from a clean checkout; one real run through the HTTP service surface; all 13 artefacts verified by the independent verifier; the screens cannot dispatch or approve; the per-role benchmark populated from that run.
- Consolidated PRD gates **G-00 through G-08** pass (see §5), including oracle panel, ruling checker, service/actor authority, operator console, cost truthfulness, integrated rehearsal, independent adversarial review and Guardian release decision.
- A release profile is chosen: **Profile L** (controlled, local anchor, no external tamper claim) or **Profile T** (external ICP anchor and certified responses).

### 2.5 What the contracts do not define

The October contracts define a governed execution kernel plus an operator platform. They do **not** define a full autonomous company: roles, teams, project formation, allocation of work across roles, capability creation, or continuous company operation. Those words are in the owner’s brief, not in the contracts. If that is the intended product, a separate written contract is required before building it. It cannot be smuggled in as “GAOT completion”.

### 2.6 The 35 scenarios are not GAOT acceptance

`scenarios_35.json` is protected and real, but its runner boots `~/rr2/genie` with a SQLite copy and tests GENIE’s own outcomes, approvals, engagements and graph. It does not test the GAOT kernel, ledger, verifier, oracle panel, anchor, receipts, console or A1–A10. The requirements baseline already records this as conflict C2. A green 35/35 run is **GENIE-seam evidence only**. It cannot close a GAOT gate or support a “GAOT ready” statement.

---

## 3. The last GAOT sessions — claim versus measured fact

The last GAOT-specific Hermes sessions found were:

1. **“Verify GAOT works via Playwright end-to-end tests”** — 7 Dec, archived. It measured the system, wrote the gap analysis and recorded that the operator platform was not built. Its conclusion (not complete; Phase 0 not built; no A1–A10 PASS) is consistent with what I measured.
2. **“Execute GAOT deployment instructions”** — 7–8 Dec. It produced baselines, the R1/R2 changes, the rescue commits and the push. Its final message claimed: “GAOT is deployed, secured, and verified”; “35/35 acceptance scenarios pass against the live instance”; “only open item is the live GENIE instance on :8021 for P01”.
3. **“Execute Genie UI build from PRD and contracts”** — 6–7 Dec. GENIE UI work; not GAOT execution or GAOT completion.
4. **“Check VPS connection status”** — 10 Dec. This later session reversed the readiness claim: “GAOT is not 100% complete, is not deployable, and has no beta testers”; it identified `GAOT-PRODUCTION-READINESS.md` as false and noted the test suite hangs.

| Claim from the 7–8 Dec deployment session | What is actually true on 24 Dec |
|---|---|
| “GAOT is deployed” | The screens run at `a3da9f482`, but the live Mycelium stand-in process is from 23 Nov and does not contain the two new commands; the acceptance page is broken. The harness and kernel are in a separate un-unified tree. No real Mycelium is deployed. |
| “Secured” | Live credentials are committed in `HEAD` and on the remote branch (`.env.bak.20261123-182626`). Port 3100 is firewall-blocked but still binds `0.0.0.0`. The screens default mode is authenticated; that part is true. |
| “G-00 closed” | Commit and branch exist and legal files are tracked, but there is no clean single release tree, no tag/artifact, the harness/kernel are separate gitlinks with no remote, and the owner/Guardian release decisions are not recorded. G-00 still fails. |
| “G-01 closed / all 11 kinds supported” | The contract suite passes 66/66 and declares 11 kinds, but the real verifier still rejects keyed ledgers for `key_id`/`scheme`, the kernel pin suite fails 2 tests (`verify_run.py` hash drift), `boundary_control.py` is not pinned, and `stop_unit` does not exist. G-01 still fails. |
| “FR-S-016 binding fixed” | The change enforces matching `issueId` on work-product update/delete. It does **not** add the canonical projection binding guard. A bound WorkUnit’s work products are still writable from the console. |
| “35/35 live instance” | It is an isolated GENIE instance on localhost/SQLite, not GAOT and not an independent live deployment. The result file itself says “Isolated build”. Port 8021 is currently `gipf-proxy.py` and `/health` returns 404. |
| “Verified” | Fresh harness gate: red, 436 tests / 57 failure units. Fresh real run: verifier FAIL. Fresh screen sweep: 6 Not Found screens, 37 failed clicks. |

Also still present on the host and wrong: `/home/hermes/GAOT-PRODUCTION-READINESS.md` (“Status: READY”; “35/35 PASS (Live instance on :8021)”) and `/home/hermes/GAOT-DEPLOYMENT-GAP-REGISTER.csv` (marks G-00, G-01 and FR-S-016 as PASS). They should be corrected or removed.

---

## 4. Measured state on 24 December 2026

### 4.1 Repository and running processes

| Item | Measured value |
|---|---|
| GAOT repo | `/home/hermes/gaot`, remote `git@github.com:Allycat1975/GAOT.git` |
| Branch / HEAD | `fix/security-p0` / `a3da9f48234ee11208dcdc1ce8715ead3f5760fa` |
| Remote branch | `refs/heads/rescue/production-baseline` = `a3da9f482…` (same commit) |
| Tags | none |
| Working tree | only `reports/gaot-sweep/LATEST` modified and 16 nightly report directories untracked; runtime source clean |
| Screens process | PID 1336200, started 7 Dec 19:18:30, running `server/src/index.ts` via `tsx` (source checkout, not a built artifact) |
| Screens listener | `0.0.0.0:3100`; UFW allows only 22, 3000, 8021, so external `:3100` timed out; mode `authenticated` |
| Mycelium stand-in process | PID 2811214, started **23 Nov 16:47:54**, running `tools/mycelium-canonical/server.ts` via `tsx` |
| Acceptance page | PID 1086784, started 7 Dec 12:05, manual process at `127.0.0.1:3214`; no systemd unit; not enabled; not in docs/README |
| Other listeners | `:8021` = `/home/hermes/gipf-proxy.py`; `:3000` = FOREST; `:3210` = GENIE meta surface (occupies the harness dev port) |
| Real Mycelium source (laptop) | `C:\Users\Laurien\Downloads\MYCI Company`, clean `main` at `fc86b57` (27 Oct 2026); real `apps/mycelium-api/src`, 28 migrations, harness commands, verifier attestations. Not copied to the VPS; an older 16 Oct copy exists at `genesis_holdings\_worktrees\mycelium` (`d439bc5`, 6 migrations). |
| Container runtime | no `docker`, `podman` or `nerdctl` |
| Database | PostgreSQL 16 on `127.0.0.1:5432`; databases: `genie`, `lex_corpus`, `postgres` |
| GAOT / stand-in / acceptance DB | all three processes point at **`lex_corpus`** (user `paperclip`) |
| Schemas in `lex_corpus` | `public`, `drizzle`, `plugin_llm_wiki_8f50da974f`, `ag_catalog`; **no `mycelium`, `org` or `roles` schema** |
| Public table counts | companies 3; approvals 3; projection bindings 5; command receipts 122; observations 0; capability registry versions 1 |
| Harness git | `/home/hermes/gaot-verify` parent `d6aa1ac` (tracks `gaot-harness` as gitlink `3e27af2`); nested `gaot-harness` HEAD `3e27af2`; nested kernel dir `_warehouse/tools/gaot1` modified (`M`); no git remote configured in either repo |
| Off-box backup | `theForest` remote has `rescue/gaot-production-baseline` at `f7e904abe` (one commit behind) and `rescue/gaot-verify-baseline` at `d6aa1ac`; the latter records `gaot-harness` only as a gitlink to `3e27af2`. A push of that parent commit does not contain the nested repository’s objects, and `3e27af2` is not present in the local `theForest` clone; the harness bytes are therefore not proven off-box. |

### 4.2 Credential exposure — immediate blocker

`.env.bak.20261123-182626` is tracked in `HEAD` and was introduced by rescue commit `80bc8a710`; it is in the pushed `rescue/production-baseline` branch. Values identical to the live `.env`:

- `DATABASE_URL` (including database credentials)
- `BETTER_AUTH_SECRET`
- `PAPERCLIP_TOOL_ACTION_SIGNING_SECRET`
- `MYCELIUM_API_TOKEN`

Also present in that file: `HOST`, `PORT`, `SERVE_UI`, `NODE_ENV`, `MYCELIUM_API_BASE_URL` (configuration, not secrets). The live `.env` has mode 600 and is ignored; the backup is not covered by `.gitignore` (only `.env` is ignored). Treat all four credentials as compromised now.

### 4.3 Live behaviour

| Check | Result |
|---|---|
| `GET :3100/api/health` | `200`, `deploymentMode: authenticated`, `commit: a3da9f482…`, `databaseBackup.status: ok` |
| `GET :3200/v1/health` | `200`, `{"status":"live","version":"1.0.0"}` |
| `POST :3200/v1/commands/verdict/create` (no token, empty body) | **404 `canonical_command_route_missing`** |
| `POST :3200/v1/commands/company/create` (no token, empty body) | **404 `canonical_command_route_missing`** |
| `POST :3200/v1/commands/work-unit/create` | route exists (401 `actor_unauthorized` on empty body without actor token) |
| `GET :3200/v1/companies/<id>/workers`, `/goals`, `/work-units`, `/runs`, `/activity`, `/costs`, `/evidence` | **404 `canonical_command_route_missing`** for all seven on the deployed process |
| `GET :3214/` | 401 without session, as designed; the form posts to the two routes that return 404 live |
| `GET :8021/health` | 404 (process is `gipf-proxy.py`, not GENIE or GAOT) |

### 4.4 Latest UI sweep at the same commit (`reports/gaot-sweep/nightly-2026-12-24/report.json`)

- 86 routes, 134 buttons found, 121 clicked.
- **6 screens show “Not Found” even though HTTP is 200:** `/runs`, `/activity/runs`, `/activity/costs`, `/activity/budgets`, `/activity/timeline`, `/budgets` (the sweep uses prefixed company URLs, e.g. `/E2E/...`).
  - Cause in code: the prefixed board routes are registered as `UnprefixedBoardRedirect`, which prepends the company prefix to an already-prefixed path.
  - Even the unprefixed donor audit pages are donor “Audit” pages, not the PRD’s GAOT harness Runs/verification/acceptance surface.
- **37 failed click attempts across 7 routes:** 6 repeated shell controls on `/`, `/dashboard`, `/agents/new`, `/workspaces`, `/cases`, `/status`, plus `/mycelium` where clicking the company produces a 404 for `/api/mycelium/companies/<id>/workers`.
- **5 API calls fail** (`/apps/byo`, `/apps/vercel-connect`, `/design-guide` attachment 404 and two connection-intent 500s).
- These are dead or broken affordances under PRD FR-U-003 and FR-U-082.

### 4.5 Latest real run — verifier fail

Run: `/home/hermes/gaot-verify/_warehouse/tools/gaot1/runs/VERIFYTEST-20261210-133152` (2 units, not a dry run, keyed ledger `hmac-sha256`).

Running `contract/verify_run_v2.py` against it directly:

```text
A1  manifest            PASS
A2  ledger              FAIL  ledger_keys_invalid: line 1: extra=['key_id', 'scheme']
A3  rationale           PASS
A4  selected_variables  FAIL  vars_unresolved: WU-CLOSURE-EVIDENCE: governance_0 has no evidence artefact; both units
A5–A11                  PASS
A12 independent_verifier SKIP (blocked by A2)
G9  pass_rule           PASS
COMPLETENESS: FAIL — 10/13 PASS, 2 blocking failures
```

The run’s `rationale.log` prints “independent verifier: PASS” during the run, while the independent verifier fails afterwards. The verifier contract must not be papered over. The runner also reports `$0.000000` cost for both units because model `hermes_rlm` has no pricing entry, and the prompt still ends with “Finish with a short report…” while its opening says “Return only the following markdown receipt and nothing else” — the B1 prompt/contract contradiction remains.

### 4.6 Fresh harness gate — red

Command run from `/home/hermes/gaot-verify/gaot-harness` on 24 Dec:

```text
.venv/bin/python make.py verify
exit 2 in 388.27s
```

| Suite | Files | Tests | Pass | Fail/timeout | Skip | Status |
|---|---:|---:|---:|---:|---:|---|
| service | 5 | 98 | 90 | 8 | 0 | FAIL (incl. `test_api.py` timed out at 180s) |
| adapter | 1 | 55 | 55 | 0 | 0 | PASS |
| contract | 2 | 66 | 66 | 0 | 0 | PASS |
| gates | 2 | 134 | 107 | 45 | 0 | FAIL |
| benchmark | 1 | 23 | 23 | 0 | 0 | PASS |
| harness | 4 | 60 | 56 | 3 | 1 | FAIL |
| kernel | 0 | – | – | – | – | **MISSING** |

Verdict: **RED** — 436 tests ran; 57 failure/error/timeout units; missing kernel suite (`tests/test_gaot_adversarial.py`, `tests/test_operational_closure_surfaces.py`; those two exist on the laptop at `~/Downloads/genesis_holdings/tests` but were not shipped to the VPS).

Precise causes:

- **kernel missing:** two declared suites are absent, so the gate can never be green as declared.
- **contract 66/66 PASS:** the G-01 vocabulary addition works at test level, but does not cover the real keyed ledger (above).
- **service:** `test_api.py` timed out at 180 s (baseline measured it needs ~241 s with 3 failures); `test_hardening.py` 1 failure; `test_idempotency.py` 5 failures, all expecting the old 4-kind ledger (`run/start, unit/start, unit/outcome, run/end`) instead of the kernel’s current 5-kind ledger with `unit/intent`.
- **hardening + two `test_api` failures have one product cause:** the service advertises a resume (`resume_eligibility` checks chain/run-start/manifest/run-end but never anchor state), dispatches, and the kernel refuses with `ANCHOR_ABSENT`; no `run/end` is written. This is a product defect, not a stale test.
- **gates 45 failures:** 44 characterisation subtests where the extracted gate lags the kernel on the evidence-mutation check (`artifact_this_run` vs `artifact_contract_ok`), plus 1 case-insensitivity path-separator failure (`DOCS\File.MD` on POSIX).
- **harness 3 failures + 1 skip:** `test_kernel_pins.py` 2 failures because `verify_run.py` on disk hashes `99ddb59a…` while `KERNEL_PINS.json` pins `15035b2b…`; `test_jev_switch.py` 1 failure; `test_kernel_stop_and_cost.py` 1 skipped. Also `KERNEL_PINS.json` pins only `runner.py`, `inbox.py`, `benchmark.py`, `verify_run.py` — `boundary_control.py` is not pinned.
- The pinned `runner.py` does match; the drift is `verify_run.py` and the pins' coverage.

### 4.7 What code is actually present / absent

| Contract item | State on host |
|---|---|
| Screens demo authority removal | Present; targeted console tests 86/86 pass (demotion 45, handoff 21, observations 15, work-products 5) |
| Handoff to Mycelium (`work-unit/create`) | Code + receipt shape present and tested; 122 receipts; works only against the stand-in |
| Observation capture | Code + 15 tests; **0 rows** live; no evidence it was exercised against a live service |
| Acceptance page | Code exists; manual process, no unit; live commands return 404; session check only, no Guardian role check; passes session token as actor token (real Mycelium would reject it) |
| Verdict integrity | `verdict/create` checks only that company/run/unit bindings exist, not that the unit belongs to the run; no idempotency; 3 verdicts exist for 2 runs including approved and rejected for the same pair; writes `public.approvals` directly |
| Mycelium canonical commands | Real contract: 14 commands. Stand-in source: 3 (`work-unit/create`, plus the two unshipped-live `verdict/create`, `company/create`); 7 collection reads are 404; no `mycelium`, `org`, `roles` schemas |
| Mycelium real source | On the **VPS**, `apps/mycelium-api` contains only `package.json` and `tsconfig.json`; no runnable source. On the **laptop**, `C:\Users\Laurien\Downloads\MYCI Company` is a clean git repo at `fc86b57` (27 Oct 2026) with `apps/mycelium-api/src` (real server), 28 SQL migrations, `@genesis/mycelium-control-plane`, harness commands (`work-unit/claim`, `run/fail`, `escalation/open`, `escalation/answer`, `evidence/attach`, `budget/reserve`), verifier attestations and escalation reads. It is not deployed. An older copy, `genesis_holdings\_worktrees\mycelium` at `d439bc5` (16 Oct 2026, 6 migrations), predates the harness commands. |
| Run service missing endpoints | Only 8 harness routes: health, POST runs, get run, ledger, unit, resume, inbox, answer. Missing: run list, chain, events/SSE, verification, acceptance, typed escalation lifecycle, role matrix, idempotent verdict |
| Kernel stop helper | No `stop_unit` function found; FR-K-011 still open |
| Oracle panel | No `panel_for_run` or oracle code found; G-02 blocked |
| Ruling checker | No `ruling_bindings` tree found; G-03 blocked |
| Anchor in verifier | No `anchor` reference in `verify_run_v2.py`; A10/anchor evidence absent |
| Work-product binding | `issueId` check added, canonical binding guard not added; SW-1 remains |
| Release artifact | None; source checkout via `tsx`; no digest/SBOM; container runtime absent |
| A1–A10 evidence | Only `reports/A1_A10_LIVE_EVIDENCE_2026-11-23.json` (6 of 10 rows, no verdicts, no SHAs); no final index or Guardian acceptance |

### 4.8 Gate status (as of this audit)

**Completion contract**

| Gate | Status | Reason |
|---|---|---|
| Phase 0 — reproducible release runtime | **FAIL / NOT BUILT** | source checkout, no artifact digest/image/SBOM, no container runtime, dirty reports tree, no unified release |
| Phase 1 — persistent services, tenancy, binding | **FAIL** | one shared `lex_corpus` DB; no real Mycelium; no tenant/role/binding provisioning; no cross-tenant test |
| Phase 2 — canonical handoff contract | **PARTIAL** | handoff code/receipts exist; real canonical service absent; only 3 stand-in commands; 7 collection reads 404; observation 0 rows; verdict lacks authority/idempotency |
| Phase 3 — A1–A10 | **NOT PASSED** | 0 of 10 meet the contract; no fixed two-service deployment; only partial historical JSON |
| Phases 4–6 — GENIE B1–B9 / TRUSTI | downstream, not assessed here | GAOT is the precondition and is not complete |

**Consolidated PRD gates**

| Gate | Status | Main blocker |
|---|---|---|
| G-00 baseline / repo integrity | **FAIL** | not one clean release tree; no artifact/tag; D-001/D-002 and other Guardian decisions unresolved; harness/kernel outside main repo |
| G-01 contract, kernel accounting, pins | **FAIL** | pin drift on `verify_run.py`; missing `boundary_control.py` pin; no `stop_unit`; verifier rejects latest keyed run; gate has 45+ failures |
| G-02 evidence bundle, verifier, oracle panel | **BLOCKED** | no `panel_for_run`; no signed bundle; anchor not checked |
| G-03 ruling binding | **BLOCKED** | no checker/tree |
| G-04 service and actor authority | **FAIL / BLOCKED** | 8 routes only; no role matrix; acceptance page has no role enforcement; verdict duplicates/unbound |
| G-05 operator console | **FAIL** | required Runs/verification/acceptance surfaces missing or Not Found; 37 failed clicks; dead `New Task`/approval controls; `/mycelium` 404 |
| G-06 factory capability decisions | **FAIL** | cost reports $0.000000 for unpriced `hermes_rlm`; “not measured” not used; anchor/limits not presented |
| G-07 integrated rehearsal | **NOT RUN** | requires a working trust path and fixed deployment |
| G-08 hardening and sign-off | **FAIL** | live secrets in git, no adversarial review, no certification, no clean artifact, no Guardian sign-off |

**Harness PRD (summary):** W3 contract verifier passes its own 66 tests but fails the real run; W4 gate extraction is red (45 failures); W5 demotion tests pass but dead controls remain; W6 README/provenance is improved; W7 benchmark tests pass but no scored real run is proven; W8 `make verify` is red and kernel suites are missing. G1/G2/G4/G5/G10/G11/G12 are not met.

---

## 5. What needs to happen, in order

This is deliberately ordered by dependency. Do not move to a later stage while an earlier acceptance check fails.

### Stage 0 — Stop the security and truth failures (today, no feature work)

1. **Rotate every credential exposed in git.**
   - Rotate the database password, `BETTER_AUTH_SECRET`, `PAPERCLIP_TOOL_ACTION_SIGNING_SECRET` and `MYCELIUM_API_TOKEN`.
   - Remove `.env.bak.20261123-182626` from the working tree and git index.
   - Add `.env.*` (except `.env.example` and `.env.runner-e2e.example`) to `.gitignore`.
   - Purge the file from the `rescue/production-baseline` history on GitHub (force-push a rewritten branch or delete/recreate the branch after an offline backup); assume any clone already has it.
   - Invalidate sessions/signatures that depended on the rotated secrets.
   - Acceptance: fresh secret scan finds no live credential in any git object on the remote; old credentials fail.
2. **Make the live services run the committed code.**
   - Restart `mycelium-canonical.service` so the process loads `tools/mycelium-canonical/server.ts` from `a3da9f482` (or the chosen release tree).
   - Add and enable a `gaot-operator@.service`/`gaot-operator.service` unit; link it from the screens or document the separate URL.
   - Bind the screens to loopback or a TLS reverse proxy; do not rely only on UFW. Keep `PAPERCLIP_DEPLOYMENT_MODE=authenticated`.
   - Acceptance:
     - `POST /v1/commands/verdict/create` and `/company/create` return 400/401/422 (not 404) on the live port.
     - The acceptance page can load, accept, refuse and create a company end-to-end; each action has one receipt and one row.
     - `systemctl --user status` shows the acceptance page and canonical services enabled and running.
     - `ss -ltnp` shows no public `0.0.0.0` binding for the operator console; external access is TLS/proxy or VPN only.
3. **Withdraw the false readiness artefacts.** Delete or correct `/home/hermes/GAOT-PRODUCTION-READINESS.md`, `/home/hermes/GAOT-DEPLOYMENT-GAP-REGISTER.csv`, and any “35/35 live / READY” statement. Replace them with this measured state or a link to the corrected register.
4. **Pin and clean the release tree.**
   - Create the one GAOT folder the owner asked for (recommended `/home/hermes/gaot-release` or `/home/hermes/gaot`), containing console, harness, kernel, Mycelium, contracts, migrations, deploy scripts, docs and evidence.
   - Move `reports/gaot-sweep/*` and evidence outside the source tree; commit the remaining runtime files only.
   - Record exact SHAs for every component in a `RELEASE_MANIFEST.json`; tag the release.
   - Acceptance: `git status` clean; every running process starts from this tree; the release manifest resolves every SHA; all components are under one root.

### Stage 1 — Build the real foundation (G-00, Phase 0 and Phase 1)

1. **Produce an immutable Linux build artifact.**
   - Use the existing Dockerfile(s) or package the workspace so `pnpm install --frozen-lockfile`, typecheck and build work from an empty context with Linux Node 24.11+ and pnpm 9.15.4.
   - Install a container runtime, or produce a reproducible tarball with a recorded SHA-256; record source SHAs, lockfile hash, SBOM, migration state and redacted config-presence manifest.
   - Start GAOT from the artifact, not `tsx` from a source checkout.
   - Acceptance: clean build from empty context; startup from fixed artifact; `GET /api/health` reports identical commit; artifact digest matches manifest.
2. **Deploy the real Mycelium source separately.**
   - The real source is on the laptop at `C:\Users\Laurien\Downloads\MYCI Company` (clean `main` at `fc86b57`, 27 Oct 2026): `apps/mycelium-api/src` has the real server, 28 migrations (`000001`–`000028`), the six harness commands the adapter expects, verifier attestations, escalation reads, contracts and control-plane packages. Use this copy, not the empty VPS copy and not the older 16 Oct worktree (`d439bc5`). Review and pin it, merge it into the single release tree, and deploy it instead of the 657-line stand-in.
   - Reconcile toolchain versions: `MYCI Company` declares pnpm 12.4.1 / Node ≥20 while GAOT declares pnpm 9.15.4 / Node 24.11+; pin the versions that actually pass both builds.
   - Create a separate database (e.g. `mycelium`) and apply all 28 migrations. Verify the `org`, `roles` and `mycelium` tables exist (`organisations`, `role_specs`, `role_versions`, `actor_role_assignments`, `intents`, `execution_plans`, `work_units`, `runs`, `evidence`, `critic_reviews`, `guardian_decisions`, escalation and attestation tables, `command_idempotency`, audit/outbox, tool nonce store).
   - Provision a controlled tenant/company binding, service identity, active human actor, RoleVersion, worker and capability envelope. Keep all secrets outside the tree.
   - Implement the 14 canonical commands and the read collections the console calls (`workers`, `goals`, `work-units`, `runs`, `activity`, `costs`, `evidence`). GAOT must hold no DB credential for this database.
   - Acceptance: both services survive restart; separate DB labels are recorded; authenticated health and scoped reads work; cross-tenant and unbound reads are denied; no GAOT process connects to the Mycelium DB.
3. **Resolve the owner/Guardian decisions** recorded in the consolidated PRD: D-001 Profile L or T, D-002 release tree, D-003/D-004 tests, D-006 Critic prerequisite, D-008 external effects, D-010 multi-user authority, D-012 target environment. Write them down; do not let them default silently.

### Stage 2 — Make the trust core actually pass (G-01, G-02, G-03, harness DoD)

1. **Fix the ledger/verifier contract and pins.**
   - Decide one keyed-ledger schema (accept and verify `key_id` and `scheme`, verify the HMAC with a key outside the tree, and keep legacy unkeyed runs labelled as legacy). Update `run_contract.json`, `verify_run_v2.py` and tests in one reviewed version.
   - Fix A4 for `governance_0` (the selected variable must resolve to a real evidence artefact or the manifest must not select it).
   - Fix the B1 prompt/contract contradiction: remove the closing-report instruction and give the worker the exact text/structure it is judged against.
   - Re-pin `KERNEL_PINS.json` after reviewed changes, including `boundary_control.py` and the durability module the runner imports.
   - Acceptance: the newest real run verifies 13/13 PASS; `test_kernel_pins.py` passes; a deliberately modified pin fails; the keyed and unkeyed cases both have named tests.
2. **Fix the run service.**
   - Make `resume_eligibility` consider anchor state so a resume the kernel will refuse is never advertised.
   - Make `test_api.py` finish within the gate budget (or set the gate budget to a measured safe value) and keep all tests running.
   - Replace stale test expectations for the 5-kind ledger (idempotency 5) and align extracted gates with the kernel (characterisation 44; path-case test 1). Do not delete or skip the tests to get green.
   - Ship the two missing kernel suites from `~/Downloads/genesis_holdings/tests` to the release tree.
   - Add the missing API endpoints and behaviour from FR-S-001–025: `GET /v1/runs` cursor list, `/chain`, `/events` with resume/gap snapshot, `/verification`, typed escalation envelopes and answer lifecycle, idempotent run submission, acceptance path, server-side actor/role matrix, audit events.
   - Acceptance: `make.py verify` exits 0 from a clean checkout, including the kernel suites.
3. **Fill the missing safety gates.**
   - Add `stop_unit()` and route all early-stop/refusal paths through it (FR-K-011/FR-K-010); prove intent/outcome coverage for every declared unit.
   - Build the oracle panel (`panel_for_run`) with four independent checks, manifest-derived identity, signed pass/block record, and genuine/forged/fabricated negative tests (G-02).
   - Build the ruling-to-code checker and wire it into pre-commit/CI (G-03).
   - Add anchor-aware verification and report the selected trust tier honestly. Profile L may use a local anchor labelled local-only; Profile T needs the external anchor.
   - Acceptance: G-01, G-02 and G-03 each have fresh evidence at the release commit; no gate result is represented as Guardian acceptance.

### Stage 3 — Make the operator product work (G-04, G-05, G-06)

1. **Build the GAOT operator surface required by the PRD** — in the console or a single integrated operator app:
   - Runs index and run detail (units, attempts, stops, artefacts, evidence, chain, verification, oracle, anchor, acceptance)
   - Run/work-unit detail with digest checks
   - Escalation queue and answer flow with typed envelope and “recorded vs consumed” status
   - Verification/oracle panel and acceptance/refusal with evidence binding and rationale, blocked until preconditions pass
   - Every section labels its source plane and freshness.
2. **Fix the existing screens.**
   - Register the prefixed `/:companyPrefix` runs/audit routes correctly (today they redirect and land on Not Found).
   - Remove or wire the `New Task`, approvals, donor-app and collapse controls that fail; every visible button must reach a mounted endpoint or be absent.
   - Fix `/mycelium` by implementing the missing canonical collection reads or not rendering those lists; show stale/offline distinctly.
   - Fix cost display (do not show `$0` when unpriced; show “not measured”), currency/minor units, status labels (only `ACCEPTED` is done), and payload drift.
   - Add browser tests for every required flow, including disconnect/reconnect, broken-chain refusal, missing evidence and role denial.
   - Acceptance: latest sweep has 86/86 usable screens, 0 error pages, 0 failed buttons, 0 API 4xx/5xx; the PRD run/unit/escalation/verification/acceptance flows have browser evidence.
3. **Repair the operator command path.**
   - Use the real Mycelium command contract (critic/verdict with critic PASS, exact run/unit/evidence binding, actor/RoleVersion authority), idempotency and append-only verdicts; no duplicate approve+reject for the same pair.
   - Make the acceptance page require an authorised Guardian actor; do not pass a session token as a Supabase token to a production Mycelium service — implement the real token exchange.
   - Close SW-1: `PATCH/DELETE /api/work-products/:id` must refuse when the parent issue is a bound projection; add app-level tests proving the guard is mounted and ordered.
   - Acceptance: end-to-end accept/refuse/create commands work through the real seam, produce one receipt and one canonical record, and deny viewer/non-Guardian/wrong-evidence/wrong-run attempts.

### Stage 4 — Prove it and sign it off (G-07, G-08, A1–A10)

1. **Run A1–A10 on one fixed deployment** and build the final evidence index. Every row needs source SHAs, artifact digest, deployment/database labels, actor class, command/correlation IDs, before/after counts, safe request/response captures, logs, screenshots where applicable and a PASS/FAIL/BLOCKED verdict. Do not claim PASS from a unit test or an isolated run. Explicitly prove:
   - A1 Mycelium outage: only last-known bound projection; command fails closed; canonical counts unchanged.
   - A2 GAOT restart: Mycelium retains canonical command/authority/audit/outbox; GAOT cannot reconstruct or mutate it.
   - A3 bound WorkUnit read works; PATCH/checkout/comment/document/attachment attempts refused, rows unchanged.
   - A4 bound worker readable; heartbeat/queued-run claim/self-checkout denied; no donor queue/run.
   - A5 every canonical WorkUnit status maps to its display; only `ACCEPTED` appears done.
   - A6 Critic PASS + exact Guardian verdict/evidence → accepted; self-review, wrong run, wrong evidence denied.
   - A7 reconciliation monotonic for every target kind; replay/stale/equal-version/repoint deny.
   - A8 Tool Gateway envelope allows only authorised capability; absent/mismatch/expired/wrong-unit/replayed deny before credential lookup.
   - A9 exact-tenant active actor/RoleVersion succeeds; absent/expired/revoked/cross-tenant/donor-membership deny.
   - A10 clean Linux build + migrations + authenticated health/read + browser trace + final reconciliation; no fixtures, shared DB, copied receipts or untracked state.
2. **Run G-07 integrated rehearsal** through the service: submit a real manifest, observe a unit, exercise a controlled stop/refusal, open and answer an escalation, verify chain/contract/artefacts/oracle/anchor, record a Guardian acceptance/refusal with evidence digests, export the bundle and re-verify it.
3. **Run G-08 hardening**: clean exact commit, CI/pre-commit gates, dependency/licence review, backup/restore rehearsal, structured logs and secret scan, independent adversarial review PASS, certification/release notes and Guardian signature on the chosen profile.
4. Only after GAOT is accepted should GENIE B1–B9 and TRUSTI proceed against that same environment. If the owner wants an autonomous company layer, write that contract first.

### Beta-testing additions (operational, beyond the contract)

- A real signed-in account path (never yet driven with a real account) and a documented user provisioning/revocation flow.
- TLS hostname/reverse proxy or private network access; no public plain-HTTP screen.
- Backup/restore rehearsal with an off-box copy.
- Monitoring, logs, incident and rollback procedure; a named recovery owner.
- Real beta users, support channel and feedback process; synthetic companies and fixtures must not be shown as real.

---

## 6. Decisions only the owner can make

1. **Release profile:** Profile L (controlled, evidence-honest, local anchor explicitly labelled) or Profile T (external ICP anchor required). The current system cannot claim T.
2. **Which Mycelium copy is canonical and when it is deployed.** The real source exists on the laptop (`C:\Users\Laurien\Downloads\MYCI Company`, `fc86b57`); the VPS only has an empty copy and the running stand-in. Confirm that `MYCI Company` at `fc86b57` is the source of record, authorise its deployment with a separate database, and retire the stand-in. Do not accept a stand-in labelled Mycelium.
3. **One GAOT folder and its location/name.** The owner has asked for one folder containing GAOT, Mycelium and everything related. Today the components are split across `/home/hermes/gaot`, `/home/hermes/gaot-verify`, `/home/hermes/genesis-holdings`, `/home/hermes/gipf-live` and others. Choose the root and the retirement order for the other copies.
4. **Company-layer scope.** The October contracts do not define roles, teams, project formation or autonomous company operation. Either write that contract and schedule it separately, or explicitly record that the first release is the governed factory + operator platform only.
5. **D-001–D-012**, especially D-002 (release tree), D-006 (Critic mandatory before acceptance), D-010 (multi-user authority/identity) and D-012 (target deployment and recovery owner).
6. **Beta scope and access:** beta users, hostname/TLS, retention, support and go/no-go authority.

---

## 7. What to preserve (do not rebuild blindly)

- The authority demotion and its 45 tests in `server/src/routes/console-demotion.ts`, `server/src/__tests__/console-demotion-routes.test.ts`.
- The projection writer, mutation guard and issue-boundary service guards.
- The GENIE handoff and observation code and tests (`mycelium-work-unit-handoff*`, `mycelium-observations*`).
- The real Mycelium source on the laptop at `C:\Users\Laurien\Downloads\MYCI Company` (`fc86b57`); it is the most complete Mycelium copy found and already matches the harness adapter’s six extra commands.
- The stand-in command logic in `tools/mycelium-canonical/server.ts` (file hash `95ac4a37…` matches `HEAD`); it is useful as a test model, but must not be the production Mycelium.
- The harness contract v1.4.0 and its 66 tests; the adapter inventory and 55 tests; the benchmark 23 tests.
- The improved README, tracked `UPSTREAM.md`, `THIRD_PARTY_NOTICES.md`, `LICENSE`, and the pushed rescue commit `a3da9f482`.
- The fact that UFW blocks external `:3100` and deployment mode is authenticated; keep both, and bind loopback too.

---

## 8. Evidence commands (all run read-only or as tests)

```bash
# Repo / runtime
ssh -F NUL -i ~/.ssh/id_ed25519_hermes_vps hermes@104.207.84.191 \
  'cd /home/hermes/gaot && git rev-parse HEAD && git status --porcelain && git ls-remote origin --heads'
curl -sS http://127.0.0.1:3100/api/health
ps -p 1336200,2811214,1086784 -o pid,lstart,cmd

# Live command routes
curl -sS -X POST -H 'content-type: application/json' -d '{}' \
  http://127.0.0.1:3200/v1/commands/verdict/create       # 404
curl -sS -X POST -H 'content-type: application/json' -d '{}' \
  http://127.0.0.1:3200/v1/commands/company/create       # 404

# Database labels
psql "$DATABASE_URL" -Atc 'select current_database(), current_user'
psql "$DATABASE_URL" -Atc "select datname from pg_database where datistemplate=false"
psql "$DATABASE_URL" -Atc "select nspname from pg_namespace where nspname not like 'pg_%'"

# Harness gate (fresh run, 24 Dec)
cd /home/hermes/gaot-verify/gaot-harness
.venv/bin/python make.py verify        # exit 2, 436 tests, 57 failure units, kernel MISSING

# Latest real run
cd /home/hermes/gaot-verify/gaot-harness/contract
python3 verify_run_v2.py \
  /home/hermes/gaot-verify/_warehouse/tools/gaot1/runs/VERIFYTEST-20261210-133152

# Latest UI sweep
cat /home/hermes/gaot/reports/gaot-sweep/nightly-2026-12-24/report.md
cat /home/hermes/gaot/reports/gaot-sweep/nightly-2026-12-24/report.json

# Console targeted tests (24 Dec)
cd /home/hermes/gaot
pnpm exec vitest run \
  server/src/__tests__/console-demotion-routes.test.ts \
  server/src/__tests__/work-products.test.ts \
  server/src/__tests__/mycelium-work-unit-handoff.test.ts \
  server/src/__tests__/mycelium-observations.test.ts   # 86 passed
```

---

## 9. One-sentence answer

**We have a working presentation shell, a tested-but-incomplete harness, and a loopback stand-in in a stale process sharing one database with live secrets in git; to finish and deploy truthfully, fix the credential leak and running versions first, then build one pinned release tree, deploy real Mycelium on a separate database, make the verifier and harness gate genuinely pass a real 13-artefact run, complete the missing operator screens and safety gates, and only then produce fresh A1–A10 evidence and Guardian acceptance.**

---

## 10. Owner decisions recorded 24 December 2026

- **Release profile:** Profile L (controlled, evidence-honest launch; local anchor labelled local; no external ICP claim).
- **Stages 1–4:** approved.
- **Real Mycelium:** the real source is `C:\Users\Laurien\Downloads\MYCI Company` at `fc86b57`; it is deployed on the VPS at deployment time, not run from the laptop.
- **One GAOT folder:** the laptop source-of-truth is `C:\Users\Laurien\Downloads\genesis_holdings\GAOT`; the VPS deployment copy will be the matching release tree (recommended: existing `/home/hermes/gaot`, kept on the same pinned commit).
- **Company layer:** in scope. The source material is in `MYCI Company`: `Genesis Agentic Company OS v1 - Comprehensive Full-Stack Technical PRD.md`, `Genesis Foundation Specification 01 - Canonical Domain Model v0.1.md` (Organisation, Department, RoleSpec, Project, Project Membership, Goals, Tasks), `…02 - RoleSpec & Authority Model…`, and `…03 - Agent Runtime & Tool Execution Contract…`. These must be adopted/reconciled as the company-layer contract before building it.
- **Beta users/access:** deferred to last; the G-08 operational items (backup/restore, secret scan, rollback, hardening) are still required before sign-off.

### Recommended retirement order (archive, prove, then remove)

“Retirement order” means the order in which old copies stop being used — not deleting them first.

1. **Freeze and back up** every old copy; do not delete anything yet.
2. **Build the canonical tree on the laptop** at `Downloads\genesis_holdings\GAOT` from VPS `a3da9f482` (the local repo already has that commit fetched as `origin/rescue/production-baseline`), preserving the existing dirty/untracked local work on a separate branch or archive first. Add `gaot-harness/`, `kernel/`, `mycelium/` (from `MYCI Company`), shared contracts, deploy and docs.
3. **Push a tagged release** from that tree.
4. **Deploy the same commit to the VPS** at `/home/hermes/gaot` (back up the old tree and `.env` outside the repo first), update systemd units, and prove health, build, tests and a real run.
5. **Archive old copies in this order:** VPS `/home/hermes/gaot-verify` (after harness/kernel are copied in), VPS `/home/hermes/genesis-holdings` Mycelium copy, laptop `Downloads\GAOT` (old), `Downloads\genesis_holdings\MYCI Company- Copy`, `Downloads\genesis_holdings\_worktrees\mycelium`, and finally `Downloads\MYCI Company` after its content is imported and verified. Do not touch `rr2/genie` (GENIE) or `gipf-live` (GIPF) — they are separate products.
6. **Remove archived copies only after** the new tree has passed the gate and the Guardian has signed off.

### Stage 0 execution status (24 December 2026)

- [x] Four live credentials rotated: database password, `BETTER_AUTH_SECRET`, `PAPERCLIP_TOOL_ACTION_SIGNING_SECRET`, `MYCELIUM_API_TOKEN`. Old database credential and old service token are refused.
- [x] Backup of the pre-change env, database dump and compromised `.env.bak` stored at `/home/hermes/backup/stage0-20261224/` with mode 600/700.
- [x] Clean release commit `9d64fdb7701a38162e550f1732393f907067da9b` pushed to `origin/rescue/production-baseline`; `.env.bak.20261123-182626` is gone from every ref, and `.gitignore` now blocks `.env.*` except examples. The old `theForest` copy of the leaked branch was deleted.
- [x] Live services restarted on the new secrets: `gaot-console` (commit `9d64fdb77`), `mycelium-canonical`, `gaot-operator`. The operator page now has its own enabled systemd unit on `127.0.0.1:3214`.
- [x] Live canonical commands exist: `verdict/create` returns 400/401/403 as expected instead of 404; `company/create` and `verdict/create` both work through the operator page (verification company `S0V` created with receipt; test bindings run/unit accepted with a verdict row and receipt). The 7 missing canonical collection reads remain 404 (Stage 1/3 work).
- [x] False readiness claims withdrawn: old readiness/gap files moved to `/home/hermes/backup/stage0-20261224/withdrawn-2026-12-24/`; `/home/hermes/GAOT-PRODUCTION-READINESS.md` now says NOT READY; this report is copied to `/home/hermes/GAOT-STATUS-AND-COMPLETION-PLAN-2026-12-24.md`.
- [x] Local test Guardian account created (credentials in `/home/hermes/backup/stage0-20261224/test-accounts.json`, mode 600) and claimed as board owner; sign-in, operator page, duplicate-prefix refusal and company creation all exercised end-to-end.
- [ ] One-folder consolidation and final Stage 0 pin/tag: in progress (local path `Downloads\genesis_holdings\GAOT`, VPS `/home/hermes/gaot`). The VPS release commit is pinned and clean except the nightly sweep report directories; those move out when the harness/kernel/Mycelium components are copied into the unified tree in Stage 1.
