import type {
  AgentId,
  AgentRunId,
  OrganisationId,
  ProjectId,
  RoleVersionId,
  TaskId,
  WorkflowRunId,
} from "./ids.js";
import type { DecisionAlternative, EvidenceRef, Money } from "./common.js";
import type {
  AgentFailureCode,
  AutonomyLevel,
  DataClassification,
  MemoryType,
  ModelClass,
  RiskLevel,
  TrustLevel,
} from "./enums.js";
import type { AuthorityManifest } from "./authority.js";
import type { ToolActionResult } from "./tools.js";

/**
 * Agent runtime contracts (Foundation Spec 03; Build Bible §42, §48).
 *
 * Agents reason. Genesis authorises. Tools execute. Workflows persist.
 * Humans govern.
 */

// ---------------------------------------------------------------------------
// Instruction package (Foundation Spec 03 §4)
// ---------------------------------------------------------------------------

export interface InstructionPackage {
  identity: string;
  mission: string;
  responsibilities: string[];
  taskInstruction: string;
  principles: string[];
  escalationRules: string[];
  prohibitedActions: string[];
  communicationRules: string[];
  completionCriteria?: string[];
}

// ---------------------------------------------------------------------------
// Context bundle (Foundation Spec 03 §5, §6)
// ---------------------------------------------------------------------------

export interface ContextItem {
  id: string;
  sourceType: string;
  sourceId: string;
  content: string;
  trustLevel: TrustLevel;
  createdAt?: string;
  classification: DataClassification;
}

export interface MemoryContextItem extends ContextItem {
  memoryType: MemoryType;
  confidence?: number;
}

export interface DocumentContextItem extends ContextItem {
  documentId: string;
  versionId: string;
}

export interface DecisionContextItem extends ContextItem {
  decisionId: string;
}

export interface ContextBudget {
  maximumItems: number;
  maximumTokens: number;
  usedItems: number;
  usedTokens: number;
}

export interface ContextBundle {
  organisationContext: ContextItem[];
  projectContext: ContextItem[];
  taskContext: ContextItem[];
  memories: MemoryContextItem[];
  documents: DocumentContextItem[];
  decisions: DecisionContextItem[];
  relationshipContext?: ContextItem[];
  contextBudget: ContextBudget;
  generatedAt: string;
}

// ---------------------------------------------------------------------------
// Runtime constraints (Foundation Spec 03 §7)
// ---------------------------------------------------------------------------

export interface RuntimeConstraints {
  providerAllowList: string[];
  preferredModelClass: ModelClass;
  timeoutMs: number;
  maximumToolCalls: number;
  maximumDelegations: number;
  maximumCostMinorUnits?: number;
  allowFallback: boolean;
}

// ---------------------------------------------------------------------------
// Output contract (Foundation Spec 03 §33)
// ---------------------------------------------------------------------------

export interface OutputContract {
  schemaRef: string;
  validationMode: "STRICT" | "BEST_EFFORT";
  maximumRepairAttempts: number;
}

// ---------------------------------------------------------------------------
// Execution request / result (Foundation Spec 03 §3, §8)
// ---------------------------------------------------------------------------

export interface AgentExecutionRequest {
  runId: AgentRunId;
  organisationId: OrganisationId;
  agentInstanceId: AgentId;
  roleVersionId: RoleVersionId;
  projectId?: ProjectId;
  taskId?: TaskId;
  workflowRunId?: WorkflowRunId;
  instructionPackage: InstructionPackage;
  authorityManifest: AuthorityManifest;
  contextBundle: ContextBundle;
  outputContract?: OutputContract;
  runtimeConstraints: RuntimeConstraints;
  correlationId: string;
}

export interface AgentResumeRequest {
  runId: AgentRunId;
  toolResults?: ToolActionResult[];
  approvalDecision?: {
    approvalId: string;
    decision: "APPROVED" | "REJECTED";
  };
  correlationId: string;
}

export interface ProposedAction {
  proposalId: string;
  capabilityKey: string;
  reason: string;
  input: unknown;
  expectedOutcome?: string;
  estimatedRisk?: RiskLevel;
  estimatedCost?: Money;
}

export interface ProposedDelegation {
  roleKey: string;
  projectId?: ProjectId;
  objective: string;
  taskIds?: string[];
  requestedAutonomy?: AutonomyLevel;
  reason: string;
}

export interface ProposedMemory {
  type: MemoryType;
  content: string;
  sourceRefs: EvidenceRef[];
  confidence?: number;
  sensitivity: DataClassification;
}

export interface ProposedDomainMutation {
  commandType: string;
  payload: unknown;
  reason: string;
}

export interface Recommendation {
  summary: string;
  rationale: string;
  alternatives?: DecisionAlternative[];
  evidenceRefs?: EvidenceRef[];
  confidence?: number;
}

export interface RuntimeUsage {
  inputTokens: number;
  outputTokens: number;
  toolCalls: number;
  costMinorUnits?: number;
  currency?: string;
  durationMs: number;
}

export interface RuntimeDiagnostics {
  provider: string;
  model: string;
  failureCode?: AgentFailureCode;
  message?: string;
  retryable?: boolean;
}

/**
 * An agent does not directly mutate persistent domain objects. It proposes.
 * Genesis validates and applies.
 */
export interface AgentExecutionResult {
  runId: AgentRunId;
  status: "COMPLETED" | "WAITING_TOOL" | "WAITING_APPROVAL" | "FAILED";
  structuredOutput?: unknown;
  narrativeOutput?: string;
  proposedActions?: ProposedAction[];
  proposedDelegations?: ProposedDelegation[];
  proposedMemories?: ProposedMemory[];
  proposedMutations?: ProposedDomainMutation[];
  recommendation?: Recommendation;
  usage: RuntimeUsage;
  diagnostics?: RuntimeDiagnostics;
}

/**
 * Provider-neutral runtime interface (Build Bible §48).
 *
 * No package outside `runtime-openai` may import `@openai/agents`.
 */
export interface AgentRuntime {
  execute(request: AgentExecutionRequest): Promise<AgentExecutionResult>;
  resume(request: AgentResumeRequest): Promise<AgentExecutionResult>;
  cancel(runId: AgentRunId): Promise<void>;
}
