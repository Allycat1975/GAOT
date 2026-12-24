import type {
  ActionPolicyRequest,
  AuthorityContext,
  AuthorityDecision,
  AutonomyLevel,
  CapabilityGrant,
  PolicyRef,
  RiskClass,
} from "@genesis/domain";
import { policyRef } from "./precedence.js";
import { checkBudget } from "./budget.js";
import { evaluateApprovals } from "./approval.js";
import { riskClassAtLeast } from "./risk.js";

/**
 * Authority resolution (Foundation Spec 02 §28; Build Bible §44, §47).
 *
 * Order of evaluation is normative:
 *
 *   1. organisation paused + side effect      → DENY
 *   2. constitution explicitly denies         → DENY
 *   3. role explicitly denies                 → DENY
 *   4. capability not granted                 → DENY
 *   5. project scope violation                → DENY
 *   6. budget threshold                       → REQUIRE_APPROVAL
 *   7. risk policy                            → REQUIRE_APPROVAL
 *   8. autonomy policy                        → REQUIRE_APPROVAL
 *   9. otherwise                              → ALLOW
 *
 * This function is pure. Every decision carries policyRefs so it is auditable.
 */

export function resolveAuthority(
  request: ActionPolicyRequest,
): AuthorityDecision {
  const { context } = request;

  // 1. A paused organisation cannot initiate new side-effecting actions.
  if (context.organisation.status === "PAUSED" && request.hasSideEffect) {
    return deny(
      "ORGANISATION_PAUSED",
      "The organisation is paused; new side effects are blocked.",
      [policyRef("ORGANISATION_POLICY", "organisation.status", "PAUSED")],
    );
  }

  // 2. Company Constitution prohibitions are absolute.
  const constitutionDenial = constitutionExplicitlyDenies(request);
  if (constitutionDenial !== undefined) return constitutionDenial;

  // 3. Role-level DENY grants.
  const roleDenial = roleExplicitlyDenies(request);
  if (roleDenial !== undefined) return roleDenial;

  // 4. The role must actually grant the capability.
  const grant = roleGrantsCapability(request);
  if (grant === undefined) {
    return deny(
      "CAPABILITY_NOT_GRANTED",
      `Role does not grant capability "${request.capabilityKey}".`,
      [policyRef("ROLE_VERSION", `capability:${request.capabilityKey}`)],
    );
  }

  // 4b. PREPARE_ONLY is a role-layer restriction: the agent may only prepare,
  // never execute. It is evaluated before any approval path so that a
  // prepare-only capability can never be escalated into execution.
  if (grant.executionMode === "PREPARE_ONLY") {
    return deny(
      "PREPARE_ONLY",
      `Capability "${request.capabilityKey}" is prepare-only for this role.`,
      [policyRef("ROLE_VERSION", `capability:${request.capabilityKey}`)],
    );
  }

  // 5. Project / task / workflow scope.
  const scopeDenial = outsideScope(request);
  if (scopeDenial !== undefined) return scopeDenial;

  // 6. Budget.
  const budgetDecision = budgetOutcome(request);
  if (budgetDecision !== undefined) return budgetDecision;

  // 7. Risk policy.
  const riskDecision = riskOutcome(request);
  if (riskDecision !== undefined) return riskDecision;

  // 8. Autonomy.
  const autonomyDecision = autonomyOutcome(request, grant);
  if (autonomyDecision !== undefined) return autonomyDecision;

  // 9. Allowed.
  return {
    outcome: "ALLOW",
    policyRefs: [
      policyRef("ROLE_VERSION", `capability:${request.capabilityKey}`),
      policyRef("AUTONOMY", context.autonomyLevel),
    ],
  };
}

// ---------------------------------------------------------------------------
// Layer checks
// ---------------------------------------------------------------------------

function constitutionExplicitlyDenies(
  request: ActionPolicyRequest,
): AuthorityDecision | undefined {
  const constitution = request.context.constitution;
  if (constitution === undefined) return undefined;

  const prohibition = constitution.prohibitedActions.find(
    (action) => action.key === request.capabilityKey,
  );
  if (prohibition === undefined) return undefined;

  return deny(
    "CONSTITUTION_DENIED",
    `The Company Constitution prohibits "${request.capabilityKey}".`,
    [
      policyRef(
        "COMPANY_CONSTITUTION",
        `prohibited:${prohibition.key}`,
        prohibition.description,
      ),
    ],
  );
}

function roleExplicitlyDenies(
  request: ActionPolicyRequest,
): AuthorityDecision | undefined {
  const grant = request.context.roleVersion.capabilities.find(
    (candidate) => candidate.capabilityKey === request.capabilityKey,
  );
  if (grant === undefined || grant.effect !== "DENY") return undefined;

  return deny(
    "ROLE_DENIED",
    `The role explicitly denies "${request.capabilityKey}".`,
    [policyRef("ROLE_VERSION", `capability:${request.capabilityKey}`)],
  );
}

function roleGrantsCapability(
  request: ActionPolicyRequest,
): CapabilityGrant | undefined {
  const grant = request.context.roleVersion.capabilities.find(
    (candidate) =>
      candidate.capabilityKey === request.capabilityKey &&
      candidate.effect === "ALLOW",
  );
  return grant;
}

function outsideScope(
  request: ActionPolicyRequest,
): AuthorityDecision | undefined {
  const { context } = request;

  const layers: Array<{
    refs: PolicyRef[];
    allowed?: string[];
    denied?: string[];
    maximumRiskClass?: RiskClass;
  }> = [];

  if (context.projectPolicy !== undefined) {
    layers.push({
      refs: [policyRef("PROJECT_POLICY", context.projectPolicy.projectId)],
      ...(context.projectPolicy.allowedCapabilityKeys !== undefined
        ? { allowed: context.projectPolicy.allowedCapabilityKeys }
        : {}),
      ...(context.projectPolicy.deniedCapabilityKeys !== undefined
        ? { denied: context.projectPolicy.deniedCapabilityKeys }
        : {}),
      ...(context.projectPolicy.maximumRiskClass !== undefined
        ? { maximumRiskClass: context.projectPolicy.maximumRiskClass }
        : {}),
    });
  }

  if (context.workflowPolicy !== undefined) {
    layers.push({
      refs: [policyRef("WORKFLOW_POLICY", context.workflowPolicy.workflowRunId)],
      ...(context.workflowPolicy.allowedCapabilityKeys !== undefined
        ? { allowed: context.workflowPolicy.allowedCapabilityKeys }
        : {}),
      ...(context.workflowPolicy.deniedCapabilityKeys !== undefined
        ? { denied: context.workflowPolicy.deniedCapabilityKeys }
        : {}),
    });
  }

  if (context.taskPolicy !== undefined) {
    layers.push({
      refs: [policyRef("TASK_POLICY", context.taskPolicy.taskId)],
      ...(context.taskPolicy.allowedCapabilityKeys !== undefined
        ? { allowed: context.taskPolicy.allowedCapabilityKeys }
        : {}),
      ...(context.taskPolicy.deniedCapabilityKeys !== undefined
        ? { denied: context.taskPolicy.deniedCapabilityKeys }
        : {}),
      ...(context.taskPolicy.maximumRiskClass !== undefined
        ? { maximumRiskClass: context.taskPolicy.maximumRiskClass }
        : {}),
    });
  }

  for (const layer of layers) {
    if (layer.denied?.includes(request.capabilityKey)) {
      return deny(
        "PROJECT_SCOPE_VIOLATION",
        `Capability "${request.capabilityKey}" is denied by a lower policy layer.`,
        layer.refs,
      );
    }
    if (
      layer.allowed !== undefined &&
      !layer.allowed.includes(request.capabilityKey)
    ) {
      return deny(
        "PROJECT_SCOPE_VIOLATION",
        `Capability "${request.capabilityKey}" is not in the layer allow-list.`,
        layer.refs,
      );
    }
    if (
      layer.maximumRiskClass !== undefined &&
      !riskClassAtLeast(layer.maximumRiskClass, request.riskClass)
    ) {
      return deny(
        "PROJECT_SCOPE_VIOLATION",
        `Risk class ${request.riskClass} exceeds the layer maximum ${layer.maximumRiskClass}.`,
        layer.refs,
      );
    }
  }

  return undefined;
}

function budgetOutcome(
  request: ActionPolicyRequest,
): AuthorityDecision | undefined {
  const budget = request.context.budget;
  const cost = request.estimatedCost;
  if (budget === undefined || cost === undefined) return undefined;

  const approvalAbove =
    request.context.roleVersion.budget.approvalAbove?.amountMinorUnits;
  const check = checkBudget(budget, cost, approvalAbove);

  if (!check.affordable) {
    return deny(
      check.reasonCode ?? "BUDGET_EXHAUSTED",
      `Budget does not permit a spend of ${cost.amountMinorUnits} ${cost.currency}.`,
      [policyRef("BUDGET", budget.budgetId)],
    );
  }

  if (check.requiresApproval) {
    return {
      outcome: "REQUIRE_APPROVAL",
      policyRefs: [policyRef("BUDGET", budget.budgetId, "Spend above approval threshold.")],
      requiredApprovers: [{ type: "HUMAN_OWNER", mode: "SINGLE" }],
    };
  }

  return undefined;
}

function riskOutcome(
  request: ActionPolicyRequest,
): AuthorityDecision | undefined {
  const { context } = request;

  const constitutionMax = context.constitution?.riskPolicy.maximumAutonomousRisk;
  const approval = evaluateApprovals(context.roleVersion.approvals, {
    capabilityKey: request.capabilityKey,
    riskClass: request.riskClass,
    ...(request.estimatedCost !== undefined
      ? {
          estimatedCostMinorUnits: request.estimatedCost.amountMinorUnits,
          currency: request.estimatedCost.currency,
        }
      : {}),
  });

  if (approval.required) {
    return {
      outcome: "REQUIRE_APPROVAL",
      policyRefs: [
        policyRef(
          "ROLE_VERSION",
          `approval:${request.capabilityKey}`,
          approval.reasonCode,
        ),
      ],
      requiredApprovers: approval.approvers,
    };
  }

  // The Constitution's risk policy caps autonomous business risk.
  if (constitutionMax !== undefined) {
    const businessRisk = request.estimatedRisk;
    if (businessRisk !== undefined) {
      const order = ["LOW", "MODERATE", "HIGH", "CRITICAL"];
      if (order.indexOf(businessRisk) > order.indexOf(constitutionMax)) {
        return {
          outcome: "REQUIRE_APPROVAL",
          policyRefs: [
            policyRef(
              "COMPANY_CONSTITUTION",
              "riskPolicy.maximumAutonomousRisk",
              `Business risk ${businessRisk} exceeds the autonomous maximum ${constitutionMax}.`,
            ),
          ],
          requiredApprovers: [{ type: "HUMAN_OWNER", mode: "SINGLE" }],
        };
      }
    }
  }

  return undefined;
}

function autonomyOutcome(
  request: ActionPolicyRequest,
  grant: CapabilityGrant,
): AuthorityDecision | undefined {
  const { context } = request;

  // GUIDED: most consequential actions require review.
  if (context.autonomyLevel === "GUIDED" && request.hasSideEffect) {
    return {
      outcome: "REQUIRE_APPROVAL",
      policyRefs: [policyRef("AUTONOMY", "GUIDED")],
      requiredApprovers: [{ type: "HUMAN_OWNER", mode: "SINGLE" }],
    };
  }

  // ASSISTED: internal low-risk work proceeds; material actions escalate.
  if (
    context.autonomyLevel === "ASSISTED" &&
    request.hasSideEffect &&
    request.riskClass !== "R0" &&
    request.riskClass !== "R1"
  ) {
    return {
      outcome: "REQUIRE_APPROVAL",
      policyRefs: [policyRef("AUTONOMY", "ASSISTED")],
      requiredApprovers: [{ type: "HUMAN_OWNER", mode: "SINGLE" }],
    };
  }

  // The role's own execution mode is authoritative for approval.
  if (grant.executionMode === "APPROVAL_REQUIRED") {
    return {
      outcome: "REQUIRE_APPROVAL",
      policyRefs: [policyRef("ROLE_VERSION", `capability:${request.capabilityKey}`)],
      requiredApprovers: [{ type: "HUMAN_OWNER", mode: "SINGLE" }],
    };
  }

  // A project autonomy ceiling can only be more restrictive.
  const ceiling = context.projectPolicy?.autonomyCeiling;
  if (ceiling !== undefined && request.hasSideEffect) {
    const order = ["GUIDED", "ASSISTED", "AUTONOMOUS"];
    if (order.indexOf(context.autonomyLevel) > order.indexOf(ceiling)) {
      return {
        outcome: "REQUIRE_APPROVAL",
        policyRefs: [
          policyRef(
            "PROJECT_POLICY",
            "autonomyCeiling",
            `Autonomy ${context.autonomyLevel} exceeds the project ceiling ${ceiling}.`,
          ),
        ],
        requiredApprovers: [{ type: "HUMAN_OWNER", mode: "SINGLE" }],
      };
    }
  }

  return undefined;
}

function deny(
  reasonCode: string,
  explanation: string,
  policyRefs: PolicyRef[],
): AuthorityDecision {
  return { outcome: "DENY", reasonCode, explanation, policyRefs };
}

/** Convenience: the effective autonomy for a context, capped by project policy. */
export function effectiveAutonomy(context: AuthorityContext): AutonomyLevel {
  const ceiling = context.projectPolicy?.autonomyCeiling;
  if (ceiling === undefined) return context.autonomyLevel;
  const order: AutonomyLevel[] = ["GUIDED", "ASSISTED", "AUTONOMOUS"];
  return order.indexOf(context.autonomyLevel) <= order.indexOf(ceiling)
    ? context.autonomyLevel
    : ceiling;
}
