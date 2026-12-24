/**
 * Branded identifier types (Build Bible §6).
 *
 * Primitive strings SHALL NOT be freely interchanged as domain identifiers.
 * UUIDv7 SHOULD be used for new identifiers.
 */
export type Brand<T, B extends string> = T & {
    readonly __brand: B;
};
export type OrganisationId = Brand<string, "OrganisationId">;
export type ProjectId = Brand<string, "ProjectId">;
export type TaskId = Brand<string, "TaskId">;
export type AgentId = Brand<string, "AgentId">;
export type RoleSpecId = Brand<string, "RoleSpecId">;
export type RoleVersionId = Brand<string, "RoleVersionId">;
export type AgentRunId = Brand<string, "AgentRunId">;
export type WorkflowRunId = Brand<string, "WorkflowRunId">;
export type ApprovalId = Brand<string, "ApprovalId">;
export type ToolActionId = Brand<string, "ToolActionId">;
export type UserId = Brand<string, "UserId">;
export type DepartmentId = Brand<string, "DepartmentId">;
export type GoalId = Brand<string, "GoalId">;
export type MilestoneId = Brand<string, "MilestoneId">;
export type BudgetId = Brand<string, "BudgetId">;
export type CapabilityId = Brand<string, "CapabilityId">;
export type DocumentId = Brand<string, "DocumentId">;
export type ContactId = Brand<string, "ContactId">;
export type ExternalOrganisationId = Brand<string, "ExternalOrganisationId">;
export type DecisionId = Brand<string, "DecisionId">;
export type OpportunityId = Brand<string, "OpportunityId">;
export type MemoryRecordId = Brand<string, "MemoryRecordId">;
export type WorkflowDefinitionId = Brand<string, "WorkflowDefinitionId">;
export type ConstitutionId = Brand<string, "ConstitutionId">;
export type ToolConnectionId = Brand<string, "ToolConnectionId">;
//# sourceMappingURL=ids.d.ts.map