import type { Capability, RoleVersion } from "@genesis/domain";
import { roleVersionSpecSchema, type RoleVersionSpec } from "./schema.js";

/**
 * RoleVersion validation (Foundation Spec 02 §36).
 *
 * All RoleVersions must validate before activation. Validation includes:
 *  - schema correctness;
 *  - referenced capability existence;
 *  - referenced parent role existence;
 *  - no authority escalation;
 *  - no contradictory allow/deny state;
 *  - valid budget rules;
 *  - valid knowledge classifications;
 *  - valid delegation depth;
 *  - no prohibited Constitution conflicts.
 */

export interface RoleValidationIssue {
  code: string;
  path: string;
  message: string;
}

export interface RoleValidationResult {
  valid: boolean;
  issues: RoleValidationIssue[];
}

export interface ValidateRoleVersionInput {
  specification: unknown;
  /** Capability registry, used to check referenced capabilities exist. */
  capabilityRegistry: Capability[];
  /** Known role keys in the organisation, used to check parent/child references. */
  knownRoleKeys?: string[];
  /** The parent RoleVersion, when this version is being created by delegation. */
  parentRoleVersion?: RoleVersion;
  /** Absolute prohibitions from the active Company Constitution. */
  constitutionProhibitedActionKeys?: string[];
}

const EXECUTION_MODE_RESTRICTIVENESS = {
  AUTO: 0,
  APPROVAL_REQUIRED: 1,
  PREPARE_ONLY: 2,
} as const;

export function validateRoleVersion(
  input: ValidateRoleVersionInput,
): RoleValidationResult {
  const issues: RoleValidationIssue[] = [];

  const parsed = roleVersionSpecSchema.safeParse(input.specification);
  if (!parsed.success) {
    for (const issue of parsed.error.issues) {
      issues.push({
        code: "SCHEMA_INVALID",
        path: issue.path.join("."),
        message: issue.message,
      });
    }
    // Without a valid shape the semantic checks cannot run.
    return { valid: false, issues };
  }

  const spec = parsed.data;
  const knownCapabilities = new Set(
    input.capabilityRegistry.map((c) => c.key),
  );
  const knownRoleKeys = new Set(input.knownRoleKeys ?? []);

  checkCapabilityExistence(spec, knownCapabilities, issues);
  checkContradictoryGrants(spec, issues);
  checkParentRoleExistence(spec, knownRoleKeys, issues);
  checkDelegationDepth(spec, issues);
  checkBudgetRules(spec, issues);
  checkKnowledgeClassifications(spec, issues);
  checkConstitutionConflicts(spec, input, issues);
  checkAuthorityEscalation(spec, input.parentRoleVersion, issues);

  return { valid: issues.length === 0, issues };
}

function checkCapabilityExistence(
  spec: RoleVersionSpec,
  knownCapabilities: Set<string>,
  issues: RoleValidationIssue[],
): void {
  spec.capabilities.forEach((grant, index) => {
    if (!knownCapabilities.has(grant.capabilityKey)) {
      issues.push({
        code: "CAPABILITY_NOT_FOUND",
        path: `capabilities.${index}.capabilityKey`,
        message: `Capability "${grant.capabilityKey}" is not in the registry.`,
      });
    }
  });
}

function checkContradictoryGrants(
  spec: RoleVersionSpec,
  issues: RoleValidationIssue[],
): void {
  const seen = new Map<string, string>();
  spec.capabilities.forEach((grant, index) => {
    const existing = seen.get(grant.capabilityKey);
    if (existing !== undefined) {
      issues.push({
        code: "CONTRADICTORY_GRANT",
        path: `capabilities.${index}.capabilityKey`,
        message: `Capability "${grant.capabilityKey}" is granted more than once.`,
      });
    }
    seen.set(grant.capabilityKey, grant.effect);
  });

  spec.authority.decisionClasses.forEach((decision, index) => {
    const duplicates = spec.authority.decisionClasses.filter(
      (d) => d.decisionClass === decision.decisionClass,
    );
    if (duplicates.length > 1) {
      issues.push({
        code: "CONTRADICTORY_DECISION_CLASS",
        path: `authority.decisionClasses.${index}.decisionClass`,
        message: `Decision class "${decision.decisionClass}" is declared more than once.`,
      });
    }
  });
}

function checkParentRoleExistence(
  spec: RoleVersionSpec,
  knownRoleKeys: Set<string>,
  issues: RoleValidationIssue[],
): void {
  const manager = spec.reporting.defaultManagerRoleKey;
  if (manager !== undefined && knownRoleKeys.size > 0 && !knownRoleKeys.has(manager)) {
    issues.push({
      code: "PARENT_ROLE_NOT_FOUND",
      path: "reporting.defaultManagerRoleKey",
      message: `Manager role "${manager}" does not exist.`,
    });
  }

  spec.delegation.allowedChildRoleKeys.forEach((key, index) => {
    if (knownRoleKeys.size > 0 && !knownRoleKeys.has(key)) {
      issues.push({
        code: "CHILD_ROLE_NOT_FOUND",
        path: `delegation.allowedChildRoleKeys.${index}`,
        message: `Child role "${key}" does not exist.`,
      });
    }
  });
}

function checkDelegationDepth(
  spec: RoleVersionSpec,
  issues: RoleValidationIssue[],
): void {
  if (!spec.delegation.canDelegate && spec.delegation.allowedChildRoleKeys.length > 0) {
    issues.push({
      code: "DELEGATION_INCONSISTENT",
      path: "delegation.allowedChildRoleKeys",
      message: "A role that cannot delegate must not declare child roles.",
    });
  }
  if (!spec.delegation.canDelegate && spec.delegation.maximumDepth > 0) {
    issues.push({
      code: "DELEGATION_INCONSISTENT",
      path: "delegation.maximumDepth",
      message: "A role that cannot delegate must have maximumDepth 0.",
    });
  }
  if (spec.delegation.canDelegate && spec.delegation.maximumDepth < 1) {
    issues.push({
      code: "DELEGATION_INCONSISTENT",
      path: "delegation.maximumDepth",
      message: "A delegating role must have maximumDepth of at least 1.",
    });
  }
}

function checkBudgetRules(
  spec: RoleVersionSpec,
  issues: RoleValidationIssue[],
): void {
  const budget = spec.budget;
  if (!budget.maySpend) {
    const declared = [
      budget.autonomousSpendLimit,
      budget.taskSpendLimit,
      budget.projectSpendLimit,
      budget.approvalAbove,
    ].some((limit) => limit !== undefined);
    if (declared) {
      issues.push({
        code: "BUDGET_INCONSISTENT",
        path: "budget",
        message: "A role that may not spend must not declare spend limits.",
      });
    }
    return;
  }

  const currencies = new Set(
    [
      budget.autonomousSpendLimit,
      budget.taskSpendLimit,
      budget.projectSpendLimit,
      budget.approvalAbove,
    ]
      .filter((limit) => limit !== undefined)
      .map((limit) => limit.currency),
  );
  if (currencies.size > 1) {
    issues.push({
      code: "BUDGET_CURRENCY_MISMATCH",
      path: "budget",
      message: "All budget limits must use the same currency.",
    });
  }

  const autonomous = budget.autonomousSpendLimit?.amountMinorUnits;
  const task = budget.taskSpendLimit?.amountMinorUnits;
  const project = budget.projectSpendLimit?.amountMinorUnits;
  if (autonomous !== undefined && task !== undefined && autonomous > task) {
    issues.push({
      code: "BUDGET_ORDER_INVALID",
      path: "budget.autonomousSpendLimit",
      message: "Autonomous spend limit cannot exceed the task spend limit.",
    });
  }
  if (task !== undefined && project !== undefined && task > project) {
    issues.push({
      code: "BUDGET_ORDER_INVALID",
      path: "budget.taskSpendLimit",
      message: "Task spend limit cannot exceed the project spend limit.",
    });
  }
}

function checkKnowledgeClassifications(
  spec: RoleVersionSpec,
  issues: RoleValidationIssue[],
): void {
  const permitted = new Set(spec.knowledge.permittedClassifications);
  if (!permitted.has(spec.knowledge.maximumContextSensitivity)) {
    issues.push({
      code: "KNOWLEDGE_INCONSISTENT",
      path: "knowledge.maximumContextSensitivity",
      message:
        "Maximum context sensitivity must be one of the permitted classifications.",
    });
  }
  if (
    !spec.scope.organisationWide &&
    spec.knowledge.projectMemory === "ALL_PROJECTS"
  ) {
    issues.push({
      code: "KNOWLEDGE_SCOPE_VIOLATION",
      path: "knowledge.projectMemory",
      message:
        "A role that is not organisation-wide cannot read all project memory.",
    });
  }
}

function checkConstitutionConflicts(
  spec: RoleVersionSpec,
  input: ValidateRoleVersionInput,
  issues: RoleValidationIssue[],
): void {
  const prohibited = new Set(input.constitutionProhibitedActionKeys ?? []);
  if (prohibited.size === 0) return;

  spec.capabilities.forEach((grant, index) => {
    if (grant.effect === "ALLOW" && prohibited.has(grant.capabilityKey)) {
      issues.push({
        code: "CONSTITUTION_CONFLICT",
        path: `capabilities.${index}.capabilityKey`,
        message: `Capability "${grant.capabilityKey}" is prohibited by the Constitution.`,
      });
    }
  });
}

/**
 * Delegation cannot increase authority (Spec 02 §11, §31; Build Bible §94).
 *
 * A child may never hold a capability the parent does not hold, and may never
 * hold it in a less restrictive execution mode.
 */
function checkAuthorityEscalation(
  spec: RoleVersionSpec,
  parent: RoleVersion | undefined,
  issues: RoleValidationIssue[],
): void {
  if (parent === undefined) return;

  const parentGrants = new Map(
    parent.capabilities.map((grant) => [grant.capabilityKey, grant]),
  );

  spec.capabilities.forEach((childGrant, index) => {
    if (childGrant.effect === "DENY") return;

    const parentGrant = parentGrants.get(childGrant.capabilityKey);
    if (parentGrant === undefined || parentGrant.effect === "DENY") {
      issues.push({
        code: "AUTHORITY_ESCALATION",
        path: `capabilities.${index}.capabilityKey`,
        message: `Child role grants "${childGrant.capabilityKey}" which the parent does not hold.`,
      });
      return;
    }

    const parentRank = EXECUTION_MODE_RESTRICTIVENESS[parentGrant.executionMode];
    const childRank = EXECUTION_MODE_RESTRICTIVENESS[childGrant.executionMode];
    if (childRank < parentRank) {
      issues.push({
        code: "AUTHORITY_ESCALATION",
        path: `capabilities.${index}.executionMode`,
        message: `Child execution mode "${childGrant.executionMode}" is less restrictive than the parent's "${parentGrant.executionMode}".`,
      });
    }
  });

  if (spec.delegation.maximumDepth > parent.delegation.maximumDepth) {
    issues.push({
      code: "AUTHORITY_ESCALATION",
      path: "delegation.maximumDepth",
      message: "Child delegation depth exceeds the parent's.",
    });
  }

  const parentChildren = new Set(parent.delegation.allowedChildRoleKeys);
  spec.delegation.allowedChildRoleKeys.forEach((key, index) => {
    if (!parentChildren.has(key)) {
      issues.push({
        code: "AUTHORITY_ESCALATION",
        path: `delegation.allowedChildRoleKeys.${index}`,
        message: `Child may delegate to "${key}", which the parent may not.`,
      });
    }
  });
}
