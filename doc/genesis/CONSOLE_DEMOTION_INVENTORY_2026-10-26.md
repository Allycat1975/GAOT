# Console demotion inventory — 26 October 2026

**Workstream:** W5 (Console demotion) · **PRD:** `docs/2026-10-26-gaot-harness-prd.md` §3.1, §7
**Status:** inventory complete · route groups unmounted · guard suite written · **export-level authority neutralised (§6)** · **no deletions executed**

Every surface below is a place where `server/src` can still *originate* authority: dispatch
work, accept work, spawn a runtime, mint a donor issue/worktree, or write canonical Genesis
state. Each row names the invariant it violates (numbers are `FORK_BOUNDARY.md:19-26` unless
prefixed `P`, which are the new invariants in PRD §3.1).

Dispositions used in this document:

- **UNMOUNTED** — the route group is no longer mounted in `server/src/app.ts`. The handler
  file is untouched; it is unreferenced by the app.
- **REFUSED** — the path lives inside a router that is otherwise retained (company/org UX,
  issue reads, adapter config). A 404 floor mounted ahead of those routers makes the path
  unreachable; the handler beneath is shadowed, not deleted.
- **FLAGGED** — observed, not removed in this pass. Reason given; needs a Guardian decision
  or belongs to a later deletion batch.

---

## 1. Authority surfaces

| # | Surface | file:line | Route (under `/api`) | What it does | Invariant | W5 |
|---|---|---|---|---|---|---|
| 1 | Heartbeat run engine | `server/src/services/heartbeat.ts:9152` (service), `:19197` (`executeRun`), `:28226` (`invoke`), `:28244` (`wakeup`) | — | Claims an issue, takes the execution lock, spawns an adapter process, runs the turn loop, writes donor run rows | 5, P9 | FLAGGED — 28k-line engine; deleting it before harness W1 exists would leave the console with no run path at all |
| 2 | Heartbeat scheduler loop | `server/src/index.ts:866` (engine constructed when enabled), `:1202` (`startRunMintingSchedulerInterval`), `:1656` (registration site), `:1678` (`tickTimers` → enqueue), `:1703` (`routines.tickScheduledTriggers`) | — | Process-level timer that mints runs for due timers and due routine triggers, with no WorkUnit | **5**, P9 | **GUARDED** — registration refused, timer never created (§6.4). Body still present, awaiting D1 |
| 3 | Agent wake (dispatch) | `server/src/routes/agents.ts:5611` | `POST /agents/:id/wakeup` | Any board member or agent key wakes any agent into a run; `source` is caller-chosen | **5**, P9 | **REFUSED** |
| 4 | Legacy heartbeat invoke | `server/src/routes/agents.ts:5618` | `POST /agents/:id/heartbeat/invoke` | Same dispatch as #3, hardcoded `on_demand`; agents may invoke themselves | **5**, P9 | **REFUSED** |
| 5 | Routine run | `server/src/routes/routines.ts:636` → `services/routines.ts:2827` (`runRoutine`) | `POST /routines/:id/run` | Mints a donor issue and wakes an agent from a routine definition | **5**, **9** | **REFUSED** (404) + **GUARDED** (`runRoutine` throws, §6.4) |
| 6 | Public routine trigger fire | `server/src/routes/routines.ts:657` → `services/routines.ts:2891` (`firePublicTrigger`) | `POST /routine-triggers/public/:publicId/fire` | Unauthenticated-by-session inbound HTTP fires a run: work originates outside any WorkUnit | **5**, **9** | **REFUSED** (404) + **GUARDED** (§6.4) |
| 7 | Scheduled trigger tick | `server/src/services/routines.ts:3077` (`tickScheduledTriggers`) | (called from #2) | Cron tick mints runs for due triggers | 5, P9 | **GUARDED** — throws at entry (§6.4) |
| 8 | Issue checkout | `server/src/routes/issues.ts:14883` | `POST /issues/:id/checkout` | Takes the issue execution lock, creates the worktree, wakes the assignee — dispatch plus worktree creation in one call | **5**, P9 | **REFUSED** |
| 9 | Donor issue creation | `server/src/routes/issues.ts:11459` | `POST /companies/:companyId/issues` | Mints a donor issue and (optionally) wakes the assignee | **1**, **9** | **REFUSED** |
| 10 | Approval accept | `server/src/routes/approvals.ts:286` → `services/approvals.ts:143` (`approve`) | `POST /approvals/:id/approve` | Applies the approval payload and accepts work without a Guardian verdict | **6**, **3** | **UNMOUNTED** |
| 11 | Approval create | `server/src/routes/approvals.ts:222` | `POST /companies/:companyId/approvals` | Creates a donor approval record that can later stand in for acceptance | **6** | **UNMOUNTED** |
| 12 | Approval reject / revision / resubmit | `server/src/routes/approvals.ts:402,437,464` | `POST /approvals/:id/reject`, `/request-revision`, `/resubmit` | Full donor decision lifecycle over work acceptance | **6** | **UNMOUNTED** |
| 13 | Approval reads + comments | `server/src/routes/approvals.ts:205,214,277,499,507` | `GET /companies/:companyId/approvals`, `GET /approvals/:id`, `GET /approvals/:id/issues`, `GET|POST /approvals/:id/comments` | Approval list/detail/comments — the *read* half of the flow; listed so no orphan UI remains | 6 (supporting) | **UNMOUNTED** |
| 14 | Approval wake side-effect | `server/src/routes/approvals.ts:76-150` (`queueAdditionalApprovalReviewPathWakes`) | (side-effect of #10/#12) | Wakes assignees on approval transitions | **5**, **6** | **UNMOUNTED** (with the router) |
| 15 | Mycelium command — preview | `server/src/routes/mycelium-commands.ts:39` | `POST /mycelium/companies/:companyId/goals/preview` | Console as command originator (PRD §7.1: commands belong to the harness) | **2** | **UNMOUNTED** |
| 16 | Mycelium command — create goal | `server/src/routes/mycelium-commands.ts:57` | `POST /mycelium/companies/:companyId/goals` | Sends `createGoal` to canonical and records a receipt: the console mints canonical intent | **2**, **9** | **UNMOUNTED** |
| 17 | Command receipts | `server/src/routes/mycelium-commands.ts:83` | `GET /mycelium/companies/:companyId/receipts` | Audit of commands the console sent. Read-only, but it is the read half of a surface that no longer exists | 2 (supporting) | **UNMOUNTED** |
| 18 | Onboarding seed | `server/src/routes/onboarding-seed.ts:36` → `services/onboarding-seed.ts` | `POST /companies/:companyId/onboarding-seed` | Cloud signup seed creates a donor goal **and** agent **and** issue in one call | **1**, **2**, **9** | **UNMOUNTED** |
| 19 | Company creation | `server/src/routes/companies.ts:1193` | `POST /companies` | Creates a donor company; companies are canonical | **1**, **2** | **REFUSED** |
| 20 | Workspace runtime control | `server/src/routes/execution-workspaces.ts:1046,1047` | `POST /execution-workspaces/:id/runtime-services/:action`, `POST /execution-workspaces/:id/runtime-commands/:action` | Starts/stops the runtime (dev server, terminal) bound to a workspace — runtime authority the harness owns | 3, P9 | **REFUSED** |
| 21 | Issue tree hold release | `server/src/routes/issue-tree-control.ts:359` | `POST /issues/:id/tree-holds/:holdId/release` | Releasing a subtree pause can wake agents (`wakeAgents: true`) — dispatch by another name | 5 | FLAGGED — pausing is safe (it withholds authority); only the waking release is a question. Needs a decision: keep pause, delete wake-on-release |
| 22 | Workspace branch reconcile | `server/src/routes/execution-workspaces.ts:1049` | `POST /execution-workspaces/:id/reconcile-branch` | Rewrites the workspace's recorded branch | 3 | FLAGGED — infrastructure bookkeeping, no work is minted |
| 23 | Agent hire | `server/src/routes/agents.ts:4168,4434` | `POST /companies/:companyId/agent-hires`, `POST /companies/:companyId/agents` | Creates donor roles. `FORK_BOUNDARY.md:12` says roles are a Mycelium projection, but line 15 keeps the shell; removing hire would remove the org UX §7.2 retains | 1, 2 | FLAGGED — needs a Guardian ruling: roles are canonical per §3.1 invariant 1, yet §7.2 retains org UX |
| 24 | Adapter environment probe | `server/src/routes/agents.ts:3130` | `POST /companies/:companyId/adapters/:type/test-environment` | Spawns a real adapter process locally to probe config | 3 (runtime) | FLAGGED — config UX; the process is short-lived and writes no donor row |
| 25 | Board chat → runs | `server/src/routes/board-chat.ts` (mounted `app.ts:785`), `services/chat-channels.ts` | `POST /companies/:companyId/board-chat/...` | An operator message creates a donor chat run | 5, P9 | FLAGGED — retained chat UX; needs a decision before §7.1 can be called complete |
| 26 | Comment / mention wake | `server/src/routes/issues.ts` (comment routes) via `queueIssueAssignmentWakeup` | `POST /issues/:id/comments` | A comment mentioning an agent wakes it | 5 | FLAGGED — side-effect of a retained UX route; deleting the wake needs the heartbeat engine gone first |
| 27 | Task watchdogs | `server/src/services/task-watchdogs.ts:860` (+ `:806` upsert) | (called from #2) | Watchdog reconciliation **creates review issues** — the console mints work about work | **9** | FLAGGED (tied to #2) |
| 28 | Wake queue module | `server/src/modules/wake-queue/index.ts:96` (`createWakeQueue`), `:104`/`:110` (`releaseIssueExecution`, `admitWakeBehindIssueExecution`) | — | Postgres-backed wake queue; the console's work queue | **5**, P9 | **GUARDED** — both run-minting capabilities throw (§6.2) |
| 29 | Queued comment queue | `server/src/services/issue-queued-comment-queue.ts` | — | Replays queued comments into wakes | 5 | FLAGGED (tied to #2) |
| 30 | Worktree creation | `server/src/services/execution-workspaces.ts:2883` (`create`) | (called from #8) | Creates the donor worktree/branch record | **1** (donor artifact as source of truth), P9 | FLAGGED — reached only through #8/#20 now; delete with them |

### 1.1 `assertBoardOrAgent` — the authz hole under the retained routes

`server/src/routes/authz.ts:56-59`:

```ts
export function assertBoardOrAgent(req: Request) {
  if (req.actor.type === "agent") {
    return;                       // ← no company check, no scope, no role
  }
  ...
}
```

An agent actor is `req.actor.type === "agent"`, which is what an **agent API key** and an
agent JWT both resolve to (`middleware/auth.ts`). So the helper is a no-op for a worker token.
It is not a board gate and never was.

Surviving routes that still rely on it after this demotion:

| Caller | Call site | What the actor gets |
|---|---|---|
| `routes/decisions.ts` | `:165` (decision stats) | followed by `assertCompanyAccess` — **scoped**, acceptable |
| `routes/decisions.ts` | `:175` (`GET /decisions/:id`) | `getAccessibleResource` scopes it, then origin-agent check — **acceptable** |
| `routes/decisions.ts` | `:194` (`POST /decisions/:id/cancel`) | `getAccessibleResource` scopes it; **but cancellation is a decision mutation any agent in the company may perform** |
| `routes/decision-queues.ts` | `:46` (all queue routes) | followed by `assertCompanyAccess` **and** `authorizationService.decide(...)` — **correct pattern; use it as the model** |
| `routes/secrets.ts` | `:586` (secret proposals) | secret proposal write reachable by any agent key in scope — **flag** |
| `routes/plugins.ts` | `:966, :1013` | plugin-scoped plugin API — **flag** |
| `routes/smoke-lab.ts` | `:192-248` | dev lab that can drive runs — **flag** (dev-gated, but it is the only surviving route that can start work) |
| `routes/tool-gateway.ts` | `:457, :502` | MCP/tool gateway calls — **flag** |

**Conclusion:** no *donor-authority* route relies on `assertBoardOrAgent` for its primary gate
once #3–#20 are refused (every dispatch/approval path above uses `assertBoard`,
`assertCompanyAccess`, or `getAccessibleResource`). But the helper itself is an authority
loosener: it is the reason an agent key can mutate decisions and file secret proposals. It
should not survive the demotion. Proposed replacement: `assertBoardOrRunScopedAgent(req, runId)`
that requires an agent actor to carry a `runId` bound to the resource it touches. Tracked in §3.

---

## 2. What was unmounted

Mechanism, in `server/src/app.ts` only (no handler file was deleted). Net effect: **3 route
groups unmounted, 23 individual paths refused with 404.**

1. **Whole route groups removed from the mount list.** `approvalRoutes`,
   `onboardingSeedRoutes` and `myceliumCommandRoutes` are no longer mounted. Their imports were
   dropped so the module graph no longer reaches them.
2. **404 floor for paths that live inside retained routers.** A new
   `routes/console-demotion.ts` exports `CONSOLE_DEMOTED_ROUTES` (the single source of truth for
   §1 rows 3–9, 19, 20) and `consoleDemotedAuthorityRoutes()`, a router that answers
   `404 {"error":"API route not found"}` — byte-identical to the app's existing `/api` fallback,
   so a probe cannot distinguish "removed" from "never existed". It is mounted **before** the
   company, agents, routines, issue and execution-workspace routers.

   Why a floor and not a line edit: those five routers mix retained UX (issue reads, company
   profile, adapter config) with the donor handlers. Splitting them is a handler-file surgery
   that §7.1 wants *deleted* in the follow-up, not refactored now. The floor makes the path
   unreachable today; §3 deletes both the handler and its floor entry together.

   The floor is **not** a config switch (§7.3 forbids "disabled by config"): it is
   unconditional, has no feature flag, no environment variable, and no database read, and it
   answers 404 rather than 403 so the surface is absent rather than protected.

3. **Retained unchanged:** `healthRoutes`, `myceliumProjectionRoutes`, `myceliumProjectionIngestRoutes`,
   `companyRoutes`, `issueRoutes` (reads/updates), agents/org UX, activity/dashboard/costs,
   `openApiRoutes`, `myceliumProjectionMutationGuard`.

---

## 3. Proposed deletions (require reviewer authorisation — nothing here was executed)

Ordered by invariant weight. Line counts are current.

### P0 — required before §7.1 can be called complete

| # | Delete | Size | Why |
|---|---|---|---|
| D1 | `server/src/index.ts:1656-1841` heartbeat scheduler tick body, `:1178-1181` interval helper, `:866` engine construction gate | ~190 lines | Invariant 5 at process level. **Registration is now refused (§6.4), so the body is unreachable**; D1 deletes the dead body and the helper, not a live timer |
| D2 | `server/src/services/routines.ts:3077` (`tickScheduledTriggers`), `:2891` (`firePublicTrigger`), `:2827` (`runRoutine`) | ~600 lines | Same tick, second origin. All four entry points now refuse (§6.4); D2 deletes the bodies |
| D3 | `server/src/services/task-watchdogs.ts` | 1815 lines | Mints review issues (#27) |
| D4 | `server/src/modules/wake-queue/` + `services/issue-queued-comment-queue.ts` | ~1.9k lines | The donor queue (#28, #29) |
| D5 | `server/src/routes/console-demotion.ts` | new file | Once its entries are gone, the floor is dead code. Delete with the handlers |

### P1 — handler files behind the unmounted groups

| # | Delete | Size |
|---|---|---|
| D6 | `server/src/routes/approvals.ts` + `server/src/services/approvals.ts` + `approval*` schemas in `packages/shared` | 533 + 314 |
| D7 | `server/src/routes/mycelium-commands.ts` + `server/src/mycelium/command-client.ts` + `server/src/mycelium/command-receipts.ts` | 137 + 244 + 88 |
| D8 | `server/src/routes/onboarding-seed.ts` + `server/src/services/onboarding-seed.ts` | 65 + 441 |
| D9 | Donor handlers inside retained routers: `routes/agents.ts:5611-5735` (wakeup/invoke), `routes/routines.ts:629-670` (run/fire), `routes/issues.ts:11459-…` (create) + `:14883-…` (checkout), `routes/companies.ts:1193-1241` (create), `routes/execution-workspaces.ts:1046-1048` (runtime control) | ~400 |
| D10 | `routes/authz.ts:56-65` (`assertBoardOrAgent`) + migrate the eight call sites in §1.1 | 10 |

### P2 — the engine itself (blocked on harness W1)

| # | Delete | Size | Note |
|---|---|---|---|
| D11 | `server/src/services/heartbeat.ts` | 28,452 | The console's run engine. Cannot go before `gaot-harness` can start a run over HTTP (W1/G2), or the product has no execution path. This is the single largest deletion in the demotion and the reason the PRD sequences W5 as independent |
| D12 | `server/src/services/execution-workspaces.ts:2883` (`create`) and the worktree lifecycle | — | Reached only via D9 once removed |

---

## 4. Guard suite

`server/src/__tests__/console-demotion-routes.test.ts`

1. Every entry in `CONSOLE_DEMOTED_ROUTES` returns `404` — asserted **with the real donor
   routers mounted beneath the floor**, so the test proves precedence, not absence of code.
2. Projection reads still return `200`: `GET /api/mycelium/companies/:id`,
   `GET /api/mycelium/companies/:id/work-units`, `GET /api/mycelium/companies/:id/runs`.
3. `app.ts` no longer mounts or constructs `approvalRoutes`, `onboardingSeedRoutes`,
   `myceliumCommandRoutes`, `HttpMyceliumCommandClient`, `createCommandReceiptStore`; it still
   mounts the projection, projection-ingest, health and company routers.
4. The floor is mounted **before** the first donor-bearing router (index comparison on the
   source), so a future edit cannot reorder the mount list into authority.
5. Every entry carries a non-empty invariant and a `routes/<file>.ts:<line>` handler reference,
   so the guard table and the deletion list cannot drift apart silently.

### 4.1 Evidence

| Check | Command | Result |
|---|---|---|
| demotion guard suite | `vitest run src/__tests__/console-demotion-routes.test.ts` | **41 passed** |
| projection reads | `vitest run src/routes/mycelium-projections.test.ts` | 4 passed |
| edited `app.ts` loads | `vitest run src/__tests__/app-hmr-port.test.ts` (imports `../app.ts`) | 7 passed |
| type check | `tsc --noEmit -p server/tsconfig.json` | exit 0 |
| DB-backed suites | e.g. `vitest run src/modules/wake-queue/adapters/postgres.test.ts` | **unrunnable on this host** — embedded Postgres misses the 20s bring-up hook (reproduced on a suite untouched by W5) |


---

## 5. Known residual risk (stated, not hidden)

- **~~The timer survives.~~ Closed in §6.4 (26 Oct, second pass).** The heartbeat scheduler tick is
  refused at registration, so the console no longer mints runs on a schedule and
  `HEARTBEAT_SCHEDULER_ENABLED=false` is no longer the defence (§7.3 satisfied at this point of
  the surface). D1 stays open only to delete the now-unreachable body. The residual timer paths
  are listed in §6.6 (1) and (8).
- **Retained UX routes that wake agents** (#25, #26) keep a dispatch side-effect reachable from
  the console. They are listed rather than removed because the wake lives inside the retained
  handler and the engine it calls is D11.
- **The console UI still calls the removed endpoints.** Any approvals page, onboarding panel or
  "checkout" button now receives `404 {"error":"API route not found"}`. That is the intended
  consequence of §7.1, not a regression to patch: the PRD limits console work to deletion and
  rename, so the dead callers are removed with the handlers in D6–D10, and W6 owns the
  user-facing wording. No new UI affordance should be built for a demoted path.
- **No test proves "no donor table is written"** (§7.3, second clause). That needs either a
  DB-level trigger audit or a projection-writer-only constraint; it is a separate workstream's
  evidence, not a route guard.

---

## 6. Export-level authority — the surfaces route tests cannot see

**Added 26 October, second pass.** An independent critic found the gap: §2 unmounts routes and
§4 proves every demoted *path* answers 404, but a route test cannot observe dispatch that never
becomes a request. Five modules and one class could still mint, dispatch, wake or approve work
with the HTTP surface gone. PRD §7.1 was extended to name them (E6), and this section inventories
and neutralises them.

### 6.1 The refusal contract

| Mechanism | File | Behaviour |
|---|---|---|
| `ConsoleAuthorityRemoved` | `server/src/console-authority-removed.ts:44` | `Error` subclass, `code: "console_authority_removed"`, plus `surface` and `invariant`. Message always reads `PRD §3.1 invariant N — <invariant text>` so a log line explains itself without the PRD open |
| `refuseConsoleAuthority(surface, invariant, detail?)` | `:81` | Throws at the top of a function. Type parameter, not `never`: a `never` return would make the retained body unreachable code and break type narrowing inside it (the bodies stay for D1–D4 to delete) |
| `retiredCapability(surface, invariant, detail, impl)` | `:99` | Returns a function with the *exact* signature of the retired capability that rejects with the named error. Used where the factory must keep working |
| `startRunMintingTimer(surface, callback, register)` | `server/src/console-scheduler-guard.ts:39` | Throws; never calls `register` and never calls `callback` |

**Why not throw in the factories.** `createRunDispatch`, `createWakeQueue` and
`createActiveRunWatchdog` are constructed inside `heartbeatService()` / `recoveryService()`, which
`index.ts` builds during boot. A throw there would stop the process — including the projection
reads §7.2 retains and §4.1 proves. The refusal therefore sits on the returned capability: still
one call from use, no longer one call from boot. The **scheduler** is the opposite case and gets
a genuine registration-time guard (§6.4).

### 6.2 Inventory — every export that can create, dispatch, wake or approve

Line numbers are current after this pass. "Call sites" lists production importers only.

| # | Exported surface | file:line | What it can do with no route | Inv. | Call sites | State |
|---|---|---|---|---|---|---|
| 1 | `HttpMyceliumCommandClient.createWorkUnit` | `server/src/mycelium/command-client.ts:131` | Mint a canonical WorkUnit | **9** | `routes/mycelium-commands.ts:4` (unmounted), tests | **REFUSED** |
| 2 | `…confirmIntent` | `:142` | Confirm canonical intent — console as command originator | **2** | same | **REFUSED** |
| 3 | `…confirmExecutionPlan` | `:150` | Confirm a canonical plan | **2** | same | **REFUSED** |
| 4 | `…dispatchWorkUnit` | `:158` | Dispatch a WorkUnit to a worker | **5** | same | **REFUSED** |
| 5 | `…submitCriticReview` | `:168` | Submit a critic verdict over a run | **3** | same | **REFUSED** |
| 6 | `…submitGuardianReview` | `:176` | Mint a Guardian verdict — accept work | **6** | same | **REFUSED** |
| 7 | `…createGoal` | `:184` | Originate a canonical goal | **2** | same | **REFUSED** |
| 8 | `…updateGoal` | `:192` | Mutate a canonical goal | **2** | same | **REFUSED** |
| 9 | `…achieveGoal` | `:200` | Mark a canonical goal achieved | **2** | same | **REFUSED** |
| 10 | `…postCommand` (private, runtime-visible) | `:208` | The only network call in the file | **2** | internal | **REFUSED** (last line of defence) |
| 11 | `createRunDispatch().evaluateScheduledRetryGate` | `modules/run-dispatch/index.ts:68`, `:76` | Decide a heartbeat may retry — authorises a fresh dispatch | **5** | `services/heartbeat.ts:9264` builds, `:14906` calls | **REFUSED** |
| 12 | `createRunDispatch().promoteScheduledRetry` | `:82` | Start a retry run | **5**, **9** | `heartbeat.ts:16008` | **REFUSED** |
| 13 | `createRunDispatch().promoteDueScheduledRetries` | `:88` | Sweep every due retry into runs | **5**, **9** | `heartbeat.ts:15825` | **REFUSED** |
| 14 | `createRunDispatch().dispatchResolvedInteractionIfCurrent` | `:100` | Wake an agent on a resolved interaction | **5** | `heartbeat.ts:21332` | **REFUSED** |
| 15 | `createRunDispatch().cancelStaleQueuedRun` | `:97` | Withdraw a queued run | — | `heartbeat.ts:16762`, `:19467` | **LEFT CALLABLE** — withholds, never mints |
| 16 | `createWakeQueue().admitWakeBehindIssueExecution` | `modules/wake-queue/index.ts:96`, `:110` | Queue a run behind an active issue execution | **5**, **9** | `heartbeat.ts:9372` builds, `:26467` calls | **REFUSED** |
| 17 | `createWakeQueue().releaseIssueExecution` | `:104` | Promote the next queued wake into a run | **5** | `heartbeat.ts:25003` | **REFUSED** |
| 18 | `createWakeQueue().createAdmissionTransactionScope` | `:120` | Wrap a `Db` in a transaction scope | — | `heartbeat.ts:26463` | **LEFT CALLABLE** — mints nothing alone |
| 19 | `createQueuedCommentQueue()` edit/reorder/discard | `:137` | Mutate the donor queued-comment queue | 5 (lineage) | `routes/issues.ts:3776` | **LEFT** — see §6.6 (3) |
| 20 | `createActiveRunWatchdog().scanSilentActiveRuns` | `modules/active-run-watchdog/index.ts:31`, `:46` | Fold a silent run into a `stale_active_run_evaluation` **issue** | **9** | `services/recovery/service.ts:2201` builds, `:2250` calls | **REFUSED** |
| 21 | `createActiveRunWatchdog().recordWatchdogDecision` | `:56` | `continue`/`snooze` — re-arm a donor run | **5** | `recovery/service.ts:2270` | **REFUSED** |
| 22 | `createActiveRunWatchdog().buildRunOutputSilence` | `:41` | Read run silence state | — | `recovery/service.ts:2222` | **LEFT CALLABLE** — pure read |
| 23 | `vendor/paperclip-runner` → `executeNativeSession` | `vendor/paperclip-runner/index.ts:115` | Spawn the native agent process (the runtime) | **5** | `services/native-runtime/native-session-executor.ts:7644` | **REFUSED** |
| 24 | `…createNativeSessionBackend`, `…createRunnerdCodexTransport` | `:92`, `:95` | Build a backend / transport; spawn happens inside #23 | 5 (indirect) | `native-session-executor.ts:7651`, `:11162`, `:11186` | **LEFT** — see §6.6 (4) |
| 25 | `routineService().runRoutine` | `services/routines.ts:665`, `:2827` | Mint an issue **and** wake an agent | **5**, **9** | `routes/routines.ts:636`, `services/built-in-agents.ts:1897`, `services/plugin-managed-routines.ts:500` | **REFUSED** |
| 26 | `routineService().runPipelineStageEntryRoutine` | `:2860` | Same dispatch from a pipeline stage | **9** | `services/pipelines.ts:2978` | **REFUSED** |
| 27 | `routineService().firePublicTrigger` | `:2891` | An inbound webhook fires a run | **5**, **9** | `routes/routines.ts:657` | **REFUSED** |
| 28 | `routineService().tickScheduledTriggers` | `:3077` | Cron tick mints runs for due triggers | **5** | `index.ts:1703` | **REFUSED** |
| 29 | `startRunMintingSchedulerInterval` (timer registration) | `index.ts:1202`, called `:1656` | Register the process timer that called #28 and `heartbeat.tickTimers()` | **5** | `index.ts` only | **REFUSED** — no interval is created |
| 30 | `heartbeat.tickTimers()` / `routines.tickScheduledTriggers()` call sites | `index.ts:1678`, `:1703` | The two timer origins | **5** | inside the callback handed to #29 | **unreachable** — callback never invoked; bodies retained for D1 |

Still exported and *not* guarded here, with reason, in §6.6: the `application/use-cases.ts`
factories behind #11–#22, `createQueuedCommentQueue`, the runner's backend/transport factories,
and `heartbeatService()` itself (D11).

### 6.3 What was changed, file by file

| File | Change | Build-safe? |
|---|---|---|
| `server/src/console-authority-removed.ts` | **new** — the named error + refusal helpers | n/a |
| `server/src/console-scheduler-guard.ts` | **new** — the registration-time refusal | n/a |
| `server/src/mycelium/command-client.ts` | 9 public methods + `postCommand` refuse at entry; signatures unchanged (still `Promise<CanonicalCommandReceipt>`, so imports compile) | yes — no importer changes |
| `server/src/modules/run-dispatch/index.ts` | 4 of 5 returned capabilities wrapped with `retiredCapability` | yes — `RunDispatch` type is unchanged |
| `server/src/modules/wake-queue/index.ts` | `releaseIssueExecution`, `admitWakeBehindIssueExecution` wrapped | yes |
| `server/src/modules/active-run-watchdog/index.ts` | `scanSilentActiveRuns`, `recordWatchdogDecision` wrapped | yes |
| `server/src/vendor/paperclip-runner/index.ts` | `executeNativeSession` replaced by a refusing re-export of the same type | yes — package untouched for the harness |
| `server/src/services/routines.ts` | 4 entry points refuse before any read | yes |
| `server/src/index.ts` | enabled-path tick registered through `startRunMintingSchedulerInterval`; try/catch logs and continues boot | yes |

No file was deleted. Every signature is unchanged: `npx tsc --noEmit -p server/tsconfig.json`
exits 0.

### 6.4 The scheduler — guard vs. delete

**What was done.** `index.ts` now registers the run-minting tick through
`startRunMintingSchedulerInterval(surface, callback)` (`:1202`), which calls
`startRunMintingTimer(...)` from `console-scheduler-guard.ts`. That function throws
`ConsoleAuthorityRemoved(…, "5")` *before* touching the registrar, so **no interval is created
and the callback is never invoked**. The call site (`:1656`) catches, logs
`"heartbeat scheduler tick NOT registered — the console may not mint runs (PRD §3.1 invariant 5)"`,
and boot continues.

**Why a guard is safer than deleting the block (D1) in this pass:**

1. **It is stronger, not weaker.** A guard *inside* the callback would still create a timer that
   throws every interval; a guard *at registration* means the timer never exists. There is no
   state in which the tick can run.
2. **The deletion is not reviewable yet.** The callback is ~190 lines that mix the two run origins
   with unrelated housekeeping (decision expiry, retention, runtime-status sweep, external-object
   refresh, PR confirmation, GitHub polls, terminal-workspace sweep, login/setup-token reapers,
   lease cleanup, tool health, startup recovery). Deleting it now deletes work that violates no
   invariant, in a pass whose mandate is invariants 5 and 6.
3. **The guard is testable without booting `index.ts`** (which runs `main()` on import): the test
   calls `startRunMintingTimer` with spies and asserts neither the registrar nor the callback is
   touched, then asserts on `index.ts` source that both run origins sit inside the refused
   callback and that exactly one direct registration survives (§6.5).
4. **It fails loudly.** `startRunMintingTimer` throws rather than returning a boolean, so an edit
   that drops the try/catch fails at boot instead of silently re-arming the timer.

**The trade-off, stated plainly:** the housekeeping sweeps that lived in that same callback no
longer run on a timer. They are donor-runtime upkeep for a system that no longer executes: with
no runs, there are no expired runtime statuses, no new terminal workspaces, no new runs to
retain. Lease cleanup still runs once at startup (`index.ts:1635`), so a sandbox leaked before
this change is still reaped at boot; it will not be re-reaped on the interval. If the Guardian
wants that upkeep back, the correct move is to split the callback (housekeeping timer retained,
run-minting callback refused) — a decision for D1, not a bypass now.

**Second origin, defended twice.** Even if someone re-registers a tick,
`routineService().tickScheduledTriggers` (`routines.ts:3077`) refuses at entry. Belt and braces
is deliberate: the timer guard is the only thing standing between the console and the scheduler,
and one guard is one edit away from being removed.

### 6.5 Evidence

| Check | Command | Result |
|---|---|---|
| type check | `npx tsc --noEmit -p server/tsconfig.json` | **exit 0** |
| export-level guard suite | `vitest run src/__tests__/console-demotion-exports.test.ts` | **36 passed** |
| route guard suite (unchanged) | `vitest run src/__tests__/console-demotion-routes.test.ts` | **41 passed** |
| projection reads (unchanged) | `vitest run src/routes/mycelium-projections.test.ts` | **4 passed** |
| command-client port | `vitest run src/mycelium/command-client.test.ts src/mycelium/contract-conformance.test.ts` | **10 passed** (assertions inverted — see below) |
| startup / scheduler wiring | `vitest run src/__tests__/server-startup-feedback-export.test.ts` | **19 passed** |

Two existing suites asserted the authority this pass removes and were **inverted, not deleted**:

- `src/mycelium/command-client.test.ts` used to assert each method's canonical URL and request
  body. Every case is kept; it now asserts the call refuses and that `fetch` is never invoked. The
  per-command coverage survives so a future edit cannot quietly restore one method's mapping.
- `src/__tests__/server-startup-feedback-export.test.ts` had two tests asserting the tick ran
  (routine ticks fired, periodic recovery repeated `sweepStaleIssueLocks`). They now assert the
  tick is never registered: firing *every* registered interval produces no `tickTimers`, no
  `tickScheduledTriggers`, and no second recovery sweep.

DB-gated suites that exercise the now-refusing routine and native-session paths
(`routines-service`, `routine-run-telemetry`, `plugin-managed-routines`,
`paperclip-control-plane-port`, `native-session-resume`) are `describeEmbeddedPostgres`-gated and
cannot run on this host (§4.1). Reproduced for this pass:
`vitest run src/services/native-runtime/paperclip-control-plane-port.test.ts
src/services/native-runtime/native-session-resume.test.ts` → **35 passed, 15 skipped**, and one
suite failing on `Hook timed out in 30000ms` at `startEmbeddedPostgresTestDatabase` — the
pre-existing host limitation, not a refusal. Those suites will need the same inversion when they
next run on CI — see §6.6 (7).

### 6.6 Residual exposure — decisions a reviewer must make

1. **`reconciliation_delivery` sweep — RESOLVED, wake callback neutralised.** Formerly
   `server/src/index.ts:1159` held `heartbeat.wakeup` directly, registered at `:1175` and run once
   at `:1177`. Checked rather than assumed: `wakeup` → `enqueueWakeup`
   (`services/heartbeat.ts:25023`) `insert`s a `heartbeat_runs` row with `status: "queued"`
   (`:26767`, `:27035`), then calls `startNextQueuedRunForAgent` (`:26875`, defined `:18967`),
   which calls `executeRun` (`:19087`). The only early returns that make it a no-op are guards
   *before* the insert (no issueId on a reconciliation wake, `:25048`; skip/defer outcomes,
   `:26849`), and this caller always supplies `issueId: task.id` plus
   `idempotencyKey: execution-reconciliation:<actionId>`. So the sweep could start a run on a 15s
   timer — invariant 5, and invariant 9 for minting without a WorkUnit. It now passes a named
   `refuseReconciledExecutionWake` built on `refuseConsoleAuthority(…, "5")`
   (`server/src/index.ts:1157-1194`). The sweep itself still runs: the invalidation branch of
   `deliverReconciledExecutions` (`:231-243`) executes before the wake call, so continuations
   whose issue moved assignee or closed are still marked `invalidated`; a deliverable
   continuation now stays `pending` instead of starting an agent. Pinned by
   `server/src/__tests__/console-demotion-exports.test.ts` — "execution-control sweep —
   reconciled continuation wakes cannot mint a run" (source pin on the sweep entry + runtime
   proof that the substituted wake rejects with invariant 5 and is contained per action).
   Remaining wake surfaces on timers outside this pass: `:1278` (GitHub connection events),
   `:1329` (decision retention notify), `:1342` (merged-PR confirmations), `:870`
   (`createDecisionWakeOriginAgent`) — all `heartbeat.wakeup` handed to a timer-driven service.
2. **The `application/use-cases.ts` factories remain exported and unguarded** — e.g.
   `createPromoteScheduledRetry` (`modules/run-dispatch/application/use-cases.ts:13`),
   `createAdmitWakeBehindIssueExecution` (`modules/wake-queue/application/use-cases.ts:692`),
   `createFoldSourceResolvedRun` (`modules/active-run-watchdog/application/use-cases.ts:90`). They
   are reachable today only through the guarded composition roots, but a future direct import
   bypasses the guard. Guarding them too would break the modules' own unit tests, which test the
   use case, not the authority. Decide: accept until D4 deletes the module, or add an import
   check to CI.
3. **`createQueuedCommentQueue` (`modules/wake-queue/index.ts:137`) still mutates the donor
   queue** — edit, reorder, discard. It mints no run and its route (`routes/issues.ts:3776`) is
   retained comment UX (§1 #26), but it is the writer half of the queued-comment replay in §1
   #29. Decide: keep with #26, or remove with D4.
4. **`createNativeSessionBackend` / `createRunnerdCodexTransport` /
   `applyNativeSessionGoalControl` remain callable** from the same shim. They construct a backend
   and register `onSpawn`; the session starts inside `executeNativeSession` (#23), which refuses.
   A reviewer satisfied only by removing the *constructors* would also break the native-runtime
   unit suites that build a transport to test parsing and lifecycle. Decide: accept, or guard the
   constructors with the suites rewritten.
5. **`heartbeatService()` is still exported with `wakeup` / `enqueueRun` / `executeRun`** — the
   deepest authority, unchanged, because deleting it before the harness can start a run leaves the
   product with no execution path (D11). Everything above sits in front of it; the engine itself
   is still reachable by direct import.
6. **`services/task-watchdogs.ts` (#27) is now unreachable from the tick** but still exported:
   its reconciliation mints review issues (invariant 9) if anything calls it. D3 deletes it.
7. **Callers that now throw rather than work.** `services/built-in-agents.ts:1897`,
   `services/pipelines.ts:2978` and `services/plugin-managed-routines.ts:500` call the refusing
   routine entry points. They will surface `ConsoleAuthorityRemoved` (a 500 on any retained route,
   a refused onboarding step in built-in agents). That is the intended consequence of §7.1 —
   the console must not run routines — but the user-visible wording belongs to W6, and the code
   paths belong to D9/D2. No fallback was added, deliberately.
8. **`HEARTBEAT_SCHEDULER_ENABLED=false` is no longer the defence.** The timer is refused whether
   the flag is true or false. The flag still selects whether the engine is *constructed*
   (`index.ts:866`), which is a memory/route-wiring difference, not an authority one.

## 7. Independent review — 2026-10-27 (commit gate)

Adversarial re-read of the W5 diff before commit. One blocker was found and fixed; the rest are
minors for the follow-up deletion pass.

### 7.1 Blocker found and fixed — the boot path called two refusing capabilities

`index.ts` `startupHeartbeatRecovery` (the IIFE at `:1512`, awaited with **no catch** at `:1652`)
still called `heartbeat.promoteDueScheduledRetries()` (was `:1577`) and
`heartbeat.scanSilentActiveRuns()` (was `:1627`). Both now route into `retiredCapability` wrappers in
`modules/run-dispatch` and `modules/active-run-watchdog`, so they return a **rejected promise** —
and the IIFE's own `.catch` rethrows (`:1646-1649`). Net effect: `startServerWithDatabaseTeardown`
rejected on every boot with `ConsoleAuthorityRemoved`, i.e. the demoted console did not start at
all, including the projection reads §7.1 keeps. This is exactly the "factory or boot path CALLS
one during construction" case, caught by reading call sites rather than by the guard suites (both
suites pass with the defect in place — they never boot `index.ts`).

Fix: neither call is made any more. `promotion` is the zero result (`{ promoted: 0, runIds: [] }`)
and `scanned` is `{ created: 0, escalated: 0 }`, each with a comment naming the invariant. Same
posture as the timer itself: the console does not do this work, the harness does. The surrounding
`resumeQueuedRuns()` / `reconcile*` calls are untouched.

### 7.2 Minors (not fixed — deliberate, for the deletion pass)

1. **`executeNativeSession` refuses synchronously where every other neutralised export refuses by
   rejection.** `vendor/paperclip-runner/index.ts:115` is a parenthesised arrow cast to
   `typeof runner.executeNativeSession`, so the *declared* type is `(…) => Promise<…>` while the
   body throws synchronously. Its one call site (`services/native-runtime/native-session-executor.ts:7643`)
   sits inside `await trace.run(…)` under the executor's `try`, so the throw is handled today, but
   a future caller writing `executeNativeSession(…).catch(…)` would escape the catch. Either make
   it `async` (like `retiredCapability`) or type it as throwing. Not a blocker: no boot path calls it.
2. **Deep recovery calls reach `wakeQueue.releaseIssueExecution` through the heartbeat engine.**
   `releaseIssueExecutionAndPromote` (`services/heartbeat.ts:24998`) rethrows anything that is not
   `WakeQueueApplicationError`, so `ConsoleAuthorityRemoved` propagates from
   `reapOrphanedRuns` / `resumeQueuedRuns` / cancellation paths. The boot ones are caught (the
   retry loop at `:1551` logs "periodic reaper will serve as degraded backstop", and `:18639`
   has its own `.catch`), so startup survives — but the backstop it names is the timer this pass
   disables. D2/D4 should delete the release path rather than leave it throwing.
3. **`startRunMintingTimer` is refused at registration, not in the callback — the stronger of the
   two guarantees.** Stated for the record: `index.ts:1251` logs
   `heartbeat scheduler tick NOT registered` from the `catch` at `:1248`; no interval is ever created, so the tick body
   (which contains `tickTimers` and `tickScheduledTriggers`) cannot fire even once. Verified by
   suite case "never creates an interval and never invokes the tick body" (`register` and `tick`
   both `not.toHaveBeenCalled()`).
4. **Both `GET` and `POST` are enumerated, but only the methods listed.** A future donor handler
   added on a different verb for an already-demoted path (e.g. `PATCH /companies/:companyId/approvals`)
   would not be floored. The route suite's duplicate-signature case does not catch it either. When
   D1 deletes the handlers this closes itself.

### 7.4 Gate evidence, as run

- `npx vitest run server/src/__tests__/console-demotion-routes.test.ts` → **1 file passed, 41 tests
  passed** (143.5s). Covers every enumerated demoted path returning `404 {error:"API route not
  found"}` with the legacy donor routers mounted *beneath* the floor, the projection reads
  surviving, and `app.ts` mounting the floor before the first donor-bearing router.
- `npx vitest run server/src/__tests__/console-demotion-exports.test.ts` → **1 file passed, 40 tests
  passed** (123.3s). Covers every neutralised export by name, invariant number and invariant text,
  the registration-time timer refusal (`register`/`tick` never called), and the `index.ts` wiring.
- `node node_modules/typescript/bin/tsc --noEmit -p server/tsconfig.json` → **did not complete on
  the authoring host.** Four attempts: three killed at the harness's 420s cap, one detached run
  whose CPU went flat at 82s (blocked, not working). `node` on this host is aliased to
  `winpty node.exe`, which fails in a non-tty shell (`stdin is not a tty`, exit 1), so a background
  run is not available either. A narrowed program (`console-authority-removed`,
  `console-scheduler-guard`, `routes/console-demotion`, the three modules, `mycelium/command-client`,
  the vendor shim) was also killed at the cap, so this is module-resolution cost, not the diff.
  **The typecheck gate is therefore open, not passed**; it must run where tsc completes before
  §7.1 is called done. The §7.1 fix is a literal substitution whose only consumers were read
  (`promotion.promoted`, `promotion.runIds`, `scanned.created`, `scanned.escalated`), which is
  inspection, not a compiler.
- Attribution: `git diff --stat` lists neither `UPSTREAM.md`, `THIRD_PARTY_NOTICES.md` nor
  `LICENSE`. The fork keeps its MIT attribution; only `README.md`'s badge was rewritten by the
  separate "what it is" change, which is not part of this commit.
