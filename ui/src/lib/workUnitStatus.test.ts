import { describe, expect, it } from "vitest";
import { WORK_UNIT_STATUS_LABELS, isDisplayedDone, workUnitStatusLabel } from "./workUnitStatus";

const CANONICAL_STATUSES = [
  "DRAFT",
  "QUEUED",
  "LEASED",
  "RUNNING",
  "AWAITING_REVIEW",
  "REVISION_REQUIRED",
  "ACCEPTED",
  "BLOCKED",
  "ESCALATED",
  "CANCELLED",
];

describe("A5 canonical WorkUnit status display", () => {
  it("maps every canonical status to a non-empty label", () => {
    for (const status of CANONICAL_STATUSES) {
      expect(Object.prototype.hasOwnProperty.call(WORK_UNIT_STATUS_LABELS, status)).toBe(true);
      expect(workUnitStatusLabel(status).trim().length).toBeGreaterThan(0);
    }
  });

  it("shows Done only for ACCEPTED", () => {
    expect(workUnitStatusLabel("ACCEPTED")).toBe("Done");
    expect(isDisplayedDone("ACCEPTED")).toBe(true);
    for (const status of CANONICAL_STATUSES.filter((value) => value !== "ACCEPTED")) {
      expect(workUnitStatusLabel(status)).not.toBe("Done");
      expect(isDisplayedDone(status)).toBe(false);
    }
    expect(isDisplayedDone("SUCCEEDED")).toBe(false);
  });
});
