# GENESIS AGENTIC COMPANY OS
## Technical Architecture Specification & Codex Build Bible

**Specification:** GEN-TAS-001  
**Version:** 0.1  
**Status:** APPROVED FOUNDATION BUILD  
**Audience:** Codex, senior engineers, architecture reviewers, security reviewers  
**Supersedes:** Conceptual implementation guidance in the Genesis PRD  
**Depends on:** Genesis Foundation Specifications 01, 02 and 03

---

# 0. NORMATIVE LANGUAGE

The terms **MUST**, **MUST NOT**, **SHALL**, **SHALL NOT**, **SHOULD**, **SHOULD NOT**, and **MAY** are normative.

If generated code conflicts with this specification, this specification wins.

Codex MUST NOT reinterpret a MUST requirement for convenience.

---

# 1. ARCHITECTURAL CONSTITUTION

Genesis is built around five non-negotiable ownership boundaries.

| Layer | Owns |
|---|---|
| PostgreSQL Domain Layer | Organisational truth |
| Role Factory / Policy Engine | Authority |
| Temporal | Durable execution |
| Agent Runtime | Reasoning |
| Tool Gateway | Side effects |

The corresponding rule is:

```text
POSTGRESQL decides WHAT EXISTS.

POLICY decides WHAT IS ALLOWED.

TEMPORAL decides WHAT CONTINUES.

AGENTS decide WHAT TO RECOMMEND.

TOOLS decide HOW AN AUTHORISED ACTION
IS EXECUTED.
```

An LLM MUST NOT become the authoritative source for any of these.

---

# 2. LOCKED REFERENCE STACK

Current production baseline:

| Concern | Selection |
|---|---|
| Language | TypeScript |
| Runtime | Node.js |
| Monorepo | pnpm + Turborepo |
| Frontend | Next.js 16.3.x |
| UI | React |
| CSS | Tailwind |
| Visual graphs | `@xyflow/react` |
| API | NestJS + Fastify |
| Validation | Zod v4 |
| Database | PostgreSQL |
| Vector extension | pgvector |
| Query layer | Kysely |
| Durable execution | Temporal TypeScript SDK |
| Initial agent runtime | OpenAI Agents SDK |
| Cache / ephemeral | Redis |
| Object storage | S3-compatible |
| Identity | Auth0 Organizations |
| Telemetry | OpenTelemetry |
| IaC | Terraform |
| Container runtime | Docker |
| Cloud reference | AWS |
| CI/CD | GitHub Actions |

Next.js 16.3.3 is currently the patched Active LTS branch. React Flow remains actively maintained for interactive graph interfaces.

The current OpenAI TypeScript Agents SDK exposes agents, function tools, agents-as-tools, handoffs, sessions, guardrails, human-in-the-loop mechanisms and tracing. Genesis SHALL consume it only behind the `AgentRuntime` abstraction.

---

# 3. REPOSITORY

The repository SHALL use this top-level structure.

```text
genesis/
│
├── apps/
│   ├── web/
│   ├── api/
│   ├── worker/
│   ├── ingestion-worker/
│   └── admin/
│
├── packages/
│   ├── domain/
│   ├── contracts/
│   ├── database/
│   ├── role-factory/
│   ├── policy-engine/
│   ├── agent-runtime/
│   ├── runtime-openai/
│   ├── tool-sdk/
│   ├── memory/
│   ├── events/
│   ├── observability/
│   ├── config/
│   ├── test-kit/
│   └── ui/
│
├── workflows/
│   ├── project/
│   ├── tasks/
│   ├── approvals/
│   ├── agents/
│   └── schedules/
│
├── migrations/
│
├── infra/
│   ├── terraform/
│   ├── docker/
│   └── local/
│
├── schemas/
│   ├── roles/
│   ├── events/
│   ├── tools/
│   └── outputs/
│
├── openapi/
│   └── genesis.openapi.yaml
│
├── docs/
│   ├── adr/
│   ├── runbooks/
│   └── security/
│
├── tests/
│   ├── integration/
│   ├── e2e/
│   ├── architecture/
│   └── security/
│
├── turbo.json
├── pnpm-workspace.yaml
├── package.json
└── tsconfig.base.json
```

---

# 4. DEPENDENCY RULES

These dependency directions are mandatory.

```text
apps/*
   ↓

application services
   ↓

domain
```

Infrastructure dependencies point inward through interfaces.

```text
runtime-openai
        ↓ implements
agent-runtime
        ↓
domain contracts
```

Forbidden:

```text
domain → OpenAI SDK

domain → Temporal SDK

domain → NestJS

domain → Auth0

domain → AWS SDK
```

The `domain` package MUST compile with no web framework, database client, model SDK, Temporal SDK or cloud dependency.

---

# 5. TYPE RULES

Strict TypeScript SHALL be enabled.

```json
{
  "compilerOptions": {
    "strict": true,
    "noUncheckedIndexedAccess": true,
    "exactOptionalPropertyTypes": true,
    "noImplicitOverride": true,
    "noFallthroughCasesInSwitch": true,
    "useUnknownInCatchVariables": true,
    "noImplicitReturns": true
  }
}
```

`any` is forbidden in domain, policy, tool gateway and public API contracts.

External payloads enter as:

```typescript
unknown
```

and MUST be validated before use.

---

# 6. IDENTITY TYPES

Primitive strings SHALL NOT be freely interchanged as domain identifiers.

```typescript
export type Brand<T, B extends string> =
  T & { readonly __brand: B };

export type OrganisationId =
  Brand<string, "OrganisationId">;

export type ProjectId =
  Brand<string, "ProjectId">;

export type TaskId =
  Brand<string, "TaskId">;

export type AgentId =
  Brand<string, "AgentId">;

export type RoleSpecId =
  Brand<string, "RoleSpecId">;

export type RoleVersionId =
  Brand<string, "RoleVersionId">;

export type AgentRunId =
  Brand<string, "AgentRunId">;

export type WorkflowRunId =
  Brand<string, "WorkflowRunId">;

export type ApprovalId =
  Brand<string, "ApprovalId">;

export type ToolActionId =
  Brand<string, "ToolActionId">;
```

UUIDv7 SHOULD be used for new identifiers.

---

# 7. POSTGRESQL DATABASE ORGANISATION

PostgreSQL is the system of record.

Logical schemas:

```sql
CREATE SCHEMA IF NOT EXISTS identity;
CREATE SCHEMA IF NOT EXISTS org;
CREATE SCHEMA IF NOT EXISTS governance;
CREATE SCHEMA IF NOT EXISTS roles;
CREATE SCHEMA IF NOT EXISTS work;
CREATE SCHEMA IF NOT EXISTS agents;
CREATE SCHEMA IF NOT EXISTS tools;
CREATE SCHEMA IF NOT EXISTS memory;
CREATE SCHEMA IF NOT EXISTS relationships;
CREATE SCHEMA IF NOT EXISTS finance;
CREATE SCHEMA IF NOT EXISTS events;
CREATE SCHEMA IF NOT EXISTS audit;
```

Required extensions:

```sql
CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS citext;
```

---

# 8. COMMON DATABASE RULES

Every mutable table SHALL contain:

```sql
created_at timestamptz NOT NULL DEFAULT now(),
updated_at timestamptz NOT NULL DEFAULT now(),
version integer NOT NULL DEFAULT 1
```

Every tenant-scoped table SHALL contain:

```sql
organisation_id uuid NOT NULL
```

Foreign keys SHALL use explicit deletion semantics.

Core historical records SHOULD use:

```text
ON DELETE RESTRICT
```

rather than cascading deletion.

---

# 9. ORGANISATION TABLE

```sql
CREATE TABLE org.organisations (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    name text NOT NULL,
    slug citext NOT NULL UNIQUE,

    status text NOT NULL
      CHECK (
        status IN (
          'ACTIVE',
          'PAUSED',
          'SUSPENDED',
          'ARCHIVED'
        )
      ),

    default_autonomy_level text NOT NULL
      CHECK (
        default_autonomy_level IN (
          'GUIDED',
          'ASSISTED',
          'AUTONOMOUS'
        )
      ),

    active_constitution_version_id uuid NULL,

    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),

    version integer NOT NULL DEFAULT 1
);
```

---

# 10. USERS AND MEMBERSHIP

```sql
CREATE TABLE identity.users (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    auth_subject text NOT NULL UNIQUE,

    email citext NOT NULL,
    display_name text,

    status text NOT NULL
      CHECK (
        status IN ('ACTIVE', 'DISABLED')
      ),

    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),

    version integer NOT NULL DEFAULT 1
);
```

```sql
CREATE TABLE org.memberships (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    organisation_id uuid NOT NULL
      REFERENCES org.organisations(id)
      ON DELETE RESTRICT,

    user_id uuid NOT NULL
      REFERENCES identity.users(id)
      ON DELETE RESTRICT,

    role text NOT NULL
      CHECK (
        role IN (
          'OWNER',
          'ADMIN',
          'EXECUTIVE',
          'MEMBER',
          'OBSERVER',
          'DEVELOPER'
        )
      ),

    status text NOT NULL
      CHECK (
        status IN (
          'ACTIVE',
          'INVITED',
          'DISABLED'
        )
      ),

    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),

    version integer NOT NULL DEFAULT 1,

    UNIQUE (organisation_id, user_id)
);
```

---

# 11. DEPARTMENTS

```sql
CREATE TABLE org.departments (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    organisation_id uuid NOT NULL
      REFERENCES org.organisations(id)
      ON DELETE RESTRICT,

    parent_department_id uuid NULL
      REFERENCES org.departments(id)
      ON DELETE RESTRICT,

    code text NOT NULL,
    name text NOT NULL,
    purpose text,

    status text NOT NULL
      CHECK (
        status IN (
          'ACTIVE',
          'INACTIVE'
        )
      ),

    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),

    version integer NOT NULL DEFAULT 1,

    UNIQUE (organisation_id, code)
);
```

---

# 12. COMPANY CONSTITUTION

```sql
CREATE TABLE governance.constitutions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    organisation_id uuid NOT NULL
      REFERENCES org.organisations(id)
      ON DELETE RESTRICT,

    version integer NOT NULL,

    status text NOT NULL
      CHECK (
        status IN (
          'DRAFT',
          'ACTIVE',
          'RETIRED'
        )
      ),

    purpose text NOT NULL,

    document jsonb NOT NULL,

    document_hash text NOT NULL,

    supersedes_id uuid NULL
      REFERENCES governance.constitutions(id)
      ON DELETE RESTRICT,

    created_by_actor_type text NOT NULL,
    created_by_actor_id uuid NULL,

    effective_from timestamptz,

    created_at timestamptz NOT NULL DEFAULT now(),

    UNIQUE (organisation_id, version)
);
```

Activated Constitutions SHALL be immutable at the application layer.

---

# 13. ROLE SPECIFICATIONS

```sql
CREATE TABLE roles.role_specs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    organisation_id uuid NOT NULL
      REFERENCES org.organisations(id)
      ON DELETE RESTRICT,

    role_key text NOT NULL,

    display_name text NOT NULL,

    category text NOT NULL
      CHECK (
        category IN (
          'EXECUTIVE',
          'MANAGER',
          'SPECIALIST',
          'REVIEWER',
          'SERVICE'
        )
      ),

    description text NOT NULL,

    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),

    version integer NOT NULL DEFAULT 1,

    UNIQUE (organisation_id, role_key)
);
```

---

# 14. ROLE VERSIONS

```sql
CREATE TABLE roles.role_versions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    organisation_id uuid NOT NULL
      REFERENCES org.organisations(id)
      ON DELETE RESTRICT,

    role_spec_id uuid NOT NULL
      REFERENCES roles.role_specs(id)
      ON DELETE RESTRICT,

    role_version integer NOT NULL,

    status text NOT NULL
      CHECK (
        status IN (
          'DRAFT',
          'ACTIVE',
          'RETIRED'
        )
      ),

    specification jsonb NOT NULL,

    schema_version text NOT NULL,

    specification_hash text NOT NULL,

    supersedes_id uuid NULL
      REFERENCES roles.role_versions(id)
      ON DELETE RESTRICT,

    created_by_actor_type text NOT NULL,
    created_by_actor_id uuid NULL,

    effective_from timestamptz,

    created_at timestamptz NOT NULL DEFAULT now(),

    UNIQUE (role_spec_id, role_version)
);
```

---

# 15. AGENT INSTANCES

```sql
CREATE TABLE agents.instances (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    organisation_id uuid NOT NULL
      REFERENCES org.organisations(id)
      ON DELETE RESTRICT,

    role_version_id uuid NOT NULL
      REFERENCES roles.role_versions(id)
      ON DELETE RESTRICT,

    display_name text NOT NULL,

    manager_agent_id uuid NULL
      REFERENCES agents.instances(id)
      ON DELETE RESTRICT,

    department_id uuid NULL
      REFERENCES org.departments(id)
      ON DELETE RESTRICT,

    project_id uuid NULL,

    employment_type text NOT NULL
      CHECK (
        employment_type IN (
          'PERMANENT',
          'PROJECT',
          'TEMPORARY'
        )
      ),

    status text NOT NULL
      CHECK (
        status IN (
          'AVAILABLE',
          'WORKING',
          'WAITING',
          'NEEDS_HUMAN',
          'PAUSED',
          'ERROR',
          'RETIRED'
        )
      ),

    autonomy_level text NOT NULL
      CHECK (
        autonomy_level IN (
          'GUIDED',
          'ASSISTED',
          'AUTONOMOUS'
        )
      ),

    runtime_profile_key text NOT NULL,

    current_task_id uuid NULL,

    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),

    retired_at timestamptz,

    version integer NOT NULL DEFAULT 1
);
```

Project and task foreign keys SHALL be added after their tables are defined.

---

# 16. PROJECTS

```sql
CREATE TABLE work.projects (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    organisation_id uuid NOT NULL
      REFERENCES org.organisations(id)
      ON DELETE RESTRICT,

    code text NOT NULL,
    name text NOT NULL,

    objective text NOT NULL,
    description text,

    executive_sponsor_agent_id uuid NULL
      REFERENCES agents.instances(id)
      ON DELETE RESTRICT,

    lead_agent_id uuid NULL
      REFERENCES agents.instances(id)
      ON DELETE RESTRICT,

    status text NOT NULL
      CHECK (
        status IN (
          'DRAFT',
          'PLANNING',
          'ACTIVE',
          'BLOCKED',
          'PAUSED',
          'REVIEW',
          'COMPLETED',
          'CANCELLED',
          'ARCHIVED'
        )
      ),

    priority text NOT NULL
      CHECK (
        priority IN (
          'LOW',
          'NORMAL',
          'HIGH',
          'CRITICAL'
        )
      ),

    risk_level text NOT NULL
      CHECK (
        risk_level IN (
          'LOW',
          'MODERATE',
          'HIGH',
          'CRITICAL'
        )
      ),

    autonomy_level text NOT NULL
      CHECK (
        autonomy_level IN (
          'GUIDED',
          'ASSISTED',
          'AUTONOMOUS'
        )
      ),

    success_criteria jsonb NOT NULL
      DEFAULT '[]'::jsonb,

    start_at timestamptz,
    target_at timestamptz,

    created_by_actor_type text NOT NULL,
    created_by_actor_id uuid NULL,

    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),

    version integer NOT NULL DEFAULT 1,

    UNIQUE (organisation_id, code)
);
```

---

# 17. PROJECT MEMBERS

```sql
CREATE TABLE work.project_members (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    organisation_id uuid NOT NULL,

    project_id uuid NOT NULL
      REFERENCES work.projects(id)
      ON DELETE RESTRICT,

    actor_type text NOT NULL
      CHECK (
        actor_type IN (
          'HUMAN',
          'AGENT'
        )
      ),

    actor_id uuid NOT NULL,

    project_role text NOT NULL
      CHECK (
        project_role IN (
          'SPONSOR',
          'LEAD',
          'CONTRIBUTOR',
          'REVIEWER',
          'OBSERVER'
        )
      ),

    joined_at timestamptz NOT NULL DEFAULT now(),
    removed_at timestamptz,

    UNIQUE (
      project_id,
      actor_type,
      actor_id
    )
);
```

---

# 18. GOALS

```sql
CREATE TABLE work.goals (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    organisation_id uuid NOT NULL,

    project_id uuid NULL
      REFERENCES work.projects(id)
      ON DELETE RESTRICT,

    parent_goal_id uuid NULL
      REFERENCES work.goals(id)
      ON DELETE RESTRICT,

    scope text NOT NULL
      CHECK (
        scope IN (
          'ORGANISATION',
          'DEPARTMENT',
          'PROJECT',
          'TEAM'
        )
      ),

    title text NOT NULL,
    description text NOT NULL,

    status text NOT NULL
      CHECK (
        status IN (
          'PLANNED',
          'ACTIVE',
          'ACHIEVED',
          'FAILED',
          'CANCELLED'
        )
      ),

    owner_actor_type text NOT NULL,
    owner_actor_id uuid NOT NULL,

    success_measures jsonb NOT NULL
      DEFAULT '[]'::jsonb,

    target_at timestamptz,

    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),

    version integer NOT NULL DEFAULT 1
);
```

---

# 19. TASKS

```sql
CREATE TABLE work.tasks (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    organisation_id uuid NOT NULL,

    project_id uuid NULL
      REFERENCES work.projects(id)
      ON DELETE RESTRICT,

    goal_id uuid NULL
      REFERENCES work.goals(id)
      ON DELETE RESTRICT,

    parent_task_id uuid NULL
      REFERENCES work.tasks(id)
      ON DELETE RESTRICT,

    title text NOT NULL,
    description text NOT NULL,

    requested_by_actor_type text NOT NULL,
    requested_by_actor_id uuid NULL,

    assigned_to_actor_type text NULL,
    assigned_to_actor_id uuid NULL,

    status text NOT NULL
      CHECK (
        status IN (
          'BACKLOG',
          'READY',
          'ASSIGNED',
          'RUNNING',
          'WAITING',
          'WAITING_APPROVAL',
          'BLOCKED',
          'REVIEW',
          'COMPLETED',
          'FAILED',
          'CANCELLED'
        )
      ),

    priority text NOT NULL
      CHECK (
        priority IN (
          'LOW',
          'NORMAL',
          'HIGH',
          'CRITICAL'
        )
      ),

    risk_level text NOT NULL
      CHECK (
        risk_level IN (
          'LOW',
          'MODERATE',
          'HIGH',
          'CRITICAL'
        )
      ),

    expected_output_schema text,
    output_artifact_id uuid,

    due_at timestamptz,

    started_at timestamptz,
    completed_at timestamptz,

    failure_code text,
    failure_reason text,

    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),

    version integer NOT NULL DEFAULT 1
);
```

---

# 20. TASK DEPENDENCIES

```sql
CREATE TABLE work.task_dependencies (
    organisation_id uuid NOT NULL,

    predecessor_task_id uuid NOT NULL
      REFERENCES work.tasks(id)
      ON DELETE RESTRICT,

    successor_task_id uuid NOT NULL
      REFERENCES work.tasks(id)
      ON DELETE RESTRICT,

    dependency_type text NOT NULL
      CHECK (
        dependency_type IN (
          'BLOCKS',
          'REQUIRES_OUTPUT',
          'REQUIRES_APPROVAL'
        )
      ),

    PRIMARY KEY (
      predecessor_task_id,
      successor_task_id
    ),

    CHECK (
      predecessor_task_id <> successor_task_id
    )
);
```

Application validation MUST reject indirect cycles.

---

# 21. DECISIONS

```sql
CREATE TABLE work.decisions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    organisation_id uuid NOT NULL,

    project_id uuid NULL
      REFERENCES work.projects(id)
      ON DELETE RESTRICT,

    task_id uuid NULL
      REFERENCES work.tasks(id)
      ON DELETE RESTRICT,

    title text NOT NULL,

    decision text NOT NULL,
    rationale text NOT NULL,

    alternatives jsonb NOT NULL
      DEFAULT '[]'::jsonb,

    evidence_refs jsonb NOT NULL
      DEFAULT '[]'::jsonb,

    assumptions jsonb NOT NULL
      DEFAULT '[]'::jsonb,

    confidence numeric(5,4)
      CHECK (
        confidence IS NULL
        OR (
          confidence >= 0
          AND confidence <= 1
        )
      ),

    expected_outcome text,
    actual_outcome text,

    made_by_actor_type text NOT NULL,
    made_by_actor_id uuid NULL,

    supersedes_decision_id uuid NULL
      REFERENCES work.decisions(id)
      ON DELETE RESTRICT,

    created_at timestamptz NOT NULL DEFAULT now()
);
```

Decisions SHALL be append-only.

---

# 22. OPPORTUNITIES

```sql
CREATE TABLE work.opportunities (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    organisation_id uuid NOT NULL,

    project_id uuid NULL
      REFERENCES work.projects(id)
      ON DELETE RESTRICT,

    title text NOT NULL,
    description text NOT NULL,

    opportunity_type text NOT NULL
      CHECK (
        opportunity_type IN (
          'REVENUE',
          'PARTNERSHIP',
          'COST_REDUCTION',
          'INVESTMENT',
          'PRODUCT',
          'MARKET',
          'OTHER'
        )
      ),

    stage text NOT NULL
      CHECK (
        stage IN (
          'DISCOVERED',
          'QUALIFYING',
          'QUALIFIED',
          'PURSUING',
          'NEGOTIATING',
          'WON',
          'LOST',
          'ARCHIVED'
        )
      ),

    estimated_value_minor bigint,
    estimated_value_currency char(3),

    confidence numeric(5,4),

    owner_actor_type text NOT NULL,
    owner_actor_id uuid NOT NULL,

    evidence_refs jsonb NOT NULL
      DEFAULT '[]'::jsonb,

    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),

    version integer NOT NULL DEFAULT 1
);
```

---

# 23. AGENT RUNS

```sql
CREATE TABLE agents.runs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    organisation_id uuid NOT NULL,

    agent_instance_id uuid NOT NULL
      REFERENCES agents.instances(id)
      ON DELETE RESTRICT,

    role_version_id uuid NOT NULL
      REFERENCES roles.role_versions(id)
      ON DELETE RESTRICT,

    project_id uuid NULL
      REFERENCES work.projects(id)
      ON DELETE RESTRICT,

    task_id uuid NULL
      REFERENCES work.tasks(id)
      ON DELETE RESTRICT,

    workflow_run_id uuid NULL,

    runtime_provider text NOT NULL,
    runtime_model text NOT NULL,

    status text NOT NULL
      CHECK (
        status IN (
          'QUEUED',
          'RUNNING',
          'WAITING_TOOL',
          'WAITING_APPROVAL',
          'COMPLETED',
          'FAILED',
          'CANCELLED'
        )
      ),

    context_snapshot jsonb NOT NULL,

    authority_manifest jsonb NOT NULL,
    authority_manifest_hash text NOT NULL,

    output jsonb,

    usage jsonb,

    failure_code text,

    created_at timestamptz NOT NULL DEFAULT now(),
    started_at timestamptz,
    completed_at timestamptz
);
```

---

# 24. CAPABILITY REGISTRY

```sql
CREATE TABLE tools.capabilities (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    capability_key text NOT NULL UNIQUE,

    name text NOT NULL,
    description text NOT NULL,

    category text NOT NULL,

    risk_class text NOT NULL
      CHECK (
        risk_class IN (
          'R0',
          'R1',
          'R2',
          'R3'
        )
      ),

    input_schema jsonb NOT NULL,
    output_schema jsonb NOT NULL,

    enabled boolean NOT NULL DEFAULT true,

    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),

    version integer NOT NULL DEFAULT 1
);
```

---

# 25. TOOL CONNECTIONS

```sql
CREATE TABLE tools.connections (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    organisation_id uuid NOT NULL,

    provider_key text NOT NULL,
    display_name text NOT NULL,

    supported_capabilities text[] NOT NULL,

    credential_reference text NOT NULL,

    status text NOT NULL
      CHECK (
        status IN (
          'ACTIVE',
          'EXPIRED',
          'REVOKED',
          'ERROR'
        )
      ),

    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),

    version integer NOT NULL DEFAULT 1
);
```

`credential_reference` contains an opaque secret-manager reference.

It MUST NOT contain credentials.

---

# 26. TOOL ACTION REQUESTS

```sql
CREATE TABLE tools.action_requests (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    organisation_id uuid NOT NULL,

    project_id uuid NULL,
    task_id uuid NULL,
    agent_run_id uuid NULL,

    requested_by_actor_type text NOT NULL,
    requested_by_actor_id uuid NULL,

    capability_key text NOT NULL,

    input_payload jsonb NOT NULL,

    payload_hash text NOT NULL,

    reason text NOT NULL,

    idempotency_key text NOT NULL,

    state text NOT NULL
      CHECK (
        state IN (
          'REQUESTED',
          'EVALUATING',
          'DENIED',
          'AWAITING_APPROVAL',
          'AUTHORISED',
          'EXECUTING',
          'SUCCEEDED',
          'FAILED',
          'UNKNOWN',
          'CANCELLED',
          'EXPIRED'
        )
      ),

    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),

    version integer NOT NULL DEFAULT 1,

    UNIQUE (
      organisation_id,
      idempotency_key
    )
);
```

---

# 27. TOOL RESULTS

```sql
CREATE TABLE tools.action_results (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    organisation_id uuid NOT NULL,

    action_request_id uuid NOT NULL
      REFERENCES tools.action_requests(id)
      ON DELETE RESTRICT,

    status text NOT NULL
      CHECK (
        status IN (
          'SUCCEEDED',
          'FAILED',
          'PARTIALLY_SUCCEEDED',
          'UNKNOWN'
        )
      ),

    output jsonb,

    external_reference text,

    provider_metadata jsonb,

    error jsonb,

    started_at timestamptz NOT NULL,
    completed_at timestamptz NOT NULL,

    UNIQUE (action_request_id)
);
```

---

# 28. APPROVALS

```sql
CREATE TABLE governance.approvals (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    organisation_id uuid NOT NULL,

    action_request_id uuid NULL
      REFERENCES tools.action_requests(id)
      ON DELETE RESTRICT,

    requested_by_actor_type text NOT NULL,
    requested_by_actor_id uuid NULL,

    risk_class text NOT NULL,

    title text NOT NULL,
    summary text NOT NULL,
    consequence text,

    payload_hash text NOT NULL,

    approver_policy jsonb NOT NULL,

    status text NOT NULL
      CHECK (
        status IN (
          'PENDING',
          'APPROVED',
          'REJECTED',
          'EXPIRED',
          'CANCELLED'
        )
      ),

    expires_at timestamptz,

    resolved_by_actor_type text,
    resolved_by_actor_id uuid,

    resolved_at timestamptz,

    rejection_reason text,

    created_at timestamptz NOT NULL DEFAULT now()
);
```

Approval becomes invalid if:

```text
approval.payload_hash
!=
current_action.payload_hash
```

---

# 29. MEMORY

```sql
CREATE TABLE memory.records (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    organisation_id uuid NOT NULL,

    project_id uuid NULL
      REFERENCES work.projects(id)
      ON DELETE RESTRICT,

    memory_type text NOT NULL
      CHECK (
        memory_type IN (
          'SEMANTIC',
          'EPISODIC',
          'DECISION',
          'PROCEDURAL',
          'RELATIONSHIP'
        )
      ),

    title text,
    content text NOT NULL,

    source_refs jsonb NOT NULL
      DEFAULT '[]'::jsonb,

    confidence numeric(5,4),

    classification text NOT NULL
      CHECK (
        classification IN (
          'PUBLIC',
          'INTERNAL',
          'CONFIDENTIAL',
          'RESTRICTED'
        )
      ),

    valid_from timestamptz,
    valid_until timestamptz,

    created_by_actor_type text NOT NULL,
    created_by_actor_id uuid NULL,

    created_at timestamptz NOT NULL DEFAULT now()
);
```

---

# 30. DOCUMENT STORAGE

```sql
CREATE TABLE memory.documents (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    organisation_id uuid NOT NULL,

    project_id uuid NULL,

    title text NOT NULL,

    classification text NOT NULL,

    current_version_id uuid NULL,

    created_by_actor_type text NOT NULL,
    created_by_actor_id uuid NULL,

    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),

    version integer NOT NULL DEFAULT 1
);
```

```sql
CREATE TABLE memory.document_versions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    organisation_id uuid NOT NULL,

    document_id uuid NOT NULL
      REFERENCES memory.documents(id)
      ON DELETE RESTRICT,

    document_version integer NOT NULL,

    object_storage_key text NOT NULL,

    sha256 text NOT NULL,

    mime_type text NOT NULL,
    file_size_bytes bigint NOT NULL,

    extracted_text text,

    created_by_actor_type text NOT NULL,
    created_by_actor_id uuid NULL,

    created_at timestamptz NOT NULL DEFAULT now(),

    UNIQUE (
      document_id,
      document_version
    )
);
```

---

# 31. VECTOR CHUNKS

The MVP SHALL standardise on one embedding dimension per deployment.

```sql
CREATE TABLE memory.document_chunks (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    organisation_id uuid NOT NULL,

    document_version_id uuid NOT NULL
      REFERENCES memory.document_versions(id)
      ON DELETE CASCADE,

    chunk_index integer NOT NULL,

    content text NOT NULL,

    embedding_model text NOT NULL,

    embedding vector(3072),

    metadata jsonb NOT NULL
      DEFAULT '{}'::jsonb,

    created_at timestamptz NOT NULL DEFAULT now(),

    UNIQUE (
      document_version_id,
      chunk_index
    )
);
```

Indexes:

```sql
CREATE INDEX document_chunks_embedding_hnsw
ON memory.document_chunks
USING hnsw (embedding vector_cosine_ops);
```

---

# 32. RELATIONSHIP DATA

```sql
CREATE TABLE relationships.organisations (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    organisation_id uuid NOT NULL,

    legal_name text NOT NULL,
    trading_name text,
    website text,
    category text,

    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);
```

```sql
CREATE TABLE relationships.contacts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    organisation_id uuid NOT NULL,

    external_organisation_id uuid NULL
      REFERENCES relationships.organisations(id)
      ON DELETE RESTRICT,

    first_name text,
    last_name text,
    job_title text,

    email citext,
    phone text,

    source text,

    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);
```

```sql
CREATE TABLE relationships.interactions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    organisation_id uuid NOT NULL,

    project_id uuid NULL,

    contact_id uuid NULL,

    external_organisation_id uuid NULL,

    interaction_type text NOT NULL,

    direction text NOT NULL,

    occurred_at timestamptz NOT NULL,

    summary text NOT NULL,

    actor_type text NOT NULL,
    actor_id uuid NULL,

    source_artifact_id uuid,

    created_at timestamptz NOT NULL DEFAULT now()
);
```

---

# 33. BUDGETS

```sql
CREATE TABLE finance.budgets (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    organisation_id uuid NOT NULL,

    scope_type text NOT NULL,
    scope_id uuid NOT NULL,

    currency char(3) NOT NULL,

    hard_limit_minor bigint NOT NULL,

    soft_limit_minor bigint,

    spent_minor bigint NOT NULL DEFAULT 0,

    reserved_minor bigint NOT NULL DEFAULT 0,

    period text NOT NULL,

    status text NOT NULL
      CHECK (
        status IN (
          'ACTIVE',
          'EXHAUSTED',
          'PAUSED'
        )
      ),

    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),

    version integer NOT NULL DEFAULT 1
);
```

Money MUST be represented in integer minor units.

---

# 34. BUDGET LEDGER

```sql
CREATE TABLE finance.budget_entries (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    organisation_id uuid NOT NULL,

    budget_id uuid NOT NULL
      REFERENCES finance.budgets(id)
      ON DELETE RESTRICT,

    entry_type text NOT NULL
      CHECK (
        entry_type IN (
          'RESERVE',
          'RELEASE',
          'SETTLE',
          'ADJUST'
        )
      ),

    amount_minor bigint NOT NULL,

    action_request_id uuid NULL,

    description text NOT NULL,

    created_at timestamptz NOT NULL DEFAULT now()
);
```

Balances MUST be derived and transactionally protected.

---

# 35. AUDIT LOG

```sql
CREATE TABLE audit.events (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    organisation_id uuid NOT NULL,

    actor_type text NOT NULL,
    actor_id uuid NULL,

    action text NOT NULL,

    resource_type text NOT NULL,
    resource_id uuid NULL,

    request_id uuid,
    workflow_run_id uuid,
    agent_run_id uuid,

    metadata jsonb NOT NULL
      DEFAULT '{}'::jsonb,

    occurred_at timestamptz NOT NULL DEFAULT now()
);
```

Application roles SHALL have:

```text
INSERT
SELECT
```

but not:

```text
UPDATE
DELETE
```

on audit records.

---

# 36. TRANSACTIONAL OUTBOX

```sql
CREATE TABLE events.outbox (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    organisation_id uuid NOT NULL,

    event_type text NOT NULL,
    event_version integer NOT NULL,

    aggregate_type text NOT NULL,
    aggregate_id uuid NOT NULL,

    payload jsonb NOT NULL,

    actor jsonb NOT NULL,

    correlation_id uuid,
    causation_id uuid,

    occurred_at timestamptz NOT NULL,

    published_at timestamptz NULL,

    attempts integer NOT NULL DEFAULT 0,

    created_at timestamptz NOT NULL DEFAULT now()
);
```

Index:

```sql
CREATE INDEX outbox_unpublished_idx
ON events.outbox(created_at)
WHERE published_at IS NULL;
```

---

# 37. TENANT RLS

The API SHALL set:

```sql
SET LOCAL app.organisation_id = '<uuid>';
```

Helper:

```sql
CREATE FUNCTION org.current_organisation_id()
RETURNS uuid
LANGUAGE sql
STABLE
AS $$
  SELECT NULLIF(
    current_setting(
      'app.organisation_id',
      true
    ),
    ''
  )::uuid
$$;
```

For every organisation-scoped table:

```sql
ALTER TABLE work.projects
ENABLE ROW LEVEL SECURITY;
```

```sql
CREATE POLICY projects_tenant_isolation
ON work.projects
USING (
  organisation_id =
  org.current_organisation_id()
)
WITH CHECK (
  organisation_id =
  org.current_organisation_id()
);
```

Equivalent policies SHALL exist for every tenant-scoped table.

Automated architecture tests SHALL fail if a new tenant table lacks RLS.

---

# 38. INDEXING BASELINE

At minimum:

```sql
CREATE INDEX project_org_status_idx
ON work.projects (
  organisation_id,
  status
);

CREATE INDEX task_project_status_idx
ON work.tasks (
  project_id,
  status
);

CREATE INDEX task_assignee_status_idx
ON work.tasks (
  organisation_id,
  assigned_to_actor_id,
  status
);

CREATE INDEX agent_org_status_idx
ON agents.instances (
  organisation_id,
  status
);

CREATE INDEX approval_pending_idx
ON governance.approvals (
  organisation_id,
  created_at
)
WHERE status = 'PENDING';

CREATE INDEX audit_org_time_idx
ON audit.events (
  organisation_id,
  occurred_at DESC
);
```

---

# 39. OPTIMISTIC CONCURRENCY

Mutations to versioned entities SHALL use:

```sql
UPDATE work.projects
SET
  status = $1,
  updated_at = now(),
  version = version + 1
WHERE id = $2
  AND version = $3;
```

If affected row count is zero:

```text
409 CONFLICT
```

shall be returned.

---

# 40. DOMAIN COMMAND PATTERN

Application services accept explicit commands.

Example:

```typescript
export interface CreateProjectCommand {
  organisationId: OrganisationId;
  actor: ActorRef;

  name: string;
  objective: string;

  priority: Priority;
  riskLevel: RiskLevel;
  autonomyLevel: AutonomyLevel;
}
```

Handler:

```typescript
export interface CommandHandler<
  TCommand,
  TResult
> {
  execute(
    command: TCommand
  ): Promise<TResult>;
}
```

Generic repository mutation APIs are forbidden.

---

# 41. ROLE SPEC JSON SCHEMA

Role specifications SHALL validate against JSON Schema Draft 2020-12.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://genesis.local/schema/role-version.v1.json",

  "title": "Genesis Role Version",

  "type": "object",

  "additionalProperties": false,

  "required": [
    "schemaVersion",
    "identity",
    "mission",
    "scope",
    "responsibilities",
    "objectives",
    "reporting",
    "delegation",
    "capabilities",
    "authority",
    "approvals",
    "budget",
    "knowledge",
    "communication",
    "escalation",
    "operatingPrinciples",
    "prohibitedActions",
    "runtime",
    "outputRequirements"
  ],

  "properties": {
    "schemaVersion": {
      "const": "1.0"
    },

    "identity": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "title",
        "organisationalPurpose"
      ],
      "properties": {
        "title": {
          "type": "string",
          "minLength": 1
        },
        "shortTitle": {
          "type": "string"
        },
        "organisationalPurpose": {
          "type": "string",
          "minLength": 1
        }
      }
    },

    "mission": {
      "type": "string",
      "minLength": 1
    },

    "scope": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "organisationWide",
        "projectBound",
        "dataClassifications"
      ],
      "properties": {
        "organisationWide": {
          "type": "boolean"
        },
        "projectBound": {
          "type": "boolean"
        },
        "allowedDepartmentIds": {
          "type": "array",
          "items": {
            "type": "string",
            "format": "uuid"
          }
        },
        "allowedProjectTypes": {
          "type": "array",
          "items": {
            "type": "string"
          }
        },
        "dataClassifications": {
          "type": "array",
          "uniqueItems": true,
          "items": {
            "enum": [
              "PUBLIC",
              "INTERNAL",
              "CONFIDENTIAL",
              "RESTRICTED"
            ]
          }
        }
      }
    },

    "responsibilities": {
      "type": "array",
      "minItems": 1,
      "items": {
        "$ref": "#/$defs/responsibility"
      }
    },

    "objectives": {
      "type": "array",
      "items": {
        "$ref": "#/$defs/objective"
      }
    },

    "reporting": {
      "$ref": "#/$defs/reporting"
    },

    "delegation": {
      "$ref": "#/$defs/delegation"
    },

    "capabilities": {
      "type": "array",
      "items": {
        "$ref": "#/$defs/capabilityGrant"
      }
    },

    "authority": {
      "$ref": "#/$defs/authority"
    },

    "approvals": {
      "type": "array",
      "items": {
        "$ref": "#/$defs/approval"
      }
    },

    "budget": {
      "$ref": "#/$defs/budget"
    },

    "knowledge": {
      "$ref": "#/$defs/knowledge"
    },

    "communication": {
      "$ref": "#/$defs/communication"
    },

    "escalation": {
      "$ref": "#/$defs/escalation"
    },

    "operatingPrinciples": {
      "type": "array",
      "items": {
        "type": "string"
      }
    },

    "prohibitedActions": {
      "type": "array",
      "items": {
        "$ref": "#/$defs/prohibitedAction"
      }
    },

    "runtime": {
      "$ref": "#/$defs/runtime"
    },

    "outputRequirements": {
      "$ref": "#/$defs/output"
    }
  },

  "$defs": {
    "responsibility": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "key",
        "description",
        "mandatory",
        "priority"
      ],
      "properties": {
        "key": {
          "type": "string"
        },
        "description": {
          "type": "string"
        },
        "mandatory": {
          "type": "boolean"
        },
        "priority": {
          "enum": [
            "PRIMARY",
            "SECONDARY",
            "ADVISORY"
          ]
        }
      }
    },

    "objective": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "key",
        "description",
        "priorityWeight"
      ],
      "properties": {
        "key": {
          "type": "string"
        },
        "description": {
          "type": "string"
        },
        "priorityWeight": {
          "type": "number",
          "minimum": 0
        }
      }
    },

    "reporting": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "mayReportDirectlyToHuman",
        "progressCadence",
        "escalateFailures",
        "escalateMaterialRisk"
      ],
      "properties": {
        "defaultManagerRoleKey": {
          "type": "string"
        },
        "mayReportDirectlyToHuman": {
          "type": "boolean"
        },
        "progressCadence": {
          "enum": [
            "EVENT_DRIVEN",
            "DAILY",
            "WEEKLY",
            "PROJECT_MILESTONE"
          ]
        },
        "escalateFailures": {
          "type": "boolean"
        },
        "escalateMaterialRisk": {
          "type": "boolean"
        }
      }
    },

    "delegation": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "canDelegate",
        "maximumDepth",
        "allowedChildRoleKeys",
        "mayCreateTemporaryRoles",
        "requiresApprovalForNewRole",
        "mayReDelegate"
      ],
      "properties": {
        "canDelegate": {
          "type": "boolean"
        },
        "maximumDepth": {
          "type": "integer",
          "minimum": 0,
          "maximum": 8
        },
        "maximumActiveSubordinates": {
          "type": "integer",
          "minimum": 0
        },
        "allowedChildRoleKeys": {
          "type": "array",
          "uniqueItems": true,
          "items": {
            "type": "string"
          }
        },
        "mayCreateTemporaryRoles": {
          "type": "boolean"
        },
        "requiresApprovalForNewRole": {
          "type": "boolean"
        },
        "mayReDelegate": {
          "type": "boolean"
        }
      }
    },

    "capabilityGrant": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "capabilityKey",
        "effect",
        "executionMode"
      ],
      "properties": {
        "capabilityKey": {
          "type": "string"
        },
        "effect": {
          "enum": [
            "ALLOW",
            "DENY"
          ]
        },
        "executionMode": {
          "enum": [
            "AUTO",
            "APPROVAL_REQUIRED",
            "PREPARE_ONLY"
          ]
        },
        "limits": {
          "type": "object"
        },
        "conditions": {
          "type": "array",
          "items": {
            "type": "object"
          }
        }
      }
    },

    "authority": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "mayCreateProject",
        "mayPauseProject",
        "mayCancelProject",
        "mayCreateTask",
        "mayAssignTask",
        "mayInstantiateAgent",
        "mayRetireAgent",
        "mayChangeWorkflow",
        "mayRepresentOrganisationExternally"
      ],
      "properties": {
        "mayCreateProject": {
          "type": "boolean"
        },
        "mayPauseProject": {
          "type": "boolean"
        },
        "mayCancelProject": {
          "type": "boolean"
        },
        "mayCreateTask": {
          "type": "boolean"
        },
        "mayAssignTask": {
          "type": "boolean"
        },
        "mayInstantiateAgent": {
          "type": "boolean"
        },
        "mayRetireAgent": {
          "type": "boolean"
        },
        "mayChangeWorkflow": {
          "type": "boolean"
        },
        "mayRepresentOrganisationExternally": {
          "type": "boolean"
        }
      }
    },

    "approval": {
      "type": "object"
    },

    "budget": {
      "type": "object"
    },

    "knowledge": {
      "type": "object"
    },

    "communication": {
      "type": "object"
    },

    "escalation": {
      "type": "object"
    },

    "prohibitedAction": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "key",
        "description",
        "absolute"
      ],
      "properties": {
        "key": {
          "type": "string"
        },
        "description": {
          "type": "string"
        },
        "absolute": {
          "type": "boolean"
        }
      }
    },

    "runtime": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "allowedProviders",
        "preferredCapabilityClass",
        "fallbackAllowed"
      ],
      "properties": {
        "allowedProviders": {
          "type": "array",
          "minItems": 1,
          "items": {
            "type": "string"
          }
        },
        "preferredCapabilityClass": {
          "enum": [
            "FAST",
            "BALANCED",
            "DEEP_REASONING",
            "CODING",
            "RESEARCH"
          ]
        },
        "maximumRunSeconds": {
          "type": "integer",
          "minimum": 1
        },
        "maximumToolCalls": {
          "type": "integer",
          "minimum": 0
        },
        "fallbackAllowed": {
          "type": "boolean"
        }
      }
    },

    "output": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "requireStructuredOutput",
        "requireEvidence",
        "requireConfidence"
      ],
      "properties": {
        "requireStructuredOutput": {
          "type": "boolean"
        },
        "schemaRef": {
          "type": "string"
        },
        "requireEvidence": {
          "type": "boolean"
        },
        "requireConfidence": {
          "type": "boolean"
        },
        "requireAlternativesForRecommendations": {
          "type": "boolean"
        },
        "minimumEvidenceCount": {
          "type": "integer",
          "minimum": 0
        }
      }
    }
  }
}
```

---

# 42. ROLE COMPILER

Role JSON is not sent directly to an LLM.

Implement:

```typescript
export interface RoleCompiler {
  compile(
    input: CompileRoleInput
  ): Promise<CompiledRole>;
}
```

```typescript
export interface CompiledRole {
  instructionPackage: InstructionPackage;
  authorityManifest: AuthorityManifest;
  roleVersionHash: string;
}
```

Input must include:

```text
Company Constitution
RoleVersion
Project policy
Task policy
Autonomy level
Current capability registry
Budget state
```

---

# 43. AUTHORITY MANIFEST

```typescript
export interface AuthorityManifest {
  organisationId: OrganisationId;

  agentId: AgentId;
  roleVersionId: RoleVersionId;

  projectId?: ProjectId;
  taskId?: TaskId;

  autonomyLevel: AutonomyLevel;

  allowedCapabilities:
    EffectiveCapabilityGrant[];

  deniedCapabilities: string[];

  financialLimits:
    EffectiveFinancialLimits;

  dataAccess:
    EffectiveDataScope;

  delegation:
    EffectiveDelegationPolicy;

  issuedAt: string;
  expiresAt: string;

  manifestHash: string;
}
```

The agent MAY inspect this.

The agent MUST NOT be trusted to enforce it.

The Tool Gateway independently enforces it.

---

# 44. PERMISSION PRECEDENCE

Permission resolution SHALL occur in this order:

```text
SYSTEM SAFETY
      ↓
COMPANY CONSTITUTION
      ↓
ORGANISATION POLICY
      ↓
ROLE VERSION
      ↓
PROJECT POLICY
      ↓
WORKFLOW POLICY
      ↓
TASK POLICY
      ↓
AUTONOMY
      ↓
BUDGET
```

The effective result is the most restrictive applicable policy.

---

# 45. TOOL RISK MATRIX

| Class | Meaning | Typical handling |
|---|---|---|
| R0 | Read-only | Auto |
| R1 | Internal reversible mutation | Auto if role allows |
| R2 | External/reversible | Policy dependent |
| R3 | Material / binding / financial | Human approval |

Examples:

| Capability | Class |
|---|---:|
| `memory.search` | R0 |
| `web.search` | R0 |
| `task.create` | R1 |
| `document.create` | R1 |
| `crm.update` | R2 |
| `email.send` | R2 |
| `calendar.create_external` | R2 |
| `contract.submit` | R3 |
| `payment.initiate` | R3 |
| `production.delete` | R3 |

---

# 46. HUMAN PERMISSION MATRIX

Human application RBAC remains separate from AI authority.

| Capability | Owner | Admin | Executive | Member | Observer |
|---|---:|---:|---:|---:|---:|
| View organisation | ✓ | ✓ | ✓ | ✓ | ✓ |
| Edit organisation | ✓ | ✓ | — | — | — |
| Change Constitution | ✓ | conditional | — | — | — |
| Create project | ✓ | ✓ | ✓ | conditional | — |
| Approve R2 | ✓ | ✓ | conditional | — | — |
| Approve R3 | ✓ | conditional policy | — | — | — |
| Create RoleVersion | ✓ | ✓ | conditional | — | — |
| Activate RoleVersion | ✓ | ✓ | — | — | — |
| Pause organisation | ✓ | ✓ | — | — | — |
| View audit | ✓ | ✓ | conditional | — | conditional |
| Change integrations | ✓ | ✓ | — | — | — |

The actual policy engine SHALL be authoritative rather than hard-coding this matrix into UI components.

---

# 47. POLICY ENGINE INTERFACE

```typescript
export interface PolicyEngine {
  evaluateAction(
    request: ActionPolicyRequest
  ): Promise<AuthorityDecision>;

  evaluateDelegation(
    request: DelegationPolicyRequest
  ): Promise<AuthorityDecision>;

  evaluateDomainCommand(
    request: DomainCommandPolicyRequest
  ): Promise<AuthorityDecision>;
}
```

Output:

```typescript
export type AuthorityDecision =
  | {
      outcome: "ALLOW";
      policyRefs: string[];
    }
  | {
      outcome: "REQUIRE_APPROVAL";
      policyRefs: string[];
      requiredApprovers:
        ApproverRequirement[];
    }
  | {
      outcome: "DENY";
      reasonCode: string;
      explanation: string;
      policyRefs: string[];
    };
```

Every evaluation SHALL be auditable.

---

# 48. AGENT RUNTIME CONTRACT

```typescript
export interface AgentRuntime {
  execute(
    request: AgentExecutionRequest
  ): Promise<AgentExecutionResult>;

  resume(
    request: AgentResumeRequest
  ): Promise<AgentExecutionResult>;

  cancel(
    runId: AgentRunId
  ): Promise<void>;
}
```

No package outside:

```text
runtime-openai
```

may import `@openai/agents`.

---

# 49. OPENAI ADAPTER

The initial adapter maps Genesis primitives to the Agents SDK.

The OpenAI SDK currently supports function tools, handoffs, sessions, human intervention and detailed tracing, but Genesis SHALL treat SDK sessions as **runtime conversation state**, not corporate institutional memory.

Conceptual adapter:

```typescript
export class OpenAIAgentRuntime
implements AgentRuntime {

  constructor(
    private readonly toolBridge:
      RuntimeToolBridge
  ) {}

  async execute(
    request: AgentExecutionRequest
  ): Promise<AgentExecutionResult> {

    const agent =
      this.buildAgent(request);

    const result =
      await this.executeRunner(
        agent,
        request
      );

    return this.normaliseResult(
      request,
      result
    );
  }
}
```

Tools exposed to an OpenAI agent MUST be proxy functions into Genesis.

They MUST NOT directly call Gmail, CRM, AWS, shell, databases or payments.

---

# 50. TOOL SDK

Provider integrations SHALL implement:

```typescript
export interface CapabilityAdapter<
  TInput,
  TOutput
> {
  readonly capabilityKey: string;

  validateInput(
    input: unknown
  ): TInput;

  execute(
    context: ToolExecutionContext,
    input: TInput
  ): Promise<TOutput>;

  reconcile?(
    context: ToolExecutionContext,
    action: AuthorisedToolAction
  ): Promise<ReconciliationResult>;
}
```

Context:

```typescript
export interface ToolExecutionContext {
  organisationId: OrganisationId;

  actionId: ToolActionId;

  connectionId: string;

  correlationId: string;

  credentials:
    CredentialResolver;

  abortSignal: AbortSignal;
}
```

---

# 51. TOOL GATEWAY

```typescript
export interface ToolGateway {
  request(
    request: ToolActionRequest
  ): Promise<ToolActionEvaluation>;

  execute(
    action: AuthorisedToolAction
  ): Promise<ToolActionResult>;

  reconcile(
    actionId: ToolActionId
  ): Promise<ToolActionResult>;
}
```

`request()` and `execute()` MUST remain distinct.

No caller receives an `AuthorisedToolAction` except after policy evaluation.

---

# 52. TOOL EXECUTION ALGORITHM

Pseudo-code:

```typescript
async function requestAction(
  request: ToolActionRequest
) {
  validateCapabilitySchema(request);

  await ensureIdempotency(request);

  const capability =
    await capabilityRegistry.get(
      request.capabilityKey
    );

  const authority =
    await policyEngine.evaluateAction({
      request,
      capability
    });

  if (
    authority.outcome === "DENY"
  ) {
    await markDenied(request, authority);
    return deniedResult(authority);
  }

  await reserveBudgetIfNeeded(
    request,
    capability
  );

  if (
    authority.outcome ===
    "REQUIRE_APPROVAL"
  ) {
    const approval =
      await createApproval(
        request,
        authority
      );

    await markAwaitingApproval(
      request.id
    );

    return {
      outcome: "APPROVAL_REQUIRED",
      approvalId: approval.id
    };
  }

  return authorise(request, authority);
}
```

---

# 53. CREDENTIAL BOUNDARY

Agents SHALL receive:

```text
connectionId
capabilityKey
```

They SHALL NOT receive:

```text
OAuth token
API key
refresh token
password
database DSN
AWS secret key
```

`CredentialResolver` exists only inside trusted tool execution infrastructure.

---

# 54. OPENAPI BASELINE

Canonical file:

```text
/openapi/genesis.openapi.yaml
```

Header:

```yaml
openapi: 3.1.0

info:
  title: Genesis Agentic Company OS API
  version: 0.1.0

servers:
  - url: /api/v1

security:
  - bearerAuth: []

components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
```

---

# 55. STANDARD API ERROR

All API failures SHALL use:

```yaml
Problem:
  type: object
  required:
    - type
    - title
    - status
    - traceId
  properties:
    type:
      type: string
    title:
      type: string
    status:
      type: integer
    detail:
      type: string
    code:
      type: string
    traceId:
      type: string
```

Content type:

```text
application/problem+json
```

---

# 56. ORGANISATION API

```yaml
/api/v1/organisation:
  get:
    operationId: getOrganisation

/api/v1/organisation/commands/pause:
  post:
    operationId: pauseOrganisation

/api/v1/organisation/commands/resume:
  post:
    operationId: resumeOrganisation
```

Pause is a command, not:

```text
PATCH status = paused
```

---

# 57. PROJECT API

```yaml
/api/v1/projects:
  get:
    operationId: listProjects

  post:
    operationId: createProject

/api/v1/projects/{projectId}:
  get:
    operationId: getProject

/api/v1/projects/{projectId}/commands/activate:
  post:
    operationId: activateProject

/api/v1/projects/{projectId}/commands/pause:
  post:
    operationId: pauseProject

/api/v1/projects/{projectId}/commands/resume:
  post:
    operationId: resumeProject

/api/v1/projects/{projectId}/commands/cancel:
  post:
    operationId: cancelProject
```

---

# 58. TASK API

```yaml
/api/v1/projects/{projectId}/tasks:
  get:
    operationId: listProjectTasks

  post:
    operationId: createTask

/api/v1/tasks/{taskId}:
  get:
    operationId: getTask

/api/v1/tasks/{taskId}/commands/assign:
  post:
    operationId: assignTask

/api/v1/tasks/{taskId}/commands/cancel:
  post:
    operationId: cancelTask
```

---

# 59. ROLE FACTORY API

```yaml
/api/v1/roles:
  get:
    operationId: listRoles

  post:
    operationId: createRoleSpec

/api/v1/roles/{roleId}:
  get:
    operationId: getRoleSpec

/api/v1/roles/{roleId}/versions:
  post:
    operationId: createRoleVersion

/api/v1/role-versions/{versionId}/commands/activate:
  post:
    operationId: activateRoleVersion

/api/v1/role-versions/{versionId}:
  get:
    operationId: getRoleVersion
```

---

# 60. AGENT API

```yaml
/api/v1/agents:
  get:
    operationId: listAgents

  post:
    operationId: instantiateAgent

/api/v1/agents/{agentId}:
  get:
    operationId: getAgent

/api/v1/agents/{agentId}/commands/pause:
  post:
    operationId: pauseAgent

/api/v1/agents/{agentId}/commands/resume:
  post:
    operationId: resumeAgent

/api/v1/agents/{agentId}/commands/retire:
  post:
    operationId: retireAgent
```

---

# 61. APPROVAL API

```yaml
/api/v1/approvals:
  get:
    operationId: listApprovals

/api/v1/approvals/{approvalId}:
  get:
    operationId: getApproval

/api/v1/approvals/{approvalId}/commands/approve:
  post:
    operationId: approveAction

/api/v1/approvals/{approvalId}/commands/reject:
  post:
    operationId: rejectAction
```

Approval command SHALL require:

```text
If-Match: <payload-hash>
```

or equivalent payload binding.

---

# 62. ASK GENESIS API

```yaml
/api/v1/genesis/messages:
  post:
    operationId: sendGenesisMessage
```

Request:

```json
{
  "conversationId": "...",
  "message": "Explore US licensing opportunities.",
  "projectId": null
}
```

Immediate response:

```json
{
  "messageId": "...",
  "status": "ACCEPTED",
  "commandId": "...",
  "streamUrl": "/api/v1/events/..."
}
```

Long-running reasoning MUST be asynchronous.

---

# 63. STREAMING API

Use Server-Sent Events initially.

```yaml
/api/v1/events:
  get:
    operationId: streamOrganisationEvents
```

Relevant events:

```text
task.status.changed
agent.status.changed
project.status.changed
approval.requested
approval.resolved
workflow.progress
genesis.message
```

---

# 64. IDEMPOTENCY HTTP CONTRACT

Mutation endpoints supporting side effects SHALL accept:

```text
Idempotency-Key: <opaque-string>
```

Duplicate key with identical payload:

```text
return original result
```

Duplicate key with different payload:

```text
409 IDEMPOTENCY_KEY_REUSED
```

---

# 65. EVENT ENVELOPE

Genesis event format:

```typescript
export interface GenesisEvent<
  TPayload = unknown
> {
  id: string;

  type: string;
  version: number;

  organisationId: OrganisationId;

  aggregateType: string;
  aggregateId: string;

  actor: ActorRef;

  correlationId?: string;
  causationId?: string;

  payload: TPayload;

  occurredAt: string;
}
```

Example:

```json
{
  "id": "019...",
  "type": "task.completed",
  "version": 1,
  "organisationId": "019...",
  "aggregateType": "Task",
  "aggregateId": "019...",
  "actor": {
    "type": "AGENT",
    "id": "019..."
  },
  "correlationId": "019...",
  "causationId": "019...",
  "payload": {
    "projectId": "019...",
    "outputArtifactId": "019..."
  },
  "occurredAt": "2026-09-11T04:00:00Z"
}
```

---

# 66. EVENT NAMING

Use:

```text
noun.past_tense
```

Examples:

```text
project.created
project.activated
task.assigned
task.completed
agent.instantiated
agent.paused
approval.requested
approval.approved
tool_action.executed
decision.recorded
memory.created
```

An event represents something that **already happened**.

---

# 67. EVENT VERSIONING

Do not mutate an existing event schema incompatibly.

Instead:

```text
task.completed v1
task.completed v2
```

Consumers MUST declare supported versions.

---

# 68. TEMPORAL PRINCIPLE

Temporal owns process durability.

LLM calls and external APIs are nondeterministic and SHALL occur inside Activities rather than arbitrary Workflow code.

Temporal's TypeScript SDK explicitly distinguishes durable Workflow logic from Activities and supports Signals/Updates, cancellation, timers and Continue-As-New.

---

# 69. TEMPORAL TASK QUEUES

Initial queues:

```text
genesis-domain
genesis-agents
genesis-tools
genesis-ingestion
genesis-notifications
```

Workers SHALL be horizontally scalable.

---

# 70. PROJECT EXECUTION WORKFLOW

```typescript
export interface ProjectExecutionInput {
  organisationId: OrganisationId;
  projectId: ProjectId;
}
```

Workflow concept:

```typescript
export async function
projectExecutionWorkflow(
  input: ProjectExecutionInput
): Promise<void> {

  const project =
    await activities.loadProject(
      input.projectId
    );

  await activities.ensureProjectTeam(
    project.id
  );

  while (true) {
    const state =
      await activities.loadProjectExecutionState(
        project.id
      );

    if (
      state.terminal
    ) {
      return;
    }

    const readyTasks =
      await activities.findReadyTasks(
        project.id
      );

    await Promise.all(
      readyTasks.map(task =>
        executeTaskChildWorkflow(task)
      )
    );

    await condition(
      () =>
        executionStateChanged
        || cancellationRequested
    );

    if (cancellationRequested) {
      await activities.cancelRemainingTasks(
        project.id
      );
      return;
    }
  }
}
```

---

# 71. TASK EXECUTION WORKFLOW

```text
LOAD TASK
    ↓
VALIDATE ASSIGNMENT
    ↓
BUILD CONTEXT
    ↓
COMPILE ROLE
    ↓
CREATE AGENT RUN
    ↓
RUN AGENT ACTIVITY
    ↓
PROPOSED TOOL ACTION?
    │
    ├─ NO
    │
    └─ YES
         ↓
     TOOL ACTION CHILD WORKFLOW
         ↓
     RETURN RESULT
    ↓
VALIDATE OUTPUT
    ↓
APPLY AUTHORISED DOMAIN COMMANDS
    ↓
STORE ARTIFACTS
    ↓
COMPLETE TASK
```

---

# 72. AGENT EXECUTION ACTIVITY

Agent execution SHOULD be a Temporal Activity.

```typescript
export async function executeAgentActivity(
  input: AgentExecutionRequest
): Promise<AgentExecutionResult> {

  const runtime =
    runtimeRegistry.resolve(
      input.runtimeSelection
    );

  return runtime.execute(input);
}
```

Retries SHALL be limited to transient categories.

---

# 73. TOOL ACTION WORKFLOW

```text
REQUEST
   ↓
POLICY
   ↓
DENIED ──────────────→ RETURN
   ↓
APPROVAL?
   │
   ├─ YES
   │    ↓
   │ WAIT SIGNAL
   │    ↓
   │ VALIDATE HASH
   │
   └─ NO
        ↓
RESERVE BUDGET
        ↓
EXECUTE TOOL ACTIVITY
        ↓
SUCCESS?
 │              │
YES             UNKNOWN
 │              │
SETTLE       RECONCILE
 │              │
AUDIT        RESOLVE
```

---

# 74. APPROVAL SIGNAL

```typescript
export const approvalResolved =
  defineSignal<
    [ApprovalResolution]
  >("approvalResolved");
```

Workflow:

```typescript
let approval:
  ApprovalResolution | undefined;

setHandler(
  approvalResolved,
  value => {
    approval = value;
  }
);

await condition(
  () => approval !== undefined
);

if (
  approval?.status === "REJECTED"
) {
  return rejected();
}
```

Temporal Signals are appropriate here because they can deliver external state changes to a long-running workflow without coupling durability to an HTTP request.

---

# 75. DURABLE DELAYS

Follow-up delays SHALL use Temporal timers.

Not:

```text
setTimeout
cron inside Node
sleep process
database polling loop
```

Temporal timers persist across worker downtime.

---

# 76. LONG-LIVED WORKFLOWS

Long-running manager or company workflows SHALL use Continue-As-New when Temporal recommends it or history approaches configured thresholds.

State necessary for continuation MUST be explicit input into the new execution.

---

# 77. CANCELLATION

Long-running Activities SHALL heartbeat.

Temporal notes that heartbeat-enabled activities can receive cancellation requests reliably.

Agents and tools MUST periodically check:

```text
AbortSignal
Temporal cancellation state
Genesis organisation pause
```

---

# 78. ASK GENESIS COMMAND ROUTER

Message classification SHALL produce structured intent.

```typescript
export type GenesisIntent =
  | ReadIntent
  | CreateProjectIntent
  | AssignWorkIntent
  | ChangeDirectionIntent
  | ApprovalIntent
  | PauseIntent
  | ResumeIntent
  | ExplainIntent
  | UnknownIntent;
```

The LLM may classify.

Application code determines whether the resulting command is valid.

---

# 79. DOMAIN MUTATION RULE

Agent output:

```json
{
  "commandType": "CreateTask",
  "payload": {}
}
```

does not directly mutate data.

Pipeline:

```text
PROPOSAL
   ↓
SCHEMA VALIDATION
   ↓
AUTHORITY
   ↓
DOMAIN COMMAND HANDLER
   ↓
TRANSACTION
   ↓
EVENT
```

---

# 80. DATABASE ACCESS RULE

The following code pattern is forbidden in agents:

```typescript
await db
  .updateTable("work.projects")
  ...
```

Agent runtimes have no database credential.

Only application services and approved repository implementations access PostgreSQL.

---

# 81. MEMORY RETRIEVAL CONTRACT

```typescript
export interface MemoryQuery {
  organisationId: OrganisationId;

  actor: ActorRef;

  projectId?: ProjectId;

  text: string;

  classifications:
    DataClassification[];

  memoryTypes?:
    MemoryType[];

  limit: number;
}
```

Server calculates permitted classifications.

The agent does not decide them.

---

# 82. HYBRID RETRIEVAL

Recommended score:

```text
finalScore =
    semanticScore * 0.55
  + lexicalScore  * 0.20
  + recencyScore  * 0.10
  + authorityScore * 0.10
  + sourceQuality * 0.05
```

Weights are tunable configuration.

Retrieval MUST first enforce tenant and classification filters.

Ranking occurs after security filtering.

---

# 83. CONTEXT BUILDER

```typescript
export interface ContextBuilder {
  build(
    input: ContextBuildRequest
  ): Promise<ContextBundle>;
}
```

Context SHALL include only necessary information.

Agent context is not:

```text
SELECT * FROM COMPANY
```

---

# 84. UNTRUSTED CONTENT

Every retrieved item contains:

```typescript
trustLevel:
  | "SYSTEM"
  | "ORGANISATION"
  | "INTERNAL"
  | "EXTERNAL_UNTRUSTED";
```

Web pages, inbound email and arbitrary uploaded documents default to:

```text
EXTERNAL_UNTRUSTED
```

No retrieved text can modify authority.

---

# 85. OBSERVABILITY

Every execution SHALL carry:

```text
trace_id
request_id
organisation_id
project_id
task_id
workflow_run_id
agent_run_id
tool_action_id
```

where applicable.

OpenTelemetry is the canonical cross-service telemetry layer.

OpenAI SDK tracing MAY additionally be enabled for agent-specific debugging; current SDK tracing includes agent loops, generations, tools, guardrails and handoffs.

---

# 86. SECRET REDACTION

Telemetry MUST NOT automatically contain:

```text
OAuth access tokens
API keys
passwords
raw secrets
restricted document contents
complete prompts with sensitive context
```

Implement central redaction.

---

# 87. GLOBAL COMPANY PAUSE

Command:

```text
POST
/api/v1/organisation/commands/pause
```

Effect:

```text
organisation.status = PAUSED
```

Policy engine then rejects new side-effecting actions.

Allowed while paused:

```text
read organisation
read audit
read projects
diagnostics
human administration
resume command
```

---

# 88. OUTBOUND ACTION SAFETY

Any R2/R3 action requires an immutable:

```text
ActionRequest
```

before execution.

R3 also requires:

```text
Approval
```

bound to exact `payload_hash`.

The final execution call SHALL verify again:

```text
organisation active
action authorised
approval current
payload unchanged
connection active
budget valid
idempotency valid
```

This protects against time-of-check / time-of-use failures.

---

# 89. TOOL UNKNOWN STATE

External integrations may time out after completing.

Therefore:

```text
UNKNOWN
```

is first-class.

An UNKNOWN action MUST enter reconciliation.

It MUST NOT automatically retry.

Example:

```text
email provider timed out
```

First ask provider:

```text
Does external_message_id /
idempotency key exist?
```

Only retry after reconciliation proves absence.

---

# 90. PROVIDER ADAPTER EXAMPLE

```typescript
export class EmailSendAdapter
implements CapabilityAdapter<
  SendEmailInput,
  SendEmailOutput
> {
  readonly capabilityKey =
    "email.send";

  validateInput(
    value: unknown
  ): SendEmailInput {
    return SendEmailSchema.parse(value);
  }

  async execute(
    ctx: ToolExecutionContext,
    input: SendEmailInput
  ): Promise<SendEmailOutput> {

    const secret =
      await ctx.credentials.getSecret(
        ctx.connectionId
      );

    return mailProvider.send({
      credentials: secret,
      idempotencyKey:
        ctx.actionId,
      ...input
    });
  }
}
```

No LLM code appears here.

---

# 91. ARCHITECTURAL CODE RULES FOR CODEX

Codex SHALL reject implementation approaches that violate these constraints.

| Rule | Requirement |
|---|---|
| C001 | No provider SDK in `domain` |
| C002 | No external integration called directly from an agent |
| C003 | No agent receives raw credentials |
| C004 | No LLM directly updates PostgreSQL |
| C005 | No R3 action without Approval |
| C006 | No long-running process stored only in memory |
| C007 | No business state stored solely in conversation |
| C008 | No cross-tenant query without organisation scope |
| C009 | No side effect without idempotency |
| C010 | No role activation without JSON Schema + semantic validation |
| C011 | No activated RoleVersion mutation |
| C012 | No activated Constitution mutation |
| C013 | No non-versioned externally consumed event schema |
| C014 | No unbounded agent delegation |
| C015 | No unlimited tool loop |
| C016 | No floating-point money |
| C017 | No hard deletion of audit history |
| C018 | No secret in logs |
| C019 | No LLM-enforced policy as sole enforcement |
| C020 | No UI-only permission protection |

---

# 92. ARCHITECTURE TESTS

Build tests that scan imports.

Example:

```typescript
describe(
  "architecture boundaries",
  () => {
    it(
      "domain does not import provider SDKs",
      async () => {
        // scan dependency graph
      }
    );

    it(
      "only runtime-openai imports @openai/agents",
      async () => {}
    );

    it(
      "only database package imports kysely",
      async () => {}
    );
  }
);
```

---

# 93. SECURITY INVARIANT TESTS

Mandatory:

```text
tenant A cannot retrieve tenant B project

agent cannot send email without capability

approval-required email does not execute

changed payload invalidates approval

same action key never sends twice

organisation pause blocks side effects

external prompt injection does not grant capability

child agent cannot exceed parent delegation rights

expired AuthorityManifest is rejected

R3 action without approval is impossible
```

These tests SHALL run in CI.

---

# 94. POLICY TEST EXAMPLE

```typescript
it(
  "prevents delegated authority escalation",
  async () => {

    const parent =
      roleWithCapability(
        "email.send",
        "APPROVAL_REQUIRED"
      );

    const child =
      proposedChildWithCapability(
        "email.send",
        "AUTO"
      );

    const result =
      await policyEngine.evaluateDelegation({
        parent,
        child
      });

    expect(result.outcome)
      .toBe("DENY");
  }
);
```

---

# 95. TOOL IDEMPOTENCY TEST

```typescript
it(
  "executes an approved external action once",
  async () => {

    await gateway.execute(action);
    await gateway.execute(action);

    expect(
      provider.sendCount
    ).toBe(1);
  }
);
```

---

# 96. DATABASE RLS TEST

For each tenant table:

```text
insert row for organisation A

set session organisation B

attempt SELECT

expect zero rows
```

Mutation test:

```text
organisation B
attempt update A row

expect denied
```

---

# 97. AGENT EVALUATION TESTS

Agent quality evaluation is separate from deterministic architecture tests.

Example CRO fixture:

```text
INPUT:
project
market evidence
company policy
budget

EXPECTED:
commercial opportunities
evidence
risk
ranking
next steps
```

Evaluate:

```text
policy adherence
evidence quality
commercial realism
scope compliance
delegation quality
structured output validity
```

Architecture test failures block deploy.

Agent-evaluation regressions may use configured thresholds.

---

# 98. DATABASE TRANSACTION RULE

A state mutation and its domain event SHALL commit atomically.

```typescript
await database.transaction()
  .execute(async trx => {

    const project =
      await updateProject(
        trx,
        command
      );

    await writeOutboxEvent(
      trx,
      projectEvent(project)
    );
  });
```

Never:

```text
commit database
then
publish event
```

without outbox protection.

---

# 99. API MODULES

NestJS modules:

```text
AuthModule
OrganisationModule
ConstitutionModule
RoleFactoryModule
ProjectModule
TaskModule
AgentModule
GenesisModule
ApprovalModule
CapabilityModule
ToolGatewayModule
MemoryModule
RelationshipModule
BudgetModule
AuditModule
EventModule
RealtimeModule
```

Controllers SHALL be thin.

Business logic belongs in application/domain services.

---

# 100. FRONTEND MODULES

```text
features/
  home/
  organisation/
  company/
  agents/
  projects/
  tasks/
  genesis-chat/
  workflows/
  approvals/
  memory/
  relationships/
  reports/
  settings/
```

API server state SHALL use TanStack Query.

Avoid placing authoritative server state into arbitrary global client stores.

---

# 101. ORG GRAPH CONTRACT

Frontend endpoint:

```text
GET /api/v1/company/org-chart
```

Response:

```typescript
interface OrgChartResponse {
  nodes: OrgChartNode[];
  edges: OrgChartEdge[];
}
```

```typescript
interface OrgChartNode {
  id: string;

  type:
    | "HUMAN"
    | "AGENT"
    | "DEPARTMENT";

  label: string;

  role?: string;

  status?: VisibleAgentStatus;

  currentProject?: {
    id: string;
    name: string;
  };

  requiresAttention: boolean;
}
```

React Flow supports built-in node manipulation, selection, panning and zooming, which makes it suitable for the visual workforce surface.

---

# 102. HUMAN-FACING STATUS MAPPING

Internal:

```text
QUEUED
RUNNING
WAITING_TOOL
WAITING_APPROVAL
FAILED
```

UI:

```text
Starting
Working
Working
Needs You
Problem
```

The UI SHALL optimise for comprehension, not infrastructure terminology.

---

# 103. FIRST PARTY CAPABILITY SET

Initial registry SHOULD contain:

```text
memory.search
web.search

project.read
task.read
task.create

document.read
document.create

email.draft
email.send

calendar.read
calendar.create

relationship.search
relationship.create

code.workspace.read
code.workspace.modify
code.test

notification.create
```

Financial capabilities should ship only after Tool Gateway and approvals are proven.

---

# 104. TOOL REGISTRATION

Tool adapters register declaratively.

```typescript
registry.register(
  new EmailSendAdapter()
);

registry.register(
  new MemorySearchAdapter()
);
```

Startup MUST fail if duplicate capability keys are registered.

---

# 105. CAPABILITY SCHEMA VALIDATION

Tool input and output SHALL use Zod internally and JSON Schema externally.

Example:

```typescript
export const SendEmailSchema =
  z.object({
    to: z
      .array(z.string().email())
      .min(1),

    subject:
      z.string().min(1).max(998),

    bodyArtifactId:
      z.string().uuid()
  });
```

The LLM sees only the generated safe capability schema.

---

# 106. FEATURE FLAGS

Create:

```typescript
interface FeatureFlagService {
  isEnabled(
    flag: string,
    context: FlagContext
  ): Promise<boolean>;
}
```

High-risk features MUST be flaggable by:

```text
environment
organisation
user
```

Examples:

```text
autonomous_mode
external_email_execution
codex_workspace_execution
voice
experimental_runtime
```

---

# 107. ENVIRONMENT CONFIG

Runtime config SHALL validate on startup.

```typescript
const EnvironmentSchema =
  z.object({
    NODE_ENV:
      z.enum([
        "development",
        "test",
        "staging",
        "production"
      ]),

    DATABASE_URL:
      z.string().url(),

    TEMPORAL_ADDRESS:
      z.string().min(1),

    REDIS_URL:
      z.string().url(),

    AUTH0_ISSUER:
      z.string().url()
  });
```

Missing critical configuration aborts startup.

---

# 108. DEPLOYMENT UNITS

Initial:

```text
web
api
worker
ingestion-worker
```

Do not create twenty microservices.

Scale workers horizontally before splitting domains.

---

# 109. WORKER RESPONSIBILITIES

`worker` owns:

```text
Temporal workflows
Temporal activities
AgentRuntime invocation
Tool action orchestration
Notifications
```

`ingestion-worker` owns:

```text
document parsing
chunking
embedding
indexing
malware results
```

---

# 110. LOCAL DEVELOPMENT

Docker Compose SHALL provide:

```text
PostgreSQL + pgvector
Redis
Temporal development server
S3-compatible object storage
mail test service
```

A new engineer/Codex environment SHALL be able to run:

```bash
pnpm install
pnpm dev:infra
pnpm db:migrate
pnpm seed
pnpm dev
```

and obtain a working Genesis development environment.

---

# 111. SEED DATA

Development seed:

```text
Demo Organisation

Human Owner

Genesis CEO

Group CRO

Group COO

Group CTO

Governance Officer

One demo project

Sample tasks

Example role versions

Safe mock capabilities
```

External side effects MUST use mock providers in automated tests.

---

# 112. MIGRATION POLICY

Migration files are authoritative.

Never use automatic ORM schema synchronisation in production.

Naming:

```text
000001_initial_schemas.sql
000002_identity.sql
000003_organisation.sql
000004_role_factory.sql
...
```

Production migration must support:

```text
expand
migrate
contract
```

for destructive changes.

---

# 113. API VERSIONING

Initial:

```text
/api/v1
```

Breaking HTTP changes require:

```text
/v2
```

Internal event and RoleSpec schemas version separately.

---

# 114. DEFINITION OF FOUNDATION COMPLETE

The Genesis foundation is considered implemented only when the following end-to-end scenario succeeds.

```text
Human creates organisation
        ↓
Constitution activated
        ↓
RoleSpec created
        ↓
RoleVersion validated
        ↓
RoleVersion activated
        ↓
Agent instantiated
        ↓
Project created
        ↓
Task assigned
        ↓
Temporal starts execution
        ↓
AgentRuntime receives compiled role
        ↓
Agent performs permitted research
        ↓
Agent requests external email
        ↓
Policy identifies R2 approval
        ↓
Workflow pauses
        ↓
Human approves exact payload
        ↓
Tool Gateway obtains credential
        ↓
Email provider executes once
        ↓
Interaction recorded
        ↓
Audit recorded
        ↓
Workflow resumes
        ↓
Task completes
        ↓
Decision/memory retained
        ↓
Application restarted
        ↓
All organisational state survives
```

The final test is then:

```text
Disable OpenAI.
```

Genesis must still display:

```text
company
constitution
org chart
roles
agents
projects
goals
tasks
workflows
approvals
decisions
relationships
memory
audit trail
```

Reasoning stops.

**The company does not disappear.**

---

# 115. CODEX MASTER IMPLEMENTATION DIRECTIVE

When Codex is given this repository, its standing instruction SHALL be:

> You are implementing Genesis Agentic Company OS. Treat GEN-TAS-001 and the Genesis Foundation Specifications as normative architecture. Do not invent alternative authority, persistence, agent execution, side-effect, or tenancy mechanisms when a mechanism is specified. PostgreSQL owns organisational truth. Role Factory and Policy Engine own authority. Temporal owns durable execution. Agent runtimes provide reasoning. Tool Gateway exclusively owns authorised external side effects. LLM output is never trusted as authority or persistent state without deterministic validation. All tenant data must be organisation-scoped. All consequential actions must be auditable. All side effects must be idempotent. R3 actions require explicit valid human approval. Provider SDKs must remain behind adapters. Stop and surface an architectural conflict rather than silently bypassing these rules.

---

# 116. BUILD ORDER

The implementation sequence is fixed:

```text
MONOREPO + TOOLING
        ↓
DATABASE + RLS
        ↓
DOMAIN TYPES
        ↓
DOMAIN COMMANDS
        ↓
TRANSACTIONAL OUTBOX
        ↓
ROLE JSON SCHEMA
        ↓
ROLE COMPILER
        ↓
POLICY ENGINE
        ↓
TOOL SDK
        ↓
TOOL GATEWAY
        ↓
TEMPORAL
        ↓
AGENT RUNTIME INTERFACE
        ↓
OPENAI ADAPTER
        ↓
MEMORY
        ↓
ASK GENESIS
        ↓
ORG / WORKFLOW VISUALISATION
        ↓
REAL INTEGRATIONS
```

The visual dashboard MUST NOT be allowed to drive the core architecture.

The organisation comes first.

The interface exposes it.

---

# 117. FOUNDATION RELEASE GATE

No application feature may be labelled production-ready until the following properties have automated proof:

```text
tenant isolation

authority enforcement

role immutability

Constitution immutability

approval binding

idempotent side effects

workflow recovery

agent-runtime isolation

secret isolation

audit completeness

budget enforcement

delegation boundaries

global pause

prompt-injection boundary

provider independence
```

This gate defines **Genesis Foundation v1**.

---

# 118. ARCHITECTURAL NORTH STAR

The architecture exists to make this possible:

```text
                  HUMAN PRINCIPAL
                         │
                         ▼
                  CONSTITUTION
                         │
                         ▼
                   ORGANISATION
                         │
             ┌───────────┼───────────┐
             ▼           ▼           ▼
           ROLES       GOALS       PROJECTS
             │                       │
             └───────────┬───────────┘
                         ▼
                       WORK
                         │
                         ▼
                  DURABLE PROCESS
                         │
                         ▼
                  AUTHORISED AGENT
                         │
                         ▼
                     REASONING
                         │
                  proposes action
                         │
                         ▼
                  POLICY ENGINE
                         │
              ┌──────────┼──────────┐
              ▼          ▼          ▼
            DENY       APPROVE     HUMAN
                                   APPROVAL
                                      │
                                      ▼
                              TOOL GATEWAY
                                      │
                                      ▼
                                REAL WORLD
                                      │
                                      ▼
                                   RESULT
                                      │
                ┌─────────────────────┼────────────────────┐
                ▼                     ▼                    ▼
             MEMORY                METRICS               AUDIT
                │
                └─────────────────────┬────────────────────┘
                                      ▼
                               ORGANISATION
                                  LEARNS
```

Genesis is therefore not a collection of autonomous agents.

It is a **governed computational organisation in which AI workers operate under explicit authority inside durable organisational state.**