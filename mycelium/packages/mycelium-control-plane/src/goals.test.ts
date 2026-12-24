import { describe, expect, it } from "vitest";
import { isLegalGoalTransition, validateAchieveGoal, validateCreateGoal, validateUpdateGoal, type GoalSnapshot } from "./goals.js";

const actor = { type: "HUMAN" as const, id: "actor-1" as never };
const base = { organisationId: "org-1" as never, requestedBy: actor, title: "Ship MVP", description: "Release the first usable version", scope: "ORGANISATION" as const, ownerActor: actor };
const snapshot: GoalSnapshot = { id: "goal-1" as never, organisationId: "org-1" as never, status: "ACTIVE", title: base.title, description: base.description, scope: base.scope };

describe("goal command validation", () => {
  it("accepts a complete create command", () => expect(validateCreateGoal(base)).toEqual({ valid: true }));
  it("rejects missing required fields and malformed measures", () => {
    const result = validateCreateGoal({ ...base, title: " ", description: "", successMeasures: ["", 4 as never] });
    expect(result).toEqual({ valid: false, errors: ["title is required", "description is required", "successMeasures must contain non-empty strings"] });
  });
  it("allows only forward lifecycle transitions", () => {
    expect(isLegalGoalTransition("PLANNED", "ACTIVE")).toBe(true);
    expect(isLegalGoalTransition("ACTIVE", "ACHIEVED")).toBe(true);
    expect(isLegalGoalTransition("ACHIEVED", "ACTIVE")).toBe(false);
    expect(isLegalGoalTransition("PLANNED", "ACHIEVED")).toBe(false);
  });
  it("requires an existing goal and rationale to achieve", () => {
    expect(validateAchieveGoal({ ...base, goalId: "goal-1" as never, rationale: " " }, undefined)).toEqual({ valid: false, errors: ["goal does not exist", "rationale is required"] });
    expect(validateAchieveGoal({ ...base, goalId: "goal-1" as never, rationale: "All measures met" }, snapshot)).toEqual({ valid: true });
  });
  it("rejects edits to achieved goals and illegal status changes", () => {
    expect(validateUpdateGoal({ ...base, goalId: "goal-1" as never, status: "PLANNED" }, { ...snapshot, status: "ACHIEVED" })).toEqual({ valid: false, errors: ["illegal goal status transition: ACHIEVED -> PLANNED", "achieved goals are immutable"] });
  });
});
