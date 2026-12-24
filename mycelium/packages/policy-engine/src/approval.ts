import type {
  ApprovalPolicy,
  ApprovalTrigger,
  ApproverRequirement,
  RiskClass,
} from "@genesis/domain";
import { riskClassAtLeast } from "./risk.js";

/**
 * Approval engine (Foundation Spec 02 §16, §17).
 *
 * Matches approval triggers against an action and derives the required
 * approvers. R3 always requires approval (INV-009, SEC-009).
 */

export interface ApprovalMatchInput {
  capabilityKey: string;
  riskClass: RiskClass;
  estimatedCostMinorUnits?: number;
  currency?: string;
  decisionClass?: string;
}

export interface ApprovalMatch {
  required: boolean;
  policies: ApprovalPolicy[];
  approvers: ApproverRequirement[];
  reasonCode?: string;
}

export function matchesTrigger(
  trigger: ApprovalTrigger,
  input: ApprovalMatchInput,
): boolean {
  switch (trigger.type) {
    case "RISK_CLASS":
      return riskClassAtLeast(input.riskClass, trigger.minimum);
    case "CAPABILITY":
      return trigger.capabilityKey === input.capabilityKey;
    case "SPEND":
      return (
        input.estimatedCostMinorUnits !== undefined &&
        input.currency === trigger.currency &&
        input.estimatedCostMinorUnits > trigger.amountGreaterThan
      );
    case "DECISION_CLASS":
      return (
        input.decisionClass !== undefined &&
        input.decisionClass === trigger.decisionClass
      );
  }
}

export function evaluateApprovals(
  policies: ApprovalPolicy[],
  input: ApprovalMatchInput,
): ApprovalMatch {
  const matched = policies.filter((policy) =>
    matchesTrigger(policy.trigger, input),
  );

  // R3 execution requires explicit current approval (SEC-009).
  const material = input.riskClass === "R3";
  if (matched.length === 0 && !material) {
    return { required: false, policies: [], approvers: [] };
  }

  const approvers = matched.map(toApproverRequirement);
  if (material && approvers.length === 0) {
    approvers.push({ type: "HUMAN_OWNER", mode: "SINGLE" });
  }

  return {
    required: true,
    policies: matched,
    approvers,
    ...(material && matched.length === 0
      ? { reasonCode: "R3_REQUIRES_APPROVAL" }
      : {}),
  };
}

function toApproverRequirement(policy: ApprovalPolicy): ApproverRequirement {
  const approver = policy.approver;
  switch (approver.type) {
    case "ROLE":
      return { type: "ROLE", roleKey: approver.roleKey, mode: policy.mode };
    case "HUMAN_OWNER":
      return { type: "HUMAN_OWNER", mode: policy.mode };
    case "SPECIFIC_ACTOR":
      return {
        type: "SPECIFIC_ACTOR",
        actorId: approver.actorId,
        mode: policy.mode,
      };
  }
}
