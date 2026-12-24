import type { RiskClass, RiskLevel } from "@genesis/domain";

/**
 * Risk handling (Foundation Spec 02 §26; Build Bible §45).
 *
 * Business risk (LOW/MODERATE/HIGH/CRITICAL) and tool risk (R0–R3) are kept
 * separate. A read-only task can still involve HIGH strategic risk.
 */

export const RISK_CLASS_ORDER: readonly RiskClass[] = ["R0", "R1", "R2", "R3"];

export const BUSINESS_RISK_ORDER: readonly RiskLevel[] = [
  "LOW",
  "MODERATE",
  "HIGH",
  "CRITICAL",
];

export function riskClassRank(riskClass: RiskClass): number {
  return RISK_CLASS_ORDER.indexOf(riskClass);
}

export function businessRiskRank(risk: RiskLevel): number {
  return BUSINESS_RISK_ORDER.indexOf(risk);
}

/** True when `actual` is at least as risky as `minimum`. */
export function riskClassAtLeast(
  actual: RiskClass,
  minimum: RiskClass,
): boolean {
  return riskClassRank(actual) >= riskClassRank(minimum);
}

export function businessRiskAtLeast(
  actual: RiskLevel,
  minimum: RiskLevel,
): boolean {
  return businessRiskRank(actual) >= businessRiskRank(minimum);
}

/** R3 is material/binding/financial and always requires explicit approval. */
export function isMaterialRisk(riskClass: RiskClass): boolean {
  return riskClass === "R3";
}
