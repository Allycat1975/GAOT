import type { BudgetState, Money } from "@genesis/domain";

/**
 * Budget engine (Foundation Spec 02 §18; Foundation Spec 03 §39).
 *
 *   available budget → reserve → execute → settle
 *
 * Failed actions release the reservation. Money is always integer minor units.
 */

export interface BudgetCheck {
  affordable: boolean;
  /** True when the spend exceeds the approval threshold rather than the limit. */
  requiresApproval: boolean;
  availableMinorUnits: number;
  reasonCode?: string;
}

export function availableMinorUnits(budget: BudgetState): number {
  return (
    budget.hardLimitMinorUnits - budget.spentMinorUnits - budget.reservedMinorUnits
  );
}

/**
 * Determines whether a spend may proceed.
 *
 * `approvalAboveMinorUnits` is the role's `approvalAbove` threshold: spending
 * at or below it is autonomous, above it requires approval. A spend that
 * exceeds the hard limit is never affordable.
 */
export function checkBudget(
  budget: BudgetState | undefined,
  cost: Money | undefined,
  approvalAboveMinorUnits?: number,
): BudgetCheck {
  if (budget === undefined || cost === undefined) {
    return {
      affordable: true,
      requiresApproval: false,
      availableMinorUnits: Infinity,
    };
  }

  if (budget.status === "PAUSED") {
    return {
      affordable: false,
      requiresApproval: false,
      availableMinorUnits: availableMinorUnits(budget),
      reasonCode: "BUDGET_PAUSED",
    };
  }

  if (budget.currency !== cost.currency) {
    return {
      affordable: false,
      requiresApproval: false,
      availableMinorUnits: availableMinorUnits(budget),
      reasonCode: "BUDGET_CURRENCY_MISMATCH",
    };
  }

  const available = availableMinorUnits(budget);
  if (cost.amountMinorUnits > available) {
    return {
      affordable: false,
      requiresApproval: false,
      availableMinorUnits: available,
      reasonCode: "BUDGET_EXHAUSTED",
    };
  }

  const requiresApproval =
    approvalAboveMinorUnits !== undefined &&
    cost.amountMinorUnits > approvalAboveMinorUnits;

  return { affordable: true, requiresApproval, availableMinorUnits: available };
}

/** Applies a reservation to a budget state, returning a new state. */
export function reserve(budget: BudgetState, cost: Money): BudgetState {
  return {
    ...budget,
    reservedMinorUnits: budget.reservedMinorUnits + cost.amountMinorUnits,
  };
}

/** Settles a reservation against actual cost. */
export function settle(
  budget: BudgetState,
  reserved: Money,
  actual: Money,
): BudgetState {
  return {
    ...budget,
    reservedMinorUnits: Math.max(
      0,
      budget.reservedMinorUnits - reserved.amountMinorUnits,
    ),
    spentMinorUnits: budget.spentMinorUnits + actual.amountMinorUnits,
  };
}

/** Releases a reservation after a failed action. */
export function release(budget: BudgetState, reserved: Money): BudgetState {
  return {
    ...budget,
    reservedMinorUnits: Math.max(
      0,
      budget.reservedMinorUnits - reserved.amountMinorUnits,
    ),
  };
}
