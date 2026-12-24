import type { AgentId, UserId } from "./ids.js";
/**
 * Actor reference (Foundation Spec 01 §10).
 *
 * All consequential events reference an Actor. No audit record may contain an
 * ambiguous actor.
 */
export type ActorRef = {
    type: "HUMAN";
    id: UserId;
} | {
    type: "AGENT";
    id: AgentId;
} | {
    type: "SYSTEM";
    id: string;
};
/**
 * Money MUST use integer minor units or exact decimal representations.
 * Never IEEE floating point (Foundation Spec 01 §25).
 */
export interface Money {
    /** ISO 4217 currency code, e.g. "USD". */
    currency: string;
    /** Amount in integer minor units (e.g. cents). */
    amountMinorUnits: number;
}
export interface EvidenceRef {
    sourceType: string;
    sourceId: string;
    description?: string;
}
export interface MetricTarget {
    key: string;
    name: string;
    measurementType: "COUNT" | "CURRENCY" | "PERCENTAGE" | "DURATION" | "SCORE";
    target?: number;
    direction: "MAXIMISE" | "MINIMISE" | "TARGET";
}
export interface SuccessCriterion {
    key: string;
    description: string;
    measurable: boolean;
}
export interface DecisionAlternative {
    key: string;
    description: string;
    rejectedReason?: string;
}
//# sourceMappingURL=common.d.ts.map