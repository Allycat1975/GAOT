import { describe, expect, it, vi } from "vitest";

import { ConsoleAuthorityRemoved } from "../console-authority-removed.js";
import { HttpMyceliumCommandClient } from "./command-client.js";

/**
 * PRD §7.1 demotes the console out of canonical writes, so this port's command
 * behaviour is retired. The assertions that used to live here mapped every
 * method onto its canonical route and asserted the exact request body. Each of
 * those cases is kept and inverted: the method is still exercised with the same
 * arguments, and it must now refuse *before* the network instead of succeeding.
 *
 * The exhaustive surface × invariant matrix lives in
 * `src/__tests__/console-demotion-exports.test.ts`; this file keeps the
 * per-command coverage so a future edit cannot quietly restore one method's
 * request mapping.
 */
const bearerToken = "x".repeat(32);
const actorToken = "actor-access-token";

describe("HttpMyceliumCommandClient", () => {
  it("keeps its transport-security contract", () => {
    expect(() => new HttpMyceliumCommandClient({ baseUrl: "http://mycelium.example", bearerToken }))
      .toThrow("HTTPS");
    expect(() => new HttpMyceliumCommandClient({ baseUrl: "http://localhost:3200", bearerToken: "short" }))
      .toThrow("32 characters");
    expect(new HttpMyceliumCommandClient({ baseUrl: "http://127.0.0.1:3200", bearerToken }))
      .toBeInstanceOf(HttpMyceliumCommandClient);
  });

  it("refuses every named command without contacting Mycelium", async () => {
    const cases: Array<{ name: string; run: (client: HttpMyceliumCommandClient) => Promise<unknown> }> = [
      {
        name: "work-unit/create",
        run: (c) => c.createWorkUnit(
          { organisationId: "org-1", title: "Inspect receipt", description: "Retired command." },
          actorToken,
        ),
      },
      {
        name: "intent",
        run: (c) => c.confirmIntent({ organisationId: "org-1", text: "ship it", confirmedBy: "actor-1" }, actorToken),
      },
      {
        name: "plan/confirm",
        run: (c) => c.confirmExecutionPlan(
          { organisationId: "org-1", planId: "plan-1", confirmedBy: "actor-1" },
          actorToken,
        ),
      },
      {
        name: "work-unit/dispatch",
        run: (c) => c.dispatchWorkUnit(
          { organisationId: "org-1", workUnitId: "wu-1", workerId: "w-1", requestedBy: "actor-1" },
          actorToken,
        ),
      },
      {
        name: "critic/review",
        run: (c) => c.submitCriticReview({
          organisationId: "org-1",
          workUnitId: "wu-1",
          runId: "run-1",
          criticWorkerId: "w-critic",
          outcome: "PASS",
          rationale: "independent review",
        }, actorToken),
      },
      {
        name: "guardian/verdict",
        run: (c) => c.submitGuardianReview({
          organisationId: "org-1",
          workUnitId: "wu-1",
          runId: "run-1",
          outcome: "ACCEPT",
          rationale: "guardian accepted",
          evidenceIds: ["ev-1"],
        }, actorToken),
      },
      {
        name: "goal/create",
        run: (c) => c.createGoal(
          { organisationId: "org-1", title: "Launch", description: "Ship the first company", scope: "ORGANISATION" },
          actorToken,
        ),
      },
      {
        name: "goal/update",
        run: (c) => c.updateGoal({ organisationId: "org-1", goalId: "goal-1", status: "ACTIVE" }, actorToken),
      },
      {
        name: "goal/achieve",
        run: (c) => c.achieveGoal({ organisationId: "org-1", goalId: "goal-1", rationale: "met" }, actorToken),
      },
    ];

    for (const { name, run } of cases) {
      const fetchImplementation = vi.fn<typeof fetch>();
      const client = new HttpMyceliumCommandClient({
        baseUrl: "http://127.0.0.1:3200",
        bearerToken,
        fetchImplementation,
      });
      await expect(run(client), name).rejects.toBeInstanceOf(ConsoleAuthorityRemoved);
      expect(fetchImplementation, name).not.toHaveBeenCalled();
    }
  });

  it("refuses before it validates the actor credential — the refusal is unconditional", async () => {
    const fetchImplementation = vi.fn<typeof fetch>();
    const client = new HttpMyceliumCommandClient({ baseUrl: "http://127.0.0.1:3200", bearerToken, fetchImplementation });

    // A blank actor token used to produce 401 actor_unauthorized. The port is
    // gone, so no credential state can reach the canonical service.
    await expect(client.createWorkUnit(
      { organisationId: "org-1", title: "t", description: "d" },
      " ",
    )).rejects.toBeInstanceOf(ConsoleAuthorityRemoved);
    expect(fetchImplementation).not.toHaveBeenCalled();
  });
});
