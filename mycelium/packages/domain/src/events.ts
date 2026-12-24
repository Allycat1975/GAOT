import type { OrganisationId } from "./ids.js";
import type { ActorRef } from "./common.js";

/**
 * Domain event envelope (Foundation Spec 01 §33).
 *
 * Every meaningful mutation emits a domain event.
 */
export interface DomainEvent<T = unknown> {
  id: string;
  type: string;
  version: number;
  organisationId: OrganisationId;
  aggregateType: string;
  aggregateId: string;
  actor: ActorRef;
  correlationId?: string;
  causationId?: string;
  payload: T;
  occurredAt: string;
}

/**
 * Required domain events (Foundation Spec 01 §34).
 */
export const DOMAIN_EVENT_TYPES = [
  "organisation.created",
  "organisation.paused",
  "organisation.resumed",
  "constitution.activated",
  "role.version.created",
  "role.version.activated",
  "agent.created",
  "agent.assigned",
  "agent.paused",
  "agent.retired",
  "project.created",
  "project.activated",
  "project.blocked",
  "project.completed",
  "goal.created",
  "goal.achieved",
  "task.created",
  "task.assigned",
  "task.started",
  "task.completed",
  "task.failed",
  "workflow.started",
  "workflow.completed",
  "workflow.failed",
  "agent_run.started",
  "agent_run.completed",
  "agent_run.failed",
  "approval.requested",
  "approval.approved",
  "approval.rejected",
  "tool_action.requested",
  "tool_action.executed",
  "tool_action.denied",
  "tool_action.failed",
  "decision.recorded",
  "memory.created",
  "opportunity.created",
  "opportunity.stage_changed",
] as const;

export type DomainEventType = (typeof DOMAIN_EVENT_TYPES)[number];
