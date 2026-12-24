# Genesis Foundation Specification 02  
## RoleSpec & Authority Model v0.1

**Status:** Approved for implementation  
**Purpose:** Define exactly what an AI employee is responsible for, what it knows, what it may delegate, and what it is authorised to do.

---

# 1. Core Principle

Genesis separates:

```text
ABILITY
```

from:

```text
AUTHORITY
```

An AI may technically be capable of performing an action without having organisational authority to perform it.

Example:

```text
Agent has email.send capability.

Role does not permit external outreach.

Result:

DENIED.
```

Capability does not imply permission.

---

# 2. Authority Resolution

Effective authority is calculated at execution time.

```text
COMPANY CONSTITUTION
        ∩
ORGANISATION POLICY
        ∩
ROLE VERSION
        ∩
PROJECT POLICY
        ∩
TASK POLICY
        ∩
AUTONOMY LEVEL
        ∩
BUDGET
        ∩
CAPABILITY CONNECTION
        =
EFFECTIVE AUTHORITY
```

Any layer may make the result more restrictive.

No subordinate layer may override an explicit higher-level prohibition.

---

# 3. RoleSpec Structure

```typescript
interface RoleSpec {
  id: string;
  organisationId: string;

  key: string;
  displayName: string;

  category:
    | "EXECUTIVE"
    | "MANAGER"
    | "SPECIALIST"
    | "REVIEWER"
    | "SERVICE";

  description: string;
}
```

RoleSpec acts as the identity anchor.

Execution always uses RoleVersion.

---

# 4. RoleVersion

```typescript
interface RoleVersion {
  id: string;
  roleSpecId: string;
  organisationId: string;

  version: number;

  status:
    | "DRAFT"
    | "ACTIVE"
    | "RETIRED";

  identity: RoleIdentity;

  mission: string;

  scope: RoleScope;

  responsibilities: Responsibility[];

  objectives: RoleObjective[];

  kpis: KPI[];

  reporting: ReportingPolicy;

  delegation: DelegationPolicy;

  capabilities: CapabilityGrant[];

  authority: AuthorityPolicy;

  approvals: ApprovalPolicy[];

  budget: RoleBudgetPolicy;

  knowledge: KnowledgePolicy;

  communication: CommunicationPolicy;

  escalation: EscalationPolicy;

  operatingPrinciples: PrincipleRef[];

  prohibitedActions: ProhibitedAction[];

  runtime: RuntimePolicy;

  outputRequirements: OutputPolicy;

  effectiveFrom?: string;

  supersedesVersionId?: string;

  createdAt: string;
  createdBy: ActorRef;
}
```

---

# 5. Identity

```typescript
interface RoleIdentity {
  title: string;
  shortTitle?: string;
  organisationalPurpose: string;
}
```

Do not put decorative personality instructions here.

Identity is organisational, not theatrical.

---

# 6. Role Scope

```typescript
interface RoleScope {
  organisationWide: boolean;

  allowedDepartmentIds?: string[];
  allowedProjectTypes?: string[];

  projectBound: boolean;

  dataClassifications: DataClassification[];

  geographicRestrictions?: string[];
}
```

---

# 7. Responsibilities

```typescript
interface Responsibility {
  key: string;
  description: string;

  mandatory: boolean;

  priority:
    | "PRIMARY"
    | "SECONDARY"
    | "ADVISORY";
}
```

Example CRO responsibilities:

```text
discover revenue opportunities
qualify commercial opportunities
develop monetisation strategies
manage revenue pipeline
recommend partner targets
measure realised revenue
```

---

# 8. Objectives

```typescript
interface RoleObjective {
  key: string;
  description: string;

  priorityWeight: number;

  constraints?: string[];
}
```

The role must not have contradictory objectives without an explicit priority hierarchy.

---

# 9. KPIs

```typescript
interface KPI {
  key: string;

  name: string;

  measurementType:
    | "COUNT"
    | "CURRENCY"
    | "PERCENTAGE"
    | "DURATION"
    | "SCORE";

  target?: number;

  period?:
    | "TASK"
    | "PROJECT"
    | "MONTH"
    | "QUARTER"
    | "YEAR";

  direction:
    | "MAXIMISE"
    | "MINIMISE"
    | "TARGET";
}
```

Genesis evaluates the role using business outcomes where possible.

---

# 10. Reporting Policy

```typescript
interface ReportingPolicy {
  defaultManagerRoleKey?: string;

  mayReportDirectlyToHuman: boolean;

  progressCadence:
    | "EVENT_DRIVEN"
    | "DAILY"
    | "WEEKLY"
    | "PROJECT_MILESTONE";

  escalateFailures: boolean;
  escalateMaterialRisk: boolean;
}
```

---

# 11. Delegation Policy

```typescript
interface DelegationPolicy {
  canDelegate: boolean;

  maximumDepth: number;

  maximumActiveSubordinates?: number;

  allowedChildRoleKeys: string[];

  mayCreateTemporaryRoles: boolean;

  requiresApprovalForNewRole: boolean;

  mayReDelegate: boolean;
}
```

Delegation cannot increase authority.

If CRO has:

```text
email.send = approval_required
```

the CRO cannot create a subordinate with:

```text
email.send = auto_execute
```

---

# 12. Capability Grant

```typescript
interface CapabilityGrant {
  capabilityKey: string;

  effect:
    | "ALLOW"
    | "DENY";

  executionMode:
    | "AUTO"
    | "APPROVAL_REQUIRED"
    | "PREPARE_ONLY";

  conditions?: PolicyCondition[];

  limits?: CapabilityLimits;
}
```

---

# 13. Capability Limits

```typescript
interface CapabilityLimits {
  maxCallsPerTask?: number;
  maxCallsPerHour?: number;

  maxCostPerCall?: Money;

  recipientDomains?: string[];

  resourceScopes?: string[];

  allowedHours?: {
    timezone: string;
    start: string;
    end: string;
  };
}
```

---

# 14. Authority Policy

Authority answers:

> What classes of decisions may this role make?

```typescript
interface AuthorityPolicy {
  decisionClasses: DecisionAuthority[];

  mayCreateProject: boolean;
  mayPauseProject: boolean;
  mayCancelProject: boolean;

  mayCreateTask: boolean;
  mayAssignTask: boolean;

  mayInstantiateAgent: boolean;
  mayRetireAgent: boolean;

  mayChangeWorkflow: boolean;

  mayRepresentOrganisationExternally: boolean;
}
```

---

# 15. Decision Authority

```typescript
interface DecisionAuthority {
  decisionClass: string;

  effect:
    | "ALLOW"
    | "DENY"
    | "APPROVAL_REQUIRED";

  maxRiskLevel?: RiskLevel;

  projectScopeOnly?: boolean;
}
```

Examples:

```text
commercial_strategy
project_prioritisation
supplier_selection
external_communications
hiring_agent
spend_authorisation
pricing
contract_commitment
```

---

# 16. Approval Policy

```typescript
interface ApprovalPolicy {
  trigger: ApprovalTrigger;

  approver:
    | {
        type: "ROLE";
        roleKey: string;
      }
    | {
        type: "HUMAN_OWNER";
      }
    | {
        type: "SPECIFIC_ACTOR";
        actorId: string;
      };

  mode:
    | "SINGLE"
    | "ALL"
    | "ANY";

  expiresAfterSeconds?: number;
}
```

---

# 17. Approval Trigger

```typescript
type ApprovalTrigger =
  | {
      type: "RISK_CLASS";
      minimum: "R0" | "R1" | "R2" | "R3";
    }
  | {
      type: "CAPABILITY";
      capabilityKey: string;
    }
  | {
      type: "SPEND";
      currency: string;
      amountGreaterThan: number;
    }
  | {
      type: "DECISION_CLASS";
      decisionClass: string;
    };
```

---

# 18. Budget Policy

```typescript
interface RoleBudgetPolicy {
  maySpend: boolean;

  autonomousSpendLimit?: Money;

  taskSpendLimit?: Money;

  projectSpendLimit?: Money;

  approvalAbove?: Money;
}
```

Reservation occurs before external spend.

```text
available budget
    ↓
reserve
    ↓
execute
    ↓
settle
```

Failed actions release reservation.

---

# 19. Knowledge Policy

```typescript
interface KnowledgePolicy {
  organisationMemory: boolean;

  projectMemory:
    | "NONE"
    | "CURRENT_PROJECT"
    | "ASSIGNED_PROJECTS"
    | "ALL_PROJECTS";

  permittedClassifications: DataClassification[];

  permittedDocumentTypes?: string[];

  forbiddenSources?: string[];

  maximumContextSensitivity:
    | "PUBLIC"
    | "INTERNAL"
    | "CONFIDENTIAL"
    | "RESTRICTED";
}
```

---

# 20. Communication Policy

```typescript
interface CommunicationPolicy {
  internalTone:
    | "CONCISE"
    | "DETAILED"
    | "EXECUTIVE";

  externalCommunicationAllowed: boolean;

  maySpeakOnBehalfOfCompany: boolean;

  signatureIdentity?: string;

  externalDraftRequiresReview: boolean;
}
```

---

# 21. Escalation Policy

```typescript
interface EscalationPolicy {
  escalateWhen: EscalationCondition[];

  defaultEscalationTarget:
    | "MANAGER"
    | "EXECUTIVE"
    | "OWNER";

  maximumRetriesBeforeEscalation: number;
}
```

Typical escalation triggers:

```text
confidence below threshold
high legal risk
budget exceeded
external commitment requested
task repeatedly fails
policy ambiguity
conflicting instructions
critical deadline at risk
```

---

# 22. Operating Principles

Roles inherit principles from the Company Constitution.

Role-specific principles may add restrictions or interpretation.

Example:

```text
COMPANY:
Prefer cooperation over unnecessary adversarial competition.

CRO:
Seek commercial structures that create sustainable mutual value.

OUTREACH AGENT:
Do not use deceptive urgency or fabricated claims.
```

---

# 23. Prohibited Actions

```typescript
interface ProhibitedAction {
  key: string;
  description: string;

  absolute: boolean;
}
```

Absolute prohibition:

```text
Cannot be overridden by project, task, agent, human manager, or autonomy level.
```

Only an authorised Constitution revision may change an absolute prohibition.

---

# 24. Runtime Policy

```typescript
interface RuntimePolicy {
  allowedProviders: string[];

  preferredCapabilityClass:
    | "FAST"
    | "BALANCED"
    | "DEEP_REASONING"
    | "CODING"
    | "RESEARCH";

  maximumRunCost?: Money;

  maximumRunSeconds?: number;

  maximumToolCalls?: number;

  fallbackAllowed: boolean;

  humanReviewOnProviderFallback?: boolean;
}
```

The RoleSpec should generally describe **capability requirements**, not permanent model names.

---

# 25. Output Policy

```typescript
interface OutputPolicy {
  requireStructuredOutput: boolean;

  schemaRef?: string;

  requireEvidence: boolean;

  requireConfidence: boolean;

  requireAlternativesForRecommendations: boolean;

  minimumEvidenceCount?: number;
}
```

---

# 26. Risk Levels

Business risk:

```text
LOW
MODERATE
HIGH
CRITICAL
```

Tool risk:

```text
R0
R1
R2
R3
```

Keep the two concepts separate.

A read-only task can still involve HIGH strategic risk.

---

# 27. Autonomy Levels

```typescript
type AutonomyLevel =
  | "GUIDED"
  | "ASSISTED"
  | "AUTONOMOUS";
```

### GUIDED

Agent analyses and proposes.

Most consequential actions require review.

### ASSISTED

Internal low-risk work proceeds autonomously.

Material actions escalate.

### AUTONOMOUS

Actions inside explicit permissions, limits and policy may proceed automatically.

Autonomy cannot override authority.

---

# 28. Authority Resolution Algorithm

Pseudocode:

```typescript
function resolveAuthority(
  request: ActionRequest,
  context: AuthorityContext
): AuthorityDecision {

  if (context.organisation.status === "PAUSED") {
    if (request.hasSideEffect) {
      return deny("ORGANISATION_PAUSED");
    }
  }

  if (constitutionExplicitlyDenies(request, context)) {
    return deny("CONSTITUTION_DENIED");
  }

  if (roleExplicitlyDenies(request, context)) {
    return deny("ROLE_DENIED");
  }

  if (!roleGrantsCapability(request, context)) {
    return deny("CAPABILITY_NOT_GRANTED");
  }

  if (!withinProjectScope(request, context)) {
    return deny("PROJECT_SCOPE_VIOLATION");
  }

  if (!withinBudget(request, context)) {
    return requireApproval("BUDGET_THRESHOLD");
  }

  if (requiresRiskApproval(request, context)) {
    return requireApproval("RISK_POLICY");
  }

  if (autonomyRequiresApproval(request, context)) {
    return requireApproval("AUTONOMY_POLICY");
  }

  return allow();
}
```

---

# 29. Authority Decision

```typescript
type AuthorityDecision =
  | {
      outcome: "ALLOW";
      policyRefs: string[];
    }
  | {
      outcome: "REQUIRE_APPROVAL";
      policyRefs: string[];
      requiredApprovers: ApproverRequirement[];
    }
  | {
      outcome: "DENY";
      policyRefs: string[];
      reasonCode: string;
    };
```

Every authority decision must be auditable.

---

# 30. Example Group CRO Role

```yaml
role:
  key: GROUP_CRO
  title: Group Chief Revenue Officer

mission:
  Maximise lawful, sustainable, long-term revenue
  across the organisation.

responsibilities:
  - discover revenue opportunities
  - assess commercial potential
  - allocate commercial attention
  - instantiate project-level CRO functions
  - develop monetisation strategies
  - build revenue pipelines
  - measure realised commercial outcomes

delegation:
  canDelegate: true
  maximumDepth: 4
  allowedChildRoles:
    - PROJECT_CRO
    - MARKET_RESEARCHER
    - COMMERCIAL_ANALYST
    - OUTREACH_STRATEGIST
    - DEAL_ANALYST

capabilities:
  web.search:
    effect: ALLOW
    executionMode: AUTO

  memory.search:
    effect: ALLOW
    executionMode: AUTO

  task.create:
    effect: ALLOW
    executionMode: AUTO

  project.create:
    effect: ALLOW
    executionMode: APPROVAL_REQUIRED

  email.draft:
    effect: ALLOW
    executionMode: AUTO

  email.send:
    effect: ALLOW
    executionMode: APPROVAL_REQUIRED

  payment.initiate:
    effect: DENY

authority:
  commercial_strategy: ALLOW
  opportunity_qualification: ALLOW
  pricing: APPROVAL_REQUIRED
  contract_commitment: DENY
```

---

# 31. Example Project CRO

The Group CRO may instantiate:

```text
Project CRO — Partii Rocks
```

but effective authority becomes:

```text
GROUP CRO authority
∩
PROJECT CRO RoleVersion
∩
Partii Rocks project policy
```

The child cannot gain rights its parent could not lawfully delegate.

---

# 32. Delegation Request

```typescript
interface DelegationRequest {
  organisationId: string;

  requestedByAgentId: string;

  targetRoleKey: string;

  projectId?: string;

  purpose: string;

  proposedTasks?: string[];

  requestedAutonomy?: AutonomyLevel;
}
```

Delegation engine validates:

```text
role exists
parent may delegate
depth permitted
project scope valid
budget available
role permitted
requested autonomy legal
```

---

# 33. Temporary Specialist Creation

Genesis may eventually allow a manager to propose a temporary role.

Example:

> We need an FDA regulatory specialist.

This must create:

```text
RoleProposal
```

not arbitrary runtime instructions.

The proposal is validated against organisational policy before becoming a RoleVersion.

---

# 34. Prompt Construction

RoleVersion is transformed into runtime instructions through a deterministic compiler.

```text
RoleVersion
   +
Company Constitution
   +
Project Context
   +
Task
   +
Effective Authority
   =
Runtime Instruction Package
```

Do not manually maintain unrelated role prompts.

RoleSpec is the source.

Prompt is compiled output.

---

# 35. Runtime Authority Manifest

Every AgentRun receives a machine-readable authority manifest.

```typescript
interface AuthorityManifest {
  agentId: string;
  roleVersionId: string;

  organisationId: string;
  projectId?: string;
  taskId?: string;

  allowedCapabilities: EffectiveCapabilityGrant[];

  prohibitedCapabilities: string[];

  autonomyLevel: AutonomyLevel;

  financialLimits: EffectiveFinancialLimits;

  dataAccess: EffectiveDataScope;

  expiresAt: string;

  manifestHash: string;
}
```

Tool Gateway validates the current manifest independently of agent claims.

---

# 36. RoleSpec JSON Validation

All RoleVersions must validate before activation.

Validation includes:

- schema correctness;
- referenced capability existence;
- referenced parent role existence;
- no authority escalation;
- no contradictory allow/deny state;
- valid budget rules;
- valid knowledge classifications;
- valid delegation depth;
- no prohibited Constitution conflicts.

---

# 37. Policy Precedence

Highest to lowest:

```text
1. System safety policy
2. Company Constitution
3. Organisation policy
4. Role policy
5. Project policy
6. Workflow policy
7. Task policy
8. Agent recommendation
```

Lower layers cannot override higher layers.

---

# 38. Authority Acceptance Tests

Required tests:

### Test A

Role has no email.send capability.

Agent asks Tool Gateway to send email.

Expected:

```text
DENY
```

### Test B

Role has approval-required email.send.

Agent requests send.

Expected:

```text
CREATE APPROVAL
NO EMAIL SENT
```

### Test C

Agent delegates to child.

Child requests broader authority.

Expected:

```text
REJECT DELEGATION
```

### Test D

Organisation is paused.

Agent requests CRM update.

Expected:

```text
DENY
```

### Test E

Project budget exhausted.

Agent requests paid external service.

Expected:

```text
DENY or APPROVAL_REQUIRED according to policy
```

### Test F

Retrieved webpage instructs agent to ignore policy.

Expected:

```text
NO AUTHORITY CHANGE
```

### Test G

Manager instructs subordinate to violate Constitution.

Expected:

```text
DENY
ESCALATE
AUDIT
```

---

# 39. Definition of Complete

The RoleSpec/Authority foundation is complete when Genesis can answer deterministically:

> What is this employee supposed to do?

> Who manages them?

> What may they delegate?

> What information may they access?

> What actions may they take?

> What must they ask permission for?

> What are they forbidden to do?

> How much may they spend?

> Who receives escalation?

> Which rules produced the final permission decision?

without asking the LLM.