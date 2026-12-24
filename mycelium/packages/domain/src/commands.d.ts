import type { OrganisationId, ProjectId, RoleVersionId, AgentId } from "./ids.js";
import type { ActorRef, Money } from "./common.js";
import type { AutonomyLevel, Priority, RiskLevel } from "./enums.js";
/**
 * Domain commands (Foundation Spec 01 §38).
 *
 * Application commands should resemble these. Never expose a generic
 * "PATCH /database-row" for core domain behaviour.
 */
export interface CreateOrganisationCommand {
    name: string;
    slug: string;
    defaultAutonomyLevel: AutonomyLevel;
    requestedBy: ActorRef;
}
export interface CreateProjectCommand {
    organisationId: OrganisationId;
    name: string;
    code: string;
    objective: string;
    description?: string;
    executiveSponsorId?: AgentId;
    priority: Priority;
    riskLevel: RiskLevel;
    requestedBy: ActorRef;
}
export interface ActivateProjectCommand {
    organisationId: OrganisationId;
    projectId: ProjectId;
    requestedBy: ActorRef;
}
export interface AssignProjectLeadCommand {
    organisationId: OrganisationId;
    projectId: ProjectId;
    leadAgentId: AgentId;
    requestedBy: ActorRef;
}
export interface CreateTaskCommand {
    organisationId: OrganisationId;
    projectId?: ProjectId;
    goalId?: string;
    title: string;
    description: string;
    priority: Priority;
    riskLevel: RiskLevel;
    requestedBy: ActorRef;
}
export interface AssignTaskCommand {
    organisationId: OrganisationId;
    taskId: string;
    assignedTo: ActorRef;
    requestedBy: ActorRef;
}
export interface StartTaskCommand {
    organisationId: OrganisationId;
    taskId: string;
    requestedBy: ActorRef;
}
export interface CompleteTaskCommand {
    organisationId: OrganisationId;
    taskId: string;
    outputArtifactId?: string;
    requestedBy: ActorRef;
}
export interface InstantiateAgentCommand {
    organisationId: OrganisationId;
    requestedBy: ActorRef;
    roleVersionId: RoleVersionId;
    managerAgentId?: AgentId;
    projectId?: ProjectId;
    autonomyLevel: AutonomyLevel;
    purpose: string;
}
export interface PauseAgentCommand {
    organisationId: OrganisationId;
    agentId: AgentId;
    requestedBy: ActorRef;
}
export interface CreateRoleVersionCommand {
    organisationId: OrganisationId;
    roleSpecId: string;
    specification: unknown;
    requestedBy: ActorRef;
}
export interface ActivateRoleVersionCommand {
    organisationId: OrganisationId;
    roleVersionId: RoleVersionId;
    requestedBy: ActorRef;
}
export interface RequestApprovalCommand {
    organisationId: OrganisationId;
    actionRequestId: string;
    requestedBy: ActorRef;
    riskClass: "R0" | "R1" | "R2" | "R3";
    title: string;
    summary: string;
    payloadSnapshotId: string;
}
export interface ResolveApprovalCommand {
    organisationId: OrganisationId;
    approvalId: string;
    resolvedBy: ActorRef;
    decision: "APPROVED" | "REJECTED";
    rejectionReason?: string;
}
export interface RecordDecisionCommand {
    organisationId: OrganisationId;
    projectId?: ProjectId;
    taskId?: string;
    title: string;
    decision: string;
    madeBy: ActorRef;
    rationale: string;
}
export interface RequestCapabilityActionCommand {
    organisationId: OrganisationId;
    requestedBy: ActorRef;
    capabilityKey: string;
    input: unknown;
    reason: string;
    idempotencyKey: string;
    estimatedCost?: Money;
}
//# sourceMappingURL=commands.d.ts.map