import type { PolicyLayer, PolicyRef } from "@genesis/domain";
import { POLICY_PRECEDENCE } from "@genesis/domain";

/**
 * Permission precedence (Build Bible §44; Foundation Spec 02 §37).
 *
 * The effective result is the most restrictive applicable policy. Lower layers
 * cannot override higher layers.
 */

export function policyRef(
  layer: PolicyLayer,
  key: string,
  description?: string,
): PolicyRef {
  return description === undefined
    ? { layer, key }
    : { layer, key, description };
}

/** Orders policy refs from highest to lowest precedence. */
export function sortByPrecedence(refs: PolicyRef[]): PolicyRef[] {
  return [...refs].sort(
    (a, b) =>
      POLICY_PRECEDENCE.indexOf(a.layer) - POLICY_PRECEDENCE.indexOf(b.layer),
  );
}

/** The most restrictive outcome wins: DENY > REQUIRE_APPROVAL > ALLOW. */
export const OUTCOME_RESTRICTIVENESS = {
  ALLOW: 0,
  REQUIRE_APPROVAL: 1,
  DENY: 2,
} as const;

export type OutcomeKind = keyof typeof OUTCOME_RESTRICTIVENESS;

export function mostRestrictive(a: OutcomeKind, b: OutcomeKind): OutcomeKind {
  return OUTCOME_RESTRICTIVENESS[a] >= OUTCOME_RESTRICTIVENESS[b] ? a : b;
}
