# GAOT Console

**`gaot-console` is the presentation and operator console for GAOT.** It is the app a human
operator looks at: company and organisational workspace UX, projection reads, activity display,
branding.

It is **not** the harness, **not** the canonical state store, and **not** a control plane. The
console **holds no canonical state** and **cannot dispatch or approve work**. Only Mycelium mutates
canonical state, and only the harness dispatches runs.

This repository is derived from [Paperclip](https://github.com/paperclipai/paperclip), which is MIT
licensed. **Attribution is retained** and is a legal requirement of the licence: see
[`UPSTREAM.md`](UPSTREAM.md), [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) and
[`LICENSE`](LICENSE). Paperclip names and trademarks are not used as Genesis product branding.

Where the rest of GAOT lives:

| Piece | Location | Role |
| --- | --- | --- |
| GAOT harness (kernel) | `_warehouse/tools/gaot1/` — `runner.py`, `inbox.py`, `benchmark.py`, `verify_run.py` | licence gate → budget → claim → dispatch → rollback → ledger → escalate |
| Harness service and Mycelium adapter | sibling `gaot-harness/` workstream | FastAPI surface, adapter, extracted gates |
| Canonical control plane | Mycelium, via `@genesis/mycelium-contracts` | sole writer of canonical state |
| **This repository** | `gaot-console` | presentation and operator console only |

The documents that govern the boundary this repo must respect:

- [`doc/genesis/FORK_BOUNDARY.md`](doc/genesis/FORK_BOUNDARY.md) — the eight invariants
- [`doc/genesis/GAOT_WHAT_IT_IS_RECORD_2026-10-26.md`](doc/genesis/GAOT_WHAT_IT_IS_RECORD_2026-10-26.md) — what GAOT actually is, with citations
- [`REPOSITORY_SCOPE.md`](REPOSITORY_SCOPE.md) — what belongs in this repository

## What the console may never do

These are deletions, not config switches. "Disabled by config" does not satisfy the boundary: the
route must not exist.

| Surface | Why it may not exist |
| --- | --- |
| Queue workers and the heartbeat dispatcher | invariant 5 — heartbeat processing cannot dispatch Mycelium work |
| Approvals flow | invariant 6 — approval cannot substitute for Guardian acceptance |
| Agent runtime spawn | the harness dispatches; the console must not |
| Donor issue and worktree creation | work originates in Mycelium |
| `/api/mycelium/*` command routes | commands belong to the harness, not the console |
| Donor onboarding and company creation | companies are canonical |

Reads are fine. A projection may be read, displayed and reconciled — it may never be written back
into Mycelium, and a stale projection may not approve or execute a material command (invariant 8).
When canonical is unreachable the console says so and shows nothing in its place; it does not
substitute donor records.

## Install from source

Requirements: **Node.js 24.11+**, **pnpm 9.15+**.

```bash
git clone https://github.com/Allycat1975/gaot.git
cd gaot
pnpm install
pnpm dev
```

This starts the API server at `http://localhost:3100`. An embedded PostgreSQL database (PGlite) is
created automatically when `DATABASE_URL` is unset — no setup required.

The published `paperclipai` npm package, the `paperclip.ing` installer and hosted Paperclip Cloud
are upstream distribution channels. They are not this console's install path and they install
nothing GAOT-specific. Run the console from source.

See [`doc/INSTALLING.md`](doc/INSTALLING.md) for pinned versions, service management, updates and
rollback.

## Development

```bash
pnpm dev              # Full dev (API + UI, watch mode)
pnpm dev:once         # Full dev without file watching
pnpm dev:server       # Server only
pnpm dev:mobile       # Serve prebuilt UI on :3101 for phones/tablets (proxies /api → :3100)
pnpm dev:both         # Run `pnpm dev` and `pnpm dev:mobile` together
pnpm build            # Build all
pnpm typecheck        # Type checking
pnpm test             # Cheap default test run (Vitest only)
pnpm test:watch       # Vitest watch mode
pnpm test:e2e         # Playwright browser suite
pnpm db:generate      # Generate DB migration
pnpm db:migrate       # Apply migrations
```

`pnpm test` does not run Playwright. Browser suites stay separate and are typically run only when
working on those flows or in CI.

Reset the local dev database:

```bash
rm -rf data/pglite
pnpm dev
```

Quick checks:

```bash
curl http://localhost:3100/api/health
curl http://localhost:3100/api/companies
```

Run `pnpm check:token-gates` before committing UI changes: every colour, spacing, radius, type,
shadow and motion value in `ui/src/components/**` and `ui/src/pages/**` must come from the token
layer in `ui/src/index.css`, per [`DESIGN.md`](DESIGN.md).

See [`doc/DEVELOPING.md`](doc/DEVELOPING.md) for the full development guide and
[`doc/CLI.md`](doc/CLI.md) for the CLI reference.

## Observability

The console ships with opt-in OpenTelemetry auto-instrumentation for the server (traces only). It
activates when `OTEL_EXPORTER_OTLP_ENDPOINT` is set and supports `grpc`, `http/protobuf` and
`http/json` via the standard `OTEL_EXPORTER_OTLP_PROTOCOL` env var. `@opentelemetry/api` is a
normal server dependency; the SDK, auto-instrumentation and exporter packages are optional peer
dependencies — install them only if you want tracing. Until an operator sets the endpoint, the
tracer is a no-operation.

Sentry error monitoring is also opt-in: set `SENTRY_DSN_FRONTEND` for the browser and
`SENTRY_DSN_BACKEND` for the server. Each variable is optional, and the legacy `SENTRY_DSN`
variable still works as a fallback for either component. The supported server SDK is
`@sentry/node@10.71.0`; `@sentry/browser` is pinned to the same exact version.

See [`doc/observability.md`](doc/observability.md) for install commands, the privacy settings, the
default capture set and the full env-var reference.

## Telemetry (inherited from the donor)

The console still carries the donor first-party telemetry client. It is **enabled by default** and
sends anonymous usage events to a Paperclip endpoint. No personal information, issue content,
prompts, file paths or secrets are collected; private repository references are hashed with a
per-install salt before being sent.

This is donor behaviour that survives the rename. An operator who does not want it should turn it
off:

| Method | How |
| --- | --- |
| Environment variable | `PAPERCLIP_TELEMETRY_DISABLED=1` |
| Standard convention | `DO_NOT_TRACK=1` |
| CI environments | Automatically disabled when `CI=true` |
| Config file | Set `telemetry.enabled: false` |

Contributors changing emitted events must follow the
[Telemetry Data Contract](packages/shared/src/telemetry/README.md) and
[Telemetry Workflow](doc/TELEMETRY_WORKFLOW.md).

## Contributing

Read [`AGENTS.md`](AGENTS.md) first — it states what this repository is, what it may never do, and
the engineering rules, including the independent adversarial review required before any commit.
PR bodies use [`.github/PULL_REQUEST_TEMPLATE.md`](.github/PULL_REQUEST_TEMPLATE.md) with every
section filled in. See [`CONTRIBUTING.md`](CONTRIBUTING.md) for the fuller guide.

## License

MIT &copy; 2026 Paperclip Labs, Inc — see [`LICENSE`](LICENSE) for the complete upstream licence
text.

Derived from Paperclip. Upstream provenance, baseline commit and merge policy:
[`UPSTREAM.md`](UPSTREAM.md). Third-party notices:
[`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).
