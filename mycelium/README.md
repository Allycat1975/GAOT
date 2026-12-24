# Genesis Agentic Company OS

A governed computational organisation in which AI workers operate under explicit
authority inside durable organisational state.

## Architecture

Genesis is built around five non-negotiable ownership boundaries:

| Layer | Owns |
|---|---|
| PostgreSQL Domain Layer | Organisational truth |
| Role Factory / Policy Engine | Authority |
| Temporal | Durable execution |
| Agent Runtime | Reasoning |
| Tool Gateway | Side effects |

```
POSTGRESQL decides WHAT EXISTS.
POLICY decides WHAT IS ALLOWED.
TEMPORAL decides WHAT CONTINUES.
AGENTS decide WHAT TO RECOMMEND.
TOOLS decide HOW AN AUTHORISED ACTION IS EXECUTED.
```

## Repository layout

```
apps/            web, api, worker, ingestion-worker, admin
packages/        domain, contracts, database, role-factory, policy-engine,
                 agent-runtime, runtime-openai, tool-sdk, memory, events,
                 observability, config, test-kit, ui
workflows/       Temporal workflows
migrations/      authoritative SQL migrations
infra/           terraform, docker, local
schemas/         roles, events, tools, outputs
openapi/         genesis.openapi.yaml
docs/            adr, runbooks, security
tests/           integration, e2e, architecture, security
```

## Local development

```bash
pnpm install
pnpm dev:infra
pnpm db:migrate
pnpm seed
pnpm dev
```

## Normative documents

- `GEN-TAS-001` — Technical Architecture Specification & Codex Build Bible
- Genesis Foundation Specification 01 — Canonical Domain Model
- Genesis Foundation Specification 02 — RoleSpec & Authority Model
- Genesis Foundation Specification 03 — Agent Runtime & Tool Execution Contract
