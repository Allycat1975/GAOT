# GAOT Completion Execution Contract

**Status:** Binding for the GAOT completion programme from 26 October 2026.  
**Completion state at issue:** Blocked; no gate is grandfathered from a
different source SHA or environment.

## Source and runtime identity

Every evidence item names:

- GAOT commit SHA and repository remotes;
- Mycelium commit SHA and deployment identity;
- GAOT and Mycelium database identities (non-secret labels only);
- command/work-unit/correlation identifiers; and
- UTC timestamp, actor class and test verdict.

An untracked state directory, a historical receipt, a mocked transport, or a
receipt from another SHA cannot establish completion.

## Command contract

GAOT may call only a named Mycelium command through `MyceliumCommandClient`.
Each call carries the organisation identifier, authenticated actor context and
the command's explicitly typed fields. The client sends no arbitrary route,
database query, raw bearer value, or optimistic GAOT state update.

Mycelium must return this receipt shape before GAOT records success:

```text
commandId: canonical identifier
acceptedAt: ISO-8601 timestamp
canonicalVersion: monotonic positive version
```

The GAOT and Mycelium package contracts are version-pinned together. A route is
callable only when its method name, path, request shape, authority preconditions
and receipt shape are represented in that reviewed shared version. Contract
drift is `BLOCKED`, not an invitation to coerce types or fall back to a generic
HTTP proxy.

Transport failures, non-2xx responses, invalid receipt fields, version
conflicts and unauthorised actors produce a visible blocked/failed result. They
do not retry into a different route and do not change canonical presentation.

## Authority and effect rules

- GAOT operator controls do not grant canonical authority.
- Mycelium policy decides whether a named command is accepted.
- Tool Gateway validates capability, payload hash, work unit, run, expiry,
  signature and nonce before any external effect.
- A Guardian verdict is bound to the exact WorkUnit, Run, evidence and
  rationale. It cannot be inferred from a completed execution.

## Evidence contract

For A1-A10, record request-safe HTTP status/body, server logs, before/after
counts, command receipts and screenshots/traces where applicable. Redact all
credentials and secret values. An evidence index must map every acceptance
criterion to one fresh final-deployment artefact and its verdict.

The index includes A1-A10, the exact live rehearsal step, source SHAs/image
digests, deployment identifier, redacted configuration-presence manifest,
actor class, correlation/command IDs, before/after counters and evidence IDs.
It records `PASS`, `FAIL` or `BLOCKED` for each row. A failure stops the
associated sequence; it cannot be overwritten by a later green unit test.

## Sign-off rule

GAOT is **Complete** only when all A1-A10 verdicts pass in the same fixed,
live, persistent two-service deployment; the final evidence index contains no
blocked/fail row; and the Guardian records explicit acceptance. Until then
GENIE must describe GAOT according to its lower evidenced status.
