import { describe, expect, it } from "vitest";
import {
  CAPABILITY_REGISTRY,
  croRoleVersion,
  grant,
} from "@genesis/test-kit";
import { roleVersionJsonSchema, roleVersionSpecSchema } from "./schema.js";
import { validateRoleVersion } from "./validate.js";

/** A valid Role Version specification (Build Bible §41). */
function validSpec(overrides: Record<string, unknown> = {}) {
  return {
    schemaVersion: "1.0",
    identity: {
      title: "Group Chief Revenue Officer",
      organisationalPurpose: "Maximise lawful revenue.",
    },
    mission: "Maximise lawful, sustainable, long-term revenue.",
    scope: {
      organisationWide: true,
      projectBound: false,
      dataClassifications: ["PUBLIC", "INTERNAL"],
    },
    responsibilities: [
      {
        key: "discover_revenue",
        description: "Discover revenue opportunities.",
        mandatory: true,
        priority: "PRIMARY",
      },
    ],
    objectives: [
      { key: "grow", description: "Grow revenue.", priorityWeight: 1 },
    ],
    reporting: {
      mayReportDirectlyToHuman: true,
      progressCadence: "WEEKLY",
      escalateFailures: true,
      escalateMaterialRisk: true,
    },
    delegation: {
      canDelegate: true,
      maximumDepth: 4,
      allowedChildRoleKeys: ["PROJECT_CRO"],
      mayCreateTemporaryRoles: false,
      requiresApprovalForNewRole: true,
      mayReDelegate: false,
    },
    capabilities: [
      { capabilityKey: "web.search", effect: "ALLOW", executionMode: "AUTO" },
      {
        capabilityKey: "email.send",
        effect: "ALLOW",
        executionMode: "APPROVAL_REQUIRED",
      },
    ],
    authority: {
      decisionClasses: [],
      mayCreateProject: true,
      mayPauseProject: false,
      mayCancelProject: false,
      mayCreateTask: true,
      mayAssignTask: true,
      mayInstantiateAgent: true,
      mayRetireAgent: false,
      mayChangeWorkflow: false,
      mayRepresentOrganisationExternally: false,
    },
    approvals: [],
    budget: { maySpend: true },
    knowledge: {
      organisationMemory: true,
      projectMemory: "ASSIGNED_PROJECTS",
      permittedClassifications: ["PUBLIC", "INTERNAL"],
      maximumContextSensitivity: "INTERNAL",
    },
    communication: {
      internalTone: "EXECUTIVE",
      externalCommunicationAllowed: true,
      maySpeakOnBehalfOfCompany: false,
      externalDraftRequiresReview: true,
    },
    escalation: {
      escalateWhen: [],
      defaultEscalationTarget: "OWNER",
      maximumRetriesBeforeEscalation: 2,
    },
    operatingPrinciples: [],
    prohibitedActions: [],
    runtime: {
      allowedProviders: ["openai"],
      preferredCapabilityClass: "DEEP_REASONING",
      fallbackAllowed: true,
    },
    outputRequirements: {
      requireStructuredOutput: true,
      requireEvidence: true,
      requireConfidence: true,
    },
    ...overrides,
  };
}

describe("role version schema (§41)", () => {
  it("accepts a valid specification", () => {
    expect(roleVersionSpecSchema.safeParse(validSpec()).success).toBe(true);
  });

  it("rejects unknown top-level properties (additionalProperties: false)", () => {
    const result = roleVersionSpecSchema.safeParse(
      validSpec({ unexpected: true }),
    );
    expect(result.success).toBe(false);
  });

  it("requires at least one responsibility", () => {
    const result = roleVersionSpecSchema.safeParse(
      validSpec({ responsibilities: [] }),
    );
    expect(result.success).toBe(false);
  });

  it("rejects a delegation depth above 8", () => {
    const spec = validSpec();
    const result = roleVersionSpecSchema.safeParse({
      ...spec,
      delegation: { ...spec.delegation, maximumDepth: 9 },
    });
    expect(result.success).toBe(false);
  });

  it("emits a Draft 2020-12 JSON Schema", () => {
    const jsonSchema = roleVersionJsonSchema();
    expect(jsonSchema.$schema).toBe(
      "https://json-schema.org/draft/2020-12/schema",
    );
    expect(jsonSchema.type).toBe("object");
  });
});

describe("role version validation (§36)", () => {
  it("accepts a valid specification", () => {
    const result = validateRoleVersion({
      specification: validSpec(),
      capabilityRegistry: CAPABILITY_REGISTRY,
      knownRoleKeys: ["PROJECT_CRO"],
    });
    expect(result.issues).toEqual([]);
    expect(result.valid).toBe(true);
  });

  it("rejects a capability that is not in the registry", () => {
    const result = validateRoleVersion({
      specification: validSpec({
        capabilities: [
          { capabilityKey: "does.not.exist", effect: "ALLOW", executionMode: "AUTO" },
        ],
      }),
      capabilityRegistry: CAPABILITY_REGISTRY,
    });
    expect(result.valid).toBe(false);
    expect(result.issues.map((i) => i.code)).toContain("CAPABILITY_NOT_FOUND");
  });

  it("rejects contradictory duplicate grants", () => {
    const result = validateRoleVersion({
      specification: validSpec({
        capabilities: [
          { capabilityKey: "web.search", effect: "ALLOW", executionMode: "AUTO" },
          { capabilityKey: "web.search", effect: "DENY", executionMode: "AUTO" },
        ],
      }),
      capabilityRegistry: CAPABILITY_REGISTRY,
    });
    expect(result.issues.map((i) => i.code)).toContain("CONTRADICTORY_GRANT");
  });

  it("rejects a Constitution conflict", () => {
    const result = validateRoleVersion({
      specification: validSpec({
        capabilities: [
          { capabilityKey: "payment.initiate", effect: "ALLOW", executionMode: "AUTO" },
        ],
      }),
      capabilityRegistry: CAPABILITY_REGISTRY,
      constitutionProhibitedActionKeys: ["payment.initiate"],
    });
    expect(result.issues.map((i) => i.code)).toContain("CONSTITUTION_CONFLICT");
  });

  it("rejects delegation to an unknown child role", () => {
    const result = validateRoleVersion({
      specification: validSpec(),
      capabilityRegistry: CAPABILITY_REGISTRY,
      knownRoleKeys: ["SOME_OTHER_ROLE"],
    });
    expect(result.issues.map((i) => i.code)).toContain("CHILD_ROLE_NOT_FOUND");
  });

  it("rejects inconsistent delegation policy", () => {
    const spec = validSpec();
    const result = validateRoleVersion({
      specification: {
        ...spec,
        delegation: {
          ...spec.delegation,
          canDelegate: false,
          maximumDepth: 4,
        },
      },
      capabilityRegistry: CAPABILITY_REGISTRY,
    });
    expect(result.issues.map((i) => i.code)).toContain("DELEGATION_INCONSISTENT");
  });

  it("rejects budget limits on a role that may not spend", () => {
    const result = validateRoleVersion({
      specification: validSpec({
        budget: {
          maySpend: false,
          autonomousSpendLimit: { currency: "USD", amountMinorUnits: 100 },
        },
      }),
      capabilityRegistry: CAPABILITY_REGISTRY,
    });
    expect(result.issues.map((i) => i.code)).toContain("BUDGET_INCONSISTENT");
  });

  it("rejects an out-of-order budget hierarchy", () => {
    const result = validateRoleVersion({
      specification: validSpec({
        budget: {
          maySpend: true,
          autonomousSpendLimit: { currency: "USD", amountMinorUnits: 500 },
          taskSpendLimit: { currency: "USD", amountMinorUnits: 100 },
        },
      }),
      capabilityRegistry: CAPABILITY_REGISTRY,
    });
    expect(result.issues.map((i) => i.code)).toContain("BUDGET_ORDER_INVALID");
  });

  it("rejects knowledge scope beyond the role scope", () => {
    const result = validateRoleVersion({
      specification: validSpec({
        scope: {
          organisationWide: false,
          projectBound: true,
          dataClassifications: ["PUBLIC"],
        },
        knowledge: {
          organisationMemory: false,
          projectMemory: "ALL_PROJECTS",
          permittedClassifications: ["PUBLIC"],
          maximumContextSensitivity: "PUBLIC",
        },
      }),
      capabilityRegistry: CAPABILITY_REGISTRY,
    });
    expect(result.issues.map((i) => i.code)).toContain(
      "KNOWLEDGE_SCOPE_VIOLATION",
    );
  });

  it("rejects authority escalation against a parent role", () => {
    // Parent holds email.send as APPROVAL_REQUIRED; child claims AUTO.
    const parent = croRoleVersion();
    const result = validateRoleVersion({
      specification: validSpec({
        capabilities: [
          { capabilityKey: "email.send", effect: "ALLOW", executionMode: "AUTO" },
        ],
      }),
      capabilityRegistry: CAPABILITY_REGISTRY,
      parentRoleVersion: parent,
    });
    expect(result.issues.map((i) => i.code)).toContain("AUTHORITY_ESCALATION");
  });

  it("rejects a child granting a capability the parent does not hold", () => {
    const parent = croRoleVersion({
      capabilities: [grant("web.search", "ALLOW", "AUTO")],
    });
    const result = validateRoleVersion({
      specification: validSpec({
        capabilities: [
          { capabilityKey: "email.send", effect: "ALLOW", executionMode: "AUTO" },
        ],
      }),
      capabilityRegistry: CAPABILITY_REGISTRY,
      parentRoleVersion: parent,
    });
    expect(result.issues.map((i) => i.code)).toContain("AUTHORITY_ESCALATION");
  });

  it("allows a child that is strictly more restrictive than the parent", () => {
    const parent = croRoleVersion();
    const result = validateRoleVersion({
      specification: validSpec({
        capabilities: [
          {
            capabilityKey: "email.send",
            effect: "ALLOW",
            executionMode: "PREPARE_ONLY",
          },
        ],
      }),
      capabilityRegistry: CAPABILITY_REGISTRY,
      parentRoleVersion: parent,
    });
    expect(result.valid).toBe(true);
  });
});
