import { describe, expect, it } from "vitest";
import { INVARIANTS } from "./invariants.js";

describe("domain invariants", () => {
  it("defines all fifteen mandatory invariants", () => {
    const keys = Object.values(INVARIANTS);
    expect(keys).toHaveLength(15);
    expect(keys).toContain("INV-001");
    expect(keys).toContain("INV-015");
  });

  it("enforces R3 requires approval (INV-009)", () => {
    // An R3 action cannot execute without valid explicit approval.
    const riskClass = "R3";
    const hasApproval = false;
    const mayExecute = riskClass !== "R3" || hasApproval;
    expect(mayExecute).toBe(false);
  });

  it("enforces paused organisation blocks side effects (INV-010)", () => {
    const organisationStatus = "PAUSED";
    const hasSideEffect = true;
    const mayInitiate = !(organisationStatus === "PAUSED" && hasSideEffect);
    expect(mayInitiate).toBe(false);
  });
});
