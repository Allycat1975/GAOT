/**
 * Stable read contract for the Paperclip-derived GAOT shell.
 *
 * These are canonical Mycelium projections, not writable Paperclip records.
 */
export type GaotCanonicalId = string & { readonly __brand: "GaotCanonicalId" };
export type GaotIsoDateTime = string;

export interface GaotProjectionMetadata {
  canonicalId: GaotCanonicalId;
  canonicalVersion: number;
  sourceHash: string;
  observedAt: GaotIsoDateTime;
}

export type GaotWorkUnitStatus = "DRAFT" | "QUEUED" | "LEASED" | "RUNNING" | "AWAITING_REVIEW" | "REVISION_REQUIRED" | "ACCEPTED" | "BLOCKED" | "ESCALATED" | "CANCELLED";

export interface GaotCompanyView extends GaotProjectionMetadata { name: string; status: "ACTIVE" | "PAUSED" | "SUSPENDED" | "ARCHIVED"; }
export interface GaotWorkerView extends GaotProjectionMetadata { companyId: GaotCanonicalId; displayName: string; roleVersionId: GaotCanonicalId; managerWorkerId?: GaotCanonicalId; controlPlane: "MYCELIUM" | "PAPERCLIP_NATIVE"; status: "AVAILABLE" | "WORKING" | "WAITING" | "NEEDS_HUMAN" | "PAUSED" | "ERROR" | "RETIRED"; }
export interface GaotGoalView extends GaotProjectionMetadata { companyId: GaotCanonicalId; parentGoalId?: GaotCanonicalId; title: string; description: string; status: "PLANNED" | "ACTIVE" | "ACHIEVED" | "FAILED" | "CANCELLED"; }
export interface GaotWorkUnitView extends GaotProjectionMetadata { companyId: GaotCanonicalId; title: string; description: string; status: GaotWorkUnitStatus; assigneeWorkerId?: GaotCanonicalId; goalId?: GaotCanonicalId; outputContractRef?: string; }
// `status` carries every value migration 000024 admits, so a TIMEOUT / BLOCKED /
// REFUSED run is projected as itself rather than being unrepresentable at the
// read boundary. Kept in step with `RunStatus` in `index.ts`.
export interface GaotRunView extends GaotProjectionMetadata { companyId: GaotCanonicalId; workUnitId?: GaotCanonicalId; workerId: GaotCanonicalId; roleVersionId: GaotCanonicalId; status: "QUEUED" | "RUNNING" | "SUCCEEDED" | "FAILED" | "TIMEOUT" | "BLOCKED" | "REFUSED" | "CANCELLED"; workspaceRef?: string; }
export interface GaotActivityView extends GaotProjectionMetadata { companyId: GaotCanonicalId; type: string; summary: string; occurredAt: GaotIsoDateTime; }
/** An immutable, observed execution cost. It is never a budget reservation. */
export interface GaotCostView extends GaotProjectionMetadata { companyId: GaotCanonicalId; workUnitId: GaotCanonicalId; runId: GaotCanonicalId; amountMinor: number; currency: string; sourceKind: "MODEL_USAGE" | "TOOL_EXECUTION" | "INFRASTRUCTURE"; occurredAt: GaotIsoDateTime; }
export interface GaotEvidenceView extends GaotProjectionMetadata { companyId: GaotCanonicalId; workUnitId?: GaotCanonicalId; runId?: GaotCanonicalId; kind: string; uri: string; contentHash: string;
  /**
   * True only when canonical recomputed `contentHash` from bytes supplied on
   * the command (000025). False means the hash is a caller's claim and the uri
   * was never dereferenced — the Guardian needs this before it decides, not
   * only in the verdict receipt.
   */
  verified: boolean;
  /**
   * True when at least one registered verifier has attested this exact
   * `(runId, kind, contentHash)` (000027). Present on the projection whenever
   * the source can join attestations; absent otherwise, and absence is not a
   * claim that none exists.
   */
  attested?: boolean;
}

/**
 * One escalation as the read boundary projects it (000023 §3.3/§3.4).
 *
 * This is the projection an asking worker needs: the question it asked, and
 * the answer once a second party has given one. Both are free text and are
 * redacted before they are read (`redactFreeText`), so a question or answer
 * that carried a credential reaches the caller scrubbed rather than verbatim.
 *
 * Deliberately absent, because the caller does not need them and a read path
 * has no authority to hand them out:
 *  - `asked_by_actor_id` / `answered_by_actor_id` — only the actor *type* is
 *    projected, so a worker cannot enumerate the humans behind a tenant;
 *  - `sourceHash` (unlike the other views) — a digest of the row would let a
 *    caller confirm a guessed question or secret without reading it, which is
 *    exactly what redaction is meant to prevent.
 */
export type GaotEscalationStatus = "PENDING" | "ANSWERED" | "CLOSED";

export interface GaotEscalationView {
  escalationId: GaotCanonicalId;
  companyId: GaotCanonicalId;
  runId: GaotCanonicalId;
  workUnitId: GaotCanonicalId;
  status: GaotEscalationStatus;
  /** Redacted free text. Always present: a question is why the row exists. */
  question: string;
  /**
   * Present only once a second party has answered, and never as an empty
   * string: absent means "not answered yet", which is a different fact from
   * "answered with nothing".
   */
  answer?: string;
  askedAt: GaotIsoDateTime;
  /**
   * Present when the row records a time, never synthesised from `askedAt`. The
   * projection omits it rather than inventing one, so a caller that needs the
   * time knows the difference between "not recorded" and "recorded then".
   */
  answeredAt?: GaotIsoDateTime;
  /** Who answered: `HUMAN` / `AGENT` / `SYSTEM`, never which one. */
  answeredByActorType?: "HUMAN" | "AGENT" | "SYSTEM";
}

/** The filters an escalation list accepts. Every one narrows; none widens tenancy. */
export interface GaotEscalationFilter {
  workUnitId?: GaotCanonicalId;
  status?: GaotEscalationStatus;
  runId?: GaotCanonicalId;
}

export interface GaotReadPort {
  getCompany(companyId: GaotCanonicalId): Promise<GaotCompanyView | undefined>;
  listWorkers(companyId: GaotCanonicalId): Promise<GaotWorkerView[]>;
  listGoals(companyId: GaotCanonicalId): Promise<GaotGoalView[]>;
  listWorkUnits(companyId: GaotCanonicalId): Promise<GaotWorkUnitView[]>;
  /** One run by id, scoped to the company; `undefined` when it is not this company's. */
  getRun(companyId: GaotCanonicalId, runId: GaotCanonicalId): Promise<GaotRunView | undefined>;
  listRuns(companyId: GaotCanonicalId, workUnitId?: GaotCanonicalId): Promise<GaotRunView[]>;
  listActivity(companyId: GaotCanonicalId): Promise<GaotActivityView[]>;
  listCosts(companyId: GaotCanonicalId): Promise<GaotCostView[]>;
  listEvidence(companyId: GaotCanonicalId, workUnitId?: GaotCanonicalId): Promise<GaotEvidenceView[]>;
  /**
   * Escalations for one company, optionally narrowed by work unit, status or
   * run. `companyId` is the only tenancy input: no filter can reach another
   * tenant's rows (GAP-ESCALATION-READ).
   */
  listEscalations(companyId: GaotCanonicalId, filter?: GaotEscalationFilter): Promise<GaotEscalationView[]>;
  /** One escalation by id, scoped to the company; `undefined` when it is not this company's. */
  getEscalation(companyId: GaotCanonicalId, escalationId: GaotCanonicalId): Promise<GaotEscalationView | undefined>;
}

export interface GaotHealthPort { inspect(): Promise<{ status: "live" | "degraded" | "offline"; observedAt: GaotIsoDateTime; version?: string }>; }
