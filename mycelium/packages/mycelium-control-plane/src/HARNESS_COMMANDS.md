# Harness contract commands — store and service contract

Authority: `docs/2026-10-26-harness-contract-prd.md` §3–§5.
Code: `service.ts` (validate → `authorize()` → store), `postgres-store.ts` (one
transaction per command), `harness-rules.ts` (the shared bounds), `errors.ts`.

Status mapping matters more than signatures here: `CommandDeniedError` is HTTP
**403**, `CommandPreconditionError` is HTTP **409** (`apps/mycelium-api/src/http.ts`).
Both are thrown from inside the store transaction, so a refusal rolls back and
leaves **no** partial lease, receipt, escalation, evidence row, or reservation.

Every command: `POST /v1/commands/<wire name>`, `Idempotency-Key` handled by the
HTTP layer (§4). The key is **required** on these six commands and optional-but-honoured
on the earlier surface (`run/start`, `run/complete`, `work-unit/dispatch`, …).
Governed command type recorded in the policy decision.

| Command | Wire | Governed type | Policy semantics | Required capability |
|---|---|---|---|---|
| `claimWorkUnit` | `work-unit/claim` | `mycelium.work-unit.claim` | `ClaimWorkUnit` | `work_unit.claim` (AGENT only) |
| `failWorkUnitRun` | `run/fail` | `mycelium.run.fail` | `FailWorkUnitRun` | `run.fail` |
| `openEscalation` | `escalation/open` | `mycelium.escalation.open` | `OpenEscalation` | `escalation.open` (AGENT only) |
| `answerEscalation` | `escalation/answer` | `mycelium.escalation.answer` | `AnswerEscalation` | `escalation.answer` (non-AGENT only) |
| `attachEvidence` | `evidence/attach` | `mycelium.evidence.attach` | `AttachEvidence` | `evidence.attach` |
| `reserveBudget` | `budget/reserve` | `mycelium.budget.reserve` | `ReserveBudget` | `budget.reserve` |

Each semantic is registered in `packages/policy-engine/src/capability-keys.ts`, which
pairs it with the capability key and the actor-type rule above. A role version that does
not carry the capability is **denied** (`CAPABILITY_NOT_GRANTED`) — the grant is not
inherited from `ExecuteAssignedWork`, from an authority flag, or from being ACTIVE.

Service-level validation runs **before** `authorize()`; nothing reaches the store
without an `ALLOW`. The service returns a `CommandReceipt` (contract type) with the
command's own result attached; the field names below are what the HTTP layer can read.

---

## 1. `claimWorkUnit` — PRD §3.1

Store signature:
```ts
claimWorkUnit(input: ClaimWorkUnitCommand): Promise<StoredLeaseReceipt>
```

Preconditions (in the locked transaction, `select … for update` on the unit):
- caller is an `AGENT` → else 409 `claim requires an AGENT actor; HUMAN actors cannot hold a
  work-unit lease`. `leased_by_agent_id` is an agent column and only an agent can execute the
  work it leases; `run/start` has the same rule, `run/fail` deliberately does not
- unit exists in the organisation → else 409 `work unit does not belong to this organisation`
- `status ∈ {QUEUED, LEASED}` → else 409 `work unit is <status>; only QUEUED work may be claimed`
- `assigned_worker_id IS NOT NULL` → else 409 `unassigned: work unit has no assigned worker;
  dispatch it before claiming` (a claim on undispatched work would lease a unit that can never be
  started, because dispatch is what writes `role_version_id`)
- if `LEASED` by **another** actor with an unexpired lease → 409
  `lease_held: <holderId> until <isoExpiry>` (never a silent steal)
- assigned to **another** worker that has never been leased (or whose lease has expired) → 409
  `lease_assigned: work unit is assigned to <id>; only the assigned worker may claim it before its
  lease expires`. An expired lease of the assigned worker *is* claimable — that is the recorded
  takeover; a unit nobody has leased yet is not. This is the difference between a takeover and a theft
- the unit's open run belongs to **another** worker → 409 `run_in_flight: run <id> is RUNNING for
  worker <id>; only that worker may hold this unit's lease` (a revived-but-expired lease must not
  hand a rival work it can neither resume nor stop)
- `leaseSeconds` default 900, `60 ≤ n ≤ 3600` (409 otherwise)

Effects (all in one transaction):
- `status = 'LEASED'`, `leased_by_agent_id = requestedBy.id`, `lease_token = new uuid`,
  `lease_expires_at = now() + leaseSeconds`, `version += 1`
- **own unexpired lease re-claimed** → success, lease extended, `idempotentReplay: true`
- **expired lease of another actor** → takeover, plus one `mycelium.run_receipts` row
  `kind='LEASE_EXPIRED', status='EXPIRED'`, payload
  `{workUnitId, previousHolderId, leaseExpiredAt, attributedTo: "run"|"work_unit"}`.
  `run_id` is the unit's most recent run; if the expired holder never started a run the
  work unit's id is used and `attributedTo = "work_unit"` says so (the column is NOT NULL).
- audit/outbox event `mycelium.work-unit.claimed`

Returns: `commandId`, `canonicalVersion`, `acceptedAt`, plus
`leaseToken`, `leaseExpiresAt` (ISO), `workUnitStatus`, `idempotentReplay`.

The `claim_work_unit` capability of PRD §3.1 is enforced as `work_unit.claim` in the
role version (`packages/policy-engine/src/capability-keys.ts`; the registry convention is
`<resource>.<verb>`, so the PRD's snake_case name is the same capability under the
registry's spelling). An AGENT whose role version does not grant it is denied
`CAPABILITY_NOT_GRANTED`, and a non-AGENT caller is denied `ACTOR_TYPE_NOT_PERMITTED`
before the capability is read.

## 2. `failWorkUnitRun` — PRD §3.2

```ts
failWorkUnitRun(input: FailWorkUnitRunCommand): Promise<StoredRunFailureReceipt>
```

Validation: `outcome ∈ {FAILED,TIMEOUT,BLOCKED,REFUSED,CANCELLED}`,
`reasonCode ∈ RUN_FAILURE_REASON_CODES` (10 values), `reason` non-empty,
`receipts[].kind ∈ {LICENCE,BUDGET,TIMEOUT,ROLLBACK}` with non-empty `status`.

Preconditions:
- run exists for this `(org, workUnitId, runId)` → else 409
- `run.status = 'RUNNING'` → else 409 `run is <status>; only a RUNNING run may record a failure`
- unit `∈ {RUNNING, ESCALATED}` (an escalation does not stop the run)
- **an `AGENT` caller stops work only under the lease it can prove it holds** — the token, not the
  actor id:
  - `leased_by_agent_id = caller.id` → else 409 `lease_required: <id> does not hold the lease on
    <workUnitId>`
  - the body carries that lease's `leaseToken` → else 409 `lease_token_required: run/fail must
    present the live leaseToken issued by work-unit/claim`; a token that is not the live one → 409
    `lease_token_mismatch: run/fail presented a lease token that is not the live token on this work
    unit`. After an expiry and a takeover both the holder column and the token have moved on, so a
    revoked holder that still knows its own id is refused
  - `runs.worker_id = caller.id` → else 409 `run_worker_mismatch: run <id> is executed by worker <id>`
- **a `HUMAN` or `SYSTEM` caller needs no lease and no token**: a stuck run must always be
  stoppable. (An earlier draft also admitted the `assigned_worker_id` and the run's own worker
  without the lease; that allowance is gone — being named on the unit proves nothing about who
  holds it now.)
- lease **liveness** is deliberately not required: the lease may lapse under a long run, and the
  worker still executing it must still be able to record that it stopped

Effects: run `status` → the outcome itself (`FAILED`, `TIMEOUT`, `BLOCKED`, `REFUSED` or
`CANCELLED`), `completed_at` set; unit → `BLOCKED` (or `CANCELLED`); **the unit's lease is ended**
(`leased_by_agent_id`, `lease_expires_at`, `lease_token` all NULL — a stopped run's token must not
survive to authorise anything else); one `run_receipts` row per supplied receipt; a `TIMEOUT` receipt
is added when `outcome = TIMEOUT` and the caller supplied none; every `PENDING` escalation on the
unit → `CLOSED` with `answer = 'CLOSED: run stopped (<OUTCOME>/<reasonCode>): <reason>'` and
`answered_by_*` = the caller (a stopped run can never answer its own escalation, and left `PENDING`
it would be unanswerable for ever while still counting in `pendingEscalations`); the executing
worker returns to `AVAILABLE`; event `mycelium.run.failed`, plus `mycelium.escalation.closed` per
closed escalation. The audit/outbox payload also carries `outcome`, `runStatus` and
`workUnitStatus`.

Returns: `runId`, `runStatus`, `workUnitStatus`, `receiptsWritten`, `escalationsClosed`.
`GovernedMyceliumCommandService.failWorkUnitRun` forwards `escalationsClosed` when the store computes
it and **omits the field** when it does not: an operator reading the response can see that the stop
closed escalations (otherwise `pendingEscalations` drops for no stated reason), and "unknown" is still
never reported as 0.

**Status breadth:** migration `000024` widened `mycelium.runs.status` to
`QUEUED|RUNNING|SUCCEEDED|FAILED|TIMEOUT|BLOCKED|REFUSED|CANCELLED` and widened the
completion rule with it, so TIMEOUT, BLOCKED and REFUSED are stored as themselves — a run
that timed out is no longer indistinguishable from one that failed. `runStatusForFailureOutcome`
is an exhaustive `Record` over `RunFailureOutcome`, so adding an outcome without deciding its
status is a compile error rather than a silent collapse. `MyceliumRun.status`,
`StoredRun.status` and `StoredRunFailureReceipt.runStatus` all carry the widened union, so
the value crosses the API boundary.

`run/fail` does **not** require an `AGENT` caller: a human operator holding the lease or
owning the run must be able to record a failure.

## 3. `openEscalation` — PRD §3.3

```ts
openEscalation(input: OpenEscalationCommand): Promise<StoredEscalationReceipt>
```

Validation: `question.trim()` non-empty and ≤ 4000 chars.

Preconditions: caller is an `AGENT` (409 otherwise — the asker must be capable of holding
the lease); unit `RUNNING` → else 409; caller is `leased_by_agent_id` **and** the
lease is unexpired → else 409 `lease_required: <actorId> does not hold a live lease on
<workUnitId>`; the caller presents that lease's `leaseToken` → else 409 `lease_token_required`
(mismatch → `lease_token_mismatch: escalation/open presented a lease token that is not the live
token on this work unit`); run belongs to the unit, is `RUNNING`, and is executed by the caller
(`run_worker_mismatch` otherwise).

Effects: `mycelium.escalations` row `PENDING` with `asked_by_actor_type/id`
(question stored trimmed); unit → `ESCALATED`; event `mycelium.escalation.opened`.

Returns: `runId`, `escalationId`, `workUnitStatus`.

## 4. `answerEscalation` — PRD §3.4

```ts
answerEscalation(input: AnswerEscalationCommand): Promise<StoredEscalationReceipt>
```

Validation: `answer` non-empty.

Preconditions (escalation row locked):
- exists in the organisation → else 409
- `status = 'PENDING'` → else 409 `escalation is <status>; only a PENDING escalation may be answered`
- **an actor may never answer its own escalation** → `CommandDeniedError`
  (`403`), `reason = "self_answer_forbidden"`. Applies to any actor type: the same
  `(type, id)` that asked is refused.
- the unit must still be `ESCALATED` → else 409

Effects: escalation → `ANSWERED`, `answer`, `answered_by_actor_type/id`, `answered_at`;
unit → `LEASED` with a **LIVE lease revived for the worker whose run is still open** — same holder,
same `lease_token`, new `lease_expires_at = now() + 900s`. Resumption stays an explicit harness act
(`run/start`), but a resumable one: leaving the lease expired while the run stayed `RUNNING` made the
unit look claimable, a takeover became legal, and the second worker's start produced a second open
run over an unrecoverable zombie. A rival claim during that lease is refused `lease_held`. When the
escalation did not pause a run (a Critic/Guardian `ESCALATE` on a unit whose last run already
`SUCCEEDED`), the lease is granted **fresh** to `assigned_worker_id` with a new token and `run/start`
opens a new run for the rework. Event `mycelium.escalation.answered`, whose payload records
`leaseHolderId`, `leaseExpiresAt` and `resumption`.

Returns: `runId`, `escalationId`, `workUnitStatus`, `leaseExpiresAt` (ISO — the revived expiry).
`GovernedMyceliumCommandService.answerEscalation` forwards it, because the answer is what hands the
unit back with a live lease: the caller's only way to know how long it has before a rival can claim
the unit again is this field, and reading it off the `mycelium.escalation.answered` event instead
would make the response depend on the outbox.

"Human or Guardian authority" is expressed by policy: `mycelium.escalation.answer` maps
to the `AnswerEscalation` semantic, whose actor-type rule admits **HUMAN and SYSTEM only**
(an allow-list, so any actor type added later is refused by default) and whose capability
is `escalation.answer`. An AGENT is therefore denied `ACTOR_TYPE_NOT_PERMITTED` even when
its role version carries the capability — and even when it carries `mayChangeWorkflow`.
The self-answer rule remains the second, row-locked half of the two-party guarantee.

## 5. `attachEvidence` — PRD §3.5

```ts
attachEvidence(input: AttachEvidenceCommand): Promise<StoredEvidenceReceipt>
```

Validation: `uri` non-empty; `contentHash` 64-hex (normalised lowercase);
`bytes` optional non-negative integer; `contentBase64` optional standard padded base64.

**Authority (E4).** The caller must be entitled to the run, not merely to the tenant:

- run `RUNNING` — an `AGENT` that holds the **live lease** on the unit **and presents that lease's
  `leaseToken`**. Nothing weaker: not the unit's `assigned_worker_id` (it survives a takeover), not
  the run's own executor without a live lease, not the holder's actor id alone;
- run **terminal** (`SUCCEEDED | FAILED | TIMEOUT | BLOCKED | REFUSED | CANCELLED`) —
  only the actor that ran it. No lease and no token: the run is over, and its executor owns the
  account of what it produced;
- run `QUEUED` — refused: it has produced nothing.

The run row is locked before the work unit, so the status and lease read cannot move
between the decision and the insert. Authority is decided **before** the replay lookup,
so a caller with no claim on the run cannot probe which hashes are attached.

**Lease-token fence.** `evidence/attach` uses the same `assertLeaseToken` as `run/start`,
`run/fail` and `escalation/open` (`harness-rules.ts`), for the same reason: the holder column and the
token move together, so after an expiry and a takeover both belong to the new holder, and a revoked
holder that still knows its own id is refused by comparison. The sequence this closes (E4's gap):

| step | state on the unit | B attaching to the RUNNING run |
|---|---|---|
| B claims and starts | `leased_by_agent_id = B`, `lease_token = t1`, `assigned_worker_id = B`, run worker B | allowed with `t1` |
| B's lease expires, A claims | takeover → `leased_by_agent_id = A`, `lease_token = t2`, `LEASE_EXPIRED` receipt; `assigned_worker_id` **stays B** | refused `lease_required` — B holds no live lease, and being the assigned worker is not authority |
| A starts | run worker A, lease live (`t2`) | refused for B with any token — `t1`, `t2` or none: B is neither the holder nor the executor |

An `AGENT` that holds the live lease but sends no token is refused `lease_token_required`; one that
sends a token that is not the live one is refused `lease_token_mismatch`. `lease_expires_at`
equality counts as expired (`leaseIsLive`). An executor whose lease lapsed mid-run must revive it
(re-claim while the unit is `LEASED`, or `run/fail`, which deliberately needs no live lease) before
it may write; that is the same bar `escalation/open` already sets.

**Verification (E4).** `verified` is `true` only when canonical recomputed the digest:

- `contentBase64` supplied — SHA-256 over the decoded bytes must equal `contentHash`
  (and `bytes`, when given, must equal the measured length); mismatch is a 409. The row
  is written `verified = true`.
- `contentBase64` absent — the hash is recorded as an **unverified claim**
  (`verified = false`, `metadata.verification.basis = "no_content_supplied"`). The uri is
  never dereferenced, so nothing here says the artefact exists.

The `leaseToken` field is on `AttachEvidenceCommand` itself (contract, `packages/mycelium-contracts`),
so the harness sends one uniform body on every leased command and the value survives the service's
`{...command}` spread into the store — it is typed all the way, not a widened literal at the HTTP
edge.

Effects: `mycelium.evidence` row with `run_id`, `kind`, `uri`, `content_hash`, `verified`,
`metadata = {bytes, attachedByActorType, attachedByActorId, verification: {verified, basis}}`.
Uniqueness is `(organisation_id, run_id, kind, content_hash)`; a re-attach (or a lost insert
race) returns the existing row with `idempotentReplay: true`, **no** new row, **no** event —
and the existing row's `verified` flag, not the new request's. Many kinds per run is the
normal case (6 artefacts on one run is fine).

Returns: `runId`, `evidenceId`, `kind`, `contentHash`, `verified`, `idempotentReplay`.

`version` is the constant `1` — evidence rows are immutable and unversioned, which is also
why `verified` is write-once: migration 000016 refuses every `UPDATE` on the table.

## 6. `reserveBudget` — PRD §3.6

```ts
reserveBudget(input: ReserveBudgetCommand): Promise<StoredBudgetReservationReceipt>
```

Validation: `units` integer ≥ 0; `windowSeconds` integer > 0.

Preconditions/effects (one transaction, `pg_advisory_xact_lock` per organisation so two
reservations cannot read the same headroom):
1. unit exists in the organisation
2. live `ACTIVE` reservations past `expires_at` are marked **`EXPIRED`** (a recorded
   state, never a delete)
3. `reserved` = sum of `ACTIVE` reservations with `expires_at > now`
4. `used` = sum of `mycelium.cost_ledger_entries.amount_minor` with
   `observed_at >= now() - windowSeconds`
5. `limit` = `hard_limit` of the organisation's `ACTIVE` `finance.budgets` row with
   `scope='ORGANISATION'`, `scope_id = organisation_id`. **No such row → 409
   `budget_unavailable: no ACTIVE organisation budget in this organisation`** (fail closed)
6. `reserved + used + units > limit` → 409
   `budget_exceeded: requested <n> + reserved <n> + used <n> > limit <n>` (the message names
   the refused request's own `units`, so the arithmetic it prints is the arithmetic it
   applied: reserved + used can sit under the limit while the request is what breaks it)
7. otherwise insert `ACTIVE` reservation, `expires_at = now() + windowSeconds`

Returns: `reservationId`, `units`, `remainingUnits` (= limit − reserved − used − units),
`committedUnits`, `limitUnits`.

Units are the same integer unit as `cost_ledger.amount_minor`; the command carries no
currency, so none is applied. The window limit is organisation-wide (a budget is an
organisation budget), so reservations in one window compete across units.

---

## Additive change outside the six: `verifier/attest` (migration 000027)

The decision paper `docs/2026-10-26-evidence-integrity-decision.md` (option iii, approved) adds one
command that is deliberately *not* one of the six above: `POST /v1/commands/verifier/attest` →
`MyceliumCommandStore.attestEvidence` → governed type `mycelium.verifier.attest` → capability
`evidence.attest`.

It is not a harness command because it carries no lease and does not require an `Idempotency-Key`:
idempotency is the `evidence_attestations_once` unique constraint
`(organisation_id, run_id, artefact_kind, content_hash, verifier_id)`, so a retry inserts nothing and
returns the existing row with `idempotentReplay: true`.

What the store decides, and in what order:

1. the signer is the **authenticated actor**, never a body field; its `mycelium.verifier_keys` rows are
   read `for share`, so a concurrent revocation either lands first or waits;
2. `admitAttestation` (`harness-rules.ts`) requires an ACTIVE key — unknown or revoked is
   **403 `verifier_not_registered`** — and a signature that verifies over the canonical payload
   — otherwise **403 `attestation_signature_invalid`**;
3. the `(run, kind, contentHash)` it names must already be attached; the composite foreign key
   enforces it, and the read gives the caller a sentence instead of a constraint violation.

The signed payload is `v1|organisationId|runId|workUnitId|artefactKind|contentHash|signedAt` with
`signedAt` normalised to `toISOString()`. The full contract, the key-generation and signing recipe,
and what is still missing (a Critic role version carrying `evidence.attest`, and any decision to make
attestation mandatory) are in `docs/2026-10-27-verifier-attestations.md`.

The Guardian's `evidenceVerification` summary now reports three states instead of two — `verified`
(hash-matched), `attested` (registered verifier), `unattested` (neither) — with
`attested + unattested = total`. `verified` and `attested` are independent, and ACCEPT is unchanged.

## Additive change outside the six: `startWorkUnitRun` accepts a live lease

`claim` leaves a unit `LEASED`, and the existing `run/start` required `QUEUED` — so a
claimed unit could never be executed. `startWorkUnitRun` now also accepts
`status = 'LEASED'` **when the caller holds the live lease and presents that lease's `leaseToken`**
(409 `lease_token_required` / `lease_token_mismatch` otherwise; the token is not needed on the
`QUEUED` path, where no lease exists). It still requires `role_version_id`. The `QUEUED` path is
unchanged, so no current caller is affected, and a takeover executes under the new holder's own
RoleVersion — never the previous worker's, whose authority manifest would otherwise be inherited.
Service-level rule unchanged: only an `AGENT` may start.

**Resume, not restart.** A unit that already has a `RUNNING` run is resumed: `run/start` returns
that same run id, writes no run row and no new authority manifest. `escalation/answer` revives the
lease precisely so this is the path the harness takes after answering — one unit, one open run. A
start by a worker other than the open run's own is refused `run_in_flight`.
The store returns the run's id as its command id, and
`GovernedMyceliumCommandService.startWorkUnitRun` attaches the same value a second time as `runId`
(GAP-RUNID). **`runId === commandId` on every `run/start` receipt** — new run or resumed, the store's
receipt carries exactly one id — so the equality is a property of this command, documented rather
than inferred: a client reads `runId` and never has to know which field the store populated.

## `GET /v1/health` counters are read without tenant context — patch, not applied

**Where:** `apps/mycelium-api/src/main.ts:60-83` (`healthPort.inspect`; the counter query is
`61-72`, the catch is `79-83`). **Fix:** `docs/health-tenant-fix.patch` — verified with
`git apply --check`, and it is the only place this is recorded, because `main.ts` belongs to another
workstream and is not edited here. The patch adds `migrations/000027_health_snapshot.sql`
(a `SECURITY DEFINER` function) and makes the port call it.

**The defect.** The three counters were plain table reads from the API's own connection, with no
`set_organisation()` in the session:

- connection role is **not** the table owner → `current_organisation_id()` is unset (NULL), the
  `tenant_isolation` policy on `mycelium.runs` / `.escalations` / `.run_receipts` compares
  `organisation_id = NULL`, which is never true, and every count is **0** no matter how much work is
  pending;
- connection role **is** the owner (what `DATABASE_URL` normally is; migrations 000014/000022/000023
  `ENABLE` row security and never `FORCE` it) → row security does not apply at all, and the same
  query sums **every tenant's** rows and reports them as one organisation's, i.e. a cross-tenant
  leak of tenant operational state.

Same code, two different answers depending on deployment. Neither is "the health of this service".

**Recommendation: service-wide, via a `SECURITY DEFINER` function — not per-tenant.** `/v1/health`
is an unauthenticated probe that carries no tenant identity:

- per-tenant counters would have to take a `companyId` from an unauthenticated caller, which turns
  a liveness probe into a tenant-enumeration oracle (does this org exist? is it busy? are its runs
  failing?);
- adding authentication to answer "which tenant" would convert the probe into a tenant dashboard and
  break its use as a k8s/uptime check;
- the numbers are operational and only meaningful aggregated: "are terminal runs failing without a
  receipt", "are escalations piling up", "when did a run last start" are service-level symptoms.

So the counters stay service-wide and are computed where that is explicit rather than accidental:
`mycelium.health_snapshot()` runs as the migration owner, bypassing row security deliberately, and
returns **three numbers and no identifier** — nothing it returns can address or reveal a tenant. If a
per-tenant health view is ever wanted, it belongs on a separate authenticated route
(`/v1/organisations/:id/health`), reading under `set_organisation()` like every other tenant read.

**The `degraded` path is not a measurement of zero.** On a database without the function the port
returns `status: "degraded"` with `pendingEscalations`/`unreceiptedRuns` at 0; `status` is the
signal, and `offline` (database unreachable) is kept distinct from `degraded` (counters unknown).
The patch states this at the catch site instead of leaving it to be inferred; the wire shape is
unchanged because `apps/mycelium-api/src/http.test.ts` pins it ("reports degraded, never a false
live"), and widening the fields to `null` would be an HTTP contract change for a signal `status`
already carries.

## Not enforced here (needs files this workstream does not own)

1. **Nothing about the six commands' authority is left unenforced.** The
   `claim_work_unit` capability (PRD §3.1) is enforced as `work_unit.claim` together with
   the other five in `packages/policy-engine/src/capability-keys.ts`; the actor-type rules
   for `claim` / `escalation-open` (AGENT) and `escalation-answer` (non-AGENT) live in the
   same table.
2. **HTTP idempotency** (§4): `mycelium.command_idempotency` is written by
   `apps/mycelium-api/src/idempotency.ts`, not by the store.
3. **Kysely mirror**: `@genesis/database`'s `Database` type now matches the schema through `000026` —
   `mycelium.command_idempotency` carries `actor_type`, `actor_id`, `state`, `claimed_at` and
   `completed_at`, `receipt` is nullable, and its key is per **actor**, not per tenant. The store
   still issues typed raw SQL for the harness commands, but no longer because the mirror is behind:
   it is because a `for update` lock order, an `on conflict do nothing` replay and an
   advisory-locked budget read stay legible as the statement itself. A raw statement that drifts
   from the mirror is now a review defect, not an accepted gap.
