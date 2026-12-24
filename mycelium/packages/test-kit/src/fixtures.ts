import type {
  AgentId,
  AuthorityContext,
  Capability,
  CapabilityGrant,
  CompanyConstitution,
  Money,
  OrganisationId,
  RoleVersion,
  RoleVersionId,
} from "@genesis/domain";

/**
 * Shared deterministic fixtures for authority, policy and tool tests.
 *
 * These mirror the Group CRO example in Foundation Spec 02 §30 and the
 * capability risk matrix in Build Bible §45.
 */

export const ORG_ID = "11111111-1111-1111-1111-111111111111" as OrganisationId;
export const OTHER_ORG_ID = "22222222-2222-2222-2222-222222222222" as OrganisationId;
export const AGENT_ID = "33333333-3333-3333-3333-333333333333" as AgentId;
export const ROLE_VERSION_ID = "44444444-4444-4444-4444-444444444444" as RoleVersionId;
export const PROJECT_ID = "55555555-5555-5555-5555-555555555555" as never;
export const TASK_ID = "66666666-6666-6666-6666-666666666666" as never;

export function usd(amountMinorUnits: number): Money {
  return { currency: "USD", amountMinorUnits };
}

/** Capability registry matching Build Bible §45. */
export const CAPABILITY_REGISTRY: Capability[] = [
  capability("memory.search", "R0", "READ"),
  capability("web.search", "R0", "READ"),
  capability("task.create", "R1", "WRITE_INTERNAL"),
  capability("document.create", "R1", "WRITE_INTERNAL"),
  capability("crm.update", "R2", "EXTERNAL_ACTION"),
  capability("email.draft", "R1", "WRITE_INTERNAL"),
  capability("email.send", "R2", "EXTERNAL_ACTION"),
  capability("calendar.create_external", "R2", "EXTERNAL_ACTION"),
  capability("contract.submit", "R3", "FINANCIAL"),
  capability("payment.initiate", "R3", "FINANCIAL"),
  capability("production.delete", "R3", "ADMINISTRATIVE"),
  // Harness-contract capabilities (`docs/2026-10-26-harness-contract-prd.md`
  // §3). Canonical keys are declared in
  // `packages/policy-engine/src/capability-keys.ts`; they are mirrored here so
  // a role spec that grants one validates against the registry. Granting them
  // is what authorises the six harness commands — nothing inherits them.
  capability("work_unit.claim", "R1", "WRITE_INTERNAL"),
  capability("run.fail", "R1", "WRITE_INTERNAL"),
  capability("escalation.open", "R1", "WRITE_INTERNAL"),
  capability("escalation.answer", "R1", "WRITE_INTERNAL"),
  capability("evidence.attach", "R1", "WRITE_INTERNAL"),
  capability("budget.reserve", "R1", "WRITE_INTERNAL"),
];

function capability(
  key: string,
  riskClass: "R0" | "R1" | "R2" | "R3",
  category: string,
): Capability {
  return {
    id: `cap-${key}`,
    key,
    name: key,
    description: key,
    category,
    riskClass,
    inputSchemaRef: `schema://tools/${key}/input`,
    outputSchemaRef: `schema://tools/${key}/output`,
    enabled: true,
  };
}

export function grant(
  capabilityKey: string,
  effect: "ALLOW" | "DENY" = "ALLOW",
  executionMode: "AUTO" | "APPROVAL_REQUIRED" | "PREPARE_ONLY" = "AUTO",
): CapabilityGrant {
  return { capabilityKey, effect, executionMode };
}

export interface RoleVersionOverrides {
  id?: RoleVersionId;
  capabilities?: CapabilityGrant[];
  autonomyCeiling?: never;
  maximumDepth?: number;
  allowedChildRoleKeys?: string[];
  canDelegate?: boolean;
  maySpend?: boolean;
  autonomousSpendLimit?: Money;
  taskSpendLimit?: Money;
  approvalAbove?: Money;
  projectMemory?: RoleVersion["knowledge"]["projectMemory"];
  organisationWide?: boolean;
  prohibitedActions?: RoleVersion["prohibitedActions"];
}

/** A Group CRO role version (Foundation Spec 02 §30). */
export function croRoleVersion(
  overrides: RoleVersionOverrides = {},
): RoleVersion {
  return {
    id: overrides.id ?? ROLE_VERSION_ID,
    roleSpecId: "role-spec-cro",
    organisationId: ORG_ID,
    version: 1,
    status: "ACTIVE",
    identity: {
      title: "Group Chief Revenue Officer",
      shortTitle: "CRO",
      organisationalPurpose:
        "Maximise lawful, sustainable, long-term revenue across the organisation.",
    },
    mission:
      "Maximise lawful, sustainable, long-term revenue across the organisation.",
    scope: {
      organisationWide: overrides.organisationWide ?? true,
      projectBound: false,
      dataClassifications: ["PUBLIC", "INTERNAL", "CONFIDENTIAL"],
    },
    responsibilities: [
      {
        key: "discover_revenue_opportunities",
        description: "Discover revenue opportunities.",
        mandatory: true,
        priority: "PRIMARY",
      },
    ],
    objectives: [
      {
        key: "grow_revenue",
        description: "Grow sustainable revenue.",
        priorityWeight: 1,
      },
    ],
    kpis: [],
    reporting: {
      mayReportDirectlyToHuman: true,
      progressCadence: "WEEKLY",
      escalateFailures: true,
      escalateMaterialRisk: true,
    },
    delegation: {
      canDelegate: overrides.canDelegate ?? true,
      maximumDepth: overrides.maximumDepth ?? 4,
      allowedChildRoleKeys: overrides.allowedChildRoleKeys ?? [
        "PROJECT_CRO",
        "MARKET_RESEARCHER",
        "COMMERCIAL_ANALYST",
        "OUTREACH_STRATEGIST",
        "DEAL_ANALYST",
      ],
      mayCreateTemporaryRoles: false,
      requiresApprovalForNewRole: true,
      mayReDelegate: false,
    },
    capabilities: overrides.capabilities ?? [
      grant("web.search", "ALLOW", "AUTO"),
      grant("memory.search", "ALLOW", "AUTO"),
      grant("task.create", "ALLOW", "AUTO"),
      grant("email.draft", "ALLOW", "AUTO"),
      grant("email.send", "ALLOW", "APPROVAL_REQUIRED"),
      grant("payment.initiate", "DENY"),
    ],
    authority: {
      decisionClasses: [
        { decisionClass: "commercial_strategy", effect: "ALLOW" },
        { decisionClass: "opportunity_qualification", effect: "ALLOW" },
        { decisionClass: "pricing", effect: "APPROVAL_REQUIRED" },
        { decisionClass: "contract_commitment", effect: "DENY" },
      ],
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
    approvals: [
      {
        trigger: { type: "CAPABILITY", capabilityKey: "email.send" },
        approver: { type: "HUMAN_OWNER" },
        mode: "SINGLE",
      },
    ],
    budget: {
      maySpend: overrides.maySpend ?? true,
      ...(overrides.autonomousSpendLimit !== undefined
        ? { autonomousSpendLimit: overrides.autonomousSpendLimit }
        : {}),
      ...(overrides.taskSpendLimit !== undefined
        ? { taskSpendLimit: overrides.taskSpendLimit }
        : {}),
      ...(overrides.approvalAbove !== undefined
        ? { approvalAbove: overrides.approvalAbove }
        : {}),
    },
    knowledge: {
      organisationMemory: true,
      projectMemory: overrides.projectMemory ?? "ASSIGNED_PROJECTS",
      permittedClassifications: ["PUBLIC", "INTERNAL", "CONFIDENTIAL"],
      maximumContextSensitivity: "CONFIDENTIAL",
    },
    communication: {
      internalTone: "EXECUTIVE",
      externalCommunicationAllowed: true,
      maySpeakOnBehalfOfCompany: false,
      externalDraftRequiresReview: true,
    },
    escalation: {
      escalateWhen: [
        { key: "budget_exceeded", description: "Budget exceeded." },
        { key: "external_commitment", description: "External commitment requested." },
      ],
      defaultEscalationTarget: "OWNER",
      maximumRetriesBeforeEscalation: 2,
    },
    operatingPrinciples: [
      "Seek commercial structures that create sustainable mutual value.",
    ],
    prohibitedActions: overrides.prohibitedActions ?? [],
    runtime: {
      allowedProviders: ["openai"],
      preferredCapabilityClass: "DEEP_REASONING",
      maximumRunSeconds: 300,
      maximumToolCalls: 20,
      fallbackAllowed: true,
    },
    outputRequirements: {
      requireStructuredOutput: true,
      requireEvidence: true,
      requireConfidence: true,
      requireAlternativesForRecommendations: true,
      minimumEvidenceCount: 2,
    },
    createdAt: "2026-01-01T00:00:00.000Z",
    createdBy: { type: "SYSTEM", id: "system" },
  };
}

export function constitution(
  overrides: Partial<CompanyConstitution> = {},
): CompanyConstitution {
  return {
    id: "77777777-7777-7777-7777-777777777777" as never,
    organisationId: ORG_ID,
    version: 1,
    status: "ACTIVE",
    purpose: "Operate lawfully and sustainably.",
    principles: [
      { key: "cooperation", text: "Prefer cooperation over unnecessary adversarial competition." },
    ],
    prohibitedActions: [
      { key: "payment.initiate", description: "No autonomous payments.", absolute: true },
    ],
    mandatoryApprovals: [],
    financialRules: [],
    riskPolicy: { key: "default", description: "Default risk policy.", maximumAutonomousRisk: "MODERATE" },
    dataPolicy: {
      key: "default",
      description: "Default data policy.",
      permittedClassifications: ["PUBLIC", "INTERNAL", "CONFIDENTIAL"],
    },
    effectiveFrom: "2026-01-01T00:00:00.000Z",
    createdBy: { type: "SYSTEM", id: "system" },
    createdAt: "2026-01-01T00:00:00.000Z",
    ...overrides,
  };
}

export function authorityContext(
  overrides: Partial<AuthorityContext> = {},
): AuthorityContext {
  return {
    organisation: { id: ORG_ID, status: "ACTIVE" },
    constitution: constitution(),
    roleVersion: croRoleVersion(),
    autonomyLevel: "AUTONOMOUS",
    ...overrides,
  };
}
