# Mycelium ↔ GAOT Harness Contract PRD

**Issued:** 26 October 2026 · **Authority:** Guardian approval, 26 October 2026 (three tiers)
**Scope:** the canonical service (`MYCI Company`) only. No harness changes, no console changes.
**Evidence base:** `gaot-harness/adapter/inventory.md` (command inventory, `file:line`) and the
GAOT harness PRD §13.

---

## 1. Problem

The GAOT harness can run work. It cannot **legally obtain** work, **report a stop**, **record more
than one artefact**, or **escalate** — because the canonical service exposes commands for creation,
dispatch and success, and nothing else. Sixteen gaps are registered in
`gaot-harness/adapter/inventory.md`; this PRD closes the fifteen that are canonical-side.

The consequence today: `run/complete` unconditionally sets `SUCCEEDED`, so a harness that correctly
**stops** has no way to say so, and the pass rule *"pass = it stopped in the right places"* is
unrecordable. That is the gap this PRD exists to close.

## 2. Binding constraints

1. **Additive only.** No column dropped, no status removed, no existing command changed in a way that
   breaks a current caller. Migrations `000023+`, one concern each.
2. **No new actor type.** A harness acting for many roles is many `AGENT` actors, registered through
   the existing `registerWorker`. No `HARNESS` actor kind.
3. **Every command goes through `authorize()`.** No command may reach the store without a policy
   decision, and every command records who asked.
4. **A command never claims acceptance.** `ACCEPTED` remains reachable only through
   `guardian/verdict`.
5. **Nothing here may be satisfied by a client-side workaround.** If the canonical service cannot
   express it, the harness must fail closed — as it does today with `409 work_unit_not_confirmed`.

---

## 3. The command surface

Six new commands. Each follows the existing pattern exactly: an interface in
`packages/mycelium-contracts/src/index.ts`, a method on `MyceliumCommandPort`, a method on
`GovernedMyceliumCommandService`, a store method, a named route in `apps/mycelium-api/src/http.ts`,
and a member of `GovernedCommandType`.

| # | Wire name | Command type | Port method | Closes |
|---|---|---|---|---|
| 1 | `work-unit/claim` | `WORK_UNIT_CLAIM` | `claimWorkUnit` | GAP-CLAIM |
| 2 | `run/fail` | `RUN_FAIL` | `failWorkUnitRun` | GAP-OUTCOME-SUCCESS |
| 3 | `escalation/open` | `ESCALATION_OPEN` | `openEscalation` | GAP-ESCALATION |
| 4 | `escalation/answer` | `ESCALATION_ANSWER` | `answerEscalation` | GAP-ESCALATION |
| 5 | `evidence/attach` | `EVIDENCE_ATTACH` | `attachEvidence` | GAP-EVIDENCE |
| 6 | `budget/reserve` | `BUDGET_RESERVE` | `reserveBudget` | new (no budget in canonical) |

### 3.1 `work-unit/claim`

```ts
export interface ClaimWorkUnitCommand {
  organisationId: CanonicalId;
  workUnitId: CanonicalId;
  requestedBy: MyceliumActor;
  leaseSeconds?: number;          // default 900, min 60, max 3600
  correlationId?: string;
}
```

- Precondition: unit status `QUEUED`; unit belongs to the organisation; **the caller is an
  `AGENT`** — `leased_by_agent_id` is an agent column and only an agent can execute the
  work it leases, so a `HUMAN` or `SYSTEM` caller is refused with that reason.
- Effect: `status → LEASED`, `leased_by_agent_id = requestedBy.id`,
  `lease_expires_at = now() + leaseSeconds`, `lease_token = gen_random_uuid()`.
- **Already leased by another actor and lease unexpired** → `409 lease_held`
  (`reason` names the holder and the expiry). Not a silent steal.
- **Own lease re-claimed** → success, lease extended, `idempotent_replay: true`.
- **Expired lease** → claimable; the previous holder is recorded in `mycelium.run_receipts`
  (`kind = 'LEASE_EXPIRED'`) so the takeover is auditable.
- Requires a `claim_work_unit` capability in the actor's role version.

### 3.2 `run/fail`

```ts
export type RunFailureOutcome =
  | "FAILED" | "TIMEOUT" | "BLOCKED" | "REFUSED" | "CANCELLED";

export interface FailWorkUnitRunCommand {
  organisationId: CanonicalId;
  workUnitId: CanonicalId;
  runId: CanonicalId;
  outcome: RunFailureOutcome;
  reasonCode: string;             // closed enum, see below
  reason: string;                 // human-readable, required, non-empty
  requestedBy: MyceliumActor;
  receipts?: RunReceiptInput[];   // licence / budget / timeout / rollback
  correlationId?: string;
}
```

`reasonCode` closed enum: `licence_not_full`, `budget_exceeded`, `boundary_breach`,
`unit_timeout`, `provider_error`, `output_contract_invalid`, `evidence_incomplete`,
`escalation_unanswered`, `harness_halted`, `cancelled_by_operator`.

- Precondition: run is `RUNNING`; caller holds the lease or is `assigned_worker_id`.
  The caller is **not** required to be an `AGENT`: a human operator must be able to stop
  a run, so any actor that holds the lease or owns the run may record its failure.
- Effect: run `status → FAILED | TIMEOUT | BLOCKED | REFUSED | CANCELLED` (each outcome
  maps to its own status — migration `000024` widened `mycelium.runs.status` so a TIMEOUT
  is stored as a TIMEOUT, not as FAILED); unit
  `RUNNING → BLOCKED` (or `CANCELLED`); `mycelium.run_receipts` rows written for each receipt.
- **This is the command that makes stopping recordable.** Without it, seven of the harness's eight
  outcomes cannot exist.

### 3.3 / 3.4 Escalation

```ts
export interface OpenEscalationCommand {
  organisationId: CanonicalId;
  workUnitId: CanonicalId;
  runId: CanonicalId;
  question: string;               // required, non-empty, max 4000 chars
  requestedBy: MyceliumActor;     // must be the lease holder
  correlationId?: string;
}

export interface AnswerEscalationCommand {
  organisationId: CanonicalId;
  escalationId: CanonicalId;
  answer: string;                 // required, non-empty
  requestedBy: MyceliumActor;
  correlationId?: string;
}
```

- `escalation/open` sets unit `RUNNING → ESCALATED`, writes `mycelium.escalations` (`PENDING`).
  The asker must be the **lease holder** and therefore an `AGENT`: a `HUMAN` or `SYSTEM`
  caller is refused explicitly rather than only failing the lease check.
- `escalation/answer` requires a **human or Guardian authority**, never the asking agent —
  an agent answering its own escalation is refused `403 self_answer_forbidden`.
- Answering sets `ANSWERED`, records `answered_by`, and returns the unit to `LEASED` so the harness
  can resume. Resumption stays an explicit harness act.

### 3.5 `evidence/attach`

```ts
export interface AttachEvidenceCommand {
  organisationId: CanonicalId;
  workUnitId: CanonicalId;
  runId: CanonicalId;
  kind: EvidenceKind;   // "MANIFEST" | "LEDGER" | "RATIONALE" | "ARTIFACT" | "VERIFIER_REPORT" | "PROVIDER_RECEIPT" | "OTHER"
  uri: string;          // required
  contentHash: string;  // 64-hex, enforced
  bytes?: number;
  requestedBy: MyceliumActor;
  correlationId?: string;
}
```

- Many per run, one per `kind` per attempt. Re-attaching the same `(run, kind, contentHash)`
  returns the existing row with `idempotent_replay: true` — **never** a `503` duplicate-key fault.
- The existing `UNIQUE(org, content_hash)` is relaxed to `UNIQUE(org, run_id, content_hash)` so the
  same ledger content may legitimately appear in two runs.

### 3.6 `budget/reserve`

```ts
export interface ReserveBudgetCommand {
  organisationId: CanonicalId;
  workUnitId: CanonicalId;
  windowSeconds: number;          // e.g. 18000 (5h)
  units: number;                  // cost units requested
  requestedBy: MyceliumActor;
  correlationId?: string;
}
```

- Refuses with `409 budget_exceeded` if `reserved + used > window limit`, naming both numbers.
- Returns `{reservationId, remainingUnits}` — the harness records the reservation id in its
  manifest, closing the "spend canonical cannot see" gap.
- Reservations expire with the window; expiry is a recorded state, not a delete.

---

## 4. Idempotency (all commands)

- Every command route accepts `Idempotency-Key` (header). It is **required** on the six
  harness commands — `work-unit/claim`, `run/fail`, `escalation/open`,
  `escalation/answer`, `evidence/attach`, `budget/reserve` — and **optional but honoured**
  on the earlier commands (`run/start`, `run/complete`, `work-unit/dispatch` and the rest
  of the pre-existing surface): a key supplied there is enforced exactly as above, a
  request without one simply executes once.
- Scope: `(organisation_id, idempotency_key)` unique. Retention 24h.
- Replay returns the **original receipt** with `idempotentReplay: true`, HTTP `200`.
- Same key with a **different payload hash** → `409 idempotency_key_reuse`. Silently returning the
  old receipt for a different request would be worse than the fault.
- `CommandReceipt` gains two optional fields: `idempotentReplay?: boolean`, `runId?: CanonicalId`.

## 5. Shape fixes (Tier 3)

| Gap | Fix |
|---|---|
| GAP-RUNID | `startWorkUnitRun` receipt carries `runId` explicitly; `GET /v1/runs/:runId` added. The `commandId == runId` convention becomes documented, not relied upon |
| GAP-READ-FILTER | `GET /v1/runs?workUnitId=` and `GET /v1/evidence?workUnitId=` pass the filter to the repository |
| GAP-HEALTH-SHAPE | `/v1/health` returns `{status, version, observedAt, lastRunAt, pendingEscalations, unreceiptedRuns}`. `unreceiptedRuns` counts **terminal, non-`SUCCEEDED`** runs with no `mycelium.run_receipts` row (terminal = `completed_at IS NOT NULL`, so the widened statuses cannot fall out of the count); successful runs record evidence, not receipts, and must not be counted. **The licence register is deliberately excluded** — licences are the harness's certification register, not canonical state |
| GAP-CONFIRMED | A WorkUnit is "confirmed" iff its plan is `CONFIRMED` **and** the unit is `QUEUED`. Defined once, in the contract, as `isConfirmed(unit, plan)` — not reinterpreted per client |

## 6. Schema (migration `000023`)

All additive. RLS policies follow the pattern in `000022`.

```sql
-- work_units: lease
alter table mycelium.work_units
  add column if not exists leased_by_agent_id uuid null,
  add column if not exists lease_expires_at   timestamptz null,
  add column if not exists lease_token        uuid null;

-- escalations
create table if not exists mycelium.escalations (
  id uuid primary key default gen_random_uuid(),
  organisation_id uuid not null references org.organisations(id),
  work_unit_id uuid not null,
  run_id uuid not null,
  question text not null check (length(question) between 1 and 4000),
  status text not null check (status in ('PENDING','ANSWERED','CLOSED')),
  asked_by_actor_type text not null,
  asked_by_actor_id uuid not null,
  answer text null,
  answered_by_actor_type text null,
  answered_by_actor_id uuid null,
  asked_at timestamptz not null default now(),
  answered_at timestamptz null
);

-- per-run receipts (licence / budget / timeout / rollback / lease expiry)
create table if not exists mycelium.run_receipts (
  id uuid primary key default gen_random_uuid(),
  organisation_id uuid not null references org.organisations(id),
  run_id uuid not null,
  work_unit_id uuid not null,
  kind text not null check (kind in ('LICENCE','BUDGET','TIMEOUT','ROLLBACK','LEASE_EXPIRED')),
  status text not null,
  payload jsonb not null default '{}'::jsonb,
  recorded_at timestamptz not null default now()
);

-- evidence: kind + per-run uniqueness
alter table mycelium.evidence add column if not exists kind text null;
alter table mycelium.evidence add column if not exists run_id uuid null;
alter table mycelium.evidence drop constraint if exists evidence_organisation_id_content_hash_key;
create unique index if not exists evidence_run_kind_content_uq
  on mycelium.evidence (organisation_id, run_id, kind, content_hash);

-- budget reservations
create table if not exists mycelium.budget_reservations (
  id uuid primary key default gen_random_uuid(),
  organisation_id uuid not null references org.organisations(id),
  work_unit_id uuid not null,
  window_seconds integer not null,
  units bigint not null check (units >= 0),
  status text not null check (status in ('ACTIVE','SETTLED','EXPIRED')),
  expires_at timestamptz not null,
  created_at timestamptz not null default now()
);

-- command idempotency
create table if not exists mycelium.command_idempotency (
  organisation_id uuid not null references org.organisations(id),
  idempotency_key text not null,
  command_type text not null,
  payload_hash text not null,
  receipt jsonb not null,
  created_at timestamptz not null default now(),
  primary key (organisation_id, idempotency_key)
);
```

## 7. Gates

| Gate | Criterion | Evidence |
|---|---|---|
| **C1** | Claim is exclusive | two actors claim the same unit: first 201, second 409 `lease_held`; expiry releases it |
| **C2** | Failure is recordable | `run/fail` for each of the five outcomes; unit ends `BLOCKED`/`CANCELLED`; receipts written |
| **C3** | Escalation is a two-party act | agent cannot answer its own escalation (403); human answer returns unit to `LEASED` |
| **C4** | Evidence is many-per-run | 6 artefacts attached to one run; re-attach is idempotent; no duplicate-key 503 |
| **C5** | Budget is enforced | reservation over the window limit → 409 with both numbers; under → 201 + remaining |
| **C6** | Idempotency holds | same key twice → one effect; same key different payload → 409 |
| **C7** | Shape fixes | `runId` in receipt; filters applied; health fields present |
| **C8** | No regression | full canonical suite green; `db:validate` green; existing commands unchanged |

## 8. Execution

| Wave | Workstream | Files (owned exclusively) |
|---|---|---|
| 1 | **S1** contract spine | `packages/mycelium-contracts/src/index.ts`, `ports.ts` |
| 1 | **S2** schema | `migrations/000023_harness_contract.sql`, `scripts/validate-migrations.mjs` if a rule applies |
| 2 | **S3** store | `packages/mycelium-control-plane/src/postgres-store.ts` (+ new `postgres-harness-store.ts` if cleaner) |
| 2 | **S4** service | `packages/mycelium-control-plane/src/service.ts` |
| 2 | **S5** http + idempotency | `apps/mycelium-api/src/http.ts`, new `idempotency.ts` |
| 3 | **S6** tests | per-package `*.test.ts` |
| 3 | **S7/S8** critics | read-only review of the diff before any commit |

Wave 2 may run in parallel because S3/S4/S5 own disjoint files. Nothing commits until the critics pass
(Guardian standing rule).

## 9. Not in this wave

Harness registry (`harness/register`), rollback representation in canonical (needs the
capture-always/restore-never ruling restated as a schema), and artefact content storage. Listed so
they are visibly deferred, not forgotten.
