import type { Db } from "@paperclipai/db";
import { retiredCapability } from "../../console-authority-removed.js";
import { createPostgresRunDispatchAdapter } from "./adapters/postgres.js";
import {
  createCancelStaleQueuedRun,
  createDispatchResolvedInteractionIfCurrent,
  createEvaluateScheduledRetryGate,
  createPromoteDueScheduledRetries,
  createPromoteScheduledRetry,
} from "./application/use-cases.js";
import type { RunDispatchWriter, ScheduledRetryReader } from "./application/ports.js";

export {
  MAX_TURN_CONTINUATION_RETRY_REASON,
  WORKSPACE_BUSY_RETRY_REASON,
  INTERACTION_CONTINUATION_INFRA_RETRY_REASON,
  INTERACTION_CONTINUATION_INFRA_WAKE_REASON,
  WAKE_COMMENT_IDS_KEY,
  RESOLVED_INTERACTION_CONTINUATION_STATUSES,
  isNonAssigneeWorkspaceBusyRetry,
  extractWakeCommentIds,
  deriveCommentId,
  allowsIssueInteractionWake,
  isResolvedInteractionContinuationWakeContext,
} from "./domain/wake-context.js";
export type {
  RetryReasonKind,
  BudgetBlockFacts,
  PauseHoldFacts,
  DependencyBlockFacts,
  DispositionRepairFacts,
  ReviewParticipantFacts,
  ScheduledRetryGateErrorCode,
  GateDecision,
  ScheduledRetryFacts,
  QueuedRunStalenessErrorCode,
  StalenessDecision,
  QueuedRunFacts,
} from "./domain/policy.js";
export type {
  PostCommitEffect,
  PromoteScheduledRetryOutcome,
  CancelStaleQueuedRunOutcome,
} from "./application/types.js";
export { RunDispatchApplicationError } from "./application/types.js";

export type RunDispatchDeps = {
  /** Overrides the Postgres adapter; a test builds its module against a fake instead. */
  adapter?: ScheduledRetryReader & RunDispatchWriter;
};

/**
 * Composes the run-dispatch module: the Postgres adapter and its semantic
 * use cases. `heartbeat.ts` holds the only caller: it builds one
 * instance per process and delegates the scheduled-retry promotion gate and
 * the queued-run staleness gate to it.
 *
 * PRD §7.1: scheduled-retry promotion and resolved-interaction dispatch mint
 * runs without a route, so they are refused here, at the composition root, and
 * not at the use case — `heartbeat.ts` constructs this module while building
 * the engine, so a throw in the factory would take the whole server down with
 * it (projection reads included). Construction stays; the four run-minting
 * capabilities throw.
 *
 * `cancelStaleQueuedRun` is deliberately left callable: it only withdraws a
 * queued run. It cannot mint, dispatch, wake or approve work.
 */
export function createRunDispatch(db: Db, deps: RunDispatchDeps = {}) {
  const adapter = deps.adapter ?? createPostgresRunDispatchAdapter(db);

  const promoteScheduledRetry = createPromoteScheduledRetry({
    writer: adapter,
  });

  return {
    evaluateScheduledRetryGate: retiredCapability(
      "createRunDispatch().evaluateScheduledRetryGate",
      "5",
      "A retry gate authorises a heartbeat to dispatch again without a WorkUnit.",
      createEvaluateScheduledRetryGate({ reader: adapter }),
    ),
    promoteScheduledRetry: retiredCapability(
      "createRunDispatch().promoteScheduledRetry",
      "5",
      "Promoting a scheduled retry starts a run outside any WorkUnit claim.",
      promoteScheduledRetry,
    ),
    promoteDueScheduledRetries: retiredCapability(
      "createRunDispatch().promoteDueScheduledRetries",
      "5",
      "The sweep mints runs for every due retry — a timer path with no WorkUnit.",
      createPromoteDueScheduledRetries({
        reader: adapter,
        promoteScheduledRetry,
      }),
    ),
    cancelStaleQueuedRun: createCancelStaleQueuedRun({
      writer: adapter,
    }),
    dispatchResolvedInteractionIfCurrent: retiredCapability(
      "createRunDispatch().dispatchResolvedInteractionIfCurrent",
      "5",
      "Dispatching a resolved interaction wakes an agent without a WorkUnit.",
      createDispatchResolvedInteractionIfCurrent({
        writer: adapter,
      }),
    ),
  };
}

export type RunDispatch = ReturnType<typeof createRunDispatch>;

