# First governed command through the GAOT seam — receipt

**Date:** 26 October 2026
**Status:** Live proof, single local environment. Not a gate sign-off.
**What this is:** the first time a GAOT command reached canonical state and came back with a
canonical receipt. Gates G4 and G10 move from blocked to demonstrated-in-part; G11 still requires the
fixed release identity and the A1–A10 matrix.

---

## What was put in place

| Step | Artefact | Identifier |
|---|---|---|
| RoleSpec approved by the Guardian | `doc/genesis/GUARDIAN_ROLESPEC_PROPOSAL_2026-10-26.json` | hash `261f79f7528221d46cea99c5bd5a03f81238535a031fc635b5ed7e341e32a446` |
| Role compiled and persisted | `roles.role_specs` / `roles.role_versions` (v1, ACTIVE) | spec `cc76edbe-b120-4382-b2cd-a0a3b1c19e3a`, version `d7f0420d-c827-470b-aaec-92115332819e` |
| Human actor | `identity.users` + `org.memberships` | user `3b4a6873-14f0-4720-85bd-c79aaa84e0dd` |
| Authority proof | `mycelium.actor_role_assignments` (ACTIVE) | actor type `HUMAN` |
| Actor token | HS256, `sub` = `identity.users.auth_subject`, 1h expiry | minted by the bootstrap script |

Bootstrap: `MYCI Company/packages/database/scripts/bootstrap-guardian.ts`. It validates the spec
against `roleVersionSpecSchema`, refuses to overwrite a version whose hash has changed, and mints the
token. Nothing in it bypasses the policy engine.

## Positive proof

**Canonical service, direct:**

```
POST /v1/commands/goal/create   →   201
{"commandId":"c7c66131-7457-4bb2-aaa1-4836a2675915","canonicalVersion":1,"acceptedAt":"2026-10-26T16:22:52.949Z"}
```

**GAOT's own command client, unmodified, against the live service:**

```
GAOT client received canonical receipt:
{
  "commandId": "9afe44db-e428-4164-a0cf-0db7ae4b9391",
  "canonicalVersion": 1,
  "acceptedAt": "2026-10-26T16:23:25.367Z"
}
```

**Canonical state, read back from `work.goals`:**

```
{ title: 'Prove the governed command path', status: 'PLANNED', version: 1 }
{ title: 'Second governed goal',            status: 'PLANNED', version: 1 }
```

The receipt is `CommandReceipt` — `commandId`, `acceptedAt`, `canonicalVersion` — which is exactly the
shape `HttpMyceliumCommandClient` validates. The 502 receipt mismatch predicted in the reconciliation
did not occur, because the canonical service already produced the right envelope.

## Negative proof

| Attempt | Result |
|---|---|
| `createGoal` with no actor token | **401** |
| `createGoal` with a malformed actor token | **401** |
| `critic/review` submitted by the HUMAN Guardian | **409** `command_precondition_failed` — "a Critic review must be submitted by its attributable AGENT worker" |

The third is stronger than the `critic_review: DENY` in the RoleSpec: the canonical service refuses to
let a human be the Critic at all, so the separation of duties is structural rather than a policy
setting that could be edited.

## What this does not prove

- Not G11: no fixed release identity, no A1–A10 matrix, no clean Linux deployment.
- Not the full command set: eight commands are wired; `pause*`, `preview*` and
  `createIntentFromRoutine` have no server route.
- Not a receipt store: GAOT validated the receipt and returned it, but nothing persists it as
  evidence yet (gate G8).
- Not multi-actor: no Critic agent exists, so `critic/review` → `guardian/verdict` → `ACCEPTED` has
  not been exercised end to end.

## Reproduce

```bash
bash scripts/dev-two-service.sh
cd "$MYCI_DIR/packages/database"
DATABASE_URL=... SUPABASE_JWT_SECRET=<32+ chars> \
  node --import tsx scripts/bootstrap-guardian.ts <path-to-rolespec.json>
# restart Mycelium with the same SUPABASE_JWT_SECRET, then issue the command
```
