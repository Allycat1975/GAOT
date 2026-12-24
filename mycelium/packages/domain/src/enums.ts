/**
 * Shared enums and union types used across the domain model.
 *
 * These are the canonical value sets from Foundation Spec 01, 02 and 03.
 */

export type AutonomyLevel = "GUIDED" | "ASSISTED" | "AUTONOMOUS";

export type OrganisationStatus =
  | "ACTIVE"
  | "PAUSED"
  | "SUSPENDED"
  | "ARCHIVED";

export type RoleCategory =
  | "EXECUTIVE"
  | "MANAGER"
  | "SPECIALIST"
  | "REVIEWER"
  | "SERVICE"
  | "EXECUTOR";

export type RoleVersionStatus = "DRAFT" | "ACTIVE" | "RETIRED";

export type ConstitutionStatus = "DRAFT" | "ACTIVE" | "RETIRED";

export type AgentEmploymentType = "PERMANENT" | "PROJECT" | "TEMPORARY";

export type AgentStatus =
  | "AVAILABLE"
  | "WORKING"
  | "WAITING"
  | "NEEDS_HUMAN"
  | "PAUSED"
  | "ERROR"
  | "RETIRED";

export type ProjectStatus =
  | "DRAFT"
  | "PLANNING"
  | "ACTIVE"
  | "BLOCKED"
  | "PAUSED"
  | "REVIEW"
  | "COMPLETED"
  | "CANCELLED"
  | "ARCHIVED";

export type Priority = "LOW" | "NORMAL" | "HIGH" | "CRITICAL";

export type TaskStatus =
  | "BACKLOG"
  | "READY"
  | "ASSIGNED"
  | "RUNNING"
  | "WAITING"
  | "WAITING_APPROVAL"
  | "BLOCKED"
  | "REVIEW"
  | "COMPLETED"
  | "FAILED"
  | "CANCELLED";

export type GoalStatus =
  | "PLANNED"
  | "ACTIVE"
  | "ACHIEVED"
  | "FAILED"
  | "CANCELLED";

export type MilestoneStatus =
  | "PLANNED"
  | "ACTIVE"
  | "COMPLETE"
  | "MISSED"
  | "CANCELLED";

export type WorkflowDefinitionStatus = "DRAFT" | "ACTIVE" | "RETIRED";

export type WorkflowRunStatus =
  | "PENDING"
  | "RUNNING"
  | "WAITING"
  | "PAUSED"
  | "COMPLETED"
  | "FAILED"
  | "CANCELLED";

export type AgentRunStatus =
  | "QUEUED"
  | "RUNNING"
  | "WAITING_TOOL"
  | "WAITING_APPROVAL"
  | "COMPLETED"
  | "FAILED"
  | "CANCELLED";

export type ApprovalStatus =
  | "PENDING"
  | "APPROVED"
  | "REJECTED"
  | "EXPIRED"
  | "CANCELLED";

export type BudgetScope = "ORGANISATION" | "DEPARTMENT" | "PROJECT" | "AGENT";

export type BudgetPeriod = "TASK" | "DAY" | "MONTH" | "PROJECT" | "UNBOUNDED";

export type BudgetStatus = "ACTIVE" | "EXHAUSTED" | "PAUSED";

export type MemoryType =
  | "SEMANTIC"
  | "EPISODIC"
  | "DECISION"
  | "PROCEDURAL"
  | "RELATIONSHIP";

export type DataClassification =
  | "PUBLIC"
  | "INTERNAL"
  | "CONFIDENTIAL"
  | "RESTRICTED";

export type RiskLevel = "LOW" | "MODERATE" | "HIGH" | "CRITICAL";

export type RiskClass = "R0" | "R1" | "R2" | "R3";

export type CapabilityCategory =
  | "READ"
  | "WRITE_INTERNAL"
  | "EXTERNAL_ACTION"
  | "FINANCIAL"
  | "ADMINISTRATIVE";

export type CapabilityEffect = "ALLOW" | "DENY";

export type ExecutionMode = "AUTO" | "APPROVAL_REQUIRED" | "PREPARE_ONLY";

export type MembershipRole =
  | "OWNER"
  | "ADMIN"
  | "EXECUTIVE"
  | "MEMBER"
  | "OBSERVER"
  | "DEVELOPER";

export type MembershipStatus = "ACTIVE" | "INVITED" | "DISABLED";

export type DepartmentStatus = "ACTIVE" | "INACTIVE";

export type ProjectMemberRole =
  | "SPONSOR"
  | "LEAD"
  | "CONTRIBUTOR"
  | "REVIEWER"
  | "OBSERVER";

export type GoalScope = "ORGANISATION" | "DEPARTMENT" | "PROJECT" | "TEAM";

export type OpportunityType =
  | "REVENUE"
  | "PARTNERSHIP"
  | "COST_REDUCTION"
  | "INVESTMENT"
  | "PRODUCT"
  | "MARKET"
  | "OTHER";

export type OpportunityStage =
  | "DISCOVERED"
  | "QUALIFYING"
  | "QUALIFIED"
  | "PURSUING"
  | "NEGOTIATING"
  | "WON"
  | "LOST"
  | "ARCHIVED";

export type InteractionType =
  | "EMAIL"
  | "CALL"
  | "MEETING"
  | "MESSAGE"
  | "DOCUMENT"
  | "OTHER";

export type InteractionDirection = "INBOUND" | "OUTBOUND" | "INTERNAL";

export type ToolConnectionStatus = "ACTIVE" | "EXPIRED" | "REVOKED" | "ERROR";

export type ToolActionStatus =
  | "REQUESTED"
  | "EVALUATING"
  | "DENIED"
  | "AWAITING_APPROVAL"
  | "AUTHORISED"
  | "EXECUTING"
  | "SUCCEEDED"
  | "FAILED"
  | "UNKNOWN"
  | "CANCELLED"
  | "EXPIRED";

export type AgentFailureCode =
  | "PROVIDER_UNAVAILABLE"
  | "MODEL_ERROR"
  | "TIMEOUT"
  | "SCHEMA_VALIDATION_FAILED"
  | "CONTEXT_ERROR"
  | "TOOL_FAILURE"
  | "POLICY_DENIED"
  | "BUDGET_EXCEEDED"
  | "MAX_TOOL_CALLS"
  | "MAX_DELEGATION_DEPTH"
  | "CANCELLED"
  | "UNKNOWN";

export type TrustLevel =
  | "SYSTEM"
  | "ORGANISATION"
  | "INTERNAL"
  | "EXTERNAL_UNTRUSTED";

export type ModelClass =
  | "FAST"
  | "BALANCED"
  | "DEEP"
  | "CODING"
  | "RESEARCH";

export type LatencyClass = "INTERACTIVE" | "NORMAL" | "BACKGROUND";

export type Complexity = "LOW" | "MEDIUM" | "HIGH";
