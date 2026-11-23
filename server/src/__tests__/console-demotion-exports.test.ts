/**
 * Guard suite for the console's *export-level* authority (PRD §7.1, extended).
 *
 * The route suite (`console-demotion-routes.test.ts`) proves every demoted
 * endpoint answers 404. It cannot see dispatch paths that are not routes. This
 * suite covers exactly those:
 *
 *   - `HttpMyceliumCommandClient` create/dispatch/approve/confirm commands
 *   - `createRunDispatch` (scheduled retry promotion, interaction dispatch)
 *   - `createWakeQueue` (wake admission, issue-execution release)
 *   - `createActiveRunWatchdog` (evaluation-issue minting, run re-arm)
 *   - `vendor/paperclip-runner` `executeNativeSession` (agent runtime spawn)
 *   - `routineService` run/fire/tick entry points
 *   - the heartbeat scheduler registration in `index.ts`
 *
 * Every assertion goes through `ConsoleAuthorityRemoved`, the named error, and
 * checks the invariant number *and* its text, so a future edit cannot swap the
 * reason for a different one silently.
 */
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { describe, expect, it, vi } from "vitest";

import {
  CONSOLE_AUTHORITY_REMOVED_CODE,
  ConsoleAuthorityRemoved,
  INVARIANT_TEXT,
  refuseConsoleAuthority,
} from "../console-authority-removed.js";
import { startRunMintingTimer } from "../console-scheduler-guard.js";
import { createActiveRunWatchdog } from "../modules/active-run-watchdog/index.js";
import { createRunDispatch } from "../modules/run-dispatch/index.js";
import { createWakeQueue } from "../modules/wake-queue/index.js";
import { HttpMyceliumCommandClient } from "../mycelium/command-client.js";
import { routineService } from "../services/routines.js";
import * as paperclipRunner from "../vendor/paperclip-runner/index.js";

const BEARER = "test-bearer-token-that-is-at-least-32-chars";

function expectRefusal(error: unknown, surface: string, invariant: string): void {
  expect(error).toBeInstanceOf(ConsoleAuthorityRemoved);
  const refusal = error as ConsoleAuthorityRemoved;
  expect(refusal.name).toBe("ConsoleAuthorityRemoved");
  expect(refusal.code).toBe(CONSOLE_AUTHORITY_REMOVED_CODE);
  expect(refusal.surface).toBe(surface);
  expect(refusal.invariant).toBe(invariant);
  // The message must cite the invariant by number and by text, so the refusal
  // is self-explaining in a log without the reader opening the PRD.
  expect(refusal.message).toContain(`invariant ${invariant}`);
  expect(refusal.message).toContain(INVARIANT_TEXT[invariant]!);
}

/** Run a synchronous call and return whatever it threw. */
function thrownBy(call: () => unknown): unknown {
  try {
    call();
  } catch (error) {
    return error;
  }
  throw new Error("expected the call to throw, but it returned");
}

describe("HttpMyceliumCommandClient — canonical command port", () => {
  const client = () => new HttpMyceliumCommandClient({
    baseUrl: "http://127.0.0.1:3200/",
    bearerToken: BEARER,
    fetchImplementation: vi.fn<typeof fetch>(),
  });

  const commands: Array<{
    method: keyof HttpMyceliumCommandClient;
    surface: string;
    invariant: string;
    invoke: (c: HttpMyceliumCommandClient) => Promise<unknown>;
  }> = [
    {
      method: "createWorkUnit",
      surface: "HttpMyceliumCommandClient.createWorkUnit",
      invariant: "9",
      invoke: (c) => c.createWorkUnit(
        { organisationId: "org-1", title: "t", description: "d" },
        "actor-token",
      ),
    },
    {
      method: "dispatchWorkUnit",
      surface: "HttpMyceliumCommandClient.dispatchWorkUnit",
      invariant: "5",
      invoke: (c) => c.dispatchWorkUnit(
        { organisationId: "org-1", workUnitId: "wu-1", workerId: "w-1", requestedBy: "u-1" },
        "actor-token",
      ),
    },
    {
      method: "submitCriticReview",
      surface: "HttpMyceliumCommandClient.submitCriticReview",
      invariant: "3",
      invoke: (c) => c.submitCriticReview(
        {
          organisationId: "org-1",
          workUnitId: "wu-1",
          runId: "run-1",
          criticWorkerId: "w-2",
          outcome: "PASS",
          rationale: "r",
        },
        "actor-token",
      ),
    },
    {
      method: "submitGuardianReview",
      surface: "HttpMyceliumCommandClient.submitGuardianReview",
      invariant: "6",
      invoke: (c) => c.submitGuardianReview(
        {
          organisationId: "org-1",
          workUnitId: "wu-1",
          outcome: "ACCEPT",
          rationale: "r",
          evidenceIds: [],
        },
        "actor-token",
      ),
    },
    {
      method: "confirmIntent",
      surface: "HttpMyceliumCommandClient.confirmIntent",
      invariant: "2",
      invoke: (c) => c.confirmIntent(
        { organisationId: "org-1", text: "t", confirmedBy: "u-1" },
        "actor-token",
      ),
    },
    {
      method: "confirmExecutionPlan",
      surface: "HttpMyceliumCommandClient.confirmExecutionPlan",
      invariant: "2",
      invoke: (c) => c.confirmExecutionPlan(
        { organisationId: "org-1", planId: "p-1", confirmedBy: "u-1" },
        "actor-token",
      ),
    },
    {
      method: "createGoal",
      surface: "HttpMyceliumCommandClient.createGoal",
      invariant: "2",
      invoke: (c) => c.createGoal(
        { organisationId: "org-1", title: "t", description: "d", scope: "TEAM" },
        "actor-token",
      ),
    },
    {
      method: "updateGoal",
      surface: "HttpMyceliumCommandClient.updateGoal",
      invariant: "2",
      invoke: (c) => c.updateGoal({ organisationId: "org-1", goalId: "g-1", title: "t" }, "actor-token"),
    },
    {
      method: "achieveGoal",
      surface: "HttpMyceliumCommandClient.achieveGoal",
      invariant: "2",
      invoke: (c) => c.achieveGoal({ organisationId: "org-1", goalId: "g-1", rationale: "r" }, "actor-token"),
    },
  ];

  it("exposes exactly the methods above and nothing else that writes", () => {
    const prototypeMethods = Object.getOwnPropertyNames(HttpMyceliumCommandClient.prototype)
      .filter((name) => name !== "constructor" && !name.startsWith("_"));
    // `postCommand` is private in TypeScript but present at runtime; it is the
    // single network call and refuses as well.
    expect(new Set(prototypeMethods)).toEqual(
      new Set([...commands.map((entry) => entry.method as string), "postCommand"]),
    );
  });

  it.each(commands)("$method refuses with a named error citing invariant $invariant", async (entry) => {
    const error = await entry.invoke(client()).then(
      () => null,
      (reason: unknown) => reason,
    );
    expectRefusal(error, entry.surface, entry.invariant);
  });

  it("never reaches the network, even with a valid token and a working fetch", async () => {
    const fetchImplementation = vi.fn<typeof fetch>();
    const c = new HttpMyceliumCommandClient({
      baseUrl: "http://127.0.0.1:3200/",
      bearerToken: BEARER,
      fetchImplementation,
    });

    await expect(c.dispatchWorkUnit(
      { organisationId: "org-1", workUnitId: "wu-1", workerId: "w-1", requestedBy: "u-1" },
      "actor-token",
    )).rejects.toBeInstanceOf(ConsoleAuthorityRemoved);
    await expect(c.createWorkUnit(
      { organisationId: "org-1", title: "t", description: "d" },
      "actor-token",
    )).rejects.toBeInstanceOf(ConsoleAuthorityRemoved);

    expect(fetchImplementation).not.toHaveBeenCalled();
  });

  it("keeps its constructor contract (HTTPS outside loopback, long token)", () => {
    expect(() => new HttpMyceliumCommandClient({ baseUrl: "http://mycelium.example", bearerToken: BEARER }))
      .toThrow("HTTPS");
    expect(() => new HttpMyceliumCommandClient({ baseUrl: "http://localhost:3200", bearerToken: "short" }))
      .toThrow("32 characters");
  });
});

describe("createRunDispatch — scheduled retry and interaction dispatch", () => {
  const adapter = {
    evaluateScheduledRetryGate: vi.fn(),
    promoteOrCancelDueRetry: vi.fn(),
    cancelStaleQueuedRun: vi.fn(async () => ({ cancelled: false })),
    listDueRetries: vi.fn(),
    dispatchResolvedInteractionIfCurrent: vi.fn(),
  };

  const build = () => createRunDispatch({} as never, { adapter: adapter as never });

  it("still constructs — the engine is built at boot and a throw here would stop the server", () => {
    expect(build()).toBeTypeOf("object");
  });

  it.each([
    ["evaluateScheduledRetryGate", { runId: "r", companyId: "c", retryReasonOverride: "x" }, "5"],
    ["promoteScheduledRetry", { runId: "r", companyId: "c" }, "5"],
    ["promoteDueScheduledRetries", { cutoff: null }, "5"],
    ["dispatchResolvedInteractionIfCurrent", { runId: "r", companyId: "c" }, "5"],
  ] as const)("%s refuses at entry", async (method, input, invariant) => {
    const dispatch = build();
    const call = (dispatch[method] as (arg: unknown) => Promise<unknown>).bind(dispatch);
    const error = await call(input).then(() => null, (reason: unknown) => reason);
    expectRefusal(error, `createRunDispatch().${method}`, invariant);
  });

  it("refuses before touching the database", async () => {
    const dispatch = build();
    await expect(dispatch.promoteDueScheduledRetries({ cutoff: null })).rejects.toBeInstanceOf(ConsoleAuthorityRemoved);
    expect(adapter.listDueRetries).not.toHaveBeenCalled();
    expect(adapter.promoteOrCancelDueRetry).not.toHaveBeenCalled();
    expect(adapter.evaluateScheduledRetryGate).not.toHaveBeenCalled();
  });

  it("leaves cancellation callable — it withdraws work and mints none", async () => {
    const dispatch = build();
    await expect(dispatch.cancelStaleQueuedRun({
      runId: "r",
      companyId: "c",
      expectedStatus: "queued",
    })).resolves.toEqual({ cancelled: false });
    expect(adapter.cancelStaleQueuedRun).toHaveBeenCalledTimes(1);
  });
});

describe("createWakeQueue — wake admission and release", () => {
  const build = () => createWakeQueue({} as never, {
    resolveResponsibleUserId: vi.fn(),
    getRoutineEnv: vi.fn(),
    resolveSessionBeforeForWakeup: vi.fn(),
    wakeAdmissionHelpers: {} as never,
    recovery: {} as never,
  });

  it("still constructs", () => {
    expect(build()).toBeTypeOf("object");
  });

  it("admitWakeBehindIssueExecution refuses (queues a run) with invariant 5", async () => {
    const queue = build();
    const error = await queue.admitWakeBehindIssueExecution({
      companyId: "c",
      issueId: "i",
      actor: { type: "system" } as never,
    } as never).then(() => null, (reason: unknown) => reason);
    expectRefusal(error, "createWakeQueue().admitWakeBehindIssueExecution", "5");
  });

  it("releaseIssueExecution refuses (promotes a run) with invariant 5", async () => {
    const queue = build();
    const error = await queue.releaseIssueExecution({
      runId: "r",
      companyId: "c",
    } as never).then(() => null, (reason: unknown) => reason);
    expectRefusal(error, "createWakeQueue().releaseIssueExecution", "5");
  });

  it("keeps the transaction scope helper — it mints nothing on its own", () => {
    expect(build().createAdmissionTransactionScope).toBeTypeOf("function");
  });
});

describe("createActiveRunWatchdog — evaluation issue minting and run re-arm", () => {
  const build = () => createActiveRunWatchdog({} as never, {
    suspicionThresholdMs: 1_000,
    criticalThresholdMs: 2_000,
    continueRearmMs: 3_000,
  });

  it("still constructs", () => {
    expect(build()).toBeTypeOf("object");
  });

  it("scanSilentActiveRuns refuses (creates evaluation issues) with invariant 9", async () => {
    const watchdog = build();
    const error = await watchdog.scanSilentActiveRuns({}).then(() => null, (reason: unknown) => reason);
    expectRefusal(error, "createActiveRunWatchdog().scanSilentActiveRuns", "9");
  });

  it("recordWatchdogDecision refuses (re-arms a run) with invariant 5", async () => {
    const watchdog = build();
    const error = await watchdog.recordWatchdogDecision({
      runId: "r",
      actor: { type: "board", userId: "u" },
      decision: "continue",
    }).then(() => null, (reason: unknown) => reason);
    expectRefusal(error, "createActiveRunWatchdog().recordWatchdogDecision", "5");
  });

  it("keeps the read-only silence projection", () => {
    expect(build().buildRunOutputSilence).toBeTypeOf("function");
  });
});

describe("vendor/paperclip-runner — agent runtime spawn", () => {
  it("executeNativeSession refuses with invariant 5 instead of launching a process", () => {
    const error = thrownBy(() => (paperclipRunner.executeNativeSession as unknown as (input: unknown) => unknown)({}));
    expectRefusal(error, "vendor/paperclip-runner.executeNativeSession", "5");
  });

  it("still re-exports the rest of the runner surface for the harness-facing code", () => {
    expect(paperclipRunner.createNativeSessionBackend).toBeTypeOf("function");
    expect(paperclipRunner.parseNativeExecutionInput).toBeTypeOf("function");
  });
});

describe("routineService — routine triggers", () => {
  const service = () => routineService({} as never, { heartbeat: {} as never } as never);

  it.each([
    ["runRoutine", "routineService().runRoutine", "9", (svc: ReturnType<typeof service>) => svc.runRoutine("r-1", { source: "manual" } as never)],
    ["runPipelineStageEntryRoutine", "routineService().runPipelineStageEntryRoutine", "9", (svc: ReturnType<typeof service>) => svc.runPipelineStageEntryRoutine("r-1", { source: "api" } as never)],
    ["tickScheduledTriggers", "routineService().tickScheduledTriggers", "5", (svc: ReturnType<typeof service>) => svc.tickScheduledTriggers(new Date())],
    ["firePublicTrigger", "routineService().firePublicTrigger", "9", (svc: ReturnType<typeof service>) => svc.firePublicTrigger("pub-1", {})],
  ] as const)("%s refuses before reading a routine", async (_name, surface, invariant, invoke) => {
    const error = await invoke(service()).then(() => null, (reason: unknown) => reason);
    expectRefusal(error, surface, invariant);
  });
});

describe("heartbeat scheduler — the timer is refused at registration", () => {
  it("never creates an interval and never invokes the tick body", () => {
    const tick = vi.fn();
    const register = vi.fn();

    const error = thrownBy(() => startRunMintingTimer("heartbeat scheduler tick", tick, register));

    expectRefusal(error, "heartbeat scheduler tick", "5");
    expect(register).not.toHaveBeenCalled();
    expect(tick).not.toHaveBeenCalled();
  });

  it("index.ts registers the run-minting tick only through the refusing wrapper", () => {
    const source = readFileSync(
      fileURLToPath(new URL("../index.ts", import.meta.url)),
      "utf8",
    );

    // 1. The enabled-path timer is registered through the wrapper that throws.
    expect(source).toContain('startRunMintingSchedulerInterval("heartbeat scheduler tick"');
    // 2. The wrapper's only body is the guard call — no fallback path.
    const wrapper = source.slice(
      source.indexOf("const startRunMintingSchedulerInterval"),
      source.indexOf("const externalObjects"),
    );
    expect(wrapper).toContain("startRunMintingTimer(");
    expect(wrapper).toContain("catch");
    expect(wrapper).not.toContain("tickTimers");

    // 3. Both run origins sit inside a callback passed to the refusing wrapper,
    //    i.e. after the registration call and before its closing `});`.
    const registration = source.indexOf('startRunMintingSchedulerInterval("heartbeat scheduler tick"');
    const tickTimers = source.indexOf(".tickTimers(new Date())");
    const routineTick = source.indexOf(".tickScheduledTriggers(new Date())");
    expect(registration).toBeGreaterThan(0);
    expect(tickTimers).toBeGreaterThan(registration);
    expect(routineTick).toBeGreaterThan(registration);
    // 4. Exactly one direct registration survives: the housekeeping-only path
    //    taken when the scheduler is disabled. It must sit *after* both run
    //    origins, so neither can be reached from it.
    const directRegistrations = [...source.matchAll(/startHeartbeatSchedulerInterval\(/g)]
      .map((match) => match.index ?? -1);
    expect(directRegistrations).toHaveLength(1);
    const disabledBranch = source.indexOf("// The heartbeat scheduler is disabled");
    expect(disabledBranch).toBeGreaterThan(0);
    expect(directRegistrations[0]).toBeGreaterThan(disabledBranch);
    expect(tickTimers).toBeLessThan(directRegistrations[0]!);
    expect(routineTick).toBeLessThan(directRegistrations[0]!);
  });

  it("routineService.tickScheduledTriggers refuses even if a caller re-registers a tick", async () => {
    // Belt and braces: the timer is refused, and the second origin refuses too.
    const svc = routineService({} as never, { heartbeat: {} as never } as never);
    await expect(svc.tickScheduledTriggers(new Date())).rejects.toBeInstanceOf(ConsoleAuthorityRemoved);
  });
});

/**
 * The 15-second execution-control sweep (`index.ts`, `executionControlSweeps`)
 * was the last timer in the console that could still wake an agent.
 *
 * `deliverReconciledExecutions` is not a notification path: to deliver a
 * reconciled continuation it calls `wake(agentId, …)`, which is
 * `heartbeat.wakeup` → `enqueueWakeup` → `tx.insert(heartbeatRuns)` with
 * `status: "queued"` (services/heartbeat.ts:26767, :27035) → hand-off to
 * `startNextQueuedRunForAgent` (:26875) → `executeRun` (:19087). A run minted
 * that way reaches a real agent, so the sweep is an invariant-5 surface and
 * cannot stay as written.
 *
 * The sweep keeps its bookkeeping duty — invalidating a continuation whose
 * source issue moved assignee or was closed happens *before* the wake call
 * (services/execution-recovery-resolution.ts:231-243) — and the wake itself is
 * replaced by a named refusal, the same mechanism used for every other demoted
 * console capability.
 */
describe("execution-control sweep — reconciled continuation wakes cannot mint a run", () => {
  const indexSource = () =>
    readFileSync(fileURLToPath(new URL("../index.ts", import.meta.url)), "utf8");

  /** The refusal the sweep hands `deliverReconciledExecutions` instead of `heartbeat.wakeup`. */
  const SURFACE = "index.ts executionControlSweeps.reconciliation_delivery -> heartbeat.wakeup";

  it("never hands heartbeat.wakeup to the reconciliation sweep", () => {
    const source = indexSource();

    expect(source).not.toContain("deliverReconciledExecutions(db, heartbeat.wakeup)");
    expect(source).not.toContain("heartbeat?.wakeup)");

    const entry = /\["reconciliation_delivery", \(\) => heartbeat \? deliverReconciledExecutions\(db, (\w+)\) : undefined\]/
      .exec(source);
    expect(entry, "reconciliation_delivery sweep entry not found").not.toBeNull();
    expect(entry![1]).toBe("refuseReconciledExecutionWake");

    // The substitute is declared against the exact capability type, so a
    // future `wakeup` signature change cannot silently widen it.
    const declaration = source.slice(
      source.indexOf("const refuseReconciledExecutionWake"),
      source.indexOf("const executionControlSweeps ="),
    );
    expect(declaration).toContain('ReturnType<typeof heartbeatService>["wakeup"]');
  });

  it("the substitute is a named refusal citing invariant 5 — not a no-op and not a bare log", () => {
    const source = indexSource();
    const declaration = source.slice(
      source.indexOf("const refuseReconciledExecutionWake"),
      source.indexOf("const executionControlSweeps ="),
    );

    expect(declaration).not.toBe("");
    expect(declaration).toContain("refuseConsoleAuthority<never>(");
    expect(declaration).toContain(`"5"`);
    expect(declaration).toContain("invariant 5");
    // No path from the substitute back into the heartbeat service.
    expect(declaration).not.toContain("heartbeat.wakeup(");
    expect(declaration).not.toContain("enqueueWakeup");
    expect(source).toContain('import { refuseConsoleAuthority } from "./console-authority-removed.js";');
  });

  it("keeps every other reconciliation duty on the same interval", () => {
    const source = indexSource();

    // The sweep still runs, still on 15s, and still calls the delivery function
    // — which is what performs the invalidation bookkeeping.
    expect(source).toContain("setInterval(sweepExecutionControl, EXECUTION_RECONCILIATION_INTERVAL_MS)");
    expect(source).toContain("deliverReconciledExecutions(db, refuseReconciledExecutionWake)");
    for (const queue of [
      "finalization",
      "replacement",
      "reconciliation_delivery",
      "status_delivery",
      "automatic_disposition",
    ]) {
      expect(source).toContain(`["${queue}",`);
    }
  });

  it("a wake refused this way cannot return a run, and its caller contains it", async () => {
    // Mirrors the substitute's shape: async, so callers that `await` or
    // `.catch()` see a rejection rather than a synchronous throw.
    const wake = async () => refuseConsoleAuthority<never>(SURFACE, "5");

    const direct = await wake().then(() => null, (reason: unknown) => reason);
    expectRefusal(direct, SURFACE, "5");

    // `deliverReconciledExecutions` wraps each action's wake in try/catch and
    // logs "remains pending for retry", so the refusal costs the continuation
    // and nothing else: the sweep's other queues keep running.
    let contained: unknown = null;
    const sweepStep = async () => {
      try {
        await wake();
      } catch (error) {
        contained = error;
      }
    };
    await expect(sweepStep()).resolves.toBeUndefined();
    expectRefusal(contained, SURFACE, "5");
  });
});
