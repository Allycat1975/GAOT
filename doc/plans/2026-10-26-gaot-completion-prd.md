# GAOT Completion PRD

**Date:** 26 October 2026  
**Owner:** Genesis Holdings Guardian  
**Delivery owner:** GAOT / Mycelium engineering  
**Status:** Active build contract; not a completion claim

## Outcome

Make GAOT a persistent, live operator shell for Mycelium-controlled companies.
GAOT must display canonical state, submit only named governed commands to
Mycelium, and retain verifiable receipts without becoming a second source of
canonical truth.

## Scope

1. Establish a provenance-clean release baseline and a persistent GAOT runtime
   backed by a separate database.
2. Add a single deep `MyceliumCommandClient` module at the GAOT-to-Mycelium
   seam. It owns URL validation, authentication transport, command allow-list,
   request construction, response validation, timeout handling and refusal
   normalisation.
3. Expose named, authorised operator command flows only through that module.
   No generic proxy, repository access, or direct canonical database writes.
4. Persist/attach canonical command receipts as GAOT evidence projections;
   never use them to infer `ACCEPTED` status.
5. Prove gates A1-A10 in one live two-service environment with fresh receipts.

## Source baseline and contract reconciliation

Before a command route is connected, release engineering records a GAOT SHA, a
Mycelium SHA and the exact version of `@genesisholdings/mycelium-contracts`.
Those three references are one release unit. The current GAOT contract and the
current Mycelium HTTP command surface must be compared and reconciled through
one reviewed versioned contract change; no adapter may paper over a mismatch
with `any`, a generic route, or a donor-local representation.

The initial implementation is deliberately unmounted. Its only purpose is to
prove the named transport seam and receipt validation. Attaching a command to
an operator route is a later acceptance item and requires the deployed
canonical contract, authenticated actor path, and authority review.

## Non-goals

- Replacing Mycelium as canonical owner of Intent, Plan, WorkUnit, Run,
  authority, evidence or Guardian verdicts.
- Letting a GAOT board approval substitute for a Guardian verdict.
- Adding browser-driven orchestration, a generic HTTP proxy, silent retries,
  or direct credential access.
- Treating unit tests, local previews, historical receipts, or a running
  listener as production completion.

## Module design

`MyceliumCommandClient` is the deep module. Its small interface exposes only
the exact, version-pinned named commands required by the live contract. Its
first built method is `createWorkUnit`; later methods are admitted only after
their shared-contract types, canonical route and authority requirements agree.

The module accepts a configured HTTPS-or-loopback base URL, an injected
authenticated transport, and a typed request. It returns either a validated
canonical receipt or a typed refusal. Its implementation hides endpoint
formatting, response decoding, error mapping and secret-bearing headers.
Callers cannot select arbitrary paths, mutate GAOT projections optimistically,
or fabricate success.

## Invariants

- Mycelium is the exclusive canonical write path.
- A command is successful only when Mycelium returns a validated canonical
  receipt containing a command identifier, accepted timestamp and canonical
  version.
- Every command is attributed to an authenticated actor and is limited to the
  named command contract.
- The Tool Gateway alone executes external effects, after validating its
  authorisation envelope and replay protection.
- Critic and Guardian remain separate from Executor. `ACCEPTED` is projected
  only after Mycelium records the exact Guardian verdict.
- A bound GAOT target is projection-only. GAOT patch, checkout, comment,
  document and attachment mutations must remain denied.
- A retry retains the same canonical idempotency/correlation identity; a route
  mutation, replay or mismatched receipt is refused and recorded.

## Acceptance gates

| Gate | Required live proof | Mandatory negative proof |
| --- | --- | --- |
| A1 | Stop Mycelium; GAOT serves only the binding-scoped last-known projection; restore without donor execution. | Every command fails closed and canonical intent/event counts remain unchanged. |
| A2 | Stop/restart GAOT; Mycelium retains the canonical command, authority, audit and outbox history. | GAOT cannot reconstruct or mutate canonical state. |
| A3 | A real bound WorkUnit is visible through GAOT's read projection. | PATCH, checkout, comment, document and attachment attempts all return the projection-lock refusal with unchanged rows. |
| A4 | A governed worker remains readable in GAOT. | Heartbeat, queued-run claim and self-checkout are denied with no donor queue/run. |
| A5 | Every canonical WorkUnit status has its specified GAOT presentation. | Only `ACCEPTED` may be displayed as `done`. |
| A6 | An independent Critic PASS followed by a Guardian verdict for the exact succeeded run/evidence produces `ACCEPTED`. | Self-review, wrong run and wrong evidence are denied. |
| A7 | Reconciliation advances a bound target monotonically across all target kinds. | Replay, stale, equal-version conflict and re-point attempts cannot change the newer target. |
| A8 | A valid Tool Gateway envelope permits only the authorised capability. | Missing, hash-mismatched, expired, wrong-unit and replayed envelopes deny before credential resolution. |
| A9 | A current active actor/RoleVersion succeeds in its exact tenant. | Missing, expired, revoked, cross-tenant and donor-membership-only actors are denied without state change. |
| A10 | A clean Linux/Docker deployment passes build, migrations, authenticated health/read, browser evidence and final reconciliation. | No fixture, copied receipt, shared database or untracked runtime state is accepted as evidence. |

## Receipt and evidence format

Each test/rehearsal receipt contains `gate`, source SHAs, image digests,
deployment identifier, UTC start/end, actor class, command/correlation IDs,
redacted configuration-presence manifest, request/result status, canonical and
binding IDs, before/after counts, evidence IDs and `PASS`, `FAIL` or `BLOCKED`.
Browser evidence stores screenshots, trace, network log and console log as
supporting observations only. Secrets, raw JWTs, bearer values and database
URLs are never placed in receipts.

## Roles and stop conditions

| Role | Responsibility | Cannot do |
| --- | --- | --- |
| GAOT engineering | Build the adapter, projection/evidence surfaces and focused tests. | Decide canonical state or sign off acceptance. |
| Mycelium engineering | Own canonical commands, policy, audit/outbox and command receipts. | Allow GAOT direct storage mutation. |
| Tool Gateway | Enforce envelope and nonce checks before side effects. | Accept a Guardian decision by implication. |
| Critic | Independently review a finished run. | Accept its own output or act as Guardian. |
| Guardian | Approve live rehearsal and record final acceptance. | Delegate final acceptance to a worker. |

Stop the rehearsal immediately on an unexpected write, unauthorised success,
missing receipt, route/contract mismatch, non-redacted secret, or result that
cannot be reconciled to the fixed release identity. Mark that gate `FAIL` or
`BLOCKED`; do not proceed by retrying through another path.

## External prerequisites

- A fixed GAOT commit accepted for release and a clean build workspace.
- Persistent GAOT PostgreSQL and a separately migrated Mycelium database.
- Live authenticated Mycelium API, approved actor identity/JWKS configuration,
  and runtime-only secrets injected outside source control.
- A supported Linux/Docker execution host for the final live rehearsal.

## Delivery order

1. Freeze and reconcile the GAOT/Mycelium shared-command contract.
2. Create the command-client module and unit/contract tests.
3. Add receipt projection and fail-closed retry/replay behaviour.
4. Wire one named operator command only after its authority and live contract
   have been approved; do not use a preview as execution evidence.
5. Extend to the remaining named command flows and required negative tests.
6. Provision the two-service persistent rehearsal environment.
7. Execute and index A1-A10 evidence; seek Guardian acceptance only then.
