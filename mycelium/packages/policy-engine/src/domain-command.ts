import type {
  AuthorityDecision,
  DomainCommandPolicyRequest,
  PolicyRef,
} from "@genesis/domain";
import { policyRef } from "./precedence.js";
import {
  COMMAND_CAPABILITY_REQUIREMENTS,
  type CommandCapabilityRequirement,
} from "./capability-keys.js";

/**
 * Domain command evaluation (Build Bible §40, §79).
 *
 * Agents may propose internal state changes, but those commands execute
 * through application services under the same authority rules. Agent-generated
 * SQL is never permitted.
 *
 * Evaluation order is normative: organisation paused → role ACTIVE → internal
 * command → capability-gated command → decision class → authority flag →
 * unrecognised command. A command appears in at most one of those tables, and
 * a command in none of them is denied.
 */

/** Commands that mutate state and therefore require a granted authority flag. */
const COMMAND_AUTHORITY_FLAGS: Record<
  string,
  keyof DomainCommandPolicyRequest["context"]["roleVersion"]["authority"]
> = {
  CreateProject: "mayCreateProject",
  PauseProject: "mayPauseProject",
  CancelProject: "mayCancelProject",
  CreateTask: "mayCreateTask",
  AssignTask: "mayAssignTask",
  InstantiateAgent: "mayInstantiateAgent",
  RetireAgent: "mayRetireAgent",
  ChangeWorkflow: "mayChangeWorkflow",
  // Mycelium commands use the same canonical authority flags as their domain
  // equivalents. They are registered here so unknown commands still deny.
  CreateIntent: "mayCreateTask",
  CreateGoal: "mayCreateProject",
  UpdateGoal: "mayChangeWorkflow",
  AchieveGoal: "mayChangeWorkflow",
  ConfirmExecutionPlan: "mayChangeWorkflow",
  DispatchWorkUnit: "mayAssignTask",
};

/** A Guardian verdict is a consequential decision, never a generic note. */
const COMMAND_DECISION_CLASSES: Record<string, string> = {
  CriticReview: "critic_review",
  GuardianVerdict: "guardian_verdict",
};

/**
 * Commands that are always internal and low-risk when the role is active.
 *
 * `ExecuteAssignedWork` stays here because `run.start` / `run.complete` ride on
 * it. The six harness commands deliberately no longer map to it: they were
 * ALLOWed by this set before any capability was read, which is the hole
 * `capability-keys.ts` closes. Do not add a harness command back to this set.
 */
const INTERNAL_COMMANDS = new Set([
  "CreateOpportunity",
  "RecordDecision",
  "CreateMemory",
  "UpdateOpportunityStage",
  "CreateDocument",
  "ExecuteAssignedWork",
]);

export function evaluateDomainCommand(
  request: DomainCommandPolicyRequest,
): AuthorityDecision {
  const { context } = request;
  const refs: PolicyRef[] = [
    policyRef("ROLE_VERSION", `command:${request.commandType}`),
  ];

  if (context.organisation.status === "PAUSED") {
    return deny(
      "ORGANISATION_PAUSED",
      "The organisation is paused; new domain mutations are blocked.",
      [policyRef("ORGANISATION_POLICY", "organisation.status", "PAUSED")],
    );
  }

  if (context.roleVersion.status !== "ACTIVE") {
    return deny(
      "ROLE_NOT_ACTIVE",
      "The role version is not active.",
      [policyRef("ROLE_VERSION", context.roleVersion.id)],
    );
  }

  if (INTERNAL_COMMANDS.has(request.commandType)) {
    return { outcome: "ALLOW", policyRefs: refs };
  }

  // Capability-gated commands. These have no authority-flag fallback: the role
  // version must carry the capability, and the actor type must be one the
  // command admits. Evaluated before the flag table so a command that appears
  // in both places can never be satisfied by a flag alone.
  const capabilityRequirement = COMMAND_CAPABILITY_REQUIREMENTS[request.commandType];
  if (capabilityRequirement !== undefined) {
    return evaluateCommandCapability(request, capabilityRequirement, refs);
  }

  const decisionClass = COMMAND_DECISION_CLASSES[request.commandType];
  if (decisionClass !== undefined) {
    return evaluateDecisionClass(request, decisionClass, refs);
  }

  const flag = COMMAND_AUTHORITY_FLAGS[request.commandType];
  if (flag === undefined) {
    // Unknown commands are never silently allowed.
    return deny(
      "COMMAND_NOT_PERMITTED",
      `Command "${request.commandType}" is not a recognised domain command.`,
      refs,
    );
  }

  if (context.roleVersion.authority[flag] !== true) {
    return deny(
      "COMMAND_NOT_PERMITTED",
      `The role is not authorised to execute "${request.commandType}".`,
      refs,
    );
  }

  return { outcome: "ALLOW", policyRefs: refs };
}

/**
 * Capability (and actor-type) gate for a command that names one.
 *
 * Order is normative and every branch fails shut:
 *
 *   1. actor type not in the command's allowed set              → DENY
 *   2. role version carries no grant for the capability         → DENY
 *   3. any grant for the capability is DENY                     → DENY
 *   4. the ALLOW grant is PREPARE_ONLY                          → DENY
 *   5. the ALLOW grant is APPROVAL_REQUIRED                     → REQUIRE_APPROVAL
 *   6. otherwise                                                → ALLOW
 *
 * Step 2 is the fail-closed rule the harness contract needs: an older role
 * version that predates these keys is denied, not grandfathered in.
 */
function evaluateCommandCapability(
  request: DomainCommandPolicyRequest,
  requirement: CommandCapabilityRequirement,
  refs: PolicyRef[],
): AuthorityDecision {
  const actorType = request.actor.type;
  const capabilityRef = policyRef("ROLE_VERSION", `capability:${requirement.capabilityKey}`);
  const scopedRefs = [...refs, capabilityRef];

  if (
    requirement.requiredActorTypes !== undefined &&
    !requirement.requiredActorTypes.includes(actorType)
  ) {
    return deny(
      "ACTOR_TYPE_NOT_PERMITTED",
      `"${request.commandType}" requires ${requirement.requiredActorTypes.join(" or ")} authority; ${actorType} is refused.`,
      scopedRefs,
    );
  }

  const grants = request.context.roleVersion.capabilities.filter(
    (candidate) => candidate.capabilityKey === requirement.capabilityKey,
  );

  if (grants.length === 0) {
    return deny(
      "CAPABILITY_NOT_GRANTED",
      `The role version does not grant "${requirement.capabilityKey}", which "${request.commandType}" requires.`,
      scopedRefs,
    );
  }

  if (grants.some((candidate) => candidate.effect === "DENY")) {
    return deny(
      "ROLE_DENIED",
      `The role version explicitly denies "${requirement.capabilityKey}".`,
      scopedRefs,
    );
  }

  const grant = grants[0];
  const executionMode = grant?.executionMode ?? "PREPARE_ONLY";

  if (executionMode === "PREPARE_ONLY") {
    return deny(
      "PREPARE_ONLY",
      `Capability "${requirement.capabilityKey}" is prepare-only for this role.`,
      scopedRefs,
    );
  }

  if (executionMode === "APPROVAL_REQUIRED") {
    return {
      outcome: "REQUIRE_APPROVAL",
      policyRefs: scopedRefs,
      requiredApprovers: [{ type: "HUMAN_OWNER", mode: "SINGLE" }],
    };
  }

  return { outcome: "ALLOW", policyRefs: scopedRefs };
}

function evaluateDecisionClass(
  request: DomainCommandPolicyRequest,
  decisionClass: string,
  refs: PolicyRef[],
): AuthorityDecision {
  const grant = request.context.roleVersion.authority.decisionClasses.find(
    (candidate) => candidate.decisionClass === decisionClass,
  );

  if (grant === undefined || grant.effect === "DENY") {
    return deny(
      "DECISION_CLASS_NOT_PERMITTED",
      `The role is not authorised to make a "${decisionClass}" decision.`,
      [...refs, policyRef("ROLE_VERSION", `decision:${decisionClass}`)],
    );
  }

  if (grant.effect === "APPROVAL_REQUIRED") {
    // DecisionAuthority identifies a decision but does not name an approver.
    // An approval-required decision without an ApprovalPolicy must fail shut.
    const approval = request.context.roleVersion.approvals.find(
      (policy) => policy.trigger.type === "DECISION_CLASS" && policy.trigger.decisionClass === decisionClass,
    );
    if (approval === undefined) {
      return deny(
        "DECISION_APPROVAL_POLICY_MISSING",
        `"${decisionClass}" requires approval but no approver policy is configured.`,
        [...refs, policyRef("ROLE_VERSION", `decision:${decisionClass}`)],
      );
    }
    const approver = approval.approver;
    const requiredApprovers = approver.type === "ROLE"
      ? [{ type: "ROLE" as const, roleKey: approver.roleKey, mode: approval.mode }]
      : approver.type === "HUMAN_OWNER"
        ? [{ type: "HUMAN_OWNER" as const, mode: approval.mode }]
        : [{ type: "SPECIFIC_ACTOR" as const, actorId: approver.actorId, mode: approval.mode }];
    return {
      outcome: "REQUIRE_APPROVAL",
      policyRefs: [...refs, policyRef("ROLE_VERSION", `approval:decision:${decisionClass}`)],
      requiredApprovers,
    };
  }

  return {
    outcome: "ALLOW",
    policyRefs: [...refs, policyRef("ROLE_VERSION", `decision:${decisionClass}`)],
  };
}

function deny(
  reasonCode: string,
  explanation: string,
  policyRefs: PolicyRef[],
): AuthorityDecision {
  return { outcome: "DENY", reasonCode, explanation, policyRefs };
}
