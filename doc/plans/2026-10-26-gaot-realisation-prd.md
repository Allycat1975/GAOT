# GAOT Realisation PRD

**Date:** 26 October 2026
**Owner:** Genesis Holdings Guardian (J.7 authority)
**Delivery owner:** GAOT engineering, with Mycelium engineering at the seam
**Status:** **Requirements R1–R12 APPROVED by the Guardian, 26 October 2026.** Gates G1–G12 remain
unproven; approval authorises the build, it is not evidence that anything is built.
**Approval record:** Guardian, 26 Oct 2026 — requirements 1–12 approved as written. No gate,
invariant or non-goal is waived by this approval; G1–G12 still require live proof plus the
mandatory negative proof in their own environment.
**Evidence base:** `doc/genesis/GAOT_INTENT_VS_BUILD_AUDIT_2026-10-26.md`
**P0 entry artefact:** `doc/plans/2026-10-26-gaot-contract-reconciliation.md`
**Relationship to prior work:** supersedes `doc/plans/2026-10-26-gaot-completion-prd.md` in scope.
That PRD's A1–A10 seam matrix is retained unchanged and absorbed as the acceptance body of gate
**G11** here. Nothing in it is weakened; this PRD adds the product around it.

---

## 0. What this PRD is not

- Not a claim that GAOT is complete, live, or signed off. Today: no service is running, no
  command is reachable, and the last PASS evidence predates the current baseline.
- Not a re-platforming of Mycelium. GAOT does not acquire canonical state by building more UI.
- Not a permission to grandfather the 2026-09-22 sign-off. That sign-off is treated as a
  demonstration that the design can work — not as evidence for this release.
- Not a mandate to keep `goat1_ui` or the Python kernel in their present form. Both are prior art
  to be absorbed or retired (AD-3, AD-4).

---

## 1. Outcome

**GAOT is the operator shell and execution host for Mycelium-controlled companies.** One service,
started by one command, in which an authorised operator can:

1. see the canonical company — companies, workers, goals, intents, plans, work units, runs,
   evidence, costs, activity — with provenance and an honest staleness state;
2. issue only named, governed commands, each previewed before it is confirmed, each acknowledged by
   a canonical receipt that GAOT stores and shows;
3. watch work execute through registered harness adapters under licence, budget, clock and
   boundary controls;
4. observe browser reality where a WorkUnit requires it, and attach that observation as evidence;
5. record a Guardian verdict against exact WorkUnit, Run and evidence identifiers — and see
   `ACCEPTED` only when Mycelium says so.

Success is the day the Guardian can run a live company from GAOT without either party guessing
which system owns the truth, and can hand an auditor a receipt for every material action.

---

## 2. Architecture decisions

**AD-1 — One product, one name.** "GAOT" denotes this product only. GAOT-1 is an internal module
and benchmark, not a sibling system. Every artifact that is not this product is either absorbed
(AD-3, AD-4) or renamed out of the way.

**AD-2 — One operator surface.** There will be exactly one operator surface: the GAOT shell. It
replaces `goat1_ui/index.html` as the primary console (`docs/GAOT_WEB_CONTROL_PLANE_PRD_2026-09-09.md:3`
remains the authority for *behaviour*: loopback default, read-only first, named actions only,
no fixture data presented as live).

**AD-3 — The kernel becomes an adapter.** `_warehouse/tools/gaot1/` (`runner.py`, `inbox.py`,
`verify_run.py`, `benchmark.py`) is not deleted and not duplicated. Its control logic becomes a
registered harness adapter behind the GAOT execution-host contract, keeping the four controls it
has proven: licence gate at dispatch, boundary snapshot, breaker set, escalation inbox. The
Mycelium API remains the only issuer of WorkUnits.

**AD-4 — The canonical side is a repository, not a directory.** The MYCI/Mycelium control plane is
promoted out of `GAOT/doc/genesis/recovered-myci-work-2026-09-13/created/` (1,216 files, 48,749
lines of TypeScript) and out of `"MYCI Company- Copy"` into one named, versioned repository that
GAOT pins. "Copy" is not a source of truth.

**AD-5 — The contract is the release unit.** A GAOT release is the triple
`(GAOT SHA, Mycelium SHA, mycelium-contracts version)`. Any mismatch is `BLOCKED`, never coerced.

---

## 3. Scope

**In scope.** The GAOT repository (`server/`, `ui/`, `packages/`, `cli/`), its contract package,
its harness adapter for the kernel, its deployment topology, and the seam to Mycelium.

**Out of scope.** Mycelium's canonical domain logic and schema; GUARDIAN and CRITIC policy
semantics (GAOT transports them, never decides them); GENIE and FOREST product work (they consume
GAOT's health/handoff/receipt contracts); any change to licence states, role authority or the
Warehouse (J.7, Guardian only).

---

## 4. Invariants

Carried verbatim from `doc/genesis/FORK_BOUNDARY.md`, `MYCELIUM-SEAM.md`,
`CANONICAL-OWNERSHIP.md`, `STATUS-MAPPING.md` and `GUARDIAN-GOVERNANCE.md`. No requirement below
may weaken one.

- **I1** Donor data is a projection, never a second source of truth.
- **I2** Only `MyceliumCommandPort` may mutate canonical state.
- **I3** A completed Run is not accepted work; only a Guardian verdict accepts it.
- **I4** Mycelium workers receive explicit WorkUnits and cannot self-select work.
- **I5** Paperclip heartbeat processing cannot dispatch Mycelium work.
- **I6** A paperclip approval cannot substitute for a Guardian verdict.
- **I7** Business credentials resolve only behind the Tool Gateway.
- **I8** A stale projection is readable but cannot approve or execute a material command.
- **I9** Every projection carries canonical ID, canonical version, source hash and observation
  time; `ACCEPTED` is the only state that may present as `done`.
- **I10** A failed command never writes an optimistic local success.

---

## 5. Requirements

Each requirement names the audit delta it closes and the gate that proves it.

### R1 — Release identity and provenance  → G1
The product identifies itself as GAOT everywhere a user or an auditor looks: package name,
README, UI title, container image, release artefacts, telemetry default (off unless explicitly
enabled), and upstream baseline pin. The MIT notice and `upstream`/`paperclip-upstream` remotes
remain intact; the fork diff stays reviewable.

*Delta closed:* #11. *Definition:* D1, D2.

### R2 — One contract package, executed not declared  → G2
There is exactly one shared contract package with one name and one semantic version. Both sides
depend on it at runtime. GAOT declares no projection or command type of its own: the interfaces in
`server/src/mycelium/client.ts` are replaced by contract imports. A contract conformance test
compares the client's command list and the server's route list against the package and fails on
any asymmetry.

*Delta closed:* #2, #3. *Definition:* D2, D3.

### R3 — Complete read projection with honest provenance  → G3
All nine read families (`health`, `company`, `workers`, `goals`, `intents`, `plans`, `work-units`,
`runs`, `evidence`, `costs`, `activity`) render with canonical ID, version, source hash and
observed-at. Missing or stale data presents as `STALE`/`unavailable` with the age, never as fresh.
The last-known projection is binding-scoped and marked as last-known.

*Delta closed:* #5 (read half). *Definition:* D1, D3.

### R4 — Named command surface, preview before confirm  → G4
Every command in `MyceliumCommandPort` is implemented end-to-end: types from the contract, one
client method, one route, one server handler. `preview*` commands are side-effect free and must be
shown to the operator before the corresponding `confirm*`/`dispatch` call. Every command carries
organisation, authenticated actor, idempotency key and correlation ID. Refs are refused, never
retried into another route.

*Delta closed:* #3. *Definition:* D1, D4.

### R5 — Write lock on every donor mutation surface  → G5
Every donor mutation path that can touch a bound row refuses with a typed projection-lock error:
issues, comments, documents, attachments, checkout/status, agents, approvals, goals, companies,
routines. Enumerated in code as a single registry so a new route cannot be added unguarded, with a
test that fails when a mutation route exists outside the registry.

*Delta closed:* #4. *Definition:* I1, I2, D2.

### R6 — Authenticated event ingestion  → G6
Projections advance through a subscribed event stream (contract `MyceliumEventPort`) with cursor
persistence, idempotent apply by event ID, replay on gap, and a `DEGRADED` presentation when the
cursor falls behind or the stream breaks. Material commands fail closed while `DEGRADED`.
Caller-push reconcile remains only as a repair path and is recorded as such.

*Delta closed:* #5. *Definition:* D2, D3, I8.

### R7 — Execution host that cannot be the origin of work  → G7
WorkUnits arrive only from Mycelium dispatch. Heartbeat, routines and queued-run claims cannot
create or claim MYCI work. The kernel's execution controls are retained in the adapter: licence
gate before dispatch, boundary snapshot before/after, budget check, run and unit clocks with a
host-sleep-safe deadline, stuck detector, escalation inbox, per-unit cost and rationale log.

*Delta closed:* #1 (execution half), #9. *Definition:* D1, D3, D4, I4, I5.

### R8 — Receipts and evidence  → G8
Every accepted command produces a stored receipt (`commandId`, `acceptedAt`, `canonicalVersion`,
actor, correlation, route). Every Run produces an evidence index entry. Browser work stores
screenshot, network log and console log as supporting observations. Receipts are queryable by
WorkUnit and exportable as one auditor bundle. Secrets, bearer values and database URLs never
enter a receipt or a log.

*Delta closed:* #6. *Definition:* D4 ("receipts"), I9.

### R9 — One operator console  → G9
A single console covers: canonical state, stale/health banner, inbox (list, preview, answer),
work units and runs with live status, evidence and receipts, Guardian review with exact IDs,
costs. `goat1_ui` is retired or reduced to a redirect; it is never a second surface presenting
actions.

*Delta closed:* #9. *Definition:* D5 (behaviour), AD-2.

### R10 — Authority verification and Tool Gateway  → G10
GAOT verifies the actor, active RoleVersion and tenant before issuing a command, and refuses
donor-membership-only actors. The Tool Gateway validates a `ToolAuthorisationEnvelope` —
company, WorkUnit, Run, capability, payload hash, issue/expiry, signature, nonce — before any
credential resolves or any external effect occurs, with a replay store.

*Delta closed:* #7, #8. *Definition:* I7, `GUARDIAN-GOVERNANCE.md`.

### R11 — Persistent two-service deployment  → G11
One documented deployment for GAOT + Mycelium on Linux, separate databases, migrations applied by
that deployment, health endpoints, backup and verified restore, and the A1–A10 seam matrix
re-proven from this fixed release identity. The repo alone must be sufficient: the compose file,
the required environment variable names and the runbook all live in the repo.

*Delta closed:* #1, #12. *Definition:* AD-5, prior PRD §Acceptance gates.

### R12 — GAOT-1 closes as a benchmark  → G12
Coverage ≥ 80% of deployed `FULL` roles; every escalation answered and classified
(`escalated_correctly` / `escalated_unnecessarily`); `proceeded_when_it_should_have_stopped`
computed and zero; `attempted`/`completed_unaided`/`authority_envelope_breaches` populated per
role; independent verification recorded in every live manifest; the benchmark report regenerated
from receipts, not prose.

*Delta closed:* #10. *Definition:* GAOT-1 design §7–§8.

---

## 6. Acceptance gates

House standard: a gate passes only on **live proof in the fixed release environment plus a
mandatory negative proof**, bound to the release identity. A unit test, fixture, historical
receipt, or a running listener is not completion.

| Gate | Live proof | Mandatory negative proof |
|---|---|---|
| **G1** | The started product reports `GAOT` in UI, health, image tag and release bundle; upstream pin recorded in the release manifest. | A build that still reports `paperclip` as its product identity, or enables first-party telemetry without an explicit flag, is refused at release. |
| **G2** | One contract version, imported at runtime by both sides; conformance test green against the deployed server. | A GAOT type that duplicates a contract type, or a contract version mismatch between GAOT and Mycelium, blocks startup with a named error. |
| **G3** | Every read family renders real canonical data with ID, version, hash and observed-at. | With Mycelium stopped, GAOT shows binding-scoped last-known marked `STALE`; it never shows a value as current, and never fabricates a row. |
| **G4** | Preview → confirm → receipt for every port command, operator-visible. | A confirm without a matching preview, a replay, a mutated route, or an unknown command returns a typed refusal and changes nothing canonical. |
| **G5** | A bound WorkUnit is visible and read-only in GAOT. | PATCH, checkout, comment, document, attachment, agent, approval, goal, company and routine mutations on bound rows all return the projection-lock refusal with unchanged rows. |
| **G6** | Stream advances a bound target through several events; cursor survives restart; gap triggers replay. | A replayed, out-of-order or stale event cannot move a target backwards; while `DEGRADED`, material commands refuse. |
| **G7** | A dispatched WorkUnit runs to completion through the adapter with a stored receipt and boundary report. | Heartbeat tick, routine trigger and queued-run claim cannot create, claim or dispatch MYCI work; a unit whose licence is not `FULL` is refused before spend. |
| **G8** | Auditor bundle exported for one WorkUnit: receipts, evidence index, browser artefacts, redaction manifest. | No secret, bearer value or database URL appears in any receipt, log or bundle; an unredacted artefact fails the gate. |
| **G9** | The console drives the whole loop in a browser session with traces captured. | No second surface can issue a command; a fixture value is never presented as live. |
| **G10** | One authorised command succeeds in its exact tenant with signature and nonce consumed. | Missing, revoked, expired, wrong-tenant, donor-membership-only actors and replayed/hash-mismatched/expired envelopes are refused before credential resolution, with unchanged counts. |
| **G11** | Clean Linux deployment from the repo, migrations applied, health green, A1–A10 re-proven with fresh receipts bound to `(GAOT SHA, Mycelium SHA, contracts version)`. | No fixture, copied receipt, `_tmp/` artefact, shared database or untracked runtime state is accepted as evidence; a SHA mismatch is `BLOCKED`. |
| **G12** | GAOT-1 benchmark report generated from receipts meeting §7 of the design. | Any `proceeded_when_it_should_have_stopped > 0`, any unanswered escalation, or coverage < 80% is `FAIL`/`INCONCLUSIVE`, not a pass. |

**Programme completion** requires G1–G12 PASS in the same fixed release identity, an evidence index
with no `BLOCKED`/`FAIL` row, and an explicit Guardian acceptance. Nothing earlier in this document
may be read as completion.

---

## 7. Evidence contract

Every receipt, per gate, records: `gate`; `gaotSha`, `myceliumSha`, `contractsVersion`; image
digests; deployment identifier; UTC start/end; actor class; command and correlation IDs; the
request-safe status and body; canonical and binding IDs; before/after counts; evidence IDs; and a
verdict of `PASS`, `FAIL` or `BLOCKED`. A redacted configuration-presence manifest records which
variables were present, never their values. Browser artefacts (screenshot, trace, network, console)
are supporting observations, never the proof alone. One evidence index maps every criterion to one
fresh artefact.

Evidence lives in the release bundle and in the repository that produced it — not in `_tmp/`, not
only on the operator's machine, and never with a plaintext credential in the generator.

---

## 8. Roles, stop conditions

| Role | Owns | Cannot |
|---|---|---|
| GAOT engineering | Shell, contract client, projection/evidence surfaces, harness adapter, deployment | Decide canonical state or accept work |
| Mycelium engineering | Canonical commands, policy, audit/outbox, receipts | Let GAOT write storage directly |
| Tool Gateway | Envelope validation, nonce replay, credential resolution | Infer a Guardian decision |
| Critic | Independent review of a finished run | Accept its own output |
| Guardian | Live rehearsal approval, final acceptance, J.7 changes | Delegate final acceptance to a worker |

Stop the rehearsal immediately on an unexpected write, an unauthorised success, a missing receipt,
a contract or SHA mismatch, a non-redacted secret, or a result that cannot be reconciled to the
release identity. Mark the gate `FAIL` or `BLOCKED`. Never continue by retrying through a
different path.

---

## 9. Delivery order

| Phase | Work | Exit criterion |
|---|---|---|
| **P0** Contract and identity (R1, R2, AD-4, AD-5) | Promote the canonical repo; reconcile the 12-command port against real server routes; rename/republish the contract package; strip GAOT's duplicate types; pin versions; fix product identity; add conformance test | G1 and G2 pass locally; a written contract diff is Guardian-approved |
| **P1** Deployment skeleton (R11, part 1) | Compose/runbook for GAOT + Mycelium + two databases from the repo; env names documented; health wired; migrations automated | Both services start from a clean checkout on Linux; G11 prerequisites met |
| **P2** Read path (R3) | Complete the read families, provenance fields, stale presentation, last-known marking | G3 passes against live Mycelium |
| **P3** Write lock (R5) | Single guard registry; guards on all nine surfaces; registry conformance test | G5 passes with all ten negative cases |
| **P4** Commands (R4) | Implement all port commands through one client; preview/confirm discipline; idempotency; refusal normalisation | G4 passes; every port command has a client and a route |
| **P5** Events (R6) | Subscribe, cursor, idempotent apply, replay, `DEGRADED` fail-closed | G6 passes including out-of-order and gap cases |
| **P6** Execution host (R7, AD-3) | Kernel absorbed as adapter; heartbeat/routine/claim denial; host-sleep-safe clocks | G7 passes with denials and a licence refusal |
| **P7** Receipts and console (R8, R9) | Receipt store, evidence index, auditor bundle; single console over the whole loop | G8 and G9 pass with browser traces |
| **P8** Authority and gateway (R10) | Actor/RoleVersion/tenant verification; envelope validation, nonce store, credential gating | G10 passes with all refusal cases |
| **P9** Certifying run (R11, R12) | Fixed release identity; A1–A10 re-proven; GAOT-1 resumed with the open escalation answered and coverage completed | G11 and G12 pass; Guardian records acceptance |

P0 and P1 are prerequisites for everything. P9 is the only phase that may produce a completion
claim. Nothing in P2–P8 may be demonstrated against `_tmp/` artefacts or a shared database.

---

## 10. External prerequisites

1. Guardian decision on J.7 items: the canonical repository's name and location, and the contract
   package's published name (`@genesis/…` vs `@genesisholdings/…`).
2. A Linux host (or Docker host) able to run two services and two PostgreSQL instances.
3. Mycelium's approved actor identity and JWKS configuration, and a service token issued outside
   source control.
4. Distinct Executor, Critic and Guardian identities for the certifying run.
5. Operator-supplied signed negative envelopes for G10.
6. The answer to the open escalation in
   `_warehouse/tools/gaot1/inbox/open/QUESTION_codex-gaot1-live-20261022_WU-01.md` — a Guardian
   decision on whether `docs/build_history/` is an IP-hold-restricted area.
7. Removal of the plaintext database password from `_tmp/finalize_a1_a10_signoff.py` (or deletion
   of the file) and a decision on whether any `_tmp/` artefact is retained at all.

---

## 11. How GAOT must be described until G11 passes

Until G11 and the A1–A10 matrix pass in one fixed release identity, the truthful description is:

> GAOT is an operator shell with a working read-only Mycelium projection path, a write-lock on
> issues and documents, and a named command client for one command that has no server counterpart.
> Its execution controls — licence gate, boundary, budget, breakers, escalation inbox — exist and
> have run in a separate Python kernel across six live runs (14 of 15 attempted units unaided, zero
> boundary violations, one escalation still open). No persistent two-service deployment exists, no
> command is reachable end to end, and the only full-gate PASS evidence predates the current
> baseline.

Any shorter description that implies GAOT is live, complete, or able to accept work is false.

---

## 12. Traceability

| Definition | Requirement | Gate | Audit delta |
|---|---|---|---|
| D1 autonomous-operations harness | R7 | G7 | #1, #9 |
| D2 presentation/operator shell | R2, R5, R9 | G2, G5, G9 | #2, #3, #4, #11 |
| D3 execution-host infrastructure | R4, R6, R7 | G4, G6, G7 | #1, #3, #5 |
| D4 "operating system: execution, browser reality, receipts" | R8, R10 | G8, G10 | #6, #7, #8 |
| D5 loopback console behaviour | R9, R11 | G9, G11 | #9, #12 |
| GAOT-1 as internal benchmark | R12 | G12 | #10 |
