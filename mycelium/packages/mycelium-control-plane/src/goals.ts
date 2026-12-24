import type { AchieveGoalCommand, CanonicalId, CreateGoalCommand, UpdateGoalCommand } from "@genesis/mycelium-contracts";

/** Goal lifecycle states persisted by work.goals. */
export type GoalStatus = "PLANNED" | "ACTIVE" | "ACHIEVED" | "FAILED" | "CANCELLED";

export type { AchieveGoalCommand, CreateGoalCommand, UpdateGoalCommand } from "@genesis/mycelium-contracts";

export interface GoalSnapshot {
  id: CanonicalId;
  organisationId: CanonicalId;
  status: GoalStatus;
  title: string;
  description: string;
  scope: CreateGoalCommand["scope"];
}

export type GoalValidationResult = { valid: true } | { valid: false; errors: string[] };

const statuses = new Set<GoalStatus>(["PLANNED", "ACTIVE", "ACHIEVED", "FAILED", "CANCELLED"]);
const scopes = new Set<CreateGoalCommand["scope"]>(["ORGANISATION", "DEPARTMENT", "PROJECT", "TEAM"]);

/**
 * Pure validation used by command handlers before authorization/persistence.
 * It intentionally has no database, clock, or network dependency.
 */
export function validateCreateGoal(command: CreateGoalCommand): GoalValidationResult {
  const errors: string[] = [];
  required(command.title, "title", errors);
  required(command.description, "description", errors);
  if (!scopes.has(command.scope)) errors.push("scope must be ORGANISATION, DEPARTMENT, PROJECT, or TEAM");
  validateMeasures(command.successMeasures, errors);
  validateTarget(command.targetAt, errors);
  return errors.length ? { valid: false, errors } : { valid: true };
}

export function validateUpdateGoal(command: UpdateGoalCommand, current?: GoalSnapshot): GoalValidationResult {
  const errors: string[] = [];
  if (!current) errors.push("goal does not exist");
  if (!command.goalId?.trim()) errors.push("goalId is required");
  if (command.title !== undefined) required(command.title, "title", errors);
  if (command.description !== undefined) required(command.description, "description", errors);
  if (command.scope !== undefined && !scopes.has(command.scope)) errors.push("scope is invalid");
  if (command.successMeasures !== undefined) validateMeasures(command.successMeasures, errors);
  if (command.targetAt !== undefined && command.targetAt !== null) validateTarget(command.targetAt, errors);
  if (command.status !== undefined && current) validateTransition(current.status, command.status, errors);
  if (current?.status === "ACHIEVED") errors.push("achieved goals are immutable");
  return errors.length ? { valid: false, errors } : { valid: true };
}

export function validateAchieveGoal(command: AchieveGoalCommand, current?: GoalSnapshot): GoalValidationResult {
  const errors: string[] = [];
  if (!current) errors.push("goal does not exist");
  if (!command.goalId?.trim()) errors.push("goalId is required");
  required(command.rationale, "rationale", errors);
  if (current) validateTransition(current.status, "ACHIEVED", errors);
  return errors.length ? { valid: false, errors } : { valid: true };
}

export function isLegalGoalTransition(from: GoalStatus, to: GoalStatus): boolean {
  return from === to || (from === "PLANNED" && (to === "ACTIVE" || to === "CANCELLED")) ||
    (from === "ACTIVE" && (to === "ACHIEVED" || to === "FAILED" || to === "CANCELLED"));
}

function validateTransition(from: GoalStatus, to: GoalStatus, errors: string[]): void {
  if (!statuses.has(to) || !isLegalGoalTransition(from, to)) errors.push(`illegal goal status transition: ${from} -> ${to}`);
}
function required(value: string, field: string, errors: string[]): void {
  if (typeof value !== "string" || !value.trim()) errors.push(`${field} is required`);
}
function validateMeasures(values: readonly string[] | undefined, errors: string[]): void {
  if (values !== undefined && (!Array.isArray(values) || values.some((value) => typeof value !== "string" || !value.trim()))) errors.push("successMeasures must contain non-empty strings");
}
function validateTarget(value: string | undefined, errors: string[]): void {
  if (value !== undefined && Number.isNaN(Date.parse(value))) errors.push("targetAt must be an ISO date");
}
