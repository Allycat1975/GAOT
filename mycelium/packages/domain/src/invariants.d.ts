/**
 * Core invariants (Foundation Spec 01 §36).
 *
 * These invariants are mandatory. They are expressed here as pure predicates
 * so they can be enforced by application services and tested directly.
 */
export declare const INVARIANTS: {
    /** INV-001: Every tenant-owned entity has exactly one organisation. */
    readonly TENANT_OWNERSHIP: "INV-001";
    /** INV-002: No actor may access entities outside its organisation. */
    readonly TENANT_ISOLATION: "INV-002";
    /** INV-003: No AgentRun may exist without an AgentInstance. */
    readonly AGENT_RUN_REQUIRES_AGENT: "INV-003";
    /** INV-004: No AgentInstance may operate without an active RoleVersion. */
    readonly AGENT_REQUIRES_ACTIVE_ROLE: "INV-004";
    /** INV-005: RoleVersions are immutable after activation. */
    readonly ROLE_VERSION_IMMUTABLE: "INV-005";
    /** INV-006: Constitution versions are immutable after activation. */
    readonly CONSTITUTION_IMMUTABLE: "INV-006";
    /** INV-007: Completed external side effects are immutable historical events. */
    readonly SIDE_EFFECT_IMMUTABLE: "INV-007";
    /** INV-008: Tasks cannot form cyclic dependencies. */
    readonly NO_TASK_CYCLES: "INV-008";
    /** INV-009: An R3 action cannot execute without valid explicit approval. */
    readonly R3_REQUIRES_APPROVAL: "INV-009";
    /** INV-010: A paused organisation cannot initiate new side-effecting actions. */
    readonly PAUSED_ORG_NO_SIDE_EFFECTS: "INV-010";
    /** INV-011: LLM output may not mutate state without schema + authority validation. */
    readonly LLM_OUTPUT_VALIDATED: "INV-011";
    /** INV-012: Every consequential mutation records an ActorRef. */
    readonly ACTOR_REQUIRED: "INV-012";
    /** INV-013: Every external action has an idempotency key. */
    readonly IDEMPOTENCY_REQUIRED: "INV-013";
    /** INV-014: Every AI execution stores the RoleVersion under which it operated. */
    readonly ROLE_VERSION_RECORDED: "INV-014";
    /** INV-015: Runtime/provider replacement cannot alter organisational semantics. */
    readonly PROVIDER_INDEPENDENCE: "INV-015";
};
export type InvariantKey = (typeof INVARIANTS)[keyof typeof INVARIANTS];
//# sourceMappingURL=invariants.d.ts.map