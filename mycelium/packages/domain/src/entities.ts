import type {
  AgentId,
  BudgetId,
  ConstitutionId,
  DepartmentId,
  OrganisationId,
  ProjectId,
  RoleVersionId,
  UserId,
} from "./ids.js";
import type {
  ActorRef,
  DecisionAlternative,
  EvidenceRef,
  MetricTarget,
  Money,
  SuccessCriterion,
} from "./common.js";
import type {
  AgentEmploymentType,
  AgentStatus,
  AutonomyLevel,
  BudgetPeriod,
  BudgetScope,
  BudgetStatus,
  ConstitutionStatus,
  DataClassification,
  DepartmentStatus,
  GoalScope,
  GoalStatus,
  MembershipRole,
  MembershipStatus,
  MilestoneStatus,
  OrganisationStatus,
  Priority,
  ProjectMemberRole,
  ProjectStatus,
  RiskLevel,
  RoleCategory,
  RoleVersionStatus,
  TaskStatus,
  WorkflowDefinitionStatus,
  WorkflowRunStatus,
} from "./enums.js";

// ---------------------------------------------------------------------------
// Organisation (Foundation Spec 01 §4)
// ---------------------------------------------------------------------------

export interface Organisation {
  id: OrganisationId;
  name: string;
  slug: string;
  status: OrganisationStatus;
  defaultAutonomyLevel: AutonomyLevel;
  constitutionId: ConstitutionId;
  createdAt: string;
  updatedAt: string;
  version: number;
}

// ---------------------------------------------------------------------------
// Company Constitution (Foundation Spec 01 §5)
// ---------------------------------------------------------------------------

export interface Principle {
  key: string;
  text: string;
}

export interface ProhibitedAction {
  key: string;
  description: string;
  absolute: boolean;
}

export interface ApprovalRule {
  key: string;
  description: string;
  trigger: string;
  approver: string;
}

export interface FinancialRule {
  key: string;
  description: string;
  limit?: Money;
}

export interface RiskPolicy {
  key: string;
  description: string;
  maximumAutonomousRisk: RiskLevel;
}

export interface DataPolicy {
  key: string;
  description: string;
  permittedClassifications: DataClassification[];
}

export interface CompanyConstitution {
  id: ConstitutionId;
  organisationId: OrganisationId;
  version: number;
  status: ConstitutionStatus;
  purpose: string;
  principles: Principle[];
  prohibitedActions: ProhibitedAction[];
  mandatoryApprovals: ApprovalRule[];
  financialRules: FinancialRule[];
  riskPolicy: RiskPolicy;
  dataPolicy: DataPolicy;
  effectiveFrom: string;
  supersedesId?: ConstitutionId;
  createdBy: ActorRef;
  createdAt: string;
}

// ---------------------------------------------------------------------------
// Department (Foundation Spec 01 §6)
// ---------------------------------------------------------------------------

export interface Department {
  id: DepartmentId;
  organisationId: OrganisationId;
  name: string;
  code: string;
  parentDepartmentId?: DepartmentId;
  purpose?: string;
  status: DepartmentStatus;
  createdAt: string;
  updatedAt: string;
}

// ---------------------------------------------------------------------------
// RoleSpec (Foundation Spec 02 §3)
// ---------------------------------------------------------------------------

export interface RoleSpec {
  id: string;
  organisationId: OrganisationId;
  key: string;
  displayName: string;
  category: RoleCategory;
  description: string;
}

// ---------------------------------------------------------------------------
// RoleVersion (Foundation Spec 02 §4)
// ---------------------------------------------------------------------------

export interface RoleIdentity {
  title: string;
  shortTitle?: string;
  organisationalPurpose: string;
}

export interface RoleScope {
  organisationWide: boolean;
  allowedDepartmentIds?: string[];
  allowedProjectTypes?: string[];
  projectBound: boolean;
  dataClassifications: DataClassification[];
  geographicRestrictions?: string[];
}

export interface Responsibility {
  key: string;
  description: string;
  mandatory: boolean;
  priority: "PRIMARY" | "SECONDARY" | "ADVISORY";
}

export interface RoleObjective {
  key: string;
  description: string;
  priorityWeight: number;
  constraints?: string[];
}

export interface KPI {
  key: string;
  name: string;
  measurementType: "COUNT" | "CURRENCY" | "PERCENTAGE" | "DURATION" | "SCORE";
  target?: number;
  period?: "TASK" | "PROJECT" | "MONTH" | "QUARTER" | "YEAR";
  direction: "MAXIMISE" | "MINIMISE" | "TARGET";
}

export interface ReportingPolicy {
  defaultManagerRoleKey?: string;
  mayReportDirectlyToHuman: boolean;
  progressCadence:
    | "EVENT_DRIVEN"
    | "DAILY"
    | "WEEKLY"
    | "PROJECT_MILESTONE";
  escalateFailures: boolean;
  escalateMaterialRisk: boolean;
}

export interface DelegationPolicy {
  canDelegate: boolean;
  maximumDepth: number;
  maximumActiveSubordinates?: number;
  allowedChildRoleKeys: string[];
  mayCreateTemporaryRoles: boolean;
  requiresApprovalForNewRole: boolean;
  mayReDelegate: boolean;
}

export interface PolicyCondition {
  key: string;
  description: string;
}

export interface CapabilityLimits {
  maxCallsPerTask?: number;
  maxCallsPerHour?: number;
  maxCostPerCall?: Money;
  recipientDomains?: string[];
  resourceScopes?: string[];
  allowedHours?: { timezone: string; start: string; end: string };
}

export interface CapabilityGrant {
  capabilityKey: string;
  effect: "ALLOW" | "DENY";
  executionMode: "AUTO" | "APPROVAL_REQUIRED" | "PREPARE_ONLY";
  conditions?: PolicyCondition[];
  limits?: CapabilityLimits;
}

export interface DecisionAuthority {
  decisionClass: string;
  effect: "ALLOW" | "DENY" | "APPROVAL_REQUIRED";
  maxRiskLevel?: RiskLevel;
  projectScopeOnly?: boolean;
}

export interface AuthorityPolicy {
  decisionClasses: DecisionAuthority[];
  mayCreateProject: boolean;
  mayPauseProject: boolean;
  mayCancelProject: boolean;
  mayCreateTask: boolean;
  mayAssignTask: boolean;
  mayInstantiateAgent: boolean;
  mayRetireAgent: boolean;
  mayChangeWorkflow: boolean;
  mayRepresentOrganisationExternally: boolean;
}

export type Approver =
  | { type: "ROLE"; roleKey: string }
  | { type: "HUMAN_OWNER" }
  | { type: "SPECIFIC_ACTOR"; actorId: string };

export type ApprovalTrigger =
  | { type: "RISK_CLASS"; minimum: "R0" | "R1" | "R2" | "R3" }
  | { type: "CAPABILITY"; capabilityKey: string }
  | { type: "SPEND"; currency: string; amountGreaterThan: number }
  | { type: "DECISION_CLASS"; decisionClass: string };

export interface ApprovalPolicy {
  trigger: ApprovalTrigger;
  approver: Approver;
  mode: "SINGLE" | "ALL" | "ANY";
  expiresAfterSeconds?: number;
}

export interface RoleBudgetPolicy {
  maySpend: boolean;
  autonomousSpendLimit?: Money;
  taskSpendLimit?: Money;
  projectSpendLimit?: Money;
  approvalAbove?: Money;
}

export interface KnowledgePolicy {
  organisationMemory: boolean;
  projectMemory: "NONE" | "CURRENT_PROJECT" | "ASSIGNED_PROJECTS" | "ALL_PROJECTS";
  permittedClassifications: DataClassification[];
  permittedDocumentTypes?: string[];
  forbiddenSources?: string[];
  maximumContextSensitivity: DataClassification;
}

export interface CommunicationPolicy {
  internalTone: "CONCISE" | "DETAILED" | "EXECUTIVE";
  externalCommunicationAllowed: boolean;
  maySpeakOnBehalfOfCompany: boolean;
  signatureIdentity?: string;
  externalDraftRequiresReview: boolean;
}

export interface EscalationCondition {
  key: string;
  description: string;
}

export interface EscalationPolicy {
  escalateWhen: EscalationCondition[];
  defaultEscalationTarget: "MANAGER" | "EXECUTIVE" | "OWNER";
  maximumRetriesBeforeEscalation: number;
}

export interface RuntimePolicy {
  allowedProviders: string[];
  preferredCapabilityClass: "FAST" | "BALANCED" | "DEEP_REASONING" | "CODING" | "RESEARCH";
  maximumRunCost?: Money;
  maximumRunSeconds?: number;
  maximumToolCalls?: number;
  fallbackAllowed: boolean;
  humanReviewOnProviderFallback?: boolean;
}

export interface OutputPolicy {
  requireStructuredOutput: boolean;
  schemaRef?: string;
  requireEvidence: boolean;
  requireConfidence: boolean;
  requireAlternativesForRecommendations: boolean;
  minimumEvidenceCount?: number;
}

export interface RoleVersion {
  id: RoleVersionId;
  roleSpecId: string;
  organisationId: OrganisationId;
  version: number;
  status: RoleVersionStatus;
  identity: RoleIdentity;
  mission: string;
  scope: RoleScope;
  responsibilities: Responsibility[];
  objectives: RoleObjective[];
  kpis: KPI[];
  reporting: ReportingPolicy;
  delegation: DelegationPolicy;
  capabilities: CapabilityGrant[];
  authority: AuthorityPolicy;
  approvals: ApprovalPolicy[];
  budget: RoleBudgetPolicy;
  knowledge: KnowledgePolicy;
  communication: CommunicationPolicy;
  escalation: EscalationPolicy;
  operatingPrinciples: string[];
  prohibitedActions: ProhibitedAction[];
  runtime: RuntimePolicy;
  outputRequirements: OutputPolicy;
  effectiveFrom?: string;
  supersedesVersionId?: RoleVersionId;
  createdAt: string;
  createdBy: ActorRef;
}

// ---------------------------------------------------------------------------
// AgentInstance (Foundation Spec 01 §8)
// ---------------------------------------------------------------------------

export interface AgentInstance {
  id: AgentId;
  organisationId: OrganisationId;
  roleVersionId: RoleVersionId;
  displayName: string;
  managerAgentId?: AgentId;
  departmentId?: DepartmentId;
  projectId?: ProjectId;
  employmentType: AgentEmploymentType;
  status: AgentStatus;
  autonomyLevel: AutonomyLevel;
  runtimeProfileId: string;
  currentTaskId?: string;
  createdAt: string;
  retiredAt?: string;
  version: number;
}

// ---------------------------------------------------------------------------
// HumanMember (Foundation Spec 01 §9)
// ---------------------------------------------------------------------------

export interface HumanMember {
  id: string;
  organisationId: OrganisationId;
  userId: UserId;
  displayName: string;
  membershipRole: MembershipRole;
  status: MembershipStatus;
}

// ---------------------------------------------------------------------------
// Project (Foundation Spec 01 §11)
// ---------------------------------------------------------------------------

export interface Project {
  id: ProjectId;
  organisationId: OrganisationId;
  name: string;
  code: string;
  objective: string;
  description?: string;
  executiveSponsorId?: AgentId;
  leadAgentId?: AgentId;
  status: ProjectStatus;
  priority: Priority;
  riskLevel: RiskLevel;
  budgetId?: BudgetId;
  startAt?: string;
  targetAt?: string;
  successCriteria: SuccessCriterion[];
  createdBy: ActorRef;
  createdAt: string;
  updatedAt: string;
  version: number;
}

export interface ProjectMember {
  id: string;
  organisationId: OrganisationId;
  projectId: ProjectId;
  actor: ActorRef;
  roleVersionId?: RoleVersionId;
  projectRole: ProjectMemberRole;
  joinedAt: string;
  removedAt?: string;
}

// ---------------------------------------------------------------------------
// Goal / Milestone (Foundation Spec 01 §13, §14)
// ---------------------------------------------------------------------------

export interface Goal {
  id: string;
  organisationId: OrganisationId;
  projectId?: ProjectId;
  parentGoalId?: string;
  scope: GoalScope;
  title: string;
  description: string;
  status: GoalStatus;
  owner: ActorRef;
  successMeasures: MetricTarget[];
  targetAt?: string;
  createdAt: string;
  updatedAt: string;
}

export interface Milestone {
  id: string;
  organisationId: OrganisationId;
  projectId: ProjectId;
  goalId?: string;
  title: string;
  status: MilestoneStatus;
  targetAt?: string;
  completedAt?: string;
}

// ---------------------------------------------------------------------------
// Task (Foundation Spec 01 §15, §16)
// ---------------------------------------------------------------------------

export interface OutputContractRef {
  schemaRef: string;
  validationMode: "STRICT" | "BEST_EFFORT";
}

export interface Task {
  id: string;
  organisationId: OrganisationId;
  projectId?: ProjectId;
  goalId?: string;
  milestoneId?: string;
  parentTaskId?: string;
  title: string;
  description: string;
  requestedBy: ActorRef;
  assignedTo?: ActorRef;
  status: TaskStatus;
  priority: Priority;
  riskLevel: RiskLevel;
  expectedOutput?: OutputContractRef;
  outputArtifactId?: string;
  dueAt?: string;
  startedAt?: string;
  completedAt?: string;
  failureReason?: string;
  createdAt: string;
  updatedAt: string;
  version: number;
}

export interface TaskDependency {
  predecessorTaskId: string;
  successorTaskId: string;
  dependencyType: "BLOCKS" | "REQUIRES_OUTPUT" | "REQUIRES_APPROVAL";
}

// ---------------------------------------------------------------------------
// Decision (Foundation Spec 01 §17)
// ---------------------------------------------------------------------------

export interface Decision {
  id: string;
  organisationId: OrganisationId;
  projectId?: ProjectId;
  taskId?: string;
  title: string;
  decision: string;
  madeBy: ActorRef;
  rationale: string;
  alternatives: DecisionAlternative[];
  evidenceRefs: EvidenceRef[];
  assumptions: string[];
  confidence?: number;
  expectedOutcome?: string;
  actualOutcome?: string;
  supersedesDecisionId?: string;
  createdAt: string;
}

// ---------------------------------------------------------------------------
// Opportunity (Foundation Spec 01 §18)
// ---------------------------------------------------------------------------

export interface Opportunity {
  id: string;
  organisationId: OrganisationId;
  projectId?: ProjectId;
  title: string;
  description: string;
  type: string;
  stage: string;
  estimatedValue?: Money;
  confidence?: number;
  owner: ActorRef;
  evidenceRefs: EvidenceRef[];
  createdAt: string;
  updatedAt: string;
}

// ---------------------------------------------------------------------------
// Workflow (Foundation Spec 01 §19, §20)
// ---------------------------------------------------------------------------

export interface WorkflowStepDefinition {
  key: string;
  name: string;
  type: string;
  config?: Record<string, unknown>;
}

export interface WorkflowDefinition {
  id: string;
  organisationId: OrganisationId;
  name: string;
  version: number;
  inputSchemaRef: string;
  outputSchemaRef?: string;
  status: WorkflowDefinitionStatus;
  steps: WorkflowStepDefinition[];
  createdAt: string;
}

export interface WorkflowRun {
  id: string;
  organisationId: OrganisationId;
  workflowDefinitionId: string;
  workflowVersion: number;
  projectId?: ProjectId;
  taskId?: string;
  status: WorkflowRunStatus;
  temporalWorkflowId?: string;
  startedAt?: string;
  completedAt?: string;
  createdAt: string;
}

// ---------------------------------------------------------------------------
// AgentRun (Foundation Spec 01 §21)
// ---------------------------------------------------------------------------

export interface AgentRun {
  id: string;
  organisationId: OrganisationId;
  agentInstanceId: AgentId;
  roleVersionId: RoleVersionId;
  projectId?: ProjectId;
  taskId?: string;
  workflowRunId?: string;
  runtimeProvider: string;
  runtimeModel: string;
  status: string;
  contextSnapshotId: string;
  inputArtifactId?: string;
  outputArtifactId?: string;
  startedAt?: string;
  completedAt?: string;
  failureCode?: string;
  createdAt: string;
}

// ---------------------------------------------------------------------------
// Capability / ToolConnection (Foundation Spec 01 §22, §23)
// ---------------------------------------------------------------------------

export interface Capability {
  id: string;
  key: string;
  name: string;
  description: string;
  category: string;
  riskClass: "R0" | "R1" | "R2" | "R3";
  inputSchemaRef: string;
  outputSchemaRef: string;
  enabled: boolean;
}

export interface ToolConnection {
  id: string;
  organisationId: OrganisationId;
  provider: string;
  displayName: string;
  supportedCapabilityKeys: string[];
  credentialReference: string;
  status: string;
  createdAt: string;
}

// ---------------------------------------------------------------------------
// ApprovalRequest (Foundation Spec 01 §24)
// ---------------------------------------------------------------------------

export interface ApprovalRequest {
  id: string;
  organisationId: OrganisationId;
  actionRequestId: string;
  requestedBy: ActorRef;
  requiredApproverType: "OWNER" | "ADMIN" | "EXECUTIVE" | "SPECIFIC_ACTOR";
  requiredApproverId?: string;
  riskClass: "R0" | "R1" | "R2" | "R3";
  title: string;
  summary: string;
  consequence?: string;
  payloadSnapshotId: string;
  status: string;
  expiresAt?: string;
  resolvedBy?: ActorRef;
  resolvedAt?: string;
  rejectionReason?: string;
  createdAt: string;
}

// ---------------------------------------------------------------------------
// Budget (Foundation Spec 01 §25)
// ---------------------------------------------------------------------------

export interface Budget {
  id: BudgetId;
  organisationId: OrganisationId;
  scope: BudgetScope;
  scopeId: string;
  currency: string;
  hardLimit: number;
  softLimit?: number;
  period: BudgetPeriod;
  spent: number;
  reserved: number;
  status: BudgetStatus;
}

// ---------------------------------------------------------------------------
// MemoryRecord (Foundation Spec 01 §26)
// ---------------------------------------------------------------------------

export interface MemoryRecord {
  id: string;
  organisationId: OrganisationId;
  projectId?: ProjectId;
  type: string;
  title?: string;
  content: string;
  sourceRef?: EvidenceRef;
  confidence?: number;
  sensitivity: DataClassification;
  validFrom?: string;
  validUntil?: string;
  createdBy: ActorRef;
  createdAt: string;
}

// ---------------------------------------------------------------------------
// Document (Foundation Spec 01 §27, §28)
// ---------------------------------------------------------------------------

export interface Document {
  id: string;
  organisationId: OrganisationId;
  projectId?: ProjectId;
  title: string;
  classification: DataClassification;
  currentVersionId: string;
  createdBy: ActorRef;
  createdAt: string;
}

export interface DocumentVersion {
  id: string;
  organisationId: OrganisationId;
  documentId: string;
  version: number;
  objectStorageKey: string;
  contentHash: string;
  mimeType: string;
  fileSize: number;
  extractedTextKey?: string;
  createdBy: ActorRef;
  createdAt: string;
}

// ---------------------------------------------------------------------------
// Relationships (Foundation Spec 01 §29, §30, §31)
// ---------------------------------------------------------------------------

export interface Contact {
  id: string;
  organisationId: OrganisationId;
  firstName?: string;
  lastName?: string;
  jobTitle?: string;
  externalOrganisationId?: string;
  email?: string;
  phone?: string;
  source?: string;
  createdAt: string;
  updatedAt: string;
}

export interface ExternalOrganisation {
  id: string;
  organisationId: OrganisationId;
  legalName: string;
  tradingName?: string;
  website?: string;
  category?: string;
  createdAt: string;
}

export interface Interaction {
  id: string;
  organisationId: OrganisationId;
  projectId?: ProjectId;
  contactId?: string;
  externalOrganisationId?: string;
  type: string;
  direction: string;
  occurredAt: string;
  summary: string;
  actor: ActorRef;
  sourceArtifactId?: string;
}

// ---------------------------------------------------------------------------
// AuditEvent (Foundation Spec 01 §32)
// ---------------------------------------------------------------------------

export interface AuditEvent {
  id: string;
  organisationId: OrganisationId;
  actor: ActorRef;
  action: string;
  resourceType: string;
  resourceId: string;
  requestId?: string;
  workflowRunId?: string;
  agentRunId?: string;
  metadata?: Record<string, unknown>;
  createdAt: string;
}
