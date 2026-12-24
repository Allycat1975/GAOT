import type {
  AuthorityManifest,
  CompileRoleInput,
  CompiledRole,
  EffectiveCapabilityGrant,
  EffectiveDataScope,
  EffectiveDelegationPolicy,
  EffectiveFinancialLimits,
  InstructionPackage,
  PolicyRef,
  RoleCompiler,
  RoleVersion,
} from "@genesis/domain";
import { contentHash } from "./hash.js";

/**
 * Role Compiler (Build Bible §42).
 *
 * Role JSON is not sent directly to an LLM. RoleSpec is the source; the prompt
 * is compiled output. This compiler is deterministic: the same inputs always
 * produce the same instruction package and manifest hash.
 */
export class DefaultRoleCompiler implements RoleCompiler {
  async compile(input: CompileRoleInput): Promise<CompiledRole> {
    const roleVersionHash = contentHash(input.roleVersion);
    const authorityManifest = buildAuthorityManifest(input);
    const instructionPackage = buildInstructionPackage(input);

    return { instructionPackage, authorityManifest, roleVersionHash };
  }
}

function buildAuthorityManifest(input: CompileRoleInput): AuthorityManifest {
  const { roleVersion, autonomyLevel } = input;
  const capabilityByKey = new Map(
    input.capabilityRegistry.map((c) => [c.key, c]),
  );

  const allowedCapabilities: EffectiveCapabilityGrant[] = [];
  const deniedCapabilities: string[] = [];

  for (const grant of roleVersion.capabilities) {
    if (grant.effect === "DENY") {
      deniedCapabilities.push(grant.capabilityKey);
      continue;
    }

    const capability = capabilityByKey.get(grant.capabilityKey);
    if (capability === undefined) {
      // A grant for an unknown capability cannot be enforced, so it is denied.
      deniedCapabilities.push(grant.capabilityKey);
      continue;
    }

    const policyRefs: PolicyRef[] = [
      {
        layer: "ROLE_VERSION",
        key: `capability:${grant.capabilityKey}`,
        description: `Granted by role version ${roleVersion.id}.`,
      },
    ];

    if (input.projectPolicy?.deniedCapabilityKeys?.includes(grant.capabilityKey)) {
      deniedCapabilities.push(grant.capabilityKey);
      continue;
    }

    allowedCapabilities.push({
      capabilityKey: grant.capabilityKey,
      executionMode: grant.executionMode,
      riskClass: capability.riskClass,
      ...(grant.limits !== undefined ? { limits: grant.limits } : {}),
      policyRefs,
    });
  }

  const manifest: Omit<AuthorityManifest, "manifestHash"> = {
    organisationId: input.organisationId,
    agentId: input.agentId,
    roleVersionId: roleVersion.id,
    ...(input.projectId !== undefined ? { projectId: input.projectId } : {}),
    ...(input.taskId !== undefined ? { taskId: input.taskId } : {}),
    autonomyLevel,
    allowedCapabilities,
    deniedCapabilities,
    financialLimits: buildFinancialLimits(roleVersion),
    dataAccess: buildDataScope(roleVersion),
    delegation: buildDelegation(roleVersion),
    issuedAt: input.issuedAt,
    expiresAt: new Date(
      Date.parse(input.issuedAt) + input.ttlSeconds * 1000,
    ).toISOString(),
  };

  return { ...manifest, manifestHash: contentHash(manifest) };
}

function buildFinancialLimits(roleVersion: RoleVersion): EffectiveFinancialLimits {
  const budget = roleVersion.budget;
  const currency =
    budget.autonomousSpendLimit?.currency ??
    budget.taskSpendLimit?.currency ??
    budget.projectSpendLimit?.currency ??
    budget.approvalAbove?.currency ??
    "USD";

  return {
    currency,
    maySpend: budget.maySpend,
    ...(budget.autonomousSpendLimit !== undefined
      ? { autonomousSpendLimitMinorUnits: budget.autonomousSpendLimit.amountMinorUnits }
      : {}),
    ...(budget.taskSpendLimit !== undefined
      ? { taskSpendLimitMinorUnits: budget.taskSpendLimit.amountMinorUnits }
      : {}),
    ...(budget.projectSpendLimit !== undefined
      ? { projectSpendLimitMinorUnits: budget.projectSpendLimit.amountMinorUnits }
      : {}),
    ...(budget.approvalAbove !== undefined
      ? { approvalAboveMinorUnits: budget.approvalAbove.amountMinorUnits }
      : {}),
  };
}

function buildDataScope(roleVersion: RoleVersion): EffectiveDataScope {
  return {
    organisationMemory: roleVersion.knowledge.organisationMemory,
    projectMemory: roleVersion.knowledge.projectMemory,
    permittedClassifications: roleVersion.knowledge.permittedClassifications,
    maximumContextSensitivity: roleVersion.knowledge.maximumContextSensitivity,
  };
}

function buildDelegation(roleVersion: RoleVersion): EffectiveDelegationPolicy {
  return {
    canDelegate: roleVersion.delegation.canDelegate,
    maximumDepth: roleVersion.delegation.maximumDepth,
    allowedChildRoleKeys: roleVersion.delegation.allowedChildRoleKeys,
    mayReDelegate: roleVersion.delegation.mayReDelegate,
  };
}

function buildInstructionPackage(input: CompileRoleInput): InstructionPackage {
  const { roleVersion } = input;

  return {
    identity: [
      roleVersion.identity.title,
      roleVersion.identity.organisationalPurpose,
    ].join(" — "),
    mission: roleVersion.mission,
    responsibilities: roleVersion.responsibilities.map(
      (r) => `${r.key}: ${r.description}`,
    ),
    taskInstruction: input.taskInstruction,
    principles: [
      ...(input.constitution?.principles.map((p) => p.text) ?? []),
      ...roleVersion.operatingPrinciples,
    ],
    escalationRules: roleVersion.escalation.escalateWhen.map(
      (c) => `${c.key}: ${c.description}`,
    ),
    prohibitedActions: roleVersion.prohibitedActions.map(
      (p) => `${p.key}: ${p.description}`,
    ),
    communicationRules: [
      `Internal tone: ${roleVersion.communication.internalTone}.`,
      roleVersion.communication.externalCommunicationAllowed
        ? "External communication is permitted within granted capabilities."
        : "External communication is not permitted.",
      roleVersion.communication.maySpeakOnBehalfOfCompany
        ? "May speak on behalf of the company."
        : "May not speak on behalf of the company.",
    ],
    completionCriteria: roleVersion.objectives.map(
      (o) => `${o.key}: ${o.description}`,
    ),
  };
}
