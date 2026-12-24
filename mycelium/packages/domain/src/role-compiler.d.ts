import type { AgentId, OrganisationId, ProjectId, TaskId } from "./ids.js";
import type { AutonomyLevel } from "./enums.js";
import type { AuthorityManifest, BudgetState, ProjectPolicy, TaskPolicy } from "./authority.js";
import type { Capability, CompanyConstitution, RoleVersion } from "./entities.js";
import type { InstructionPackage } from "./runtime.js";
/**
 * Role compiler contract (Build Bible §42).
 *
 * Role JSON is not sent directly to an LLM. RoleSpec is the source; the prompt
 * is compiled output.
 *
 *   RoleVersion + Company Constitution + Project Context + Task
 *     + Effective Authority = Runtime Instruction Package
 */
export interface CompileRoleInput {
    organisationId: OrganisationId;
    agentId: AgentId;
    roleVersion: RoleVersion;
    constitution?: CompanyConstitution;
    projectPolicy?: ProjectPolicy;
    taskPolicy?: TaskPolicy;
    autonomyLevel: AutonomyLevel;
    capabilityRegistry: Capability[];
    budget?: BudgetState;
    projectId?: ProjectId;
    taskId?: TaskId;
    taskInstruction: string;
    issuedAt: string;
    ttlSeconds: number;
}
export interface CompiledRole {
    instructionPackage: InstructionPackage;
    authorityManifest: AuthorityManifest;
    roleVersionHash: string;
}
export interface RoleCompiler {
    compile(input: CompileRoleInput): Promise<CompiledRole>;
}
//# sourceMappingURL=role-compiler.d.ts.map