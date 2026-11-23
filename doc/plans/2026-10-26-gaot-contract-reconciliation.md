# GAOT ⇄ Mycelium contract reconciliation — P0.1

**Date:** 26 October 2026
**Phase:** P0 of `doc/plans/2026-10-26-gaot-realisation-prd.md` (requirements approved by the Guardian 2026-10-26)
**Status:** Analysis complete. The contract change it recommends is **not yet made** — it needs the
Guardian decisions in §5.

This is the "compare and reconcile through one reviewed versioned contract change" step that
`doc/plans/2026-10-26-gaot-completion-prd.md` §"Source baseline and contract reconciliation"
demands before any command route is connected.

---

## 1. Three surfaces, three different command lists

| Surface | Path | Declares |
|---|---|---|
| Contract | `packages/mycelium-contracts/src/index.ts` — `MyceliumCommandPort` | 12 commands |
| GAOT client | `server/src/mycelium/command-client.ts` | 1 method, **not in the contract** |
| Mycelium server | `"MYCI Company- Copy"/apps/mycelium-api/src/http.ts` — `handleCommand` | 8 routes, **4 of which map to the contract** |

### 1.1 Command matrix

| Contract command | Server route | GAOT client | Verdict |
|---|---|---|---|
| `previewIntent` | — | — | **Missing both sides** |
| `confirmIntent` | `POST /v1/commands/intent` (creates) | — | Naming and semantics differ; no preview/confirm pair |
| `previewExecutionPlan` | — | — | **Missing both sides** |
| `confirmExecutionPlan` | `POST /v1/commands/plan/confirm` | — | Server implemented, contract-shaped only |
| `previewDispatch` | — | — | **Missing both sides** |
| `dispatchWorkUnit` | `POST /v1/commands/work-unit/dispatch` | — | Server implemented, no client |
| `submitGuardianReview` | `POST /v1/commands/guardian/verdict` | — | Server implemented, no client |
| `pauseCompany` | — | — | **Missing both sides** |
| `resumeCompany` | — | — | **Missing both sides** |
| `pauseWorker` | — | — | **Missing both sides** |
| `resumeWorker` | — | — | **Missing both sides** |
| `createIntentFromRoutine` | — | — | **Missing both sides** |
| *(not in contract)* | `POST /v1/commands/critic/review` | — | **Contract omits a canonical governance command** |
| *(not in contract)* | `POST /v1/commands/goal/create` | — | Goal commands absent from the port |
| *(not in contract)* | `POST /v1/commands/goal/update` | — | Goal commands absent from the port |
| *(not in contract)* | `POST /v1/commands/goal/achieve` | — | Goal commands absent from the port |
| *(not in contract)* | — | `createWorkUnit` → `POST /v1/commands/work-unit/create` | **Phantom: no server route, no port method** |

Counts: contract 12 · server 8 · client 1 · **commands present on all three surfaces: 0**.

### 1.2 Read matrix

| Contract `MyceliumReadPort` (19) | Server route | GAOT client method |
|---|---|---|
| `getPortfolio` | — | — |
| `getCompany` | `GET /v1/companies/:id` | `getCompany` |
| `getOrganisation` | — | — |
| `listWorkers` | — | `listWorkers` |
| `getWorker` | — | — |
| `listGoals` | `GET /v1/companies/:id/goals` | `listGoals` |
| `listIntents` / `getIntent` | — | — |
| `getExecutionPlan` | — | — |
| `listWorkUnits` | `GET /v1/companies/:id/work-units` | `listWorkUnits` |
| `getWorkUnit` | — | — |
| `listRuns` / `getRun` | — | `listRuns` |
| `listGuardianDecisions` | — | — |
| `listEvidence` | `GET /v1/companies/:id/evidence` | `listEvidence` |
| `listMemory` | — | — |
| `getAuthority` | — | — |
| `getCosts` | — | `listCosts` |
| `listActivity` | — | `listActivity` |

Server implements 5 read endpoints; the GAOT client calls 9; **four calls the client makes
(`workers`, `runs`, `activity`, `costs`) will return 404 today**, because
`server/src/routes/mycelium-projections.ts` mounts them but the Mycelium server has no handler.

---

## 2. What this proves

1. The contract was written **ahead of** both implementations and never reconciled against either.
   It is a design artefact, not an agreement.
2. The one command GAOT implemented is the one nobody else has. Connecting it today would fail at
   the first call — which is why the prior PRD keeps it unmounted, and why that is correct for now.
3. The contract is **also incomplete**: it omits `critic/review`, which
   `doc/genesis/GUARDIAN-GOVERNANCE.md` requires ("Critic review is independent, and final
   acceptance requires an explicit Guardian verdict"). A port without a critic step cannot express
   the governance it claims to transport.
4. Names drift on both sides: contract says `@genesis/mycelium-contracts`, package is
   `@genesisholdings/mycelium-contracts`, stale build output in `server/dist/` still says
   `@genesis/…`.

---

## 3. Recommended contract change (one reviewed version bump, 0.1.0 → 0.2.0)

**Add**
- `submitCriticReview(request: CriticReviewRequest): Promise<CriticReview>` — the server already
  implements it and governance requires it.
- `createGoal`, `updateGoal`, `achieveGoal` — the server already implements them and the read port
  already exposes goals; a goal the operator can see but never change is an inconsistency.
- `createWorkUnit(request: CreateWorkUnitRequest): Promise<WorkUnitView>` — the operation GAOT
  actually needs, with a server counterpart, replacing the phantom client method.

**Keep, and name exactly as the server names them**
- `dispatchWorkUnit`, `submitGuardianReview`, `confirmExecutionPlan` (server path
  `plan/confirm`).

**Defer behind a later version, with the client method absent rather than stubbed**
- `previewIntent`, `confirmIntent`, `previewExecutionPlan`, `previewDispatch`, `pauseCompany`,
  `resumeCompany`, `pauseWorker`, `resumeWorker`, `createIntentFromRoutine`.
  Rationale: no server implementation exists, and PRD §0 forbids a stub that returns success.

**Read port**
- Keep 19 methods as the target.
- The server must implement `workers`, `runs`, `activity`, `costs` before the GAOT client calls
  them; until then GAOT must fail closed and show `unavailable`, never an empty list that reads as
  "no work".

**Transport**
- One name, one version. Neither side may carry a local copy of a contract type
  (PRD R2, gate G2).

---

## 4. Sequence (unchanged from P0, now specific)

1. Guardian decides §5 below.
2. One PR per side, both referencing this document and the same contract version.
3. Conformance test added to GAOT: enumerate client methods and server routes, assert both are a
   subset of the contract and that every contract command has a handler and a client.
4. Only then connect a route — and the first route connected is `createWorkUnit`, because it is the
   only command whose authority requirements are already exercised by the A-gate rehearsals.

---

## 5. Decisions (Guardian, J.7) — recorded 26 October 2026

| # | Decision | Ruling | Consequence |
|---|---|---|---|
| 1 | Published contract package name | **`@genesis/mycelium-contracts`** (RESOLVED) | GAOT renames its package, dependency and four shim imports; no doc changes needed — every governing doc already uses this name |
| 2 | Canonical MYCI repository name and location | **`genesis/myci`** (RESOLVED) — promote the recovered 48,749 lines; archive `"MYCI Company- Copy"` | AD-4 satisfied; GAOT pins `genesis/myci` by SHA. Promotion is a separate, confirmed operation — it moves 1,216 files and retires a working directory |
| 3 | Does GAOT get a WorkUnit-creation command? | **Intent-first (RESOLVED, Guardian 26 Oct 2026: "B")** — a WorkUnit exists only because a confirmed plan produced it; `createWorkUnit` is deferred in the contract, not deleted | GAOT never originates work (invariant I4). P4 must implement `previewIntent`/`confirmIntent`/`previewExecutionPlan`/`confirmExecutionPlan` before the operator has any entry point. Revisit only if ad-hoc creation proves operationally necessary, as a version bump |

All three decisions are now resolved. The contract change may proceed without further authority.

---

## 6. P0.1 execution record — package rename (Decision 1, done)

| Step | Result |
|---|---|
| `packages/mycelium-contracts/package.json` name | `@genesis/mycelium-contracts` |
| `server/package.json` dependency | `@genesis/mycelium-contracts: workspace:*` |
| Four shim imports (`server/src/mycelium/{read,command,event,health}.ts`) | Repointed |
| Workspace relink | `pnpm install --offline --ignore-scripts` → 51.2s, "Already up to date"; `server/node_modules/@genesis/mycelium-contracts` → `packages/mycelium-contracts`; old `@genesisholdings` scope gone; one lockfile reference updated |
| Contract package typecheck | PASS (`tsc --noEmit`, exit 0) |
| Mycelium test suite | 21 of 22 pass. `issue-mutation-guard.test.ts` timed out at its 15s default; re-run at `--testTimeout=60000` **passes in 43.9s** — an embedded-Postgres cold-boot timeout on this host, not a regression. Pre-existing; the suite's default timeout is too low for that test |

**Not done in P0.1, deliberately:** the version bump to 0.2.0 and the command additions
(`submitCriticReview`, goal commands) are the next step, because they change behaviour and need the
conformance test to exist first. `server/src/mycelium/command-client.ts` remains untracked and
unmounted; under Decision 3 its `createWorkUnit` is deferred, so it is deleted at P4 rather than
kept as a phantom. It must not acquire a route before then.

---

## 7. P0.2 — drift guard landed (commit `6e9449343`)

The disagreement in §1 can no longer change silently:

- `MYCELIUM_COMMAND_NAMES` is now a runtime tuple in the contract package, with a compile-time
  exhaustiveness type (`COMMAND_MANIFEST_IS_EXHAUSTIVE`) that makes any port method missing from
  the manifest — or any extra name — a `tsc` error.
- `server/src/mycelium/contract-conformance.test.ts` asserts the recorded baseline: the 12 contract
  commands, the one phantom client method, the four contract→server mappings, the eight
  unimplemented commands and the four orphan server routes. **6 of 6 pass; `tsc --noEmit` exit 0.**
- Verified alongside: contracts typecheck clean, server typecheck clean, no behaviour change.

Editing any surface without updating the baseline now fails CI, and updating the baseline without
updating this document is the only way to hide a gap — which is why the test's header names it.

## 8. New blocking finding — the wire field is `organisationId`, the contract says `companyId`

Every command body on the server is read with `requiredBodyString(body, "organisationId")`
(`"MYCI Company- Copy"/apps/mycelium-api/src/http.ts:74`). The GAOT client sends `organisationId`
(`server/src/mycelium/command-client.ts`), which is why the A5–A9 rehearsals worked. But **every
type in the contract package names the field `companyId`** — `CreateWorkUnitCommand`,
`GuardianReviewRequest`, `DispatchRequest`, `ConfirmPlanRequest` and the rest.

Consequences:

1. Any implementation written from the contract types — the natural thing to do — sends `companyId`
   and is rejected `400 invalid_command_body` with no obvious cause.
2. The contract and the wire disagree on the name of the single field that scopes every command to
   a company, which is the kind of mismatch that turns into a cross-tenant defect if someone
   "fixes" it on one side only.

This was resolved in contract **0.2.0** the way the evidence pointed: every command request type now
carries `organisationId`, matching the server, the GAOT client and the A-gate rehearsals. `companyId`
survives only in read views, where the canonical projection genuinely names a company.

---

## 9. 0.2.0 landed, and the two services are talking (26 October 2026)

| Change | Result |
|---|---|
| Contract 0.2.0: `organisationId` on every command request | GAOT client, server and contract now agree on the scoping field |
| `submitCriticReview` + `createGoal`/`updateGoal`/`achieveGoal` added to the port | 16 commands declared; 8 have a server route and a client method |
| Client: 8 named methods, one route table, base-URL normalisation | Wire test asserts path and body for all 8; 5 client tests pass |
| Conformance ratchet rewritten for stage 2 | 7 tests pass; "present on all three surfaces" is now 8, not 0 |
| Server typecheck | `tsc --noEmit` exit 0 |
| Live two-service round trip | GAOT `/api/mycelium/health` → `200 live`; GAOT rendered canonical company `Genesis Holdings` with Mycelium's `sourceHash` and version |
| Command transport | `503 command_transport_unavailable` until actor auth is configured — correct fail-closed |

Evidence and exact commands: `doc/genesis/BUILD-AND-RUN.md` §6.

---

## 10. Still two packages with one name (RESOLVED 26 Oct 2026 — staged)

The rename made the *name* right, not the *package*. Two different packages both called
themselves `@genesis/mycelium-contracts`:

| Owner | Version | Shape |
|---|---|---|
| `GAOT/packages/mycelium-contracts` | `0.2.0` | `MyceliumReadPort`, `MyceliumCommandPort`, `CompanyView`, `WorkUnitView`… |
| `MYCI Company/packages/mycelium-contracts` | `0.1.0` | `GaotReadPort`, `GaotCompanyView`, `GaotWorkerView`, `GaotHealthPort`… plus a partial `Mycelium*` set |

**Guardian ruling:** the canonical service owns the wire contract.

**Executed:** the canonical package's source is now vendored verbatim at
`packages/mycelium-contracts/src/canonical/` (from `genesis-myci-baseline-2026-10-26`) and exported as
a namespace:

```ts
export * as Canonical from "./canonical/index.js";
```

Consumers write `Canonical.MyceliumCommandPort`, `Canonical.CommandReceipt`,
`Canonical.CompanyView`. The surface guard reports **60 exports, 1 added, 0 removed** — GAOT's
existing vocabulary is still exported, so nothing was deleted to achieve the decision.

**Why staged rather than replaced.** A straight replacement would have deleted 39 identifiers that
only exist on the GAOT side, which the Guardian explicitly forbade. The namespace gives the canonical
contract primacy without a destructive single step: the unprefixed types are now legacy, and each is
removed when its last consumer moves to `Canonical.*`. The guard fails on any removal, so that
migration cannot silently drop a name.

**Remaining:** point GAOT's runtime consumers (the four type-only shims, the read client's inline
projection types, and the conformance ratchet) at `Canonical.*`, then delete the legacy set in one
reviewed change with the guard's baseline updated deliberately.

---

## 11. Command authority bootstrap does not exist (open — blocks G10)

Reads are live. Writes are refused, and the reason is not a bug in GAOT:

```
POST :3200/v1/commands/goal/create  →  503 command_transport_unavailable
```

`apps/mycelium-api/src/main.ts` builds `commandPort` and `actorAuthenticator` only when
`SUPABASE_JWT_SECRET` (32+) or a JWKS URL is present, so with no auth config every command route
short-circuits before it even reads the actor header.

Configuring the secret is the easy part. The chain behind it is:

1. `SupabaseActorAuthenticator.authenticate` (HS256, `sub` + `exp`) resolves a HUMAN actor through
   `identity.users.auth_subject` with `status = ACTIVE`.
2. `PolicyEngineCommandAuthorizer.authorize` resolves the actor's role via
   `mycelium.actor_role_assignments` → `roles.role_versions`, and denies with
   "actor has no proven role authority in this organisation" if either is missing.
3. It then needs `loadPolicyContext` to return a supplement, and the policy engine evaluates the
   command against the role's `capabilities[]`
   (`PolicyEngineCommandAuthorizer`, `packages/mycelium-control-plane/src/policy-authorizer.ts`).

**The blocker:** nothing in the repository creates step 2 or 3. `packages/database/src/seed.ts`
creates one `identity.users` row and a set of mock tool capabilities — no role specs, no role
versions, no assignments. And `roles.role_versions.specification` must satisfy the strict
`roleVersionSpecSchema` in `packages/role-factory/src/schema.ts` (identity, mission, scope,
responsibilities, objectives, reporting, delegation, capabilities, authority, approvals, budget,
knowledge, communication, escalation, operatingPrinciples, prohibitedActions, runtime,
outputRequirements) — a genuine governance artefact, not test data.

So the next step is a **RoleSpec for the Guardian**, authored once, compiled through
`role-factory`'s compiler, persisted, and assigned. Injecting a hand-made row would produce a role
whose capabilities the policy engine never validated — a false green on the exact gate (G10) that is
supposed to prove authority is real. That is why this stops here rather than continuing.

Deliverable when it is built: `scripts/bootstrap-actor.ts` in the canonical repo, plus a JWT mintage
step, then `goal/create` → `guardian/verdict` driven from GAOT with receipts.
