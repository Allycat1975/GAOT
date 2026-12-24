import type { Db } from "@paperclipai/db";
import { retiredCapability } from "../../console-authority-removed.js";
import { createPostgresWatchdogAdapter } from "./adapters/postgres.js";
import { createProcessAdapter } from "./adapters/process.js";
import {
  createBuildRunOutputSilence,
  createFoldSourceResolvedRun,
  createRecordWatchdogDecision,
  createScanSilentActiveRuns,
} from "./application/use-cases.js";

export type ActiveRunWatchdogConfig = {
  suspicionThresholdMs: number;
  criticalThresholdMs: number;
  continueRearmMs: number;
};

/**
 * Composes the active-run output watchdog module: the Postgres adapter,
 * the process adapter, and the four use cases. The recovery service holds
 * the only caller.
 *
 * PRD §7.1: this module dispatches without a route. `scanSilentActiveRuns`
 * folds a source-resolved run and can create a `stale_active_run_evaluation`
 * issue — the console minting work about work (invariant 9) — and
 * `recordWatchdogDecision` records `continue`/`snooze`, which re-arms a donor
 * run (invariant 5). Both refuse at entry. `buildRunOutputSilence` is a pure
 * read of run output state and stays callable, because the console still
 * displays it.
 */
export function createActiveRunWatchdog(db: Db, config: ActiveRunWatchdogConfig) {
  const postgresAdapter = createPostgresWatchdogAdapter(db);
  const processController = createProcessAdapter();

  const foldSourceResolvedRun = createFoldSourceResolvedRun({
    writer: postgresAdapter,
    processController,
  });

  return {
    buildRunOutputSilence: createBuildRunOutputSilence({
      reader: postgresAdapter,
      suspicionThresholdMs: config.suspicionThresholdMs,
      criticalThresholdMs: config.criticalThresholdMs,
    }),
    scanSilentActiveRuns: retiredCapability(
      "createActiveRunWatchdog().scanSilentActiveRuns",
      "9",
      "The scan folds silent runs into evaluation issues — work the console may not mint.",
      createScanSilentActiveRuns({
        reader: postgresAdapter,
        foldSourceResolvedRun,
        suspicionThresholdMs: config.suspicionThresholdMs,
      }),
    ),
    recordWatchdogDecision: retiredCapability(
      "createActiveRunWatchdog().recordWatchdogDecision",
      "5",
      "A continue/snooze decision re-arms a donor run outside any WorkUnit.",
      createRecordWatchdogDecision({
        reader: postgresAdapter,
        writer: postgresAdapter,
        continueRearmMs: config.continueRearmMs,
      }),
    ),
  };
}

export type ActiveRunWatchdog = ReturnType<typeof createActiveRunWatchdog>;

export type {
  RunOutputSilenceSummary,
  ScanSilentActiveRunsResult,
  WatchdogDecisionActor,
  WatchdogDecisionRecord,
} from "./application/types.js";
export { WatchdogDecisionApplicationError } from "./application/types.js";
