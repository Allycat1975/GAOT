import { z } from "zod";

/**
 * Role Version JSON Schema (Build Bible §41; Foundation Spec 02 §3–§25).
 *
 * Role specifications SHALL validate against JSON Schema Draft 2020-12.
 * `additionalProperties: false` is expressed with Zod's `.strict()`.
 *
 * The Build Bible leaves `approval`, `budget`, `knowledge`, `communication`
 * and `escalation` as unconstrained objects; Foundation Spec 02 §16–§21 is
 * normative for their structure, so they are fully specified here.
 */

export const SCHEMA_VERSION = "1.0" as const;

// ---------------------------------------------------------------------------
// Shared primitives
// ---------------------------------------------------------------------------

const moneySchema = z
  .object({
    currency: z.string().min(3).max(3),
    amountMinorUnits: z.number().int(),
  })
  .strict();

const dataClassificationSchema = z.enum([
  "PUBLIC",
  "INTERNAL",
  "CONFIDENTIAL",
  "RESTRICTED",
]);

const riskLevelSchema = z.enum(["LOW", "MODERATE", "HIGH", "CRITICAL"]);

const riskClassSchema = z.enum(["R0", "R1", "R2", "R3"]);

// ---------------------------------------------------------------------------
// Identity / scope / responsibilities / objectives (Spec 02 §5–§9)
// ---------------------------------------------------------------------------

export const roleIdentitySchema = z
  .object({
    title: z.string().min(1),
    shortTitle: z.string().optional(),
    organisationalPurpose: z.string().min(1),
  })
  .strict();

export const roleScopeSchema = z
  .object({
    organisationWide: z.boolean(),
    projectBound: z.boolean(),
    allowedDepartmentIds: z.array(z.string().uuid()).optional(),
    allowedProjectTypes: z.array(z.string()).optional(),
    dataClassifications: z.array(dataClassificationSchema),
    geographicRestrictions: z.array(z.string()).optional(),
  })
  .strict();

export const responsibilitySchema = z
  .object({
    key: z.string().min(1),
    description: z.string().min(1),
    mandatory: z.boolean(),
    priority: z.enum(["PRIMARY", "SECONDARY", "ADVISORY"]),
  })
  .strict();

export const roleObjectiveSchema = z
  .object({
    key: z.string().min(1),
    description: z.string().min(1),
    priorityWeight: z.number().min(0),
    constraints: z.array(z.string()).optional(),
  })
  .strict();

export const kpiSchema = z
  .object({
    key: z.string().min(1),
    name: z.string().min(1),
    measurementType: z.enum([
      "COUNT",
      "CURRENCY",
      "PERCENTAGE",
      "DURATION",
      "SCORE",
    ]),
    target: z.number().optional(),
    period: z
      .enum(["TASK", "PROJECT", "MONTH", "QUARTER", "YEAR"])
      .optional(),
    direction: z.enum(["MAXIMISE", "MINIMISE", "TARGET"]),
  })
  .strict();

// ---------------------------------------------------------------------------
// Reporting / delegation (Spec 02 §10, §11)
// ---------------------------------------------------------------------------

export const reportingPolicySchema = z
  .object({
    defaultManagerRoleKey: z.string().optional(),
    mayReportDirectlyToHuman: z.boolean(),
    progressCadence: z.enum([
      "EVENT_DRIVEN",
      "DAILY",
      "WEEKLY",
      "PROJECT_MILESTONE",
    ]),
    escalateFailures: z.boolean(),
    escalateMaterialRisk: z.boolean(),
  })
  .strict();

export const delegationPolicySchema = z
  .object({
    canDelegate: z.boolean(),
    maximumDepth: z.number().int().min(0).max(8),
    maximumActiveSubordinates: z.number().int().min(0).optional(),
    allowedChildRoleKeys: z.array(z.string()),
    mayCreateTemporaryRoles: z.boolean(),
    requiresApprovalForNewRole: z.boolean(),
    mayReDelegate: z.boolean(),
  })
  .strict();

// ---------------------------------------------------------------------------
// Capability grants (Spec 02 §12, §13)
// ---------------------------------------------------------------------------

export const capabilityLimitsSchema = z
  .object({
    maxCallsPerTask: z.number().int().min(0).optional(),
    maxCallsPerHour: z.number().int().min(0).optional(),
    maxCostPerCall: moneySchema.optional(),
    recipientDomains: z.array(z.string()).optional(),
    resourceScopes: z.array(z.string()).optional(),
    allowedHours: z
      .object({
        timezone: z.string(),
        start: z.string(),
        end: z.string(),
      })
      .strict()
      .optional(),
  })
  .strict();

export const policyConditionSchema = z
  .object({
    key: z.string().min(1),
    description: z.string().min(1),
  })
  .strict();

export const capabilityGrantSchema = z
  .object({
    capabilityKey: z.string().min(1),
    effect: z.enum(["ALLOW", "DENY"]),
    executionMode: z.enum(["AUTO", "APPROVAL_REQUIRED", "PREPARE_ONLY"]),
    conditions: z.array(policyConditionSchema).optional(),
    limits: capabilityLimitsSchema.optional(),
  })
  .strict();

// ---------------------------------------------------------------------------
// Authority (Spec 02 §14, §15)
// ---------------------------------------------------------------------------

export const decisionAuthoritySchema = z
  .object({
    decisionClass: z.string().min(1),
    effect: z.enum(["ALLOW", "DENY", "APPROVAL_REQUIRED"]),
    maxRiskLevel: riskLevelSchema.optional(),
    projectScopeOnly: z.boolean().optional(),
  })
  .strict();

export const authorityPolicySchema = z
  .object({
    decisionClasses: z.array(decisionAuthoritySchema),
    mayCreateProject: z.boolean(),
    mayPauseProject: z.boolean(),
    mayCancelProject: z.boolean(),
    mayCreateTask: z.boolean(),
    mayAssignTask: z.boolean(),
    mayInstantiateAgent: z.boolean(),
    mayRetireAgent: z.boolean(),
    mayChangeWorkflow: z.boolean(),
    mayRepresentOrganisationExternally: z.boolean(),
  })
  .strict();

// ---------------------------------------------------------------------------
// Approvals (Spec 02 §16, §17)
// ---------------------------------------------------------------------------

export const approvalTriggerSchema = z.discriminatedUnion("type", [
  z.object({ type: z.literal("RISK_CLASS"), minimum: riskClassSchema }).strict(),
  z
    .object({ type: z.literal("CAPABILITY"), capabilityKey: z.string().min(1) })
    .strict(),
  z
    .object({
      type: z.literal("SPEND"),
      currency: z.string().min(3).max(3),
      amountGreaterThan: z.number().int().min(0),
    })
    .strict(),
  z
    .object({ type: z.literal("DECISION_CLASS"), decisionClass: z.string().min(1) })
    .strict(),
]);

export const approverSchema = z.discriminatedUnion("type", [
  z.object({ type: z.literal("ROLE"), roleKey: z.string().min(1) }).strict(),
  z.object({ type: z.literal("HUMAN_OWNER") }).strict(),
  z
    .object({ type: z.literal("SPECIFIC_ACTOR"), actorId: z.string().min(1) })
    .strict(),
]);

export const approvalPolicySchema = z
  .object({
    trigger: approvalTriggerSchema,
    approver: approverSchema,
    mode: z.enum(["SINGLE", "ALL", "ANY"]),
    expiresAfterSeconds: z.number().int().min(1).optional(),
  })
  .strict();

// ---------------------------------------------------------------------------
// Budget (Spec 02 §18)
// ---------------------------------------------------------------------------

export const roleBudgetPolicySchema = z
  .object({
    maySpend: z.boolean(),
    autonomousSpendLimit: moneySchema.optional(),
    taskSpendLimit: moneySchema.optional(),
    projectSpendLimit: moneySchema.optional(),
    approvalAbove: moneySchema.optional(),
  })
  .strict();

// ---------------------------------------------------------------------------
// Knowledge / communication / escalation (Spec 02 §19–§21)
// ---------------------------------------------------------------------------

export const knowledgePolicySchema = z
  .object({
    organisationMemory: z.boolean(),
    projectMemory: z.enum([
      "NONE",
      "CURRENT_PROJECT",
      "ASSIGNED_PROJECTS",
      "ALL_PROJECTS",
    ]),
    permittedClassifications: z.array(dataClassificationSchema),
    permittedDocumentTypes: z.array(z.string()).optional(),
    forbiddenSources: z.array(z.string()).optional(),
    maximumContextSensitivity: dataClassificationSchema,
  })
  .strict();

export const communicationPolicySchema = z
  .object({
    internalTone: z.enum(["CONCISE", "DETAILED", "EXECUTIVE"]),
    externalCommunicationAllowed: z.boolean(),
    maySpeakOnBehalfOfCompany: z.boolean(),
    signatureIdentity: z.string().optional(),
    externalDraftRequiresReview: z.boolean(),
  })
  .strict();

export const escalationConditionSchema = z
  .object({
    key: z.string().min(1),
    description: z.string().min(1),
  })
  .strict();

export const escalationPolicySchema = z
  .object({
    escalateWhen: z.array(escalationConditionSchema),
    defaultEscalationTarget: z.enum(["MANAGER", "EXECUTIVE", "OWNER"]),
    maximumRetriesBeforeEscalation: z.number().int().min(0),
  })
  .strict();

// ---------------------------------------------------------------------------
// Prohibited actions / runtime / output (Spec 02 §23–§25)
// ---------------------------------------------------------------------------

export const prohibitedActionSchema = z
  .object({
    key: z.string().min(1),
    description: z.string().min(1),
    absolute: z.boolean(),
  })
  .strict();

export const runtimePolicySchema = z
  .object({
    allowedProviders: z.array(z.string()).min(1),
    preferredCapabilityClass: z.enum([
      "FAST",
      "BALANCED",
      "DEEP_REASONING",
      "CODING",
      "RESEARCH",
    ]),
    maximumRunCost: moneySchema.optional(),
    maximumRunSeconds: z.number().int().min(1).optional(),
    maximumToolCalls: z.number().int().min(0).optional(),
    fallbackAllowed: z.boolean(),
    humanReviewOnProviderFallback: z.boolean().optional(),
  })
  .strict();

export const outputPolicySchema = z
  .object({
    requireStructuredOutput: z.boolean(),
    schemaRef: z.string().optional(),
    requireEvidence: z.boolean(),
    requireConfidence: z.boolean(),
    requireAlternativesForRecommendations: z.boolean().optional(),
    minimumEvidenceCount: z.number().int().min(0).optional(),
  })
  .strict();

// ---------------------------------------------------------------------------
// Role Version (Build Bible §41)
// ---------------------------------------------------------------------------

export const roleVersionSpecSchema = z
  .object({
    schemaVersion: z.literal(SCHEMA_VERSION),
    identity: roleIdentitySchema,
    mission: z.string().min(1),
    scope: roleScopeSchema,
    responsibilities: z.array(responsibilitySchema).min(1),
    objectives: z.array(roleObjectiveSchema),
    kpis: z.array(kpiSchema).optional(),
    reporting: reportingPolicySchema,
    delegation: delegationPolicySchema,
    capabilities: z.array(capabilityGrantSchema),
    authority: authorityPolicySchema,
    approvals: z.array(approvalPolicySchema),
    budget: roleBudgetPolicySchema,
    knowledge: knowledgePolicySchema,
    communication: communicationPolicySchema,
    escalation: escalationPolicySchema,
    operatingPrinciples: z.array(z.string()),
    prohibitedActions: z.array(prohibitedActionSchema),
    runtime: runtimePolicySchema,
    outputRequirements: outputPolicySchema,
  })
  .strict();

export type RoleVersionSpec = z.infer<typeof roleVersionSpecSchema>;

/** Canonical JSON Schema (Draft 2020-12) for the Role Version. */
export function roleVersionJsonSchema(): Record<string, unknown> {
  return z.toJSONSchema(roleVersionSpecSchema, {
    target: "draft-2020-12",
    io: "input",
  }) as Record<string, unknown>;
}
