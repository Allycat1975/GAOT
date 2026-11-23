# Guardian RoleSpec — proposal for approval

**Date:** 26 October 2026
**Status:** **DRAFT — not persisted.** No database row exists for this role.
**Spec:** `GUARDIAN_ROLESPEC_PROPOSAL_2026-10-26.json` (same directory)
**Validated:** against `packages/role-factory/src/schema.ts` — `roleVersionSpecSchema.safeParse` returns
**VALID** (8 capability grants, 8 authority flags, 5 decision classes).
**Blocks:** gate G10 — until an actor holds a validated role, every command returns
`503 command_transport_unavailable` / `403 command_denied`.

## Why a RoleSpec is needed at all

`PolicyEngineCommandAuthorizer` refuses a command unless the actor holds an active role version in
that organisation. The engine then reads two things from the specification:

| What the engine reads | What it gates |
|---|---|
| `authority.decisionClasses[]` | `CriticReview`, `GuardianVerdict` — consequential decisions |
| `authority.mayCreateProject / mayCreateTask / mayAssignTask / mayChangeWorkflow …` | `CreateGoal`, `CreateIntent`, `DispatchWorkUnit`, `UpdateGoal`, `AchieveGoal`, `ConfirmExecutionPlan` |

The flag mapping is fixed in `packages/policy-engine/src/domain-command.ts` and is not something
this role can redefine:

```
CreateGoal → mayCreateProject      CreateIntent → mayCreateTask
DispatchWorkUnit → mayAssignTask   UpdateGoal / AchieveGoal / ConfirmExecutionPlan → mayChangeWorkflow
GuardianVerdict → decisionClass "guardian_verdict"   CriticReview → decisionClass "critic_review"
```

## The five judgement calls in this draft

**1. The Guardian may not be the Critic.** `critic_review` is `DENY` and the corresponding
capability is `DENY / PREPARE_ONLY`. `GUARDIAN-GOVERNANCE.md` requires an independent Critic, and an
actor that can both review and accept defeats the separation the verdict is supposed to prove. If
you want one person to do both, that is a governance change and should be recorded as one.

**2. The Guardian does not speak for the organisation.** `externalCommunicationAllowed: false`,
`maySpeakOnBehalfOfCompany: false`, `mayRepresentOrganisationExternally: false`, drafts require
review. Consistent with "agents propose, the Guardian decides" — the Guardian is the decider, not an
outbound channel.

**3. No autonomous spend; $100 is the approval line.** `autonomousSpendLimit` is **zero** — no agent
spends anything without a Guardian decision. `taskSpendLimit` is **$2.00**, just under the most
expensive unit ever observed ($2.07), so a task cannot quietly outspend the worst case. Anything
above **$100.00** (`approvalAbove`, `amountMinorUnits: 10000`) requires explicit owner approval, and
so does R3 risk. Set by the Guardian on 26 October 2026.

**4. Runtime providers are Hermes and Ollama.** Taken from `ORCHESTRATION.md` (Hermes Genesis
Engineer on `deepseek-v4.1-flash`, Ollama local). `fallbackAllowed: false` so a provider fallback
cannot silently change who executed a Run. If you also run Claude Code, Codex or Cursor against this
role, they must be added or dispatch will refuse.

**5. Data reach is total, delegation is empty.** `maximumContextSensitivity: RESTRICTED` and
`projectMemory: ALL_PROJECTS` — the Guardian sees everything, including LEX material; the Chinese
Wall is enforced inside LEX, not by this role. `allowedChildRoleKeys: []` and
`mayCreateTemporaryRoles: false` because no child roles are certified yet; adding them is a separate
decision, not a default.

## What approval unlocks

On your word the sequence is:

1. compile this spec through `role-factory` → role version + `specification_hash`;
2. insert `roles.role_specs` + `roles.role_versions` + `mycelium.actor_role_assignments`;
3. mint an HS256 actor token (`sub` = `identity.users.auth_subject`, `exp` set);
4. drive `goal/create` → `plan/confirm` → `work-unit/dispatch` → `critic/review` → `guardian/verdict`
   from GAOT with the actor token, and record the receipts.

Step 4 is the first time a GAOT command reaches canonical state. Until then G10 stays open.

## What this proposal deliberately does not do

- It does not grant the Critic role, a CEO role, or any departmental role.
- It does not change any policy, constitution or approval threshold in code.
- It does not create a row anywhere. Nothing takes effect until it is compiled and assigned.
