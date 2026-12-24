import type {
  AgentRunId,
  OrganisationId,
  ProjectId,
  TaskId,
  ToolActionId,
} from "./ids.js";
import type { ActorRef, Money } from "./common.js";
import type { CapabilityCategory, RiskClass } from "./enums.js";
import type { Capability } from "./entities.js";
import type { PolicyRef } from "./authority.js";

/**
 * Tool execution contracts (Foundation Spec 03 §11–§20; Build Bible §50–§53).
 *
 * The Tool Gateway exclusively owns authorised external side effects.
 * `request()` and `execute()` MUST remain distinct: no caller receives an
 * `AuthorisedToolAction` except after policy evaluation.
 */

// ---------------------------------------------------------------------------
// Request (Foundation Spec 03 §12)
// ---------------------------------------------------------------------------

export interface ToolActionRequest<TInput = unknown> {
  id: ToolActionId;
  organisationId: OrganisationId;
  requestedBy: ActorRef;
  agentRunId?: AgentRunId;
  taskId?: TaskId;
  projectId?: ProjectId;
  capabilityKey: string;
  input: TInput;
  reason: string;
  /** Estimated cost, used to reserve budget before execution (§39). */
  estimatedCost?: Money;
  authorityManifestHash?: string;
  idempotencyKey: string;
  requestedAt: string;
}

// ---------------------------------------------------------------------------
// Evaluation (Foundation Spec 03 §13)
// ---------------------------------------------------------------------------

export type ToolActionEvaluation =
  | {
      outcome: "DENIED";
      requestId: ToolActionId;
      reasonCode: string;
      explanation: string;
      policyRefs: PolicyRef[];
    }
  | {
      outcome: "APPROVAL_REQUIRED";
      requestId: ToolActionId;
      approvalRequestId: string;
      policyRefs: PolicyRef[];
    }
  | {
      outcome: "AUTHORISED";
      authorisedAction: AuthorisedToolAction;
      policyRefs: PolicyRef[];
    };

// ---------------------------------------------------------------------------
// Authorised action (Foundation Spec 03 §14)
// ---------------------------------------------------------------------------

/**
 * The authorisation snapshot records exactly why execution was permitted.
 * This object is the only input `execute()` accepts.
 */
export interface AuthorisedToolAction {
  actionId: ToolActionId;
  requestId: ToolActionId;
  organisationId: OrganisationId;
  capabilityKey: string;
  validatedInput: unknown;
  connectionId: string;
  idempotencyKey: string;
  authorisationSnapshot: string;
  payloadHash: string;
  approvalId?: string;
  expiresAt: string;
}

// ---------------------------------------------------------------------------
// Result (Foundation Spec 03 §15, §16)
// ---------------------------------------------------------------------------

export interface ToolError {
  code: string;
  message: string;
  retryable: boolean;
  providerCode?: string;
}

export interface ToolActionResult<T = unknown> {
  actionId: ToolActionId;
  status: "SUCCEEDED" | "FAILED" | "PARTIALLY_SUCCEEDED" | "UNKNOWN";
  output?: T;
  externalReference?: string;
  error?: ToolError;
  startedAt: string;
  completedAt: string;
  providerMetadata?: Record<string, unknown>;
}

export interface ReconciliationResult {
  status: "SUCCEEDED" | "FAILED" | "UNKNOWN";
  externalReference?: string;
  output?: unknown;
  explanation: string;
}

// ---------------------------------------------------------------------------
// Execution context and credentials (Foundation Spec 03 §19, §20; §53)
// ---------------------------------------------------------------------------

export interface ResolvedSecret {
  /** Provider credential material. MUST NOT be returned to the agent runtime. */
  value: string;
  expiresAt?: string;
}

/**
 * Exists only inside trusted tool execution infrastructure (Build Bible §53).
 * Agents receive `connectionId` and `capabilityKey` — never a token or key.
 */
export interface CredentialResolver {
  getSecret(connectionId: string): Promise<ResolvedSecret>;
}

export interface ToolExecutionContext {
  organisationId: OrganisationId;
  actionId: ToolActionId;
  connectionId: string;
  correlationId: string;
  credentials: CredentialResolver;
  abortSignal: AbortSignal;
}

// ---------------------------------------------------------------------------
// Capability adapter (Foundation Spec 03 §18; Build Bible §50)
// ---------------------------------------------------------------------------

export interface CapabilityAdapter<TInput = unknown, TOutput = unknown> {
  readonly capabilityKey: string;
  validateInput(input: unknown): TInput;
  execute(
    context: ToolExecutionContext,
    input: TInput,
  ): Promise<TOutput>;
  reconcile?(
    context: ToolExecutionContext,
    action: AuthorisedToolAction,
  ): Promise<ReconciliationResult>;
}

// ---------------------------------------------------------------------------
// Capability registry (Build Bible §24, §104)
// ---------------------------------------------------------------------------

export interface CapabilityDefinition {
  key: string;
  name: string;
  description: string;
  category: CapabilityCategory;
  riskClass: RiskClass;
  inputSchemaRef: string;
  outputSchemaRef: string;
  enabled: boolean;
}

export interface CapabilityRegistry {
  get(capabilityKey: string): Promise<Capability | undefined>;
  list(): Promise<Capability[]>;
}

// ---------------------------------------------------------------------------
// Gateway (Foundation Spec 03 §11; Build Bible §51)
// ---------------------------------------------------------------------------

export interface ToolGateway {
  request(request: ToolActionRequest): Promise<ToolActionEvaluation>;
  execute(action: AuthorisedToolAction): Promise<ToolActionResult>;
  reconcile(actionId: ToolActionId): Promise<ToolActionResult>;
}

/** Cost estimate used for budget reservation before execution. */
export interface CostEstimate {
  amount: Money;
  source: "CAPABILITY_DEFAULT" | "REQUEST" | "PROVIDER_QUOTE";
}
