import type { ActorRef } from "@genesis/domain";

/**
 * Capability keys and actor-type rules for the six harness commands
 * (`docs/2026-10-26-harness-contract-prd.md` §3).
 *
 * Why this file exists: a domain command could previously reach ALLOW on the
 * role's authority flags alone, and `ExecuteAssignedWork` — the semantic the
 * harness commands shared — is an INTERNAL command, i.e. ALLOW for any ACTIVE
 * role version before a capability is ever read. The harness commands are not
 * "internal work": each one acts on a run somebody else may own. So each names
 * a capability the role version must actually grant, and the absence of a
 * grant is a denial — never an inherited permission.
 *
 * Key naming follows the existing capability registry (`memory.search`,
 * `task.create`, `email.send`, `payment.initiate`, `production.delete`):
 * `<resource>.<verb>`, lowercase, dot separated. The PRD writes the same six
 * capabilities in snake_case; the mapping is one-to-one and exhaustive:
 *
 *   claim_work_unit     -> work_unit.claim
 *   fail_work_unit_run  -> run.fail
 *   escalate_work_unit  -> escalation.open
 *   answer_escalation   -> escalation.answer
 *   attach_evidence     -> evidence.attach
 *   reserve_budget      -> budget.reserve
 *
 * No role-spec schema change is implied: `capabilityKey` is a free-form string
 * in `roleVersionSpecSchema` and in `schemas/roles/role-version.v1.json`, so a
 * role version may carry these keys without a migration. What a role version
 * does *not* do is inherit them.
 */
export const HARNESS_CAPABILITY_KEYS = {
  claimWorkUnit: "work_unit.claim",
  failWorkUnitRun: "run.fail",
  openEscalation: "escalation.open",
  answerEscalation: "escalation.answer",
  attachEvidence: "evidence.attach",
  reserveBudget: "budget.reserve",
} as const;

export type HarnessCapabilityKey =
  (typeof HARNESS_CAPABILITY_KEYS)[keyof typeof HARNESS_CAPABILITY_KEYS];

/**
 * The evidence-attestation capability (`verifier/attest`).
 *
 * Deliberately separate from `HARNESS_CAPABILITY_KEYS`: that table is the six
 * PRD §3 harness commands, and a seventh entry there would change what the
 * harness contract means. This key is the Critic's — the independent verifier
 * already required before acceptance (000020) — and it is granted to no other
 * role by default. Like the harness keys it has no authority-flag fallback: a
 * role version that does not carry it is denied, never grandfathered in.
 *
 * IMPORTANT, and not resolvable in code: role versions are hash-pinned, and the
 * Guardian's standing grants cover the six harness keys. `evidence.attest` is a
 * seventh key, so no existing role version can carry it — a NEW Critic role
 * version is required before this command can be authorised for anybody. This
 * mapping does not mutate a role row; it makes the command evaluate against the
 * key so that the grant becomes a role-version change, not a code change.
 */
export const ATTESTATION_CAPABILITY_KEY = "evidence.attest";

/** Actor types, taken from the canonical actor reference rather than restated. */
export type CommandActorType = ActorRef["type"];

/**
 * A domain command that requires a capability grant.
 *
 * `requiredActorTypes` is absolute: no grant can widen it. When it is absent
 * any actor type may issue the command (subject to the capability); when it is
 * present, an actor type not in the list is refused before the capability is
 * even read.
 */
export interface CommandCapabilityRequirement {
  /** The role version must carry this key with a non-DENY grant. */
  capabilityKey: string;
  /** The only actor types that may issue this command, if restricted. */
  requiredActorTypes?: readonly CommandActorType[];
}

/**
 * The command→capability table. A command listed here is evaluated only
 * through its capability: it has no authority-flag fallback and is not an
 * INTERNAL command. Because the lookup is by exact key, a command that is
 * accidentally dropped from this table does not become permissive — it falls
 * through to `COMMAND_AUTHORITY_FLAGS` (which does not name it) and is denied
 * as unrecognised.
 *
 * `escalation.answer` is a non-agent command. Answering an escalation decides
 * how another actor's work proceeds and moves the unit back to LEASED, so it is
 * human or Guardian authority — an agent may never answer an escalation,
 * including its own role's, including its own escalation. The rule is written
 * as an allow-list (`HUMAN`, `SYSTEM`) rather than as "not AGENT" so that any
 * actor type added later is refused by default instead of being admitted by
 * omission. `self_answer_forbidden` in the store remains the second,
 * row-locked half of that guarantee.
 */
export const COMMAND_CAPABILITY_REQUIREMENTS: Readonly<
  Record<string, CommandCapabilityRequirement>
> = {
  ClaimWorkUnit: {
    capabilityKey: HARNESS_CAPABILITY_KEYS.claimWorkUnit,
    requiredActorTypes: ["AGENT"],
  },
  FailWorkUnitRun: {
    capabilityKey: HARNESS_CAPABILITY_KEYS.failWorkUnitRun,
  },
  OpenEscalation: {
    capabilityKey: HARNESS_CAPABILITY_KEYS.openEscalation,
    requiredActorTypes: ["AGENT"],
  },
  AnswerEscalation: {
    capabilityKey: HARNESS_CAPABILITY_KEYS.answerEscalation,
    requiredActorTypes: ["HUMAN", "SYSTEM"],
  },
  AttachEvidence: {
    capabilityKey: HARNESS_CAPABILITY_KEYS.attachEvidence,
  },
  ReserveBudget: {
    capabilityKey: HARNESS_CAPABILITY_KEYS.reserveBudget,
  },
  /**
   * `verifier/attest`. An AGENT only: a HUMAN cannot sign under a registered
   * key without holding its private half, and a SYSTEM actor has no key pair.
   * The store repeats the actor-type rule inside the transaction and then
   * proves the key, so this is the early refusal, not the only one.
   */
  AttestEvidence: {
    capabilityKey: ATTESTATION_CAPABILITY_KEY,
    requiredActorTypes: ["AGENT"],
  },
};
