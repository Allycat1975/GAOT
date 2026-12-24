/**
 * Command-name surface of the canonical command port.
 *
 * Wire names and governed command types are declared once, here, so the HTTP
 * router, the command service and the GAOT harness cannot drift apart. They are
 * strings on the wire and stable identifiers in an authorization decision.
 */

/**
 * The six harness commands added by the harness contract PRD (26 Oct 2026 §3).
 *
 * These are the PRD's "command type" names; each maps to one wire name, one
 * `MyceliumCommandPort` method and one `GovernedCommandType` member.
 */
export type HarnessCommandKind =
  | "WORK_UNIT_CLAIM"
  | "RUN_FAIL"
  | "ESCALATION_OPEN"
  | "ESCALATION_ANSWER"
  | "EVIDENCE_ATTACH"
  | "BUDGET_RESERVE";

/** Wire name per harness command, as matched by `POST /v1/commands/<wire name>`. */
export const MYCELIUM_COMMAND_NAMES = {
  WORK_UNIT_CLAIM: "work-unit/claim",
  RUN_FAIL: "run/fail",
  ESCALATION_OPEN: "escalation/open",
  ESCALATION_ANSWER: "escalation/answer",
  EVIDENCE_ATTACH: "evidence/attach",
  BUDGET_RESERVE: "budget/reserve",
} as const satisfies Readonly<Record<HarnessCommandKind, string>>;

/** A wire name accepted by the command router. */
export type MyceliumCommandWireName = (typeof MYCELIUM_COMMAND_NAMES)[HarnessCommandKind];

/**
 * The evidence-attestation command (decision paper of 26 Oct 2026, option iii).
 *
 * It is deliberately NOT a member of `HarnessCommandKind`: that union is the
 * six-command harness surface of PRD §3, each of which rides an idempotency key
 * and a lease. `verifier/attest` is idempotent by database constraint
 * (`evidence_attestations_once`) and carries no lease, so folding it into that
 * union would have quietly changed what "the six harness commands" means.
 */
export const ATTESTATION_COMMAND_WIRE_NAME = "verifier/attest" as const;

/** Governed command type for `verifier/attest`, evaluated against `evidence.attest`. */
export const ATTESTATION_GOVERNED_COMMAND_TYPE = "mycelium.verifier.attest" as const;

/**
 * Governed command type per harness command, as passed to `CommandAuthorizer`
 * and recorded in the policy decision. Follows the `mycelium.<resource>.<verb>`
 * form of the existing governed command types.
 */
export const MYCELIUM_GOVERNED_COMMAND_TYPES = {
  WORK_UNIT_CLAIM: "mycelium.work-unit.claim",
  RUN_FAIL: "mycelium.run.fail",
  ESCALATION_OPEN: "mycelium.escalation.open",
  ESCALATION_ANSWER: "mycelium.escalation.answer",
  EVIDENCE_ATTACH: "mycelium.evidence.attach",
  BUDGET_RESERVE: "mycelium.budget.reserve",
} as const satisfies Readonly<Record<HarnessCommandKind, string>>;

/** A governed command type belonging to the harness command surface. */
export type HarnessGovernedCommandType = (typeof MYCELIUM_GOVERNED_COMMAND_TYPES)[HarnessCommandKind];

/** The port method that serves each harness command. */
export const MYCELIUM_COMMAND_PORT_METHODS = {
  WORK_UNIT_CLAIM: "claimWorkUnit",
  RUN_FAIL: "failWorkUnitRun",
  ESCALATION_OPEN: "openEscalation",
  ESCALATION_ANSWER: "answerEscalation",
  EVIDENCE_ATTACH: "attachEvidence",
  BUDGET_RESERVE: "reserveBudget",
} as const satisfies Readonly<Record<HarnessCommandKind, string>>;
