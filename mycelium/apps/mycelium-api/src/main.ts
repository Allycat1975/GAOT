import { createDatabase } from "@genesis/database";
import { sql } from "kysely";
import { createPostgresMyceliumCommandService } from "@genesis/mycelium-control-plane";
import { createMyceliumApi, type MyceliumHealthPort } from "./http.js";
import { createPostgresIdempotencyStore, createPostgresReplayAuthorizer } from "./idempotency.js";
import { PostgresGaotReadPort } from "./repository.js";
import { SupabaseActorAuthenticator } from "./supabase-auth.js";

const API_VERSION = "0.1.0";

const databaseUrl = process.env.DATABASE_URL;
const bearerToken = process.env.MYCELIUM_API_TOKEN;
const port = Number(process.env.MYCELIUM_API_PORT ?? "3200");
const host = process.env.MYCELIUM_API_HOST?.trim() || "127.0.0.1";

if (!databaseUrl) throw new Error("DATABASE_URL is required for Mycelium API startup.");
if (!bearerToken || bearerToken.length < 32) throw new Error("MYCELIUM_API_TOKEN must be at least 32 characters.");
if (!Number.isInteger(port) || port < 1 || port > 65535) throw new Error("MYCELIUM_API_PORT must be a valid TCP port.");
if (!host) throw new Error("MYCELIUM_API_HOST must not be empty.");

const db = createDatabase(databaseUrl);
const supabaseJwtSecret = process.env.SUPABASE_JWT_SECRET?.trim();
const supabaseJwksUrl = process.env.SUPABASE_JWKS_URL?.trim();
const supabaseJwksJson = process.env.SUPABASE_JWKS_JSON?.trim();
const authConfigured = (supabaseJwtSecret && supabaseJwtSecret.length >= 32) || supabaseJwksUrl || supabaseJwksJson;
const provisioningApprovalReference = process.env.MYCELIUM_PROVISIONING_APPROVAL_REFERENCE?.trim();
const commandPort = authConfigured
  ? createPostgresMyceliumCommandService(db)
  : undefined;
const idempotencyStore = createPostgresIdempotencyStore(db);
/**
 * A replay returns a stored receipt without executing the command, so the same
 * policy decision the command service makes has to be made here too — otherwise
 * a receipt outlives the caller's authority.
 */
const replayAuthorizer = createPostgresReplayAuthorizer(db);
const actorAuthenticator = authConfigured
  ? new SupabaseActorAuthenticator(db, supabaseJwtSecret, undefined, supabaseJwksUrl, supabaseJwksJson)
  : undefined;

/**
 * PRD §5 health shape. `unreceiptedRuns` counts *terminal, non-successful* runs
 * that produced no `mycelium.run_receipts` row — the field means what its name
 * says: a run that stopped badly left no receipt explaining why. `SUCCEEDED`
 * runs are excluded because run/complete records evidence, not a receipt, so
 * counting them would report every success as a defect. Terminality is read
 * from `completed_at`, not from a hard-coded status list, so a future widening
 * of `mycelium.runs.status` (see 000024) cannot silently drop rows from the
 * count. `lastRunAt` is when a run last started.
 * The licence register is deliberately not reported: it belongs to the harness.
 */
const healthPort: MyceliumHealthPort = {
  async inspect() {
    const observedAt = new Date().toISOString();
    try {
      await db.selectFrom("org.organisations").select("id").limit(1).execute();
    } catch {
      return { status: "offline", version: API_VERSION, observedAt, lastRunAt: null, pendingEscalations: 0, unreceiptedRuns: 0 };
    }
    try {
      const { rows } = await sql<{ last_run_at: Date | null; pending_escalations: string; unreceipted_runs: string }>`
        select
          (select max(coalesce(started_at, created_at)) from mycelium.runs) as last_run_at,
          (select count(*) from mycelium.escalations where status = 'PENDING') as pending_escalations,
          (select count(*) from mycelium.runs r
             where r.completed_at is not null
               and r.status <> 'SUCCEEDED'
               and not exists (select 1 from mycelium.run_receipts rr where rr.run_id = r.id)) as unreceipted_runs
      `.execute(db);
      const row = rows[0];
      return {
        status: "live",
        version: API_VERSION,
        observedAt,
        lastRunAt: row?.last_run_at ? new Date(row.last_run_at).toISOString() : null,
        pendingEscalations: Number(row?.pending_escalations ?? 0),
        unreceiptedRuns: Number(row?.unreceipted_runs ?? 0),
      };
    } catch {
      // The harness-contract tables arrive with migration 000023; until then the
      // service is up but its harness fields are unknown.
      return { status: "degraded", version: API_VERSION, observedAt, lastRunAt: null, pendingEscalations: 0, unreceiptedRuns: 0 };
    }
  },
};

const server = createMyceliumApi({ readPort: new PostgresGaotReadPort(db), healthPort, idempotencyStore, replayAuthorizer, bearerToken, ...(commandPort && actorAuthenticator ? { commandPort, actorAuthenticator } : {}), ...(provisioningApprovalReference ? { provisioningApprovalReference } : {}) });
server.listen(port, host, () => console.log(`Mycelium API listening on ${host}:${port}`));

const shutdown = async (): Promise<void> => {
  server.close();
  await db.destroy();
};
process.once("SIGINT", () => void shutdown());
process.once("SIGTERM", () => void shutdown());
