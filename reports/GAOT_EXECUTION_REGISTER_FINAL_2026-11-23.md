# GAOT A1–A10 / P01–P35 — Final Execution Register (evidence-backed)

**Executed:** 2026-11-23, live VPS `hermes@104.207.84.191`
**GAOT console:** `127.0.0.1:3100` (`systemd --user gaot-console.service`)
**Canonical (Mycelium stand-in):** `127.0.0.1:3200` (`systemd --user mycelium-canonical.service`)
**Database:** Postgres `lex_corpus` on `127.0.0.1:5432` (schemas: `public`, `drizzle`, `ag_catalog`)
**Seeded fixtures:** company `11111111-1111-4111-8111-111111111111` · issue `22222222-2222-4222-8222-222222222222` · binding `wu_e2e_test_0001` (work_unit) · **company-kind binding (added this run)**

> This register supersedes `GAOT_EXECUTION_REGISTER_2026-11-23.md`. Two fixes the brief said
> should have landed were verified this run: the **company-kind binding** is now present in the live
> DB, and the **canonical company read route** now answers live (source was present but the running
> process was stale — it was restarted under its systemd unit). Raw HTTP/DB captures:
> `reports/A1_A10_LIVE_EVIDENCE_2026-11-23.json`, `reports/A7_LIVE_EVIDENCE_2026-11-23.json`,
> `/home/hermes/gaot-scen/GAOT-SCENARIOS-RESULT.{json,md}`.

---

## Verdict table

| ID | Verdict | Evidence (one line) |
|---|---|---|
| **A1** | **PASS** | Live read 200; unbound 404 `mycelium_projection_not_bound`; `/api/mycelium/commands` 404; with canonical **stopped** health→`offline`, company/work-units/workers served **last-known 200**; restored 200. |
| **A2** | **BLOCKED** | Canonical read API answers `GET /v1/companies/:id` 200 and 401 without bearer, but `GET /v1/companies/:id/work-units` → 404 `canonical_command_route_missing`; DB has **no** `org./agents./audit./events.` schemas (only `public`, `drizzle`, `ag_catalog`). Lifecycle tables / audit-outbox not implemented. |
| **A3** | **PASS** | `PATCH /api/issues/2222…` → **409** `mycelium_projection_target_locked`; `issue-mutation-guard.test.ts` 1/1. |
| **A4** | **PARTIAL** | `worker-control.test.ts` **2/2**; guard is wired into `server/src/services/heartbeat.ts` (:150-151, :9157, :25055). Live denial not exercised: `agents=0`, agent bindings=0, no authenticated heartbeat available. |
| **A5** | **PASS** | `status-mapping.test.ts` 1/1 (only `ACCEPTED`→`done`); A7 live write mapped issue to `done`. |
| **A6** | **PASS** | `POST /api/mycelium/companies/…/work-units` → **201** `handoff:"gaot.mycelium.work-unit.create.v1"`, `result:"succeeded"`, `correlationId` echoed; row persisted in `genesis_command_receipts` (command_id `dfa21c56-ff85-422a-9faf-2fe1edb2a30f`). |
| **A7** | **PASS** | apply v3→200 applied; v4→200 applied; replay v4→202 duplicate; v3→202 stale; v4 divergent→**409**; re-point→**409**; no bearer→**401**; DB after `4\|h4\|e4`. |
| **A8** | **PARTIAL** | `contract-conformance.test.ts` **7/7**. Live Supabase/nonce/JWKS integration not configured (no `SUPABASE`/`JWKS` env), so live replay/expiry unverified. |
| **A9** | **BLOCKED** | No identity substrate: 0 users / 0 memberships / 0 RoleVersions; no JWKS/ES256 config. No route to exercise a positive 201 / five negative 403. |
| **A10** | **PARTIAL** | Mycelium tests **48/48**; runner-acceptance **19/19**; capability generator `--check` **passes** and `capability-contract.test.mjs` **2/2** (stale pin 152→154 corrected after `--check` confirmed 154 from source); 276 migration files present. Full repo build/typecheck and migration validation not run. |
| **P01–P35** | **PASS (35/35)** | `cd ~/gaot-scen && ./run-scenarios.sh` → `35/35 passed, 0 failed`, fresh run 2026-11-23. |

**Overall sign-off:** GAOT is **not Complete** under its own rule (all A1–A10 PASS in one live deployment).
Green with live/code evidence: **A1, A3, A5, A6, A7, P01–P35** (40 rows). Partially proven (code green,
live infra absent): **A4, A8, A10**. Blocked: **A2** (canonical lifecycle schema/collections),
**A9** (no identity substrate).

---

## Raw evidence

### A1 — read client fails closed + serves binding-scoped last-known (PASS)
```
health_live               200  {"status":"live",...}
company_live              200  {"canonicalId":"1111…","name":"E2E Test Company","status":"ACTIVE"}
unbound (9999…)           404  {"error":"mycelium_projection_not_bound"}
/api/mycelium/commands    404  (command client not exposed — W5 demotion)
--- canonical service stopped (systemctl --user stop mycelium-canonical.service; port closed: true) ---
health_offline            200  {"status":"offline","observedAt":"…"}
company_lastknown         200  {"canonicalId":"1111…","name":"E2E Test Company"}   ← from GAOT binding-scoped store
workunits_lastknown       200  [ …bound issue row… ]                                ← last-known
workers_lastknown         200  [ … ]
--- canonical service restarted (health_restored 200) ---
```

### A2 — canonical read API / lifecycle (BLOCKED)
```
GET /v1/companies/1111…            200  {"canonicalId":"1111…", "canonicalVersion":1795442670, "name":"E2E Test Company"}
GET /v1/companies/1111…/work-units 404  {"error":"canonical_command_route_missing"}
GET /v1/companies/1111… (no auth)  401  {"error":"service_token_required"}
pg_namespace (non-system)          ag_catalog, drizzle, public   ← no org./agents./audit./events.
```

### A3 — bound issue mutation guard (PASS)
```
PATCH /api/issues/22222222-2222-4222-8222-222222222222  409
{"error":"mycelium_projection_target_locked","reason":"Mycelium is the sole writer for this bound projection target", …}
```

### A4 — worker-control (PARTIAL: code green, live blocked)
```
server/src/mycelium/worker-control.test.ts ........ 2/2 pass
wired: server/src/services/heartbeat.ts:150-151 (import), :9157 (default lookup), :25055 (call)
live: agents=0, agent-kind bindings=0 → no Mycelium-controlled worker to deny
```

### A6 — governed work-unit handoff (PASS)
```
POST /api/mycelium/companies/1111…/work-units  201
{"handoff":"gaot.mycelium.work-unit.create.v1","receipt":{
  "commandId":"dfa21c56-ff85-422a-9faf-2fe1edb2a30f","canonicalVersion":1,
  "acceptedAt":"2026-11-23T14:47:35.206Z","route":"gaot-work-unit-dispatch",
  "correlationId":"corr-a6-20261123144735","result":"succeeded","recordedAt":"…",
  "evidence":["gaot:command:dfa21c56…","gaot:correlation:corr-a6-20261123144735"],
  "criterionKeys":["accepted"]}}
DB: genesis_command_receipts → idempotency_key=idem-a6-20261123144735, correlation_id=corr-a6-20261123144735,
    command_id=dfa21c56-ff85-422a-9faf-2fe1edb2a30f, canonical_version=1
```

### A7 — monotonic projection writer (PASS)
```
apply v3              200 {"result":"applied"}
apply v4              200 {"result":"applied"}
replay v4             202 {"result":"duplicate"}
stale v3              202 {"result":"stale"}
divergent v4 (hash)   409 {"error":"projection_write_rejected","reason":"A canonical version may not resolve to different projection content"}
re-point v4           409 {"reason":"A canonical projection binding may not be re-pointed to a different GAOT target"}
no bearer             401 {"error":"unauthorized"}
DB after: canonical_version=4 | source_hash=h4 | last_applied_event_id=e4 ; issue 2222… status=done (ACCEPTED→done)
```

### A10 — capability inventory / tests (PARTIAL)
```
server/src/mycelium + mycelium-projection-*.test.ts   13 files, 48 tests passed
tests/runner-acceptance                                3 files, 19 tests passed
generate-capability-contract.mjs --check               exit 0 (154 rows match source)
generate-capability-inventory.mjs --check              exit 0
packages/paperclip-runner/test/capability-contract.test.mjs  2/2 pass (pin corrected 152→154)
migrations present: 276 *.sql
```

### P01–P35 — scenario suite (PASS)
```
cd ~/gaot-scen && ./run-scenarios.sh
P01..P35 PASS   35/35 passed, 0 failed
written: ~/gaot-scen/GAOT-SCENARIOS-RESULT.json / .md
```

---

## Remaining blockers (exact)

1. **A2 — canonical lifecycle/collections.** `tools/mycelium-canonical/server.ts` implements
   `GET /v1/companies/:id` and `GET /v1/commands/receipts/:id`, not the seven collection reads, and the
   `org./agents./audit./events.` schemas do not exist in `lex_corpus`. Closing A2 requires the real
   Mycelium lifecycle schema + collection read API (a build, not a test fix).
2. **A9 — identity substrate.** 0 users/memberships/RoleVersions and no JWKS. Closing A9 requires
   seeded actors, memberships, RoleVersions and an ES256 JWKS.
3. **A4/A8 live.** A4 needs one bound agent + an authenticated heartbeat call; A8 needs the
   Supabase/nonce/JWKS configuration. Both are code-green today.
