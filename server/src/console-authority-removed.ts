/**
 * Named refusal for the console's removed authority.
 *
 * PRD `docs/2026-10-26-gaot-harness-prd.md` §7.1 demotes the console to a
 * presentation app: "deletion of donor authority paths, not dormancy". Route
 * unmounting alone cannot achieve that, because several surfaces create,
 * dispatch, wake or approve work without ever appearing as a route:
 *
 *   - `modules/run-dispatch`  (scheduled-retry promotion, interaction dispatch)
 *   - `modules/wake-queue`    (wake admission, issue-execution release)
 *   - `modules/active-run-watchdog` (creates evaluation issues, rearms runs)
 *   - `vendor/paperclip-runner` (spawns the native agent session)
 *   - `mycelium/command-client` (canonical command port: createWorkUnit,
 *     dispatchWorkUnit, guardian verdict)
 *   - the heartbeat scheduler tick in `index.ts` and routine triggers in
 *     `services/routines.ts`
 *
 * Each of those entry points now throws `ConsoleAuthorityRemoved` at entry.
 * The class name is the contract: a test or a reviewer greps for it, and the
 * message always names the invariant the call would have violated.
 *
 * This module imports nothing, so any server module can depend on it without
 * creating a cycle.
 */

/** PRD §3.1 invariant text, keyed by the number used in refusal messages. */
export const INVARIANT_TEXT: Readonly<Record<string, string>> = {
  "1": "Donor data is a projection, never a second source of truth.",
  "2": "Only MyceliumCommandPort mutates canonical state.",
  "3": "A completed Run is not accepted work; only a Guardian verdict accepts it.",
  "4": "Workers receive explicit WorkUnits and cannot self-select work.",
  "5": "Heartbeat processing cannot dispatch Mycelium work.",
  "6": "Approval cannot substitute for Guardian acceptance.",
  "9": "The harness may not mint work.",
};

export const CONSOLE_AUTHORITY_REMOVED_CODE = "console_authority_removed";

/**
 * Thrown at the entry of every console function that could mint, dispatch,
 * wake or approve work. Never caught to fall back to a quieter path — the
 * caller either lets it surface or logs it and does without the capability.
 */
export class ConsoleAuthorityRemoved extends Error {
  public readonly code = CONSOLE_AUTHORITY_REMOVED_CODE;
  /** The exported surface that was called, e.g. `HttpMyceliumCommandClient.dispatchWorkUnit`. */
  public readonly surface: string;
  /** PRD §3.1 invariant number, as a string ("5", "9", …). */
  public readonly invariant: string;

  public constructor(surface: string, invariant: string, detail?: string) {
    const text = INVARIANT_TEXT[invariant] ?? "Console authority is removed.";
    super(
      `ConsoleAuthorityRemoved: ${surface} is retired and may not run. `
        + `PRD §3.1 invariant ${invariant} — ${text}`
        + (detail ? ` ${detail}` : ""),
    );
    this.name = "ConsoleAuthorityRemoved";
    this.surface = surface;
    this.invariant = invariant;
  }
}

/** Build (without throwing) the refusal for a surface. */
export function consoleAuthorityRemoved(surface: string, invariant: string, detail?: string): ConsoleAuthorityRemoved {
  return new ConsoleAuthorityRemoved(surface, invariant, detail);
}

/**
 * Throw the refusal. Used at the entry of every neutralised export.
 *
 * The return type is a type parameter rather than a plain `never` because a
 * `never`-returning call at the top of a function makes the *rest* of that
 * function unreachable code to TypeScript: local narrowing inside it collapses
 * (`trigger` becomes `never`, `payload` stops narrowing to a record) and the
 * compiler reports errors in code that is deliberately kept in place for the
 * follow-up deletion (inventory §3, D2/D4). Passing `void` at those call sites
 * keeps the original body type-checkable. Runtime behaviour is identical
 * either way: this function always throws before the body gets a chance to run.
 */
export function refuseConsoleAuthority<T = never>(surface: string, invariant: string, detail?: string): T {
  throw new ConsoleAuthorityRemoved(surface, invariant, detail);
}

/**
 * Keeps a capability's exact signature so importers still compile, while
 * refusing every call.
 *
 * Used where the *factory* must keep working: `createRunDispatch`,
 * `createWakeQueue` and `createActiveRunWatchdog` are all composed inside
 * `heartbeatService()` / `recoveryService()`, which the app builds at boot. A
 * throw in the factory would stop the process — including the projection reads
 * the console still serves — so the refusal belongs on the returned capability,
 * one call away from use rather than one call away from boot.
 *
 * The implementation is accepted only so the signature comes from the real
 * capability instead of being restated by hand; it is never invoked.
 */
export function retiredCapability<T extends (...args: never[]) => unknown>(
  surface: string,
  invariant: string,
  detail: string | undefined,
  _implementation: T,
): T {
  // Declared `async` on purpose. Every capability wrapped here returns a
  // promise, and its call sites use `await` / `.catch(...)`. A synchronous
  // throw would escape a `.catch()` that the caller wrote for a promise
  // rejection, so the refusal is delivered as a rejected promise instead —
  // same refusal, same error, at the same instant.
  const refuse = async (..._args: Parameters<T>): Promise<never> => {
    return refuseConsoleAuthority<never>(surface, invariant, detail);
  };
  return refuse as unknown as T;
}

