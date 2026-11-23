# Building and running GAOT on this host

**Verified:** 26 October 2026, branch `extraction-baseline/2026-10-15`, commit `2b0b471aa`.
Every command below was run on this machine; the results quoted are real output.

---

## 1. Prerequisites

| Requirement | State on this host |
|---|---|
| Node.js 24.11+ | present |
| pnpm 9.15+ | present |
| Rust / `cargo` | **absent** — only needed to build the runner binary (see §3) |
| PostgreSQL | not required in dev; the server creates an embedded cluster |

```bash
pnpm install --offline --ignore-scripts     # ~51s with the store warm
```

## 2. Starting the server

The shared instance at `~/.paperclip/instances/default` is **not** GAOT's: another Paperclip
checkout owns it, and starting GAOT against it fails with
`PostgresError 42P07 relation "agent_runtime_state" already exists` (268 migrations replayed onto an
existing schema). GAOT must be given its own home:

```bash
mkdir -p .local-state/gaot-home
PAPERCLIP_HOME="C:/Users/<user>/Downloads/genesis_holdings/GAOT/.local-state/gaot-home" \
PAPERCLIP_TELEMETRY_DISABLED=1 PORT=3100 SERVE_UI=false \
pnpm dev:server
```

First start initialises the cluster and applies all migrations — it took **~67 s** here. Expected
log line, then health is live:

```
INFO: Server startup recovery complete on 127.0.0.1:3100
```

```bash
curl -s http://127.0.0.1:3100/api/health
# {"status":"ok","version":"2026.831.0+514.git.2b0b471aa.dirty", ...}
```

`.local-state/` is git-ignored and must never be committed: it holds a database.

## 3. Type checking

```bash
pnpm --filter @paperclipai/server typecheck   # FAILS on this host — see below
cd server && npx tsc --noEmit                 # PASSES, exit 0
```

The full script runs `prepare:runner-vendor`, which builds the Rust runner binary and stops at:

```
'cargo' is not recognized as an internal or external command
```

Everything before that step passes (protocol schema, ACPX sidecar contract, eval kernel, semantic
contracts, runner traceability). **The TypeScript gate itself is green** — use
`npx tsc --noEmit` from `server/` until a Rust toolchain is installed. Installing `cargo` is only
required to build `paperclip-runnerd`; it is not required to develop the server or the UI.

## 4. Tests

```bash
npx vitest run server/src/mycelium --reporter=verbose
```

Result on this host: **21 of 22 pass**. `issue-mutation-guard.test.ts` starts an embedded Postgres
and exceeds Vitest's 15 s default; it passes in **43.9 s** with `--testTimeout=60000`. Treat that
file's timeout as an environment cost, not a failure.

## 5. The Mycelium seam

Set both or neither:

```bash
MYCELIUM_API_BASE_URL=https://mycelium.internal.example
MYCELIUM_API_TOKEN=<32+ character service token>
```

With neither set, the `/api/mycelium/*` routes are **not mounted** — the correct, fail-closed
default. Verify:

```bash
curl -o /dev/null -w "%{http_code}\n" http://127.0.0.1:3100/api/mycelium/health   # 404
curl -o /dev/null -w "%{http_code}\n" http://127.0.0.1:3100/api/companies          # 200
```

With only one set, startup fails closed by design (`server/src/index.ts:878`).

## 6. Two-service round trip — verified 26 October 2026

**One command:**

```bash
bash scripts/dev-two-service.sh     # GAOT :3100 + Mycelium :3200 + PostgreSQL :54329
node scripts/two-service-seed.mjs   # one canonical organisation, one company, one binding
```

Both scripts are idempotent and verified on this host. The start script fails closed: a Mycelium
that answers `200` but reports `"status":"offline"` (missing schema) is treated as a failure, as is
a migration run that cannot complete.

The manual sequence, if you need to see each step:

```bash
# 1. GAOT boots its embedded PostgreSQL (127.0.0.1:54329, user/password paperclip)
PAPERCLIP_HOME="C:/.../GAOT/.local-state/gaot-home" PORT=3100 pnpm dev:server

# 2. Create the canonical database in that cluster
create database mycelium;

# 3. Apply the 22 canonical migrations (see the pgvector note below)
DATABASE_URL="postgres://paperclip:paperclip@127.0.0.1:54329/mycelium" \
  pnpm --filter @genesis/database migrate

# 4. Canonical service
cd "~/Downloads/MYCI Company"
DATABASE_URL="postgres://paperclip:paperclip@127.0.0.1:54329/mycelium" \
MYCELIUM_API_TOKEN="gaot-local-dev-service-token-0123456789abcdef" \
MYCELIUM_API_PORT=3200 pnpm --filter @genesis/mycelium-api dev

# 5. GAOT pointed at it
MYCELIUM_API_BASE_URL="http://127.0.0.1:3200" \
MYCELIUM_API_TOKEN="gaot-local-dev-service-token-0123456789abcdef" PORT=3100 pnpm dev:server
```

Observed:

| Probe | Result |
|---|---|
| `GET :3200/v1/health` with bearer | `{"status":"live","observedAt":"…","version":"0.1.0"}` |
| `GET :3200/v1/health` without bearer | `401` |
| `GET :3100/api/mycelium/health` (through GAOT) | `200 {"status":"live",…}` |
| `GET :3100/api/mycelium/companies/<local uuid>` | `{"canonicalId":"c025dc0a-…","canonicalVersion":1,"sourceHash":"b187fd1b…","observedAt":"…","name":"Genesis Holdings","status":"ACTIVE"}` |
| `POST :3200/v1/commands/goal/create` | `503 command_transport_unavailable` — commands are closed until actor auth is configured |

That last row is the exact remaining boundary: reads flow, writes are refused by the canonical
service because no `SUPABASE_JWT_SECRET`/JWKS is configured and therefore no `commandPort` exists.
Enabling commands requires three things, in this order: auth config on Mycelium, an actor row with
an active RoleVersion and an `actor_role_assignments` grant, and a JWT minted for that actor.

**Deviation, recorded:** the embedded PostgreSQL build ships without `pgvector`, so
`000001_extensions.sql` (`CREATE EXTENSION vector`) and `000009_memory.sql`
(`embedding vector(1536)`) cannot apply unmodified. `scripts/dev-migrate.mjs` writes patched copies
into `.local-state/migrations-dev` (extension line dropped, column typed `jsonb`) and applies those
against the canonical `_migrations` ledger. The canonical migration files are never edited. Memory
embeddings are therefore non-functional in this dev database.

## 7. What is deliberately absent

- No WorkUnit-creation route. Under Guardian decision **B** (26 Oct 2026) a WorkUnit exists only
  because a confirmed plan produced it; `createWorkUnit` is deferred in the contract. Anything that
  mounts it is out of contract, whichever agent wrote it.
- No second operator surface. `goat1_ui` is prior art (PRD AD-2), not a target.
