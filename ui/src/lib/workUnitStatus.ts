/**
 * Display mapping for canonical Mycelium WorkUnit statuses (A5).
 *
 * Every canonical status maps to a human label, and only ACCEPTED maps to "Done".
 * A run SUCCEEDED, a critic PASS or any donor issue status is never displayed as done.
 */
export const WORK_UNIT_STATUS_LABELS: Readonly<Record<string, string>> = {
  DRAFT: "Draft",
  QUEUED: "Queued",
  LEASED: "Leased",
  RUNNING: "Running",
  AWAITING_REVIEW: "Awaiting review",
  REVISION_REQUIRED: "Revision required",
  ACCEPTED: "Done",
  BLOCKED: "Blocked",
  ESCALATED: "Escalated",
  CANCELLED: "Cancelled",
};

export function workUnitStatusLabel(status: string): string {
  return WORK_UNIT_STATUS_LABELS[status] ?? status;
}

export function isDisplayedDone(status: string): boolean {
  return status === "ACCEPTED";
}
