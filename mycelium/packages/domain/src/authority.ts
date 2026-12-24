import type {
  AgentId,
  BudgetId,
  OrganisationId,
  ProjectId,
  RoleVersionId,
  TaskId,
} from "./ids.js";
import type { ActorRef, Money } from "./common.js";
import type {
  AutonomyLevel,
  BudgetStatus,
  DataClassification,
  ExecutionMode,
  OrganisationStatus,
  RiskClass,
  RiskLevel,
} from "./enums.js";
import type {
  Capability,
  CapabilityLimits,
  CompanyConstitution,
  RoleVersion,
} from "./entities.js";

/**
 * Authority contracts (Foundation Spec 02; Build Bible §43, §44, §47).
 *
 * Effective authority is the intersection of every applicable policy layer.
 * Any layer may make the result more restrictive; no subordinate layer may
 * override an explicit higher-level prohibition.
 */

// ---------------------------------------------------------------------------
// Policy precedence (Build Bible §44)
// ---------------------------------------------------------------------------

export type PolicyLayer =
  | "SYSTEM_SAFETY"
  | "COMPANY_CONSTITUTION"
  | "ORGANISATION_POLICY"
  | "ROLE_VERSION"
  | "PROJECT_POLICY"
  | "WORKFLOW_POLICY"
  | "TASK_POLICY"
  | "AUTONOMY"
  | "BUDGET";

/** Highest to lowest. Lower layers cannot override higher layers. */
export const POLICY_PRECEDENCE: readonly PolicyLayer[] = [
  "SYSTEM_SAFETY",
  "COMPANY_CONSTITUTION",
  "ORGANISATION_POLICY",
  "ROLE_VERSION",
  "PROJECT_POLICY",
  "WORKFLOW_POLICY",
  "TASK_POLICY",
  "AUTONOMY",
  "BUDGET",
] as const;

export interface PolicyRef {
  layer: PolicyLayer;
  key: string;
  description?: string;
}

// ---------------------------------------------------------------------------
// Effective authority (Build Bible §43)
// ---------------------------------------------------------------------------

export interface EffectiveCapabilityGrant {
  capabilityKey: string;
  executionMode: ExecutionMode;
  riskClass: RiskClass;
  limits?: CapabilityLimits;
  policyRefs: PolicyRef[];
}

export interface EffectiveFinancialLimits {
  currency: string;
  maySpend: boolean;
  autonomousSpendLimitMinorUnits?: number;
  taskSpendLimitMinorUnits?: number;
  projectSpendLimitMinorUnits?: number;
  approvalAboveMinorUnits?: number;
}

export interface EffectiveDataScope {
  organisationMemory: boolean;
  projectMemory:
    | "NONE"
    | "CURRENT_PROJECT"
    | "ASSIGNED_PROJECTS"
    | "ALL_PROJECTS";
  permittedClassifications: DataClassification[];
  maximumContextSensitivity: DataClassification;
}

export interface EffectiveDelegationPolicy {
  canDelegate: boolean;
  maximumDepth: number;
  allowedChildRoleKeys: string[];
  mayReDelegate: boolean;
}

/**
 * Every AgentRun receives a machine-readable authority manifest.
 *
 * The agent MAY inspect this. The agent MUST NOT be trusted to enforce it.
 * The Tool Gateway independently enforces it (SEC-003, SEC-004).
 */
export interface AuthorityManifest {
  organisationId: OrganisationId;
  agentId: AgentId;
  roleVersionId: RoleVersionId;
  projectId?: ProjectId;
  taskId?: TaskId;
  autonomyLevel: AutonomyLevel;
  allowedCapabilities: EffectiveCapabilityGrant[];
  deniedCapabilities: string[];
  financialLimits: EffectiveFinancialLimits;
  dataAccess: EffectiveDataScope;
  delegation: EffectiveDelegationPolicy;
  issuedAt: string;
  expiresAt: string;
  manifestHash: string;
}

// ---------------------------------------------------------------------------
// Authority decision (Foundation Spec 02 §29; Build Bible §47)
// ---------------------------------------------------------------------------

export interface ApproverRequirement {
  type: "ROLE" | "HUMAN_OWNER" | "SPECIFIC_ACTOR";
  roleKey?: string;
  actorId?: string;
  mode: "SINGLE" | "ALL" | "ANY";
}

export type AuthorityDecision =
  | { outcome: "ALLOW"; policyRefs: PolicyRef[] }
  | {
      outcome: "REQUIRE_APPROVAL";
      policyRefs: PolicyRef[];
      requiredApprovers: ApproverRequirement[];
    }
  | {
      outcome: "DENY";
      reasonCode: string;
      explanation: string;
      policyRefs: PolicyRef[];
    };

// ---------------------------------------------------------------------------
// Policy inputs
// ---------------------------------------------------------------------------

export interface ProjectPolicy {
  projectId: ProjectId;
  allowedCapabilityKeys?: string[];
  deniedCapabilityKeys?: string[];
  maximumRiskClass?: RiskClass;
  autonomyCeiling?: AutonomyLevel;
  budgetId?: BudgetId;
}

export interface TaskPolicy {
  taskId: TaskId;
  allowedCapabilityKeys?: string[];
  deniedCapabilityKeys?: string[];
  maximumRiskClass?: RiskClass;
}

export interface WorkflowPolicy {
  workflowRunId: string;
  allowedCapabilityKeys?: string[];
  deniedCapabilityKeys?: string[];
}

export interface BudgetState {
  budgetId: BudgetId;
  currency: string;
  hardLimitMinorUnits: number;
  softLimitMinorUnits?: number;
  spentMinorUnits: number;
  reservedMinorUnits: number;
  status: BudgetStatus;
}

/**
 * Everything the authority resolver needs. All policy inputs are supplied by
 * the caller from PostgreSQL; the resolver itself is pure.
 */
export interface AuthorityContext {
  organisation: { id: OrganisationId; status: OrganisationStatus };
  constitution?: CompanyConstitution;
  roleVersion: RoleVersion;
  autonomyLevel: AutonomyLevel;
  projectPolicy?: ProjectPolicy;
  taskPolicy?: TaskPolicy;
  workflowPolicy?: WorkflowPolicy;
  budget?: BudgetState;
  capability?: Capability;
}

export interface ActionPolicyRequest {
  organisationId: OrganisationId;
  actor: ActorRef;
  capabilityKey: string;
  input: unknown;
  estimatedCost?: Money;
  /** Business risk of the action. Distinct from the tool risk class. */
  estimatedRisk?: RiskLevel;
  riskClass: RiskClass;
  hasSideEffect: boolean;
  context: AuthorityContext;
}

export interface DelegationPolicyRequest {
  organisationId: OrganisationId;
  parentRoleVersion: RoleVersion;
  childRoleVersion: RoleVersion;
  /** The child's role key, matched against `allowedChildRoleKeys`. */
  childRoleKey: string;
  requestedAutonomy: AutonomyLevel;
  projectId?: ProjectId;
  currentDepth: number;
}

export interface DomainCommandPolicyRequest {
  organisationId: OrganisationId;
  actor: ActorRef;
  commandType: string;
  payload: unknown;
  context: AuthorityContext;
}

/** The authority decision point (Build Bible §47). */
export interface PolicyEngine {
  evaluateAction(request: ActionPolicyRequest): Promise<AuthorityDecision>;
  evaluateDelegation(
    request: DelegationPolicyRequest,
  ): Promise<AuthorityDecision>;
  evaluateDomainCommand(
    request: DomainCommandPolicyRequest,
  ): Promise<AuthorityDecision>;
}
