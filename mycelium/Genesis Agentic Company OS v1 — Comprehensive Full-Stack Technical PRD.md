# GENESIS AGENTIC COMPANY OS v1

## Comprehensive Full-Stack Product Requirements Document

**Document status:** Technical build specification  
**Version:** 1.0  
**Product:** Genesis Agentic Company OS  
**Product class:** Multi-tenant agentic enterprise operating system  
**Primary interface:** Visual, conversational, non-technical  
**Primary runtime model:** Persistent digital organisation  
**Target:** Production-grade MVP → scalable platform

---

# 1. EXECUTIVE SUMMARY

Genesis Agentic Company OS is a visual operating system through which a person can create, operate, supervise, and scale an organisation composed of AI executives, project teams, specialist agents, workflows, tools, knowledge, and human decision gates.

Genesis is not fundamentally a chatbot.

It is not fundamentally a workflow builder.

It is not fundamentally a multi-agent framework.

It is a **persistent organisational operating system**.

The system maintains durable representations of:

- companies;
- people;
- AI employees;
- roles;
- reporting structures;
- projects;
- goals;
- workflows;
- tasks;
- budgets;
- capabilities;
- policies;
- approvals;
- decisions;
- relationships;
- documents;
- institutional knowledge;
- performance;
- external actions.

The central product experience is deliberately non-technical.

A user should perceive:

> “I have a company. I can see who works here, what they are doing, why they are doing it, what decisions need me, and what progress we are making.”

The underlying system may contain sophisticated autonomous orchestration, multiple model providers, workflow engines, semantic retrieval, event processing, sandboxes and policy controls.

The user should not need to understand any of them.

---

# 2. PRODUCT VISION

Genesis enables a person to say:

> “Build a commercialisation strategy for this invention.”

and have the system autonomously:

1. understand the objective;
2. create a project;
3. inspect institutional knowledge;
4. assign an executive owner;
5. determine what expertise is required;
6. instantiate a project team;
7. construct a work plan;
8. execute permissible research;
9. create tasks;
10. maintain state across days or months;
11. identify opportunities;
12. request human approval where necessary;
13. execute authorised external actions;
14. measure results;
15. learn from the outcome;
16. update organisational memory.

The experience should resemble delegating work inside a well-managed company.

---

# 3. CORE PRODUCT THESIS

Existing agent systems usually begin with:

> Agent → Prompt → Tool → Result

Genesis begins with:

> Organisation → Objective → Authority → Responsibility → Work → Decision → Action → Outcome → Memory

Agents are implementation components inside the organisation.

They are not the organisation itself.

---

# 4. ARCHITECTURAL PRINCIPLE

## 4.1 Genesis owns organisational truth

The following must remain independent of any individual LLM vendor or agent framework:

- company;
- organisation chart;
- roles;
- authority;
- goals;
- projects;
- tasks;
- workflow state;
- budgets;
- policies;
- approvals;
- memory;
- relationships;
- decisions;
- audit records.

The agent runtime may be replaced without destroying the company.

Conceptually:

```text
GENESIS COMPANY STATE
        │
        ├── Role Factory
        ├── Projects
        ├── Goals
        ├── Policies
        ├── Memory
        ├── Workflows
        └── Authority
                 │
                 ▼
         ORCHESTRATION LAYER
                 │
          ┌──────┼───────┐
          ▼      ▼       ▼
       OpenAI  Other   Specialist
       Agents  Models   Runtimes
```

---

# 5. PRODUCT GOALS

## G1 — Accessibility

A non-technical person must be capable of operating Genesis without understanding AI terminology.

## G2 — Organisational persistence

The company must continue to exist independently of individual conversations or agent executions.

## G3 — Visual comprehension

The user must be able to visually understand:

- who exists;
- who reports to whom;
- who is working;
- what project they are working on;
- progress;
- decisions;
- blockers;
- workflow state.

## G4 — Delegation

High-level agents must be able to delegate authorised work to subordinate roles.

## G5 — Project spawning

Genesis must be capable of generating an appropriately structured project organisation from a high-level objective.

## G6 — Controlled autonomy

Agents must execute low-risk activities autonomously while escalating consequential decisions.

## G7 — Institutional memory

Genesis must maintain durable organisational knowledge across agent sessions.

## G8 — Explainability

Major decisions must expose:

- what happened;
- who decided;
- why;
- evidence;
- confidence;
- alternatives;
- resulting action.

## G9 — Auditability

All meaningful machine and human actions must be traceable.

## G10 — Runtime independence

Genesis must permit multiple LLM/model/agent providers.

---

# 6. NON-GOALS FOR v1

Genesis v1 will not attempt to:

- replace conventional accounting software;
- become a full enterprise CRM;
- autonomously sign legally binding agreements;
- autonomously execute unrestricted financial transactions;
- provide unrestricted shell access to AI workers;
- give agents arbitrary access to user credentials;
- create fully self-modifying production infrastructure;
- implement general AGI;
- replace specialist regulated professionals.

Such capabilities may be integrated later through controlled interfaces.

---

# 7. PRIMARY USERS

## 7.1 Non-technical founder

Wants to operate an AI workforce without understanding AI infrastructure.

Primary needs:

- simplicity;
- visibility;
- guidance;
- business execution.

## 7.2 Small-business owner

Wants digital employees handling research, sales, operations, documentation and administration.

## 7.3 Portfolio entrepreneur

Runs multiple companies/projects and needs executive-level delegation.

## 7.4 Advanced operator

Wants access to configuration, workflow logic, models and detailed execution histories.

## 7.5 Organisation administrator

Controls:

- users;
- access;
- billing;
- connections;
- policies;
- role permissions;
- data retention.

---

# 8. UX PRINCIPLE

## “Show the company, hide the machinery.”

The default UI must never require understanding:

- APIs;
- context windows;
- embeddings;
- vector databases;
- prompts;
- tokens;
- model temperature;
- orchestration graphs;
- MCP;
- JSON;
- queues;
- workflow workers.

Use human organisational language instead.

| Technical concept | Genesis UI |
|---|---|
| Agent | Team Member |
| System prompt | Role Instructions |
| Tool call | Action |
| Handoff | Delegation |
| Vector database | Company Memory |
| Workflow instance | Work Process |
| Context | Relevant Knowledge |
| Trace | Work History |
| Agent error | Team Member Needs Help |
| Human-in-loop | Needs Your Approval |
| LLM | Intelligence Engine |
| Tool permissions | Capabilities |
| Runtime | Worker Engine |

An optional **Advanced View** may expose technical terminology.

---

# 9. INFORMATION ARCHITECTURE

Primary application navigation:

```text
HOME
COMPANY
PROJECTS
DECISIONS
ASK GENESIS
```

Secondary navigation:

```text
WORK
MEMORY
RELATIONSHIPS
REPORTS
NOTIFICATIONS
SETTINGS
```

Advanced navigation:

```text
ROLE FACTORY
WORKFLOWS
CAPABILITIES
POLICIES
AGENT RUNS
AUDIT
DEVELOPER
```

---

# 10. HOME — COMPANY COCKPIT

Home is an executive summary.

It answers:

### What is happening?

### What needs me?

### What should happen next?

Required widgets:

- active projects;
- active team members;
- current opportunities;
- outstanding approvals;
- blockers;
- recent achievements;
- company health;
- recommended next action;
- recent activity.

Example:

```text
Good morning.

Your company is working.

4 Projects Active
17 Tasks in Motion
2 Decisions Need You
3 Opportunities Found
0 Critical Problems
```

Below this:

```text
NEEDS YOU

Partii Rocks — US Licensing

The CRO wants permission to contact five licensing partners.

[Review]
```

---

# 11. ASK GENESIS

Ask Genesis is the universal natural-language control surface.

Users may type or eventually speak:

> What's happening?

> Start a project around this idea.

> Find the strongest way to monetise this IP.

> Why did we stop pursuing Company X?

> Ask the CRO to prepare another strategy.

> Pause all external outreach.

> Who is waiting for me?

> Show me everything we've learned about Company Y.

> Have the CTO build this feature.

The routing layer determines:

- whether the request is informational;
- whether it represents a command;
- which organisational entity owns it;
- whether planning is necessary;
- whether an existing project should receive it;
- whether a new project should be created;
- whether approval is necessary.

---

# 12. COMPANY VIEW

The Company screen provides a Relevance-AI-inspired visual workforce experience.

The org chart must display cards connected through reporting relationships.

Example:

```text
                   ALASTAIR
                Human Principal
                      │
                      ▼
                 GENESIS CEO
                      │
        ┌─────────────┼──────────────┐
        ▼             ▼              ▼
       CRO            COO            CTO
        │
        ▼
       PROJECT CRO
        │
   ┌────┼─────┬───────┐
   ▼    ▼     ▼       ▼
Research Sales Legal Finance
```

Every card contains:

- avatar;
- friendly name;
- formal role;
- purpose;
- status;
- current assignment;
- current project;
- workload;
- most recent result;
- indicator if attention is required.

Actions:

- Talk;
- View Work;
- View Team;
- View Role;
- Assign Work;
- Pause.

---

# 13. VISUAL WORKFORCE REQUIREMENTS

Genesis should use an interactive node-based visualisation.

Required capabilities:

- pan;
- zoom;
- collapse department;
- expand department;
- click team member;
- drag optional custom layouts;
- keyboard accessibility;
- focus states;
- screen-reader fallback;
- status animation;
- project overlays;
- workload overlays;
- reporting-line edges;
- delegation flow edges.

The current React Flow library provides a suitable foundation for interactive node-based React interfaces and includes built-in interaction such as node selection, dragging, panning and keyboard behaviour.

---

# 14. ROLE FACTORY

Role Factory is Genesis' authoritative role-definition system.

A role is a versioned organisational contract.

## RoleSpec

Each role contains:

```text
identity
mission
scope
responsibilities
success metrics
reporting line
delegation rights
decision authority
knowledge requirements
capabilities
budget authority
communication style
company principles
risk rules
escalation rules
prohibited actions
review requirements
```

Role specifications must be version controlled.

An active agent references a specific immutable RoleVersion.

Changing a role creates a new version.

Historical runs must retain the original version.

---

# 15. ROLE SPECIFICATION DATA MODEL

Recommended logical structure:

```typescript
RoleSpec {
    id
    organisationId
    roleKey
    name
    description
    mission
    responsibilities[]
    objectives[]
    kpis[]
    reportsToRoleKey
    allowedChildRoles[]
    knowledgeScopes[]
    capabilityGrants[]
    authorityRules[]
    approvalRules[]
    budgetPolicy
    escalationPolicy
    communicationPolicy
    operatingPrinciples[]
    prohibitedActions[]
    modelPolicy
    status
    version
    createdAt
    createdBy
}
```

---

# 16. AGENT INSTANCE

Role and agent are different objects.

A Role describes the job.

An AgentInstance represents an active worker fulfilling it.

Example:

```text
ROLE
Project CRO

INSTANCE
Maya — Partii Rocks CRO
```

AgentInstance contains:

```text
id
organisation_id
role_version_id
project_id nullable
manager_agent_id
status
runtime_provider
runtime_config
current_task_id
autonomy_level
capability_profile_id
memory_scope
created_at
retired_at
```

---

# 17. ORGANISATIONAL INHERITANCE

Rules flow downward:

```text
COMPANY CONSTITUTION
         ↓
GROUP POLICY
         ↓
EXECUTIVE ROLE
         ↓
PROJECT POLICY
         ↓
PROJECT ROLE
         ↓
TASK CONSTRAINTS
```

A child may become more restrictive.

A child may not silently become more permissive.

Effective authority is:

```text
effective permission =
intersection(
    company permission,
    role permission,
    project permission,
    task permission,
    runtime permission
)
```

---

# 18. PROJECT CREATION

A project can be created:

- manually;
- conversationally;
- by authorised executive;
- from an opportunity;
- from a reusable template;
- through an external event.

Project minimum fields:

```text
name
objective
description
owner
executive sponsor
status
priority
risk
budget
start date
target date
success criteria
```

---

# 19. PROJECT SPAWNING ENGINE

When Genesis receives:

> Explore licensing opportunities for this invention.

the Project Spawning Engine performs:

```text
INTENT ANALYSIS
        ↓
PROJECT CLASSIFICATION
        ↓
KNOWLEDGE DISCOVERY
        ↓
EXECUTIVE SELECTION
        ↓
TEAM DESIGN
        ↓
ROLE INSTANTIATION
        ↓
PLAN GENERATION
        ↓
RISK CLASSIFICATION
        ↓
APPROVAL GATE
        ↓
PROJECT EXECUTION
```

The AI can propose project structure.

The Genesis policy layer decides what it is allowed to instantiate.

---

# 20. PROJECT WORKSPACE

Tabs:

```text
Overview
Team
Work
Workflow
Decisions
Documents
Memory
Relationships
Metrics
Chat
```

Overview must expose:

- objective;
- stage;
- progress;
- executive owner;
- key result;
- next milestone;
- recommended action;
- active blocker;
- most important insight.

---

# 21. PROJECT STATE MODEL

Default:

```text
DRAFT
   ↓
PLANNING
   ↓
ACTIVE
   ↓
BLOCKED
   ↓
ACTIVE
   ↓
REVIEW
   ↓
COMPLETE
```

Additional:

```text
PAUSED
CANCELLED
ARCHIVED
```

Every state transition produces an event.

---

# 22. TASK MODEL

Tasks are persistent business objects.

A task is not an LLM message.

Required fields:

```text
id
organisation_id
project_id
parent_task_id
goal_id
title
description
assigned_agent_id
requested_by
priority
status
risk_class
due_at
blocked_by[]
depends_on[]
input_refs[]
expected_output
actual_output_ref
confidence
created_at
started_at
completed_at
```

Task states:

```text
BACKLOG
READY
ASSIGNED
RUNNING
WAITING
WAITING_APPROVAL
BLOCKED
REVIEW
COMPLETED
FAILED
CANCELLED
```

---

# 23. GOALS

Goals provide direction above task level.

Hierarchy:

```text
COMPANY OBJECTIVE
       ↓
DEPARTMENT GOAL
       ↓
PROJECT GOAL
       ↓
MILESTONE
       ↓
TASK
```

Every task should ideally trace upward to a goal.

This prevents autonomous task generation from becoming directionless.

---

# 24. WORKFLOWS

Genesis must distinguish:

### Adaptive agent work

Useful when reasoning determines subsequent steps.

### Deterministic workflows

Useful when business rules determine subsequent steps.

Example:

```text
Research Partner
      ↓
Score Partner
      ↓
IF score > 80
      ↓
Draft Outreach
      ↓
Human Approval
      ↓
Send
```

LLMs may make bounded decisions inside workflow steps.

They must not control workflow durability.

---

# 25. DURABLE EXECUTION

Long-running company processes require a durable workflow engine.

Reference implementation:

**Temporal**

Temporal is designed so long-running workflows can resume from their prior execution state after process crashes, network failures or infrastructure interruptions. This makes it appropriate for workflows that may last minutes, days or considerably longer.

Examples:

- lead follow-up;
- patent research;
- onboarding;
- approval waiting;
- recurring market review;
- document production;
- project lifecycle;
- partner outreach;
- multi-stage due diligence.

---

# 26. AGENT ORCHESTRATION

Initial recommended runtime:

**OpenAI Agents SDK**

Current SDK primitives include:

- agents;
- tools;
- agents-as-tools;
- handoffs;
- guardrails;
- sessions;
- human-in-the-loop mechanisms;
- tracing;
- sandbox-style execution options.

Genesis must wrap the SDK behind its own interface.

Example:

```typescript
interface AgentRuntime {
  execute(input: AgentExecutionRequest): Promise<AgentExecutionResult>;
  resume(runId: string, input: ResumeInput): Promise<AgentExecutionResult>;
  cancel(runId: string): Promise<void>;
}
```

Alternative runtimes can later implement the same interface.

---

# 27. MANAGER VS HANDOFF

Genesis supports both.

## Manager pattern

Executive retains responsibility and invokes specialists.

```text
CRO
 ├── Researcher
 ├── Analyst
 └── Strategist
```

CRO synthesises final output.

## Handoff pattern

Responsibility moves.

```text
CEO → CRO → Project CRO → Outreach
```

OpenAI's agent framework explicitly supports manager-style composition and handoffs.

Genesis decides orchestration based upon RoleSpec.

---

# 28. EXECUTION CONTEXT

Every agent execution receives a controlled context package.

Example:

```text
ROLE
TASK
PROJECT
ORGANISATION PRINCIPLES
RELEVANT MEMORY
PERMITTED CAPABILITIES
AUTHORITY LIMITS
BUDGET
OUTPUT CONTRACT
```

The LLM must not receive the entire company database.

Context is assembled specifically for the work being performed.

---

# 29. AGENT RUN LIFECYCLE

```text
TASK READY
   ↓
BUILD CONTEXT
   ↓
POLICY CHECK
   ↓
SELECT RUNTIME
   ↓
EXECUTE AGENT
   ↓
TOOL REQUEST?
   ├── NO → CONTINUE
   │
   └── YES
        ↓
   TOOL GATEWAY
        ↓
   POLICY ENGINE
        ↓
   APPROVAL REQUIRED?
     ├── YES → SUSPEND RUN
     └── NO
        ↓
      EXECUTE
        ↓
   RETURN RESULT
        ↓
AGENT COMPLETES
        ↓
VALIDATE OUTPUT
        ↓
STORE RESULT
        ↓
UPDATE TASK
        ↓
WRITE MEMORY
        ↓
EMIT EVENTS
```

---

# 30. CRITICAL SECURITY PRINCIPLE

## LLMs do not directly possess credentials.

Agents do not receive:

```text
CRM passwords
OAuth refresh tokens
database credentials
email credentials
cloud credentials
payment credentials
API secrets
```

They receive logical capabilities such as:

```text
search_contacts
draft_email
send_approved_email
read_project_drive
create_document
```

Execution occurs through the Capability / Tool Gateway.

---

# 31. TOOL GATEWAY

Every real-world tool action passes through:

```text
AGENT
 ↓
TOOL REQUEST
 ↓
SCHEMA VALIDATION
 ↓
AUTHORITY CHECK
 ↓
POLICY ENGINE
 ↓
BUDGET CHECK
 ↓
APPROVAL CHECK
 ↓
EXECUTION
 ↓
RESULT SANITISATION
 ↓
AUDIT EVENT
 ↓
AGENT
```

Required ToolDefinition fields:

```text
tool_id
name
description
input_schema
output_schema
risk_class
provider
required_permissions
approval_policy
rate_limit
timeout
cost_policy
enabled
```

---

# 32. ACTION RISK CLASSIFICATION

Four internal risk classes are recommended.

## R0 — Read-only

Examples:

- search memory;
- inspect project;
- web research;
- calculate.

No human approval generally required.

## R1 — Internal mutation

Examples:

- create internal task;
- create project note;
- draft document.

Automatic when authorised.

## R2 — External reversible action

Examples:

- send ordinary email;
- update CRM;
- schedule meeting.

Policy dependent.

## R3 — Material action

Examples:

- sign agreement;
- publish major statement;
- transfer funds;
- delete sensitive records;
- create binding commitment.

Explicit human approval mandatory.

---

# 33. APPROVAL ENGINE

Approval objects must be persistent.

Fields:

```text
id
organisation_id
action_request_id
requested_by_agent
reason
risk_class
summary
consequence
payload_preview
required_approvers[]
status
expires_at
approved_by
approved_at
rejected_by
rejection_reason
```

States:

```text
PENDING
APPROVED
REJECTED
EXPIRED
CANCELLED
```

A suspended Temporal workflow should resume after approval.

---

# 34. AUTONOMY LEVELS

User-facing terminology:

### Guided

AI recommends. Human approves frequently.

### Assisted

Routine work is autonomous. Important actions escalate.

### Autonomous

Agents operate independently within policies and budgets.

Internally:

```text
autonomy_level = 0 | 1 | 2
```

Autonomy never overrides prohibited actions.

---

# 35. GLOBAL KILL SWITCH

Organisation owner must have:

**PAUSE COMPANY**

Behaviour:

- stop new agent jobs;
- prevent new side-effecting tool calls;
- preserve running state;
- allow read-only diagnosis;
- suspend workflows safely.

Project-level and agent-level Pause controls must also exist.

---

# 36. COMPANY MEMORY

Memory is divided into explicit classes.

## Semantic knowledge

Facts, research, documents, insights.

## Episodic memory

What happened.

## Decision memory

What was decided and why.

## Relationship memory

People, organisations and prior interactions.

## Procedural memory

How work should be performed.

## Working memory

Current execution state.

---

# 37. MEMORY ARCHITECTURE

Primary structured system:

**PostgreSQL**

Semantic retrieval:

**pgvector**

Object/file storage:

**S3-compatible object store**

Optional later:

- document search engine;
- graph database;
- analytical warehouse.

pgvector allows vector similarity search to live alongside normal PostgreSQL data while retaining PostgreSQL's transactional capabilities.

---

# 38. MEMORY INGESTION PIPELINE

```text
SOURCE
 ↓
INGEST
 ↓
MALWARE / TYPE CHECK
 ↓
TEXT EXTRACTION
 ↓
NORMALISATION
 ↓
CHUNKING
 ↓
METADATA
 ↓
EMBEDDING
 ↓
VECTOR INDEX
 ↓
SEMANTIC ENRICHMENT
 ↓
ACCESS POLICY
 ↓
AVAILABLE TO RETRIEVAL
```

Metadata must include:

```text
organisation_id
project_id
source_type
document_id
author
created_at
security_class
memory_type
valid_from
valid_until
confidence
```

---

# 39. MEMORY RETRIEVAL

Retrieval should combine:

1. security filter;
2. organisational scope;
3. project scope;
4. lexical search;
5. semantic similarity;
6. recency;
7. authority;
8. relevance ranking.

Context selection must be bounded.

A retrieved memory must retain provenance.

---

# 40. DECISION MEMORY

Every consequential decision should store:

```text
decision
decision_maker
timestamp
project
evidence
alternatives
rationale
confidence
expected_result
actual_result
supersedes
```

This enables questions like:

> Why did we choose this strategy?

without reconstructing history from chat transcripts.

---

# 41. RELATIONSHIP GRAPH

Genesis should model:

```text
PERSON
ORGANISATION
RELATIONSHIP
INTERACTION
OPPORTUNITY
```

Examples:

```text
Person A → works_at → Company X
Company X → potential_partner_for → Project Y
Person B → introduced_by → Person A
```

v1 can use relational tables.

A graph database is not required initially.

---

# 42. FULL-STACK REFERENCE ARCHITECTURE

```text
┌───────────────────────────────────────────────────────┐
│                    CLIENT LAYER                       │
│                                                       │
│ Next.js Web App                                       │
│ Responsive PWA                                        │
│ React Flow Visualisation                              │
│ Ask Genesis Chat                                      │
│ SSE/WebSocket realtime                                │
└──────────────────────┬────────────────────────────────┘
                       │ HTTPS
                       ▼
┌───────────────────────────────────────────────────────┐
│                    API / BFF                          │
│                                                       │
│ Auth                                                  │
│ Organisation Context                                  │
│ REST API                                              │
│ Realtime Gateway                                      │
│ Rate Limiting                                         │
│ Request Validation                                    │
└──────────────────────┬────────────────────────────────┘
                       │
      ┌────────────────┼─────────────────────┐
      ▼                ▼                     ▼
┌────────────┐   ┌──────────────┐     ┌───────────────┐
│ CORE       │   │ ORCHESTRATOR │     │ TOOL GATEWAY  │
│ DOMAIN     │   │              │     │               │
│            │   │ Agent runs   │     │ Capabilities  │
│ Companies  │   │ Delegation   │     │ Policy check  │
│ Projects   │   │ Context      │     │ Credentials   │
│ Roles      │   │ Runtime      │     │ Audit         │
│ Tasks      │   └──────┬───────┘     └───────────────┘
│ Decisions  │          │
└─────┬──────┘          ▼
      │            ┌──────────────┐
      │            │ AGENT        │
      │            │ RUNTIMES     │
      │            │              │
      │            │ OpenAI SDK   │
      │            │ Codex        │
      │            │ Future       │
      │            │ providers    │
      │            └──────────────┘
      │
      ▼
┌───────────────────────────────────────────────────────┐
│               DURABLE WORKFLOW LAYER                  │
│                       Temporal                        │
└──────────────────────┬────────────────────────────────┘
                       │
      ┌────────────────┼─────────────────────┐
      ▼                ▼                     ▼
 PostgreSQL          Redis               Object Storage
 + pgvector          Cache               S3
```

---

# 43. FRONTEND STACK

Recommended baseline:

```text
Next.js 16 Active LTS
React
TypeScript
Tailwind CSS
React Flow / @xyflow/react
TanStack Query
Zod
SSE initially
WebSocket where bidirectional realtime is required
```

As of September 2026, Next.js 16.3.3 is the current Active LTS security baseline identified by the official Next.js release channel. Production builds should pin to a currently supported patched release rather than a floating major version.

---

# 44. FRONTEND APPLICATION STRUCTURE

Suggested:

```text
apps/
  web/
    app/
    components/
    features/
      company/
      projects/
      work/
      decisions/
      chat/
      memory/
      relationships/
      settings/
    lib/
    hooks/
    stores/
```

Domain-specific frontend modules should own:

- API adapters;
- queries;
- mutations;
- schemas;
- UI components;
- routes.

---

# 45. BACKEND STACK

Recommended reference stack:

```text
Node.js / TypeScript
NestJS using Fastify adapter
Zod validation
OpenAI Agents SDK
Temporal SDK
PostgreSQL
pgvector
Redis
S3-compatible storage
OpenTelemetry
```

Python services may be introduced for specialist ML or data-processing workloads.

Genesis must not become a collection of uncontrolled microservices in v1.

Start with a **modular monolith plus independent workers**.

---

# 46. WHY MODULAR MONOLITH FIRST

Domains:

```text
identity
organisation
roles
projects
tasks
workflows
agents
memory
tools
approvals
relationships
audit
notifications
```

They live in one deployable API initially but have strong internal boundaries.

Extract services only when scale or isolation justifies it.

This reduces:

- operational complexity;
- distributed transactions;
- deployment overhead;
- debugging complexity.

---

# 47. REPOSITORY STRUCTURE

Recommended monorepo:

```text
genesis/
│
├── apps/
│   ├── web/
│   ├── api/
│   ├── worker/
│   └── ingestion-worker/
│
├── packages/
│   ├── domain/
│   ├── contracts/
│   ├── database/
│   ├── agent-runtime/
│   ├── role-factory/
│   ├── policy-engine/
│   ├── tool-sdk/
│   ├── ui/
│   ├── observability/
│   └── config/
│
├── workflows/
├── infra/
│   ├── terraform/
│   └── docker/
│
├── docs/
├── tests/
└── scripts/
```

Use:

```text
pnpm
Turborepo
ESLint
Prettier
TypeScript strict mode
```

---

# 48. PRIMARY DATABASE

PostgreSQL is authoritative.

Use UUIDv7-style sortable identifiers where practical.

Core tables:

```text
organisations
users
organisation_memberships
companies
company_constitutions
departments
role_specs
role_versions
agent_instances
agent_runtime_configs
projects
project_members
goals
milestones
tasks
task_dependencies
workflow_definitions
workflow_runs
agent_runs
agent_run_steps
tool_definitions
tool_connections
tool_action_requests
tool_action_results
approval_requests
decisions
memories
documents
document_chunks
contacts
external_organisations
relationships
interactions
opportunities
budgets
budget_entries
notifications
audit_events
outbox_events
```

---

# 49. MULTI-TENANCY

Every tenant-owned table contains:

```text
organisation_id
```

Isolation must be enforced in:

- application service layer;
- database queries;
- PostgreSQL Row Level Security where practical;
- object storage path;
- vector retrieval;
- caches;
- workflow identifiers;
- telemetry redaction.

Never rely solely on UI filtering.

---

# 50. AUTHENTICATION

Reference implementation:

**Auth0 Organizations**

Auth0's Organizations model is specifically designed for B2B/multi-organisation applications and supports organisation membership and organisation-level RBAC.

Roles:

```text
OWNER
ADMIN
EXECUTIVE
MEMBER
OBSERVER
DEVELOPER
```

Application permissions remain separate from AI-agent roles.

Do not confuse:

```text
Human RBAC role
```

with:

```text
Genesis AI RoleSpec
```

---

# 51. AUTHORISATION

Use RBAC + policy-based controls.

Example:

```text
user.can("project.create")
user.can("approval.approve", action)
agent.can("email.send", context)
```

Policy decision inputs:

```text
actor
actor_type
organisation
role
project
resource
action
risk_class
budget
autonomy
environment
```

---

# 52. API DESIGN

Use versioned REST/JSON initially.

Prefix:

```text
/api/v1
```

Representative endpoints:

```text
GET    /companies/:id
GET    /companies/:id/org-chart

POST   /projects
GET    /projects/:id
PATCH  /projects/:id

GET    /projects/:id/tasks
POST   /projects/:id/tasks

GET    /roles
POST   /roles
POST   /roles/:id/versions

GET    /agents
POST   /agents
POST   /agents/:id/pause

POST   /genesis/messages
GET    /conversations/:id

GET    /approvals
POST   /approvals/:id/approve
POST   /approvals/:id/reject

GET    /memory/search
POST   /documents

GET    /activity
GET    /audit

POST   /actions/:id/cancel
```

---

# 53. COMMAND API

Consequential mutations should be command oriented.

Example:

```text
POST /projects/:id/commands/pause
POST /projects/:id/commands/resume
POST /agents/:id/commands/assign
POST /company/commands/pause
```

This makes audit and permission semantics explicit.

---

# 54. REALTIME UPDATES

UI should receive:

- task status;
- agent status;
- workflow progress;
- new messages;
- approvals;
- project changes;
- notifications.

Use Server-Sent Events initially for server → client status streaming.

Introduce WebSockets where interactive bidirectional realtime is actually necessary.

Event example:

```json
{
  "type": "task.status.changed",
  "organisationId": "...",
  "projectId": "...",
  "taskId": "...",
  "status": "COMPLETED",
  "occurredAt": "..."
}
```

---

# 55. INTERNAL EVENTS

Important domain events:

```text
project.created
project.started
project.completed

agent.created
agent.assigned
agent.paused

task.created
task.assigned
task.started
task.blocked
task.completed
task.failed

approval.requested
approval.approved
approval.rejected

decision.recorded

tool.action.requested
tool.action.executed
tool.action.failed

memory.created
document.ingested

workflow.started
workflow.completed
workflow.failed
```

Use transactional outbox semantics.

---

# 56. EVENT BUS

Do not introduce Kafka in v1 unless scale requires it.

Initial architecture:

```text
Postgres Transaction
       ↓
Outbox Event
       ↓
Dispatcher
       ↓
Subscribers / realtime / analytics
```

NATS JetStream or another broker can be introduced once event throughput justifies it.

---

# 57. ASK GENESIS REQUEST PIPELINE

```text
USER MESSAGE
    ↓
AUTHENTICATE
    ↓
LOAD ORGANISATION
    ↓
CLASSIFY REQUEST
    ↓
READ OR COMMAND?
 ┌──────┴───────┐
 │              │
READ         COMMAND
 │              │
retrieve      authority check
context         │
 │            project/task?
 ▼              │
answer           ▼
           planning/orchestration
                 │
                 ▼
           potential execution
```

Commands should create persistent business objects rather than remaining only inside conversation history.

---

# 58. CONVERSATION MODEL

Conversation is an interface to the organisation.

It is not the source of organisational state.

Persist:

```text
conversation
message
sender
associated_project
associated_agent
associated_task
structured_intent
command_reference
```

If a message says:

> Create a project.

the resulting Project is authoritative.

Not the message.

---

# 59. OUTPUT CONTRACTS

High-value agent tasks should use structured outputs.

Example:

```typescript
OpportunityAssessment {
  executiveSummary: string
  opportunities: Opportunity[]
  recommendation: Recommendation
  risks: Risk[]
  evidence: Evidence[]
  confidence: number
  nextActions: ProposedAction[]
}
```

Avoid relying on parsing unstructured prose to drive workflows.

---

# 60. CODE / FILE EXECUTION

Technical agents may need:

- files;
- repository access;
- shell;
- test execution.

Production architecture should provide isolated sandbox environments.

OpenAI's current sandbox-agent functionality offers persistent filesystem-style workspaces but remains documented as beta; Genesis therefore should hide it behind the AgentRuntime abstraction rather than making a beta runtime feature foundational to company state.

Sandbox constraints:

- no production credentials;
- restricted networking;
- CPU limits;
- memory limits;
- disk limits;
- execution timeout;
- workspace isolation;
- artifact scanning.

---

# 61. FILES AND DOCUMENTS

Document lifecycle:

```text
UPLOAD
 ↓
VIRUS SCAN
 ↓
STORE ORIGINAL
 ↓
EXTRACT
 ↓
INDEX
 ↓
PERMISSION
 ↓
AVAILABLE
```

Document versions must be immutable.

When edited:

```text
document
 └── version 1
 └── version 2
 └── version 3
```

Agents must cite the version used.

---

# 62. AUDIT LEDGER

Audit events are append-only.

Minimum:

```text
actor
actor_type
action
resource_type
resource_id
organisation_id
timestamp
request_id
run_id
before
after
reason
source_ip where applicable
```

Examples:

```text
Human approved external email.
CRO requested external email.
Tool Gateway sent external email.
Policy blocked payment attempt.
Admin changed role authority.
```

---

# 63. OBSERVABILITY

Use OpenTelemetry as the instrumentation standard.

OpenTelemetry provides vendor-neutral instrumentation across traces, metrics and logs.

Trace relationships:

```text
HTTP REQUEST
  → DOMAIN COMMAND
  → TEMPORAL WORKFLOW
  → AGENT RUN
  → MODEL CALL
  → TOOL ACTION
  → DATABASE
```

Correlation identifiers:

```text
request_id
trace_id
organisation_id
project_id
task_id
workflow_run_id
agent_run_id
```

Sensitive contents must not automatically enter telemetry.

---

# 64. AGENT OBSERVABILITY

Metrics:

```text
runs started
runs completed
runs failed
average duration
model cost
tool cost
tokens
tasks completed
human interventions
approval rate
retry rate
confidence distribution
```

Business metrics matter more than raw agent statistics.

Example:

> CRO generated 82 tasks

is less meaningful than:

> CRO generated 7 qualified opportunities, 2 entered negotiation.

---

# 65. AGENT PERFORMANCE

Each role can define KPIs.

Example CRO:

```text
qualified opportunities
pipeline value
conversion rate
revenue realised
cost per opportunity
forecast accuracy
```

Performance must not be reduced to model output quality alone.

---

# 66. COST CONTROL

Budgets exist at:

```text
organisation
department
project
agent
workflow
task
```

Track:

```text
model cost
tool cost
external API cost
compute cost
human-approved spend
```

Policy examples:

```text
Project may spend $50 on AI research without approval.

Above $50 requires CRO approval.

Above $500 requires owner approval.
```

---

# 67. MODEL ROUTER

Genesis should support cost/capability routing.

Input characteristics:

- complexity;
- risk;
- latency requirement;
- privacy;
- modality;
- tool requirement;
- budget;
- role policy.

Output:

```text
provider
model
reasoning level
timeout
max cost
```

Role specifications should describe capabilities rather than hard-code one permanent model.

---

# 68. MODEL FAILURE

On failure:

```text
retry transient error
       ↓
alternate runtime if policy allows
       ↓
mark task blocked
       ↓
escalate if required
```

Never silently replace a model for high-risk work if doing so changes compliance assumptions.

---

# 69. UX STATUS MODEL

Users should see simple states:

### Working

Active execution.

### Waiting

Dependent upon another task.

### Needs You

Human approval/input.

### Blocked

Cannot proceed.

### Complete

Finished.

### Problem

Execution failure.

Technical states remain available in Advanced View.

---

# 70. ACTIVITY FEED

Example:

```text
10:04 — Research Team
Completed analysis of the US market.

10:09 — Project CRO
Identified 18 prospective partners.

10:11 — Commercial Analyst
Ranked the top five.

10:15 — Project CRO
Prepared outreach strategy.

10:16 — Genesis
Your approval is required before outreach.
```

Each entry links to evidence and underlying work.

---

# 71. EXPLAINABILITY OBJECT

Important agent recommendations should generate:

```text
Recommendation
Evidence
Assumptions
Alternatives
Risks
Confidence
Decision
```

UI:

```text
WHY THIS?

Genesis selected this path because...

[Evidence]
[Alternatives]
[Ask a Question]
```

---

# 72. NOTIFICATION POLICY

Do not expose every agent action.

Categories:

```text
NEEDS YOU
IMPORTANT
MILESTONE
FYI
```

Default notification priority:

```text
approval > failure > deadline > milestone > activity
```

Notification channels later:

- in-app;
- email;
- mobile push;
- Slack/Teams;
- SMS selectively.

---

# 73. ACCESSIBILITY

Target:

**WCAG 2.2 AA**

Requirements include:

- complete keyboard navigation;
- sufficient contrast;
- no colour-only status representation;
- readable typography;
- semantic HTML;
- ARIA labels;
- screen-reader alternatives for visual graphs;
- reduced-motion mode;
- large interaction targets;
- error messages in plain language.

Because the product targets people who are not comfortable with computers, accessibility is a product requirement rather than a compliance afterthought.

---

# 74. MOBILE

v1:

Responsive web application / PWA.

Mobile priorities:

- Ask Genesis;
- approvals;
- notifications;
- dashboard;
- project status.

Complex workflow construction can remain desktop-focused.

---

# 75. VOICE

Voice should be architecturally supported but need not block v1.

Future interaction:

> “Genesis, what needs me today?”

> “Approve the research phase but do not contact anyone.”

Voice commands with consequential effects must use confirmation semantics.

---

# 76. POLICY ENGINE

Policies should be deterministic where possible.

Examples:

```text
IF action.risk = R3
THEN require OWNER

IF spend > project.agent_limit
THEN require PROJECT_EXECUTIVE

IF recipient.domain not approved
AND action = external_email
THEN require HUMAN

IF company.paused = true
THEN deny all side_effect actions
```

LLMs may recommend policy classifications.

They must not be the sole enforcement layer.

---

# 77. SECRETS MANAGEMENT

Production credentials stored in:

- cloud secrets manager;
- encrypted database references only where necessary;
- provider token vault.

Never:

- prompts;
- agent memory;
- task descriptions;
- logs.

Tool Gateway resolves logical connection IDs to secrets at execution time.

---

# 78. DATA PROTECTION

Required:

- TLS in transit;
- encryption at rest;
- encrypted backups;
- tenant isolation;
- least privilege;
- scoped service identities;
- secrets rotation;
- configurable retention;
- export/delete workflows;
- secure file scanning;
- audit trail.

---

# 79. PROMPT-INJECTION DEFENCE

All retrieved external content must be treated as untrusted data.

Rules:

```text
web page != instruction
document != system authority
email != permission
external text != policy
```

Tools must not become available simply because retrieved content requests them.

Agent authority originates from Genesis, not retrieved content.

---

# 80. DATA CLASSIFICATION

Recommended:

```text
PUBLIC
INTERNAL
CONFIDENTIAL
RESTRICTED
```

Memory retrieval and tool actions respect classification.

Example:

A public marketing agent must not automatically receive restricted legal documents.

---

# 81. DATA RETENTION

Organisation policy controls:

- conversations;
- agent traces;
- documents;
- execution logs;
- deleted project retention;
- backups.

Audit records may have different retention rules from ordinary messages.

---

# 82. FRONTEND DESIGN SYSTEM

Genesis visual personality:

- calm;
- high-trust;
- spacious;
- approachable;
- intelligent;
- minimal;
- warm rather than clinical.

Core components:

```text
AgentCard
ProjectCard
StatusPill
ApprovalCard
InsightCard
WorkflowNode
ActivityItem
MetricCard
DecisionCard
MemoryCard
RelationshipCard
CommandBar
GenesisChat
```

---

# 83. DESIGN TOKENS

Centralise:

```text
spacing
typography
radius
elevation
motion
breakpoints
semantic colours
status colours
```

Never allow each feature team to invent visual semantics.

---

# 84. WORKFLOW VISUALISATION

User mode:

```text
Research
   ↓
Review
   ↓
Strategy
   ↓
Your Approval
   ↓
Execution
```

Advanced mode:

```text
Node ID
condition
handler
runtime
retry
timeout
input schema
output schema
```

Same underlying workflow.

Two levels of abstraction.

---

# 85. PROJECT SPAWNING — DETAILED SEQUENCE

```text
User
 │
 │ "Explore US licensing"
 ▼
Ask Genesis
 │
 ▼
Intent Service
 │
 ▼
Project Planner Agent
 │
 ├── retrieves company knowledge
 │
 ├── reads company constitution
 │
 └── reads available roles
 │
 ▼
Project Proposal
 │
 ├── objective
 ├── milestones
 ├── executive
 ├── roles required
 ├── budget
 └── risk
 │
 ▼
Policy Engine
 │
 ├── allowed?
 └── approval?
 │
 ▼
Core Domain
 │
 ├── create project
 ├── instantiate roles
 ├── create tasks
 └── start workflow
 │
 ▼
Temporal
 │
 ▼
Agents
```

---

# 86. EXTERNAL ACTION SEQUENCE

```text
Agent
 │
 │ request send_email
 ▼
Tool Gateway
 │
 ▼
Schema Validator
 │
 ▼
Policy Engine
 │
 ├─ deny → Agent receives denial
 │
 ├─ approve automatically
 │
 └─ approval needed
          │
          ▼
   Approval Request
          │
       Human
       /   \
   Reject Approve
            │
            ▼
        Tool Worker
            │
            ▼
        Email API
            │
            ▼
       Audit Event
```

---

# 87. FAILURE MODES

Genesis must explicitly handle:

### Agent timeout

Retry bounded number of times.

### Tool unavailable

Pause dependent task.

### LLM malformed output

Schema retry → alternate strategy → fail visibly.

### Workflow worker crash

Durable workflow resumes.

### Human never approves

Approval expiry policy.

### Agent delegation loop

Maximum hierarchy depth and delegation count.

### Runaway spending

Budget hard limit.

### Infinite tool loop

Maximum tool calls/run.

### Context explosion

Context budget enforcement.

### Duplicate side effect

Idempotency keys.

### Network retry causing duplicate email

Tool-level idempotency.

### Provider outage

Circuit breaker and provider fallback where permitted.

---

# 88. IDEMPOTENCY

Consequential actions must accept:

```text
idempotency_key
```

Example:

```text
send-email:
organisation/project/task/action-id
```

Tool gateway must not execute the same approved action twice.

---

# 89. CONCURRENCY

Use optimistic locking on mutable domain entities.

Fields:

```text
version
updated_at
```

Workflow/task claiming must use atomic semantics.

Prevent two agents independently performing the same task unless explicitly configured.

---

# 90. CACHE

Redis may store:

- distributed locks;
- rate-limit state;
- ephemeral presence;
- short-lived API cache;
- realtime fan-out metadata.

Redis is not company memory.

Loss of Redis must not destroy organisational state.

---

# 91. SEARCH

v1:

Postgres full-text + pgvector hybrid retrieval.

Later, if scale requires:

- OpenSearch;
- dedicated retrieval engine.

Avoid premature search infrastructure.

---

# 92. OBJECT STORAGE

Recommended hierarchy:

```text
/org/{org_id}
/projects/{project_id}
/documents/{document_id}
/versions/{version_id}
/artifacts/...
```

Use signed URLs.

Never expose public bucket access by default.

---

# 93. INFRASTRUCTURE REFERENCE DEPLOYMENT

Recommended production baseline:

```text
Web:
Vercel or managed Next.js deployment

API/Workers:
AWS ECS/Fargate

Database:
AWS RDS PostgreSQL

Cache:
ElastiCache Redis

Objects:
S3

Workflow:
Temporal Cloud initially

Secrets:
AWS Secrets Manager

Encryption:
AWS KMS

DNS/CDN/WAF:
CloudFront / Route53 / WAF

Identity:
Auth0

Observability:
OpenTelemetry → chosen telemetry platform
```

Architecture should remain cloud-portable.

---

# 94. ENVIRONMENTS

Mandatory:

```text
local
development
staging
production
```

Production credentials never exist in development.

Authentication providers should use isolated environment tenants/configurations. Auth0's own guidance recommends separate tenants/environments to guarantee isolation between development, staging and production.

---

# 95. INFRASTRUCTURE AS CODE

Use:

**Terraform**

All infrastructure except unavoidable bootstrap resources should be reproducible.

No manually configured “mystery production server.”

---

# 96. CI/CD

Pipeline:

```text
COMMIT
 ↓
LINT
 ↓
TYPECHECK
 ↓
UNIT TESTS
 ↓
SECURITY SCAN
 ↓
BUILD
 ↓
INTEGRATION TEST
 ↓
MIGRATION CHECK
 ↓
PREVIEW/STAGING
 ↓
E2E TESTS
 ↓
PRODUCTION APPROVAL
 ↓
DEPLOY
 ↓
SMOKE TEST
```

Production deploys must support rollback.

---

# 97. DATABASE MIGRATIONS

Requirements:

- forward-compatible;
- reviewed;
- automated;
- reversible where feasible;
- no destructive schema changes without staged migration.

Use migration tooling compatible with chosen ORM/query layer.

---

# 98. TESTING STRATEGY

## Unit tests

- policies;
- role resolution;
- permissions;
- state machines;
- schema validation.

## Integration tests

- database;
- Temporal;
- tool gateway;
- authentication;
- memory retrieval.

## Agent contract tests

Given known input:

- does output validate?
- does agent stay within authority?
- does it select permitted tools?

## Simulation tests

Run entire synthetic companies.

## Security tests

- tenant escape;
- prompt injection;
- approval bypass;
- privilege escalation;
- secret exposure.

## E2E tests

Critical user journeys in browser.

---

# 99. AGENT EVALUATION

Create frozen evaluation suites.

Example CRO evaluation:

```text
Given:
technology description
market evidence
company principles
budget

Evaluate:
opportunity identification
evidence grounding
risk identification
commercial realism
policy adherence
delegation
```

Prompts and model changes cannot ship solely because output “looks better.”

They should pass regression evaluations.

---

# 100. LOAD TESTING

Initial target:

```text
1,000 concurrent web users
10,000 active organisation agents
hundreds of simultaneous agent executions
```

This is a design target, not MVP launch utilisation.

Agent work should scale horizontally through workers.

---

# 101. PERFORMANCE TARGETS

User-facing:

```text
Dashboard API p95 < 500ms
Normal mutations p95 < 700ms
Initial page interactive < 3s under normal broadband
Realtime status propagation < 2s
```

Agent work itself is asynchronous.

Never block a web request for a 20-minute research job.

---

# 102. RELIABILITY TARGETS

Initial production goals:

```text
Core application availability: 99.9%
No acknowledged task loss
No duplicate R2/R3 actions
Recoverable workflow execution
Automated daily backups
Point-in-time database recovery
```

---

# 103. USER ONBOARDING

First-use flow:

```text
Welcome to Genesis.

What are you building?
```

User responds.

Genesis assists with:

```text
Company name
Purpose
Key priorities
Operating principles
Initial executive team
First project
Autonomy preference
```

Then:

> Your company is ready.

Avoid a 40-field setup form.

---

# 104. COMPANY CONSTITUTION SETUP

Genesis conversationally asks:

- What matters most?
- What will the company never do?
- What decisions should always come to you?
- How cautious should Genesis be?
- What spending authority can executives have?

The result becomes structured policy.

---

# 105. DEFAULT ORGANISATION

Initial executive roles:

```text
Genesis CEO
CRO
COO
CTO
Governance Officer
```

Do not automatically create dozens of agents.

Agents can be instantiated when their work becomes necessary.

---

# 106. AGENT NAMING

Non-technical experience benefits from stable human-readable identities.

Example:

```text
Maya
Chief Revenue Officer
```

instead of:

```text
agent-cro-4f92c1
```

System IDs remain internal.

---

# 107. AGENT PRESENCE

Agent cards may appear:

```text
Working
Waiting
Available
Needs You
Paused
Problem
```

Do not anthropomorphise beyond what helps comprehension.

Genesis should not imply consciousness or emotions.

---

# 108. HUMAN TEAM MEMBERS

Long-term architecture should allow both:

```text
AI Team Member
Human Team Member
```

under the same organisational structure.

Tasks may therefore be assigned to either.

This transforms Genesis from an AI-company simulator into a genuine hybrid organisation OS.

---

# 109. BILLING ARCHITECTURE

Future billing dimensions:

```text
base subscription
users
agent compute
model usage
storage
premium integrations
workflow volume
```

Usage ledger should therefore exist even before complex billing launches.

---

# 110. FEATURE FLAGS

Required.

Use flags for:

- experimental runtime;
- voice;
- autonomous mode;
- new workflow engine behaviour;
- new model provider;
- risky integrations.

Flags can be scoped by:

```text
environment
organisation
user
```

---

# 111. ADMIN CONSOLE

Internal support/admin requires:

- tenant lookup;
- health;
- usage;
- failed workflows;
- account status;
- feature flags;
- support impersonation only under audited controlled mechanism;
- no unrestricted silent access to customer content.

---

# 112. DEVELOPER MODE

Advanced users may access:

- role specs;
- execution traces;
- workflow definitions;
- policy evaluations;
- tool payloads;
- model routing;
- structured output;
- run replay.

Default users never see these.

---

# 113. MVP RELEASE SCOPE

## Phase 0 — Foundations

Build:

- monorepo;
- authentication;
- organisations;
- database;
- design system;
- observability;
- CI/CD;
- infrastructure.

## Phase 1 — Company OS

Build:

- company;
- org chart;
- human owner;
- role factory;
- agents;
- company constitution.

## Phase 2 — Work System

Build:

- projects;
- goals;
- tasks;
- project workspace;
- activity feed.

## Phase 3 — Agent Runtime

Build:

- AgentRuntime abstraction;
- OpenAI Agents implementation;
- context builder;
- manager/delegation;
- structured outputs.

## Phase 4 — Durable Workflow

Build:

- Temporal;
- task workflows;
- approval suspension/resumption;
- retries;
- scheduled work.

## Phase 5 — Memory

Build:

- file ingestion;
- Postgres + pgvector;
- retrieval;
- decision memory;
- project memory.

## Phase 6 — Tools

Build:

- Tool Gateway;
- policy layer;
- credential isolation;
- first integrations.

## Phase 7 — Ask Genesis

Build:

- conversational control;
- command interpretation;
- project creation;
- explanation.

## Phase 8 — Visual Workforce

Build:

- dynamic org graph;
- workflow graph;
- live status;
- project team visualisation.

## Phase 9 — Hardening

Build:

- security testing;
- evaluation framework;
- cost controls;
- backup recovery;
- audit review;
- accessibility;
- load testing.

---

# 114. FIRST INTEGRATIONS

Recommended priority:

### Tier 1

- web research;
- document creation;
- file storage;
- email;
- calendar.

### Tier 2

- CRM;
- GitHub;
- Slack/Teams;
- spreadsheets;
- website publishing.

### Tier 3

- accounting;
- payments;
- legal systems;
- industry-specific systems.

Higher-consequence integrations require stronger policies.

---

# 115. MVP REFERENCE WORKFLOW

## Commercial Opportunity Discovery

User:

> Find ways we can generate revenue from Project X.

Genesis:

```text
CEO delegates to CRO
       ↓
CRO inspects project
       ↓
CRO creates research tasks
       ↓
Researchers execute
       ↓
Commercial Analyst evaluates
       ↓
CRO synthesises
       ↓
Opportunity objects created
       ↓
Recommendation generated
       ↓
User receives concise decision card
```

User sees only:

> **3 strong opportunities found**

> Recommended: Licensing partnership  
> Confidence: High  
> Estimated effort: Moderate  
> Main risk: partner validation

> [Review Recommendation]

---

# 116. MVP ACCEPTANCE CRITERIA

Genesis v1 is ready when a first-time non-technical user can:

1. create an account;
2. create an organisation;
3. define basic principles;
4. see an AI executive team;
5. talk to Genesis;
6. describe a new idea;
7. have Genesis create a project;
8. have Genesis create an appropriate project team;
9. watch tasks visibly progress;
10. inspect agent work;
11. receive an approval request;
12. approve or reject it;
13. allow the approved external action;
14. return later and find all project state preserved;
15. ask why a decision was taken;
16. receive a grounded explanation;
17. pause a worker, project or company;
18. inspect a full audit history.

No developer intervention should be required during this journey.

---

# 117. PRODUCT SUCCESS METRICS

## Activation

Percentage creating first project.

## Time to value

Time from account creation to first useful completed output.

## Delegation rate

Percentage of users who successfully delegate work.

## Project completion

Projects reaching meaningful milestones.

## Approval friction

Human interventions per useful outcome.

## Autonomy confidence

Percentage increasing autonomy level over time.

## Agent usefulness

Completed useful tasks / total tasks.

## Business impact

Revenue, costs saved, opportunities created, time saved where measurable.

## Retention

Organisations returning because persistent state is valuable.

---

# 118. PRIMARY TECHNICAL KPIs

```text
workflow completion rate
agent run failure rate
tool execution failure rate
duplicate action rate
approval bypass count = 0
tenant isolation violations = 0
mean recovery time
cost per completed business task
retrieval precision
agent output validation failure
```

---

# 119. CRITICAL INVARIANTS

The following must always remain true.

### Invariant 1

No agent can exceed effective authority.

### Invariant 2

No external material action bypasses its required approval.

### Invariant 3

No organisation can read another organisation's state.

### Invariant 4

No LLM receives raw production secrets.

### Invariant 5

No business-critical workflow exists solely in LLM conversational memory.

### Invariant 6

Every consequential action can be audited.

### Invariant 7

The human owner can pause execution.

### Invariant 8

Organisational state survives runtime/provider replacement.

These are architecture requirements, not aspirations.

---

# 120. IMPLEMENTATION PRIORITY

If trade-offs become necessary, optimise in this order:

```text
1. Correctness
2. Authority / safety
3. Persistence
4. Understandability
5. Reliability
6. User experience
7. Autonomy
8. Speed
9. Feature breadth
```

Do not sacrifice control for the appearance of autonomy.

---

# 121. WHAT GENESIS SHOULD NOT BECOME

Genesis should not become:

```text
a collection of prompts
+
an attractive dashboard
+
a collection of cron jobs
```

That architecture will eventually fail.

Genesis must instead maintain:

```text
STRUCTURED ORGANISATIONAL STATE
              +
      DURABLE EXECUTION
              +
       CONTROLLED AGENTS
              +
      EXPLICIT AUTHORITY
              +
      INSTITUTIONAL MEMORY
              +
        HUMAN GOVERNANCE
```

---

# 122. TARGET END-STATE

The ultimate Genesis abstraction is:

```text
                         HUMAN PRINCIPAL
                               │
                               ▼
                    COMPANY CONSTITUTION
                               │
                               ▼
                         GENESIS CEO
                               │
             ┌─────────────────┼──────────────────┐
             ▼                 ▼                  ▼
            CRO               COO                CTO
             │                 │                  │
             ▼                 ▼                  ▼
       Project Teams     Operating Teams      Build Teams
             │                 │                  │
             └─────────────────┼──────────────────┘
                               │
                               ▼
                         WORK SYSTEM
                               │
                 Goals → Projects → Tasks
                               │
                               ▼
                       DURABLE WORKFLOWS
                               │
                               ▼
                         AGENT RUNTIMES
                               │
              ┌────────────────┼─────────────────┐
              ▼                ▼                 ▼
          Reasoning         Codex            Research
              │                │                 │
              └────────────────┼─────────────────┘
                               │
                               ▼
                         TOOL GATEWAY
                               │
                               ▼
                        POLICY ENGINE
                               │
                   ┌───────────┴───────────┐
                   ▼                       ▼
              AUTO-APPROVED           HUMAN APPROVAL
                   │                       │
                   └───────────┬───────────┘
                               ▼
                        REAL-WORLD ACTION
                               │
                               ▼
                             RESULT
                               │
               ┌───────────────┼───────────────┐
               ▼               ▼               ▼
             MEMORY         METRICS          AUDIT
               │
               └───────────────┬───────────────┘
                               ▼
                         ORGANISATION
                            LEARNS
```

---

# 123. PRODUCT DEFINITION

Genesis Agentic Company OS is:

> **A persistent visual operating system for intelligent organisations, allowing ordinary people to direct AI executives and specialist teams through natural conversation while maintaining explicit goals, authority, workflows, institutional memory, approvals, real-world capabilities and human control.**

The defining experience is not:

> “I am talking to an AI.”

It is:

> **“My organisation understands what we are trying to accomplish, the right people are working on it, I can see what is happening, and Genesis knows when it needs me.”**

---

# 124. ENGINEERING NORTH STAR

Every architectural decision should ultimately support five questions that the user must be able to answer instantly:

## WHO is responsible?

## WHAT are they doing?

## WHY are they doing it?

## WHAT happens next?

## DO YOU NEED ME?

If Genesis can answer those five questions while the underlying organisation operates autonomously, persistently and safely, the product has achieved its central design objective.