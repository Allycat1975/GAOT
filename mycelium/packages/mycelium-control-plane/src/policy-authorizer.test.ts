import { describe, expect, it } from "vitest";
import { croRoleVersion, ORG_ID } from "@genesis/test-kit";
import type { AuthorityContext, RoleVersion } from "@genesis/domain";
import type { CanonicalId, MyceliumActor } from "@genesis/mycelium-contracts";
import { PolicyEngineCommandAuthorizer, MYCELIUM_COMMAND_POLICY_SEMANTICS, type MyceliumAuthorityResolver } from "./policy-authorizer.js";
import type { GovernedCommandType } from "./ports.js";

const id = (value: string) => value as CanonicalId;
const organisationId = ORG_ID as unknown as CanonicalId;
const agent: MyceliumActor = { type: "AGENT", id: id("33333333-3333-3333-3333-333333333333") };
const runId = id("00000000-0000-4000-8000-000000000010");

function resolver(overrides: Partial<MyceliumAuthorityResolver> = {}): MyceliumAuthorityResolver {
  const baseRole = croRoleVersion();
  const role = {
    ...baseRole,
    authority: {
      ...baseRole.authority,
      decisionClasses: [{ decisionClass: "guardian_verdict", effect: "ALLOW" }],
    },
  } as RoleVersion;
  const context: Omit<AuthorityContext, "organisation" | "roleVersion"> = { autonomyLevel: "AUTONOMOUS" };
  return {
    async loadOrganisation(idValue) { return { id: idValue, status: "ACTIVE" }; },
    async loadActorRole() { return role; },
    async loadPolicyContext() { return context; },
    async loadRunExecutor() { return { type: "AGENT", id: id("00000000-0000-4000-8000-000000000099") }; },
    ...overrides,
  };
}

describe("PolicyEngineCommandAuthorizer", () => {
  it("fails closed when a resolver cannot prove the actor's role", async () => {
    const authorizer = new PolicyEngineCommandAuthorizer(resolver({ async loadActorRole() { return undefined; } }));
    await expect(authorizer.authorize({ commandType: "mycelium.intent.create", organisationId, actor: agent, payload: { text: "Canonical only" } })).resolves.toEqual({ outcome: "DENY", reason: "actor has no proven role authority in this organisation" });
  });

  it("denies policy that does not grant the mapped semantic", async () => {
    const baseRole = croRoleVersion();
    const role = { ...baseRole, authority: { ...baseRole.authority, mayCreateTask: false } } as RoleVersion;
    const authorizer = new PolicyEngineCommandAuthorizer(resolver({ async loadActorRole() { return role; } }));
    const result = await authorizer.authorize({ commandType: "mycelium.intent.create", organisationId, actor: agent, payload: { text: "Canonical only" } });
    expect(result.outcome).toBe("DENY");
  });

  it("allows a command only after complete context and a recognised grant", async () => {
    const authorizer = new PolicyEngineCommandAuthorizer(resolver());
    await expect(authorizer.authorize({ commandType: "mycelium.intent.create", organisationId, actor: agent, payload: { text: "Canonical only" } })).resolves.toEqual({ outcome: "ALLOW" });
  });

  it("preserves Guardian independence before a canonical verdict write", async () => {
    const authorizer = new PolicyEngineCommandAuthorizer(resolver({ async loadRunExecutor() { return agent; } }));
    await expect(authorizer.authorize({
      commandType: "mycelium.guardian.verdict",
      organisationId,
      actor: agent,
      payload: { verdict: { runId } },
    })).resolves.toEqual({ outcome: "DENY", reason: "Guardian cannot review its own execution" });
  });
});

// ---------------------------------------------------------------------------
// Harness commands: each has its own capability-gated semantic
// ---------------------------------------------------------------------------

const human: MyceliumActor = { type: "HUMAN", id: id("00000000-0000-4000-8000-000000000002") };

const HARNESS_MAPPING: Array<{
  commandType: GovernedCommandType;
  semantic: string;
  capabilityKey: string;
  actor: MyceliumActor;
}> = [
  { commandType: "mycelium.work-unit.claim", semantic: "ClaimWorkUnit", capabilityKey: "work_unit.claim", actor: agent },
  { commandType: "mycelium.run.fail", semantic: "FailWorkUnitRun", capabilityKey: "run.fail", actor: agent },
  { commandType: "mycelium.escalation.open", semantic: "OpenEscalation", capabilityKey: "escalation.open", actor: agent },
  { commandType: "mycelium.escalation.answer", semantic: "AnswerEscalation", capabilityKey: "escalation.answer", actor: human },
  { commandType: "mycelium.evidence.attach", semantic: "AttachEvidence", capabilityKey: "evidence.attach", actor: agent },
  { commandType: "mycelium.budget.reserve", semantic: "ReserveBudget", capabilityKey: "budget.reserve", actor: agent },
];

function roleWithCapabilities(capabilities: string[], mayChangeWorkflow = false): RoleVersion {
  const base = croRoleVersion();
  return {
    ...base,
    capabilities: capabilities.map((capabilityKey) => ({ capabilityKey, effect: "ALLOW", executionMode: "AUTO" })),
    authority: { ...base.authority, mayChangeWorkflow },
  } as RoleVersion;
}

describe("harness command authority", () => {
  it("gives every harness command its own capability-gated semantic", () => {
    for (const entry of HARNESS_MAPPING) {
      expect(MYCELIUM_COMMAND_POLICY_SEMANTICS[entry.commandType]).toBe(entry.semantic);
      // The pre-fix mapping: flag-free internal work, or a mayChangeWorkflow flag.
      expect(MYCELIUM_COMMAND_POLICY_SEMANTICS[entry.commandType]).not.toBe("ExecuteAssignedWork");
      expect(MYCELIUM_COMMAND_POLICY_SEMANTICS[entry.commandType]).not.toBe("ConfirmExecutionPlan");
    }
  });

  it("denies every harness command for a role version that predates the capabilities", async () => {
    // croRoleVersion carries a real capability set (web.search, task.create,
    // email.send, …) and none of the six. It used to be allowed anyway.
    const authorizer = new PolicyEngineCommandAuthorizer(resolver());
    for (const entry of HARNESS_MAPPING) {
      const decision = await authorizer.authorize({
        commandType: entry.commandType,
        organisationId,
        actor: entry.actor,
        payload: {},
      });
      expect(decision.outcome).toBe("DENY");
      if (decision.outcome === "DENY") expect(decision.reason).toContain("CAPABILITY_NOT_GRANTED");
    }
  });

  it("allows each harness command once the role version carries its capability", async () => {
    for (const entry of HARNESS_MAPPING) {
      const role = roleWithCapabilities([entry.capabilityKey]);
      const authorizer = new PolicyEngineCommandAuthorizer(resolver({
        async loadActorRole() { return role; },
      }));
      const decision = await authorizer.authorize({
        commandType: entry.commandType,
        organisationId,
        actor: entry.actor,
        payload: {},
      });
      expect(decision.outcome).toBe("ALLOW");
    }
  });

  it("never lets an agent answer an escalation, even with the capability and mayChangeWorkflow", async () => {
    const role = roleWithCapabilities(["escalation.answer"], true);
    const authorizer = new PolicyEngineCommandAuthorizer(resolver({
      async loadActorRole() { return role; },
    }));
    const decision = await authorizer.authorize({
      commandType: "mycelium.escalation.answer",
      organisationId,
      actor: agent,
      payload: {},
    });
    expect(decision.outcome).toBe("DENY");
    if (decision.outcome === "DENY") expect(decision.reason).toContain("ACTOR_TYPE_NOT_PERMITTED");
  });

  it("refuses a human claiming a work unit, capability or not", async () => {
    const role = roleWithCapabilities(["work_unit.claim"]);
    const authorizer = new PolicyEngineCommandAuthorizer(resolver({
      async loadActorRole() { return role; },
    }));
    const decision = await authorizer.authorize({
      commandType: "mycelium.work-unit.claim",
      organisationId,
      actor: human,
      payload: {},
    });
    expect(decision.outcome).toBe("DENY");
    if (decision.outcome === "DENY") expect(decision.reason).toContain("ACTOR_TYPE_NOT_PERMITTED");
  });

  it("still allows run.start on an ACTIVE role without a capability (unchanged surface)", async () => {
    const authorizer = new PolicyEngineCommandAuthorizer(resolver());
    await expect(authorizer.authorize({
      commandType: "mycelium.run.start",
      organisationId,
      actor: agent,
      payload: {},
    })).resolves.toEqual({ outcome: "ALLOW" });
  });
});
