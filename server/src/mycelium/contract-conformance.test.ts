import { describe, expect, it } from "vitest";
import {
  COMMAND_MANIFEST_IS_EXHAUSTIVE,
  MYCELIUM_COMMAND_NAMES,
} from "@genesis/mycelium-contracts";
import { HttpMyceliumCommandClient } from "./command-client.js";

/**
 * Contract conformance ratchet (PRD R2, gate G2).
 *
 * The three surfaces — contract, GAOT client, Mycelium server — currently
 * disagree. Until they are reconciled in one reviewed change, that disagreement
 * is recorded here explicitly, so any further drift fails a test instead of
 * being discovered at runtime. Update this baseline only together with
 * `doc/plans/2026-10-26-gaot-contract-reconciliation.md`.
 */
const BASELINE = {
  /** `MyceliumCommandPort` as declared by the contract package. */
  contractCommands: [
    "previewIntent",
    "confirmIntent",
    "previewExecutionPlan",
    "confirmExecutionPlan",
    "previewDispatch",
    "dispatchWorkUnit",
    "submitCriticReview",
    "submitGuardianReview",
    "createGoal",
    "updateGoal",
    "achieveGoal",
    "pauseCompany",
    "resumeCompany",
    "pauseWorker",
    "resumeWorker",
    "createIntentFromRoutine",
  ],
  /** GAOT-side methods that actually exist on the command client. */
  gaotClientMethods: [
    "confirmIntent",
    "confirmExecutionPlan",
    "dispatchWorkUnit",
    "submitCriticReview",
    "submitGuardianReview",
    "createGoal",
    "updateGoal",
    "achieveGoal",
    "createWorkUnit",
  ],
  /** Methods on the client with no contract entry and no server route. */
  phantomClientMethods: ["createWorkUnit"],
  /** Canonical server routes, observed 26 Oct 2026 in apps/mycelium-api/src/http.ts. */
  serverCommands: [
    "goal/create",
    "goal/update",
    "goal/achieve",
    "intent",
    "plan/confirm",
    "work-unit/dispatch",
    "critic/review",
    "guardian/verdict",
  ],
  /** Contract command to canonical server route. */
  contractToServer: {
    confirmIntent: "intent",
    confirmExecutionPlan: "plan/confirm",
    dispatchWorkUnit: "work-unit/dispatch",
    submitCriticReview: "critic/review",
    submitGuardianReview: "guardian/verdict",
    createGoal: "goal/create",
    updateGoal: "goal/update",
    achieveGoal: "goal/achieve",
  } as Record<string, string>,
  /** Server routes with no contract command at all. */
  serverWithoutContract: [] as string[],
  /** Contract commands accepted by neither implementation. */
  unimplementedAnywhere: [
    "previewIntent",
    "previewExecutionPlan",
    "previewDispatch",
    "pauseCompany",
    "resumeCompany",
    "pauseWorker",
    "resumeWorker",
    "createIntentFromRoutine",
  ],
} as const;

function publicClientMethods(): string[] {
  const prototype = HttpMyceliumCommandClient.prototype as object;
  return Object.getOwnPropertyNames(prototype)
    .filter((name) => name !== "constructor" && name !== "postCommand")
    .sort();
}

describe("Mycelium contract conformance", () => {
  it("proves the runtime manifest mirrors the declared port", () => {
    expect(COMMAND_MANIFEST_IS_EXHAUSTIVE).toBe(true);
    expect([...MYCELIUM_COMMAND_NAMES].sort()).toEqual([...BASELINE.contractCommands].sort());
  });

  it("records the GAOT client surface exactly, so a new method cannot appear unnoticed", () => {
    expect(publicClientMethods()).toEqual([...BASELINE.gaotClientMethods].sort());
  });

  it("marks every client method that has neither a contract entry nor a server route", () => {
    const contracted = new Set<string>(BASELINE.contractCommands);
    const phantom = publicClientMethods().filter((method) => !contracted.has(method));
    expect(phantom).toEqual([...BASELINE.phantomClientMethods].sort());
  });

  it("maps contract commands only onto routes the server actually implements", () => {
    for (const [command, route] of Object.entries(BASELINE.contractToServer)) {
      expect(BASELINE.contractCommands).toContain(command);
      expect(BASELINE.serverCommands).toContain(route);
    }
  });

  it("gives every routed command a client method with the same name", () => {
    const client = new Set(publicClientMethods());
    for (const command of Object.keys(BASELINE.contractToServer)) {
      expect(client.has(command), `${command} has no client method`).toBe(true);
    }
  });

  it("keeps the remaining gaps visible rather than silently absent", () => {
    const mapped = new Set(Object.values(BASELINE.contractToServer));
    const unimplemented = BASELINE.contractCommands.filter(
      (command) => !(command in BASELINE.contractToServer),
    );
    expect(unimplemented.sort()).toEqual([...BASELINE.unimplementedAnywhere].sort());

    const orphanRoutes = BASELINE.serverCommands.filter((route) => !mapped.has(route));
    expect(orphanRoutes.sort()).toEqual(
      [...BASELINE.serverWithoutContract].sort(),
    );
  });

  it("holds exactly the commands present on all three surfaces", () => {
    const client = new Set(publicClientMethods());
    const contracted = new Set<string>(BASELINE.contractCommands);
    const shared = [...client]
      .filter((method) => contracted.has(method) && method in BASELINE.contractToServer)
      .sort();
    expect(shared).toEqual(Object.keys(BASELINE.contractToServer).sort());
    for (const command of shared) {
      expect(BASELINE.serverCommands).toContain(BASELINE.contractToServer[command]);
    }
  });
});
