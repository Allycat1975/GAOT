/**
 * The console's run-minting timer, refused at registration.
 *
 * PRD `docs/2026-10-26-gaot-harness-prd.md` §7.1 extended: "heartbeat scheduler
 * and routine triggers (`server/src/index.ts`, `services/routines.ts`) — these
 * mint runs on a timer, outside `app.ts`, so unmounting endpoints does not stop
 * them (invariant 5)".
 *
 * Design note — why this file exists instead of deleting `index.ts:1622-1808`:
 *
 *   1. The tick body is ~190 lines that also holds housekeeping (retention,
 *      external-object refresh, PR polling, sandbox lease cleanup). Deleting it
 *      in this pass would delete work that has nothing to do with invariants 5
 *      and 6, and would make the diff unreviewable against the inventory.
 *   2. A guard at the *registration* point is stronger than a guard inside the
 *      callback: the timer is never created, so a tick cannot fire even once.
 *      A guard inside the callback would still register a timer that throws
 *      every interval.
 *   3. The guard is a named, importable function, so a test can assert the
 *      refusal without booting `index.ts` (which runs `main()` on import).
 *
 * The guard throws; `index.ts` catches at the registration boundary, logs, and
 * continues booting. Throwing rather than returning a boolean is deliberate: a
 * future edit that drops the try/catch fails the process loudly instead of
 * silently re-arming the timer.
 */
import { ConsoleAuthorityRemoved, consoleAuthorityRemoved } from "./console-authority-removed.js";

/** A timer registration call, e.g. `setInterval`. */
export type TimerRegistrar = (callback: () => void, intervalMs: number) => unknown;

/**
 * Registers the heartbeat scheduler tick — or, since PRD §7.1, refuses to.
 *
 * @param surface  Human-readable timer name, used in the refusal and the log.
 * @param callback The tick body. Never invoked.
 * @param register The real registrar. Never called.
 */
export function startRunMintingTimer(
  surface: string,
  callback: () => void,
  register: TimerRegistrar,
): never {
  // Parameters are named so the call site reads as a registration. Nothing in
  // this function may read them: touching `callback` or `register` would defeat
  // the guard.
  void callback;
  void register;
  throw consoleAuthorityRemoved(
    surface,
    "5",
    "The console may not mint runs on a timer; every run must trace to a confirmed "
      + "Mycelium WorkUnit claimed by the harness (§7.1, §3.1 invariant 9).",
  );
}

/**
 * Non-throwing form for a caller that wants the refusal value itself, e.g. to
 * log it as structured data before continuing.
 */
export function runMintingTimerRefusal(surface: string): ConsoleAuthorityRemoved {
  return consoleAuthorityRemoved(surface, "5");
}
