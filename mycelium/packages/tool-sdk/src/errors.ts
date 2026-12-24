import type { ToolError, ToolActionResult, ToolActionId } from "@genesis/domain";

/**
 * Normalised tool errors (Foundation Spec 03 §28, §30).
 *
 * Failures must be machine-readable, and retryability is explicit: policy
 * denials, approval rejections and unknown external side effects are never
 * automatically retried (Foundation Spec 03 §29).
 */

export const NON_RETRYABLE_CODES = new Set([
  "POLICY_DENIED",
  "APPROVAL_REJECTED",
  "INVALID_ROLE",
  "BUDGET_EXHAUSTED",
  "PERMANENT_PROVIDER_ERROR",
  "UNKNOWN_EXTERNAL_SIDE_EFFECT",
  "SCHEMA_VALIDATION_FAILED",
]);

export function toolError(
  code: string,
  message: string,
  options: { retryable?: boolean; providerCode?: string } = {},
): ToolError {
  const retryable = options.retryable ?? !NON_RETRYABLE_CODES.has(code);
  return {
    code,
    message,
    retryable,
    ...(options.providerCode !== undefined
      ? { providerCode: options.providerCode }
      : {}),
  };
}

/** A normalised capability-unavailable result for an unhealthy integration. */
export function capabilityUnavailable(
  actionId: ToolActionId,
  provider: string,
): ToolActionResult {
  const now = new Date().toISOString();
  return {
    actionId,
    status: "FAILED",
    error: toolError(
      "CAPABILITY_UNAVAILABLE",
      `The ${provider} integration is currently unavailable.`,
      { retryable: true },
    ),
    startedAt: now,
    completedAt: now,
  };
}

/**
 * An UNKNOWN outcome: the request timed out but the provider may have
 * completed the action. Genesis must reconcile before any retry.
 */
export function unknownOutcome(
  actionId: ToolActionId,
  explanation: string,
): ToolActionResult {
  const now = new Date().toISOString();
  return {
    actionId,
    status: "UNKNOWN",
    error: toolError("UNKNOWN_EXTERNAL_SIDE_EFFECT", explanation, {
      retryable: false,
    }),
    startedAt: now,
    completedAt: now,
  };
}
