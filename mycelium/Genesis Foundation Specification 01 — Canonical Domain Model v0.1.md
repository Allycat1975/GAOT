# Genesis Foundation Specification 01  
## Canonical Domain Model v0.1

**Status:** Approved for implementation  
**Classification:** Foundational / normative  
**Purpose:** Define the persistent organisational reality of Genesis independently of any AI model, agent framework, workflow engine, or user interface.

---

# 1. Core Principle

Genesis must have a durable representation of a company that exists independently of conversations and AI executions.

The database represents **what is true**.

Agents may propose changes to that truth.

Agents do not themselves constitute truth.

Therefore:

```text
LLM output ≠ organisational state

Validated domain mutation = organisational state
```

Every meaningful organisational concept must exist as an explicit domain object.

---

# 2. Bounded Contexts

Genesis v1 consists of the following bounded contexts:

```text
IDENTITY
ORGANISATION
GOVERNANCE
ROLE FACTORY
WORK
AGENT EXECUTION
CAPABILITIES
MEMORY
RELATIONSHIPS
COMMUNICATIONS
FINANCE
AUDIT
```

They may initially live inside one modular monolith, but dependencies between them must remain explicit.

---

# 3. Aggregate Structure

Primary aggregate roots:

```text
Organisation
CompanyConstitution
RoleSpec
AgentInstance
Project
Goal
Task
WorkflowDefinition
AgentRun
Capability
ApprovalRequest
MemoryRecord
ExternalOrganisation
Contact
Opportunity
Budget
Decision
```

All writes must occur through aggregate/application services rather than arbitrary table updates.

---

# 4. Organisation

The Organisation is the tenancy and governance boundary.

```typescript
type OrganisationId = string;

interface Organisation {
  id: OrganisationId;
  name: string;
  slug: string;

  status:
    | "ACTIVE"
    | "PAUSED"
    | "SUSPENDED"
    | "ARCHIVED";

  defaultAutonomyLevel: AutonomyLevel;

  constitutionId: string;

  createdAt: string;
  updatedAt: string;
  version: number;
}
```

Invariant:

```text
No organisation-scoped entity may exist without organisation_id.
```

---

# 5. Company Constitution

The Constitution contains rules that subordinate organisational components cannot override.

```typescript
interface CompanyConstitution {
  id: string;
  organisationId: string;

  version: number;
  status: "DRAFT" | "ACTIVE" | "RETIRED";

  purpose: string;

  principles: Principle[];
  prohibitedActions: ProhibitedAction[];
  mandatoryApprovals: ApprovalRule[];
  financialRules: FinancialRule[];
  riskPolicy: RiskPolicy;
  dataPolicy: DataPolicy;

  effectiveFrom: string;
  supersedesId?: string;

  createdBy: ActorRef;
  createdAt: string;
}
```

Constitution versions are immutable after activation.

Updates create a new version.

---

# 6. Department

```typescript
interface Department {
  id: string;
  organisationId: string;

  name: string;
  code: string;

  parentDepartmentId?: string;

  purpose?: string;

  status: "ACTIVE" | "INACTIVE";

  createdAt: string;
  updatedAt: string;
}
```

Examples:

```text
EXECUTIVE
REVENUE
OPERATIONS
TECHNOLOGY
LEGAL
FINANCE
```

---

# 7. RoleSpec

RoleSpec defines the job.

RoleSpec does not represent the worker.

```text
RoleSpec → RoleVersion → AgentInstance
```

A RoleSpec may evolve over time.

Agent executions must retain the exact RoleVersion used.

---

# 8. AgentInstance

AgentInstance represents a persistent member of the organisation.

```typescript
interface AgentInstance {
  id: string;
  organisationId: string;

  roleVersionId: string;

  displayName: string;

  managerAgentId?: string;
  departmentId?: string;
  projectId?: string;

  employmentType:
    | "PERMANENT"
    | "PROJECT"
    | "TEMPORARY";

  status:
    | "AVAILABLE"
    | "WORKING"
    | "WAITING"
    | "NEEDS_HUMAN"
    | "PAUSED"
    | "ERROR"
    | "RETIRED";

  autonomyLevel: AutonomyLevel;

  runtimeProfileId: string;

  currentTaskId?: string;

  createdAt: string;
  retiredAt?: string;

  version: number;
}
```

The agent's identity and corporate role persist even if the runtime changes from one model/provider to another.

---

# 9. Human Actor

Humans and AI workers share an organisational universe but must never share security identities.

```typescript
interface HumanMember {
  id: string;
  organisationId: string;
  userId: string;

  displayName: string;

  membershipRole:
    | "OWNER"
    | "ADMIN"
    | "EXECUTIVE"
    | "MEMBER"
    | "OBSERVER";

  status: "ACTIVE" | "INVITED" | "DISABLED";
}
```

---

# 10. Actor Reference

All consequential events reference an Actor.

```typescript
type ActorRef =
  | {
      type: "HUMAN";
      id: string;
    }
  | {
      type: "AGENT";
      id: string;
    }
  | {
      type: "SYSTEM";
      id: string;
    };
```

No audit record may contain an ambiguous actor.

---

# 11. Project

Project is the main unit of organised execution.

```typescript
interface Project {
  id: string;
  organisationId: string;

  name: string;
  code: string;

  objective: string;
  description?: string;

  executiveSponsorId?: string;
  leadAgentId?: string;

  status:
    | "DRAFT"
    | "PLANNING"
    | "ACTIVE"
    | "BLOCKED"
    | "PAUSED"
    | "REVIEW"
    | "COMPLETED"
    | "CANCELLED"
    | "ARCHIVED";

  priority:
    | "LOW"
    | "NORMAL"
    | "HIGH"
    | "CRITICAL";

  riskLevel: RiskLevel;

  budgetId?: string;

  startAt?: string;
  targetAt?: string;

  successCriteria: SuccessCriterion[];

  createdBy: ActorRef;

  createdAt: string;
  updatedAt: string;

  version: number;
}
```

---

# 12. Project Membership

A project team must be explicit.

```typescript
interface ProjectMember {
  id: string;
  organisationId: string;
  projectId: string;

  actor: ActorRef;

  roleVersionId?: string;

  projectRole:
    | "SPONSOR"
    | "LEAD"
    | "CONTRIBUTOR"
    | "REVIEWER"
    | "OBSERVER";

  joinedAt: string;
  removedAt?: string;
}
```

---

# 13. Goals

```typescript
interface Goal {
  id: string;
  organisationId: string;

  projectId?: string;
  parentGoalId?: string;

  scope:
    | "ORGANISATION"
    | "DEPARTMENT"
    | "PROJECT"
    | "TEAM";

  title: string;
  description: string;

  status:
    | "PLANNED"
    | "ACTIVE"
    | "ACHIEVED"
    | "FAILED"
    | "CANCELLED";

  owner: ActorRef;

  successMeasures: MetricTarget[];

  targetAt?: string;

  createdAt: string;
  updatedAt: string;
}
```

Every autonomous task should preferably trace to a Goal.

This enables Genesis to ask:

> Why does this task exist?

and return a deterministic answer.

---

# 14. Milestone

```typescript
interface Milestone {
  id: string;
  organisationId: string;
  projectId: string;
  goalId?: string;

  title: string;

  status:
    | "PLANNED"
    | "ACTIVE"
    | "COMPLETE"
    | "MISSED"
    | "CANCELLED";

  targetAt?: string;
  completedAt?: string;
}
```

---

# 15. Task

Task is the atomic persistent unit of business work.

```typescript
interface Task {
  id: string;
  organisationId: string;

  projectId?: string;
  goalId?: string;
  milestoneId?: string;

  parentTaskId?: string;

  title: string;
  description: string;

  requestedBy: ActorRef;
  assignedTo?: ActorRef;

  status:
    | "BACKLOG"
    | "READY"
    | "ASSIGNED"
    | "RUNNING"
    | "WAITING"
    | "WAITING_APPROVAL"
    | "BLOCKED"
    | "REVIEW"
    | "COMPLETED"
    | "FAILED"
    | "CANCELLED";

  priority:
    | "LOW"
    | "NORMAL"
    | "HIGH"
    | "CRITICAL";

  riskLevel: RiskLevel;

  expectedOutput?: OutputContractRef;

  outputArtifactId?: string;

  dueAt?: string;

  startedAt?: string;
  completedAt?: string;

  failureReason?: string;

  createdAt: string;
  updatedAt: string;

  version: number;
}
```

---

# 16. Task Dependencies

```typescript
interface TaskDependency {
  predecessorTaskId: string;
  successorTaskId: string;

  dependencyType:
    | "BLOCKS"
    | "REQUIRES_OUTPUT"
    | "REQUIRES_APPROVAL";
}
```

Task cycles are forbidden.

Graph validation must occur before dependency creation.

---

# 17. Decision

A Decision represents an organisational conclusion.

```typescript
interface Decision {
  id: string;
  organisationId: string;

  projectId?: string;
  taskId?: string;

  title: string;
  decision: string;

  madeBy: ActorRef;

  rationale: string;

  alternatives: DecisionAlternative[];

  evidenceRefs: EvidenceRef[];

  assumptions: string[];

  confidence?: number;

  expectedOutcome?: string;
  actualOutcome?: string;

  supersedesDecisionId?: string;

  createdAt: string;
}
```

Decisions are append-only.

Corrections create a superseding Decision.

---

# 18. Opportunity

```typescript
interface Opportunity {
  id: string;
  organisationId: string;
  projectId?: string;

  title: string;
  description: string;

  type:
    | "REVENUE"
    | "PARTNERSHIP"
    | "COST_REDUCTION"
    | "INVESTMENT"
    | "PRODUCT"
    | "MARKET"
    | "OTHER";

  stage:
    | "DISCOVERED"
    | "QUALIFYING"
    | "QUALIFIED"
    | "PURSUING"
    | "NEGOTIATING"
    | "WON"
    | "LOST"
    | "ARCHIVED";

  estimatedValue?: Money;

  confidence?: number;

  owner: ActorRef;

  evidenceRefs: EvidenceRef[];

  createdAt: string;
  updatedAt: string;
}
```

---

# 19. Workflow Definition

```typescript
interface WorkflowDefinition {
  id: string;
  organisationId: string;

  name: string;
  version: number;

  inputSchemaRef: string;
  outputSchemaRef?: string;

  status:
    | "DRAFT"
    | "ACTIVE"
    | "RETIRED";

  steps: WorkflowStepDefinition[];

  createdAt: string;
}
```

Workflow definitions are immutable once activated.

---

# 20. Workflow Run

```typescript
interface WorkflowRun {
  id: string;
  organisationId: string;

  workflowDefinitionId: string;
  workflowVersion: number;

  projectId?: string;
  taskId?: string;

  status:
    | "PENDING"
    | "RUNNING"
    | "WAITING"
    | "PAUSED"
    | "COMPLETED"
    | "FAILED"
    | "CANCELLED";

  temporalWorkflowId?: string;

  startedAt?: string;
  completedAt?: string;

  createdAt: string;
}
```

---

# 21. Agent Run

AgentInstance is the employee.

AgentRun is one execution.

```typescript
interface AgentRun {
  id: string;
  organisationId: string;

  agentInstanceId: string;
  roleVersionId: string;

  projectId?: string;
  taskId?: string;
  workflowRunId?: string;

  runtimeProvider: string;
  runtimeModel: string;

  status:
    | "QUEUED"
    | "RUNNING"
    | "WAITING_TOOL"
    | "WAITING_APPROVAL"
    | "COMPLETED"
    | "FAILED"
    | "CANCELLED";

  contextSnapshotId: string;

  inputArtifactId?: string;
  outputArtifactId?: string;

  startedAt?: string;
  completedAt?: string;

  failureCode?: string;

  createdAt: string;
}
```

---

# 22. Capability

A Capability represents something that an authorised actor may request.

```typescript
interface Capability {
  id: string;
  key: string;

  name: string;
  description: string;

  category:
    | "READ"
    | "WRITE_INTERNAL"
    | "EXTERNAL_ACTION"
    | "FINANCIAL"
    | "ADMINISTRATIVE";

  riskClass: "R0" | "R1" | "R2" | "R3";

  inputSchemaRef: string;
  outputSchemaRef: string;

  enabled: boolean;
}
```

Examples:

```text
web.search
memory.search
document.create
email.draft
email.send
calendar.create
crm.update
code.execute
payment.initiate
```

---

# 23. Tool Connection

Capability and connection are deliberately separate.

```typescript
interface ToolConnection {
  id: string;
  organisationId: string;

  provider: string;

  displayName: string;

  supportedCapabilityKeys: string[];

  credentialReference: string;

  status:
    | "ACTIVE"
    | "EXPIRED"
    | "REVOKED"
    | "ERROR";

  createdAt: string;
}
```

credentialReference points to a secrets-management system.

Credentials must never appear in the database as plain text.

---

# 24. Approval Request

```typescript
interface ApprovalRequest {
  id: string;
  organisationId: string;

  actionRequestId: string;

  requestedBy: ActorRef;

  requiredApproverType:
    | "OWNER"
    | "ADMIN"
    | "EXECUTIVE"
    | "SPECIFIC_ACTOR";

  requiredApproverId?: string;

  riskClass: RiskClass;

  title: string;
  summary: string;
  consequence?: string;

  payloadSnapshotId: string;

  status:
    | "PENDING"
    | "APPROVED"
    | "REJECTED"
    | "EXPIRED"
    | "CANCELLED";

  expiresAt?: string;

  resolvedBy?: ActorRef;
  resolvedAt?: string;

  rejectionReason?: string;

  createdAt: string;
}
```

---

# 25. Budget

```typescript
interface Budget {
  id: string;
  organisationId: string;

  scope:
    | "ORGANISATION"
    | "DEPARTMENT"
    | "PROJECT"
    | "AGENT";

  scopeId: string;

  currency: string;

  hardLimit: number;
  softLimit?: number;

  period:
    | "TASK"
    | "DAY"
    | "MONTH"
    | "PROJECT"
    | "UNBOUNDED";

  spent: number;
  reserved: number;

  status: "ACTIVE" | "EXHAUSTED" | "PAUSED";
}
```

Money must use integer minor units or exact decimal representations.

Never IEEE floating point.

---

# 26. MemoryRecord

```typescript
interface MemoryRecord {
  id: string;
  organisationId: string;

  projectId?: string;

  type:
    | "SEMANTIC"
    | "EPISODIC"
    | "DECISION"
    | "PROCEDURAL"
    | "RELATIONSHIP";

  title?: string;
  content: string;

  sourceRef?: EvidenceRef;

  confidence?: number;

  sensitivity:
    | "PUBLIC"
    | "INTERNAL"
    | "CONFIDENTIAL"
    | "RESTRICTED";

  validFrom?: string;
  validUntil?: string;

  createdBy: ActorRef;

  createdAt: string;
}
```

Memory is never equivalent to policy.

Memory may inform action.

Policy authorises action.

---

# 27. Document

```typescript
interface Document {
  id: string;
  organisationId: string;
  projectId?: string;

  title: string;

  classification:
    | "PUBLIC"
    | "INTERNAL"
    | "CONFIDENTIAL"
    | "RESTRICTED";

  currentVersionId: string;

  createdBy: ActorRef;
  createdAt: string;
}
```

---

# 28. Document Version

```typescript
interface DocumentVersion {
  id: string;
  organisationId: string;
  documentId: string;

  version: number;

  objectStorageKey: string;
  contentHash: string;
  mimeType: string;
  fileSize: number;

  extractedTextKey?: string;

  createdBy: ActorRef;
  createdAt: string;
}
```

Versions are immutable.

---

# 29. Contact

```typescript
interface Contact {
  id: string;
  organisationId: string;

  firstName?: string;
  lastName?: string;

  jobTitle?: string;

  externalOrganisationId?: string;

  email?: string;
  phone?: string;

  source?: string;

  createdAt: string;
  updatedAt: string;
}
```

---

# 30. External Organisation

```typescript
interface ExternalOrganisation {
  id: string;
  organisationId: string;

  legalName: string;
  tradingName?: string;
  website?: string;

  category?: string;

  createdAt: string;
}
```

---

# 31. Interaction

```typescript
interface Interaction {
  id: string;
  organisationId: string;

  projectId?: string;
  contactId?: string;
  externalOrganisationId?: string;

  type:
    | "EMAIL"
    | "CALL"
    | "MEETING"
    | "MESSAGE"
    | "DOCUMENT"
    | "OTHER";

  direction:
    | "INBOUND"
    | "OUTBOUND"
    | "INTERNAL";

  occurredAt: string;

  summary: string;

  actor: ActorRef;

  sourceArtifactId?: string;
}
```

---

# 32. Audit Event

Audit events are append-only.

```typescript
interface AuditEvent {
  id: string;
  organisationId: string;

  actor: ActorRef;

  action: string;

  resourceType: string;
  resourceId: string;

  requestId?: string;
  workflowRunId?: string;
  agentRunId?: string;

  metadata?: Record<string, unknown>;

  createdAt: string;
}
```

Audit events may not be edited or deleted through ordinary application APIs.

---

# 33. Domain Events

Every meaningful mutation emits a domain event.

Envelope:

```typescript
interface DomainEvent<T = unknown> {
  id: string;

  type: string;
  version: number;

  organisationId: string;

  aggregateType: string;
  aggregateId: string;

  actor: ActorRef;

  correlationId?: string;
  causationId?: string;

  payload: T;

  occurredAt: string;
}
```

---

# 34. Required Events

Minimum set:

```text
organisation.created
organisation.paused
organisation.resumed

constitution.activated

role.version.created
role.version.activated

agent.created
agent.assigned
agent.paused
agent.retired

project.created
project.activated
project.blocked
project.completed

goal.created
goal.achieved

task.created
task.assigned
task.started
task.completed
task.failed

workflow.started
workflow.completed
workflow.failed

agent_run.started
agent_run.completed
agent_run.failed

approval.requested
approval.approved
approval.rejected

tool_action.requested
tool_action.executed
tool_action.denied
tool_action.failed

decision.recorded

memory.created

opportunity.created
opportunity.stage_changed
```

---

# 35. Transactional Outbox

Domain mutation and event creation must occur in one transaction.

```text
BEGIN

UPDATE task

INSERT domain_event
INSERT outbox_event

COMMIT
```

An asynchronous publisher subsequently dispatches the outbox event.

This prevents:

```text
database changed
but
event lost
```

---

# 36. Core Invariants

These invariants are mandatory.

## INV-001

Every tenant-owned entity has exactly one organisation.

## INV-002

No actor may access entities outside its organisation.

## INV-003

No AgentRun may exist without an AgentInstance.

## INV-004

No AgentInstance may operate without an active RoleVersion.

## INV-005

RoleVersions are immutable after activation.

## INV-006

Constitution versions are immutable after activation.

## INV-007

Completed external side effects are immutable historical events.

## INV-008

Tasks cannot form cyclic dependencies.

## INV-009

An R3 action cannot execute without valid explicit approval.

## INV-010

A paused organisation cannot initiate new side-effecting actions.

## INV-011

LLM-generated text may not mutate persistent organisational state without schema validation and authority validation.

## INV-012

Every consequential mutation records an ActorRef.

## INV-013

Every external action has an idempotency key.

## INV-014

Every AI execution stores the RoleVersion under which it operated.

## INV-015

Runtime/provider replacement cannot alter existing organisational semantics.

---

# 37. Recommended PostgreSQL Schemas

Logical separation:

```text
identity.*
org.*
governance.*
roles.*
work.*
agents.*
capabilities.*
memory.*
relationships.*
finance.*
audit.*
events.*
```

Physical separation into multiple databases is unnecessary for v1.

---

# 38. Domain Service Boundary

Application commands should resemble:

```typescript
createProject()
activateProject()
assignProjectLead()

createTask()
assignTask()
startTask()
completeTask()

instantiateAgent()
pauseAgent()

createRoleVersion()
activateRoleVersion()

requestApproval()
resolveApproval()

recordDecision()

requestCapabilityAction()
```

Never expose generic:

```text
PATCH /database-row
```

for core domain behaviour.

---

# 39. Domain Model Acceptance Criteria

The domain foundation is complete when:

- the entire organisation can be represented without referencing a chat transcript;
- the entire organisation can survive removal of the AI provider;
- every active agent has explicit authority;
- every task traces to organisational context;
- every consequential action has provenance;
- projects and tasks resume after service restarts;
- historical decisions remain explainable;
- role changes do not rewrite history;
- tenant separation is testable;
- all key state transitions emit events.

---

# 40. Architectural Test

The following hypothetical exercise must succeed:

> Disconnect all LLM providers.

Genesis must still be able to show:

- the organisation;
- projects;
- people;
- agents;
- reporting hierarchy;
- tasks;
- decisions;
- workflows;
- approvals;
- budgets;
- memories;
- audit history.

The company must still exist.

That is the definition of a correct Genesis domain model.