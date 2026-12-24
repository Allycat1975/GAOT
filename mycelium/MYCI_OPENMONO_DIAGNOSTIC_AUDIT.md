# MYCI / OpenMono Diagnostic Audit

Status: code gates green; live ACP/WSL worker verification complete.

## Objective

Verify governed goal persistence and execution through the DeepSeek-backed OpenMono worker, reliable ACP/VS Code connectivity, tenant isolation, auditability, and restart recovery.

## Workstreams

### W1 — Infrastructure and worker health

- Verify WSL 2, Docker, Ollama, the configured model, and ACP workers on ports
  7476–7478.
- Verify a minimal completion and a tool-call request from the ACP runtime.
- Verify workspace lock registration, restart recovery, and credential redaction.

### W2 — Goal lifecycle and canonical state

- Add governed `CreateGoal`, `UpdateGoal`, and `AchieveGoal` commands.
- Validate tenancy, parent goals, fields, and legal status transitions.
- Persist mutations transactionally in `work.goals` with audit and outbox events.
- Enforce RLS, actor authority, idempotency, and worker goal-context propagation.
- Expose explicit command routes; keep generic mutation routes forbidden.

### W3 — Independent review and release gates

- Test cross-tenant isolation, approval boundaries, retries, restart recovery,
  event completeness, evidence binding, and executor/critic separation.
- Reject release until every gate has authoritative runtime or test evidence.

## Current evidence

- `work.goals` and `GET /v1/companies/:companyId/goals` exist.
- The command port now exposes governed `createGoal`, `updateGoal`, and
  `achieveGoal` operations with validation, policy authorization, and
  transactional audit/outbox persistence.
- Explicit API routes are available at `/v1/commands/goal/{create,update,achieve}`;
  authenticated actor identity is never taken from a spoofable request body.
- Migration `000022_mycelium_rls_and_goal_version.sql` closes Mycelium-table RLS
  gaps and adds monotonic goal versions; parent cycles and owner-principal
  mismatches are rejected.
- Windows VS Code cannot auto-spawn the agent because Docker is not on PATH;
  WSL ACP registration is required.
- Full typecheck/build/lint/test and migration validation pass. ACP listeners on
  ports `7476`–`7478` are live, and the WSL relay returns the Ollama model
  catalog without requiring inbound firewall access. Direct authenticated HTTPS
  to Ollama Cloud succeeds, and the relay routes `/v1/chat/completions` through
  that path for `deepseek-v4-flash:cloud`, avoiding the blocked Ollama-process
  outbound hop. A live relay completion returned HTTP 200 with a valid DeepSeek
  response, and all three worker containers were restarted with the configured
  model and endpoint.
- The `deepseek-v4-flash:cloud` model catalog is reachable directly and from
  Docker/WSL through the relay; worker requests use the authenticated cloud
  route described above.
- Supervised launchers are available in `scripts/start-openmono-acp.sh` and
  `scripts/start-openmono-workers.sh`; the latter provisions planner, builder,
  and critic workers on ACP ports 7476–7478 with `unless-stopped` recovery.
- `scripts/wsl-ollama-relay.py` bridges Docker/WSL requests through Windows
  PowerShell interop and is started automatically by both launchers.

## Implementation order

1. Stabilise worker/ACP health and restart behavior.
2. Add goal command contracts and transition validators.
3. Add transactional repository, audit/outbox, RLS, and idempotency.
4. Add API routes and the OpenMono `/goal` adapter.
5. Propagate goal context and progress across three workers.
6. Run build, typecheck, migration, tenancy, security, and restart tests.
7. Obtain independent review and record the final readiness decision.
