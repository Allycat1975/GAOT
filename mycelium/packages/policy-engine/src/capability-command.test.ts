import { describe, expect, it } from "vitest";
import type {
  ActorRef,
  CapabilityGrant,
  DomainCommandPolicyRequest,
  RoleVersion,
} from "@genesis/domain";
import {
  AGENT_ID,
  ORG_ID,
  authorityContext,
  croRoleVersion,
  grant,
} from "@genesis/test-kit";
import { evaluateDomainCommand } from "./domain-command.js";
import {
  ATTESTATION_CAPABILITY_KEY,
  COMMAND_CAPABILITY_REQUIREMENTS,
  HARNESS_CAPABILITY_KEYS,
  type HarnessCapabilityKey,
} from "./capability-keys.js";

const HUMAN = { type: "HUMAN", id: "77777777-7777-4777-8777-777777777777" } as unknown as ActorRef;
const AGENT = { type: "AGENT", id: AGENT_ID } as unknown as ActorRef;
const SYSTEM = { type: "SYSTEM", id: "harness" } as unknown as ActorRef;

/** The six harness semantics, with the capability each must require. */
const HARNESS_COMMANDS: Array<{ command: string; capabilityKey: HarnessCapabilityKey }> = [
  { command: "ClaimWorkUnit", capabilityKey: HARNESS_CAPABILITY_KEYS.claimWorkUnit },
  { command: "FailWorkUnitRun", capabilityKey: HARNESS_CAPABILITY_KEYS.failWorkUnitRun },
  { command: "OpenEscalation", capabilityKey: HARNESS_CAPABILITY_KEYS.openEscalation },
  { command: "AnswerEscalation", capabilityKey: HARNESS_CAPABILITY_KEYS.answerEscalation },
  { command: "AttachEvidence", capabilityKey: HARNESS_CAPABILITY_KEYS.attachEvidence },
  { command: "ReserveBudget", capabilityKey: HARNESS_CAPABILITY_KEYS.reserveBudget },
];

/** The actor type each command admits when the capability *is* granted. */
const ADMITTED_ACTOR: Record<string, ActorRef> = {
  ClaimWorkUnit: AGENT,
  FailWorkUnitRun: AGENT,
  OpenEscalation: AGENT,
  // Answering an escalation is never agent authority.
  AnswerEscalation: HUMAN,
  AttachEvidence: AGENT,
  ReserveBudget: AGENT,
};

function roleWith(capabilities: CapabilityGrant[], overrides: Partial<RoleVersion> = {}): RoleVersion {
  return { ...croRoleVersion({ capabilities }), ...overrides };
}

function command(
  commandType: string,
  actor: ActorRef,
  capabilities: CapabilityGrant[],
  overrides: Partial<RoleVersion> = {},
): DomainCommandPolicyRequest {
  return {
    organisationId: ORG_ID,
    actor,
    commandType,
    payload: {},
    context: authorityContext({ roleVersion: roleWith(capabilities, overrides) }),
  };
}

describe("harness command capability registry", () => {
  it("declares one distinct capability key per harness command", () => {
    const keys = HARNESS_COMMANDS.map((entry) => entry.capabilityKey);
    expect(new Set(keys).size).toBe(6);
    expect(Object.keys(HARNESS_CAPABILITY_KEYS).length).toBe(6);
    expect(keys.sort()).toEqual(Object.values(HARNESS_CAPABILITY_KEYS).sort());
  });

  it("gates every harness semantic through exactly its own capability", () => {
    for (const entry of HARNESS_COMMANDS) {
      expect(COMMAND_CAPABILITY_REQUIREMENTS[entry.command]?.capabilityKey).toBe(entry.capabilityKey);
    }
  });

  it("keeps the PRD's snake_case names out of the enforcement path", () => {
    // The PRD writes these in snake_case; the registry convention is
    // `<resource>.<verb>`. The dot form is canonical, so a role spec carrying
    // only the snake_case spelling is not silently honoured.
    const values: string[] = Object.values(HARNESS_CAPABILITY_KEYS);
    for (const key of values) expect(key).toMatch(/^[a-z_]+\.[a-z_]+$/);
  });
});

describe("harness commands require their capability (fail closed)", () => {
  for (const entry of HARNESS_COMMANDS) {
    it(`denies ${entry.command} when the role version predates the capability`, async () => {
      const result = await evaluateDomainCommand(command(entry.command, ADMITTED_ACTOR[entry.command]!, []));
      expect(result.outcome).toBe("DENY");
      if (result.outcome === "DENY") expect(result.reasonCode).toBe("CAPABILITY_NOT_GRANTED");
    });

    it(`allows ${entry.command} once the role version carries the capability`, async () => {
      const result = await evaluateDomainCommand(
        command(entry.command, ADMITTED_ACTOR[entry.command]!, [grant(entry.capabilityKey, "ALLOW", "AUTO")]),
      );
      expect(result.outcome).toBe("ALLOW");
      if (result.outcome === "ALLOW") {
        expect(result.policyRefs.map((ref) => ref.key)).toContain(`capability:${entry.capabilityKey}`);
      }
    });

    it(`does not substitute an authority flag for ${entry.command}`, async () => {
      // Every authority flag granted, no capability: still a denial. This is
      // the regression that made the six commands flag-free before.
      const wideOpen = {
        ...croRoleVersion({ capabilities: [] }).authority,
        mayCreateProject: true,
        mayPauseProject: true,
        mayCancelProject: true,
        mayCreateTask: true,
        mayAssignTask: true,
        mayInstantiateAgent: true,
        mayRetireAgent: true,
        mayChangeWorkflow: true,
        mayRepresentOrganisationExternally: true,
      };
      const result = await evaluateDomainCommand({
        organisationId: ORG_ID,
        actor: ADMITTED_ACTOR[entry.command]!,
        commandType: entry.command,
        payload: {},
        context: authorityContext({
          roleVersion: { ...croRoleVersion({ capabilities: [] }), authority: wideOpen },
        }),
      });
      expect(result.outcome).toBe("DENY");
      if (result.outcome === "DENY") expect(result.reasonCode).toBe("CAPABILITY_NOT_GRANTED");
    });
  }

  it("denies an explicit DENY grant even when other evidence would allow", async () => {
    const result = await evaluateDomainCommand(
      command("ClaimWorkUnit", AGENT, [grant("work_unit.claim", "DENY")]),
    );
    expect(result.outcome).toBe("DENY");
    if (result.outcome === "DENY") expect(result.reasonCode).toBe("ROLE_DENIED");
  });

  it("denies a prepare-only grant", async () => {
    const result = await evaluateDomainCommand(
      command("ReserveBudget", AGENT, [grant("budget.reserve", "ALLOW", "PREPARE_ONLY")]),
    );
    expect(result.outcome).toBe("DENY");
    if (result.outcome === "DENY") expect(result.reasonCode).toBe("PREPARE_ONLY");
  });

  it("routes an approval-required grant to REQUIRE_APPROVAL rather than ALLOW", async () => {
    const result = await evaluateDomainCommand(
      command("AttachEvidence", AGENT, [grant("evidence.attach", "ALLOW", "APPROVAL_REQUIRED")]),
    );
    expect(result.outcome).toBe("REQUIRE_APPROVAL");
    if (result.outcome === "REQUIRE_APPROVAL") {
      expect(result.requiredApprovers).toEqual([{ type: "HUMAN_OWNER", mode: "SINGLE" }]);
    }
  });

  it("ignores grants for a different harness capability", async () => {
    const result = await evaluateDomainCommand(
      command("ClaimWorkUnit", AGENT, [grant("evidence.attach"), grant("run.fail")]),
    );
    expect(result.outcome).toBe("DENY");
  });
});

describe("actor-type rules", () => {
  it("refuses an AGENT answering an escalation even with the capability and mayChangeWorkflow", async () => {
    const role = roleWith([grant("escalation.answer")], {
      authority: { ...croRoleVersion().authority, mayChangeWorkflow: true },
    });
    const result = await evaluateDomainCommand({
      organisationId: ORG_ID,
      actor: AGENT,
      commandType: "AnswerEscalation",
      payload: {},
      context: authorityContext({ roleVersion: role }),
    });
    expect(result.outcome).toBe("DENY");
    if (result.outcome === "DENY") expect(result.reasonCode).toBe("ACTOR_TYPE_NOT_PERMITTED");
  });

  it("admits a SYSTEM operator answering an escalation with the capability (non-agent, auditable)", async () => {
    const result = await evaluateDomainCommand(
      command("AnswerEscalation", SYSTEM, [grant("escalation.answer")]),
    );
    expect(result.outcome).toBe("ALLOW");
  });

  it("admits a HUMAN answering an escalation without mayChangeWorkflow", async () => {
    const role = roleWith([grant("escalation.answer")], {
      authority: { ...croRoleVersion().authority, mayChangeWorkflow: false },
    });
    const result = await evaluateDomainCommand({
      organisationId: ORG_ID,
      actor: HUMAN,
      commandType: "AnswerEscalation",
      payload: {},
      context: authorityContext({ roleVersion: role }),
    });
    expect(result.outcome).toBe("ALLOW");
  });

  it("requires an AGENT to claim a work unit, even with the capability", async () => {
    for (const actor of [HUMAN, SYSTEM]) {
      const result = await evaluateDomainCommand(command("ClaimWorkUnit", actor, [grant("work_unit.claim")]));
      expect(result.outcome).toBe("DENY");
      if (result.outcome === "DENY") expect(result.reasonCode).toBe("ACTOR_TYPE_NOT_PERMITTED");
    }
  });

  it("requires an AGENT to open an escalation, even with the capability", async () => {
    const result = await evaluateDomainCommand(
      command("OpenEscalation", HUMAN, [grant("escalation.open")]),
    );
    expect(result.outcome).toBe("DENY");
    if (result.outcome === "DENY") expect(result.reasonCode).toBe("ACTOR_TYPE_NOT_PERMITTED");
  });

  it("lets a HUMAN record a run failure with the capability (an operator must be able to stop a run)", async () => {
    const result = await evaluateDomainCommand(
      command("FailWorkUnitRun", HUMAN, [grant("run.fail")]),
    );
    expect(result.outcome).toBe("ALLOW");
  });
});

describe("non-harness command evaluation is unchanged", () => {
  it("still treats run.start as internal work for an ACTIVE role", async () => {
    const result = await evaluateDomainCommand(command("ExecuteAssignedWork", AGENT, []));
    expect(result.outcome).toBe("ALLOW");
  });

  it("still denies an unrecognised command", async () => {
    const result = await evaluateDomainCommand(command("DropAllTables", AGENT, []));
    expect(result.outcome).toBe("DENY");
    if (result.outcome === "DENY") expect(result.reasonCode).toBe("COMMAND_NOT_PERMITTED");
  });

  it("still denies every harness command while the organisation is paused", async () => {
    for (const entry of HARNESS_COMMANDS) {
      const result = await evaluateDomainCommand({
        organisationId: ORG_ID,
        actor: ADMITTED_ACTOR[entry.command]!,
        commandType: entry.command,
        payload: {},
        context: authorityContext({
          organisation: { id: ORG_ID, status: "PAUSED" },
          roleVersion: roleWith([grant(entry.capabilityKey)]),
        }),
      });
      expect(result.outcome).toBe("DENY");
      if (result.outcome === "DENY") expect(result.reasonCode).toBe("ORGANISATION_PAUSED");
    }
  });
});

/**
 * `evidence.attest` — the seventh key, `verifier/attest` (migration 000027).
 *
 * It is deliberately outside `HARNESS_CAPABILITY_KEYS`: that table is the six
 * PRD §3 commands, and counting a seventh there would change what the harness
 * contract means. The enforcement shape is identical — no authority-flag
 * fallback, AGENT only — and the grant has to come from a new role version
 * because role versions are hash-pinned.
 */
describe("evidence.attest (verifier/attest)", () => {
  it("is separate from the six harness keys and named <resource>.<verb>", () => {
    expect(ATTESTATION_CAPABILITY_KEY).toBe("evidence.attest");
    expect(Object.values(HARNESS_CAPABILITY_KEYS)).not.toContain(ATTESTATION_CAPABILITY_KEY);
    expect(COMMAND_CAPABILITY_REQUIREMENTS.AttestEvidence?.capabilityKey).toBe(ATTESTATION_CAPABILITY_KEY);
    expect(COMMAND_CAPABILITY_REQUIREMENTS.AttestEvidence?.requiredActorTypes).toEqual(["AGENT"]);
  });

  it("denies an agent whose role version predates the capability", async () => {
    const result = await evaluateDomainCommand(command("AttestEvidence", AGENT, [grant("evidence.attach")]));
    expect(result.outcome).toBe("DENY");
    if (result.outcome === "DENY") expect(result.reasonCode).toBe("CAPABILITY_NOT_GRANTED");
  });

  it("allows it once the role version carries evidence.attest", async () => {
    const result = await evaluateDomainCommand(command("AttestEvidence", AGENT, [grant(ATTESTATION_CAPABILITY_KEY, "ALLOW", "AUTO")]));
    expect(result.outcome).toBe("ALLOW");
    if (result.outcome === "ALLOW") {
      expect(result.policyRefs.map((ref) => ref.key)).toContain(`capability:${ATTESTATION_CAPABILITY_KEY}`);
    }
  });

  it("refuses a HUMAN or SYSTEM actor even with the grant: a key pair signs, not a person", async () => {
    for (const actor of [HUMAN, SYSTEM]) {
      const result = await evaluateDomainCommand(command("AttestEvidence", actor, [grant(ATTESTATION_CAPABILITY_KEY, "ALLOW", "AUTO")]));
      expect(result.outcome).toBe("DENY");
      if (result.outcome === "DENY") expect(result.reasonCode).toBe("ACTOR_TYPE_NOT_PERMITTED");
    }
  });

  it("has no authority-flag fallback: a fully-flagged role without the capability is denied", async () => {
    const wideOpen = roleWith([], {
      authority: {
        ...croRoleVersion({ capabilities: [] }).authority,
        mayCreateTask: true, mayCreateProject: true, mayChangeWorkflow: true, mayAssignTask: true,
        mayInstantiateAgent: true, mayRetireAgent: true, mayPauseProject: true, mayCancelProject: true,
      },
    });
    const result = await evaluateDomainCommand({
      organisationId: ORG_ID, actor: AGENT, commandType: "AttestEvidence", payload: {},
      context: authorityContext({ roleVersion: wideOpen }),
    });
    expect(result.outcome).toBe("DENY");
    if (result.outcome === "DENY") expect(result.reasonCode).toBe("CAPABILITY_NOT_GRANTED");
  });

  it("denies it while the organisation is paused", async () => {
    const result = await evaluateDomainCommand({
      organisationId: ORG_ID, actor: AGENT, commandType: "AttestEvidence", payload: {},
      context: authorityContext({
        organisation: { id: ORG_ID, status: "PAUSED" },
        roleVersion: roleWith([grant(ATTESTATION_CAPABILITY_KEY)]),
      }),
    });
    expect(result.outcome).toBe("DENY");
    if (result.outcome === "DENY") expect(result.reasonCode).toBe("ORGANISATION_PAUSED");
  });
});
