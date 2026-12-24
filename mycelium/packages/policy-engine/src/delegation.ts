import type {
  AuthorityDecision,
  DelegationPolicyRequest,
  PolicyRef,
} from "@genesis/domain";
import { policyRef } from "./precedence.js";

/**
 * Delegation evaluation (Foundation Spec 02 §11, §31, §32; Build Bible §94).
 *
 * Delegation cannot increase authority. A child may never hold a capability
 * the parent does not hold, nor hold it in a less restrictive execution mode.
 */

const EXECUTION_MODE_RESTRICTIVENESS = {
  AUTO: 0,
  APPROVAL_REQUIRED: 1,
  PREPARE_ONLY: 2,
} as const;

const AUTONOMY_ORDER = ["GUIDED", "ASSISTED", "AUTONOMOUS"] as const;

export function evaluateDelegation(
  request: DelegationPolicyRequest,
): AuthorityDecision {
  const { parentRoleVersion: parent, childRoleVersion: child } = request;
  const refs: PolicyRef[] = [
    policyRef("ROLE_VERSION", `delegation:${parent.id}`),
  ];

  if (!parent.delegation.canDelegate) {
    return deny(
      "DELEGATION_NOT_PERMITTED",
      "The parent role may not delegate.",
      refs,
    );
  }

  if (request.currentDepth >= parent.delegation.maximumDepth) {
    return deny(
      "MAX_DELEGATION_DEPTH",
      `Delegation depth ${request.currentDepth} has reached the parent maximum ${parent.delegation.maximumDepth}.`,
      refs,
    );
  }

  if (
    parent.delegation.allowedChildRoleKeys.length > 0 &&
    !parent.delegation.allowedChildRoleKeys.includes(request.childRoleKey)
  ) {
    return deny(
      "CHILD_ROLE_NOT_ALLOWED",
      `The parent may not delegate to role "${request.childRoleKey}".`,
      refs,
    );
  }

  // Autonomy may not be increased by delegation.
  if (
    AUTONOMY_ORDER.indexOf(request.requestedAutonomy) >
    AUTONOMY_ORDER.indexOf(parentAutonomyCeiling(parent))
  ) {
    return deny(
      "AUTONOMY_ESCALATION",
      "Delegation cannot grant a higher autonomy level than the parent holds.",
      refs,
    );
  }

  // Capability escalation check.
  const parentGrants = new Map(
    parent.capabilities.map((grant) => [grant.capabilityKey, grant]),
  );

  for (const childGrant of child.capabilities) {
    if (childGrant.effect === "DENY") continue;

    const parentGrant = parentGrants.get(childGrant.capabilityKey);
    if (parentGrant === undefined || parentGrant.effect === "DENY") {
      return deny(
        "AUTHORITY_ESCALATION",
        `Child grants "${childGrant.capabilityKey}" which the parent does not hold.`,
        refs,
      );
    }

    if (
      EXECUTION_MODE_RESTRICTIVENESS[childGrant.executionMode] <
      EXECUTION_MODE_RESTRICTIVENESS[parentGrant.executionMode]
    ) {
      return deny(
        "AUTHORITY_ESCALATION",
        `Child execution mode "${childGrant.executionMode}" is less restrictive than the parent's "${parentGrant.executionMode}".`,
        refs,
      );
    }
  }

  if (child.delegation.maximumDepth > parent.delegation.maximumDepth) {
    return deny(
      "AUTHORITY_ESCALATION",
      "Child delegation depth exceeds the parent's.",
      refs,
    );
  }

  return { outcome: "ALLOW", policyRefs: refs };
}

/**
 * The parent's autonomy ceiling is derived from its runtime policy: a role
 * that requires human review on fallback is treated as ASSISTED at most.
 */
function parentAutonomyCeiling(
  parent: DelegationPolicyRequest["parentRoleVersion"],
): (typeof AUTONOMY_ORDER)[number] {
  return parent.runtime.humanReviewOnProviderFallback === true
    ? "ASSISTED"
    : "AUTONOMOUS";
}

function deny(
  reasonCode: string,
  explanation: string,
  policyRefs: PolicyRef[],
): AuthorityDecision {
  return { outcome: "DENY", reasonCode, explanation, policyRefs };
}
