#!/usr/bin/env node
/**
 * Seed the two-service development environment with one canonical organisation,
 * one GAOT company and the projection binding between them.
 *
 * Idempotent: an existing organisation, company or binding is reused.
 *
 *   node scripts/seed-two-service.mjs
 *
 * This is development seed data. It is not a Guardian role, not an authority
 * grant, and it creates nothing the policy engine would accept as authorisation.
 */
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(here, "..");
const require = createRequire(path.join(repoRoot, "server", "package.json"));
const postgres = require("postgres");

const GAOT_PORT = process.env.GAOT_PORT ?? "3100";
const PG = process.env.GAOT_PG_URL ?? "postgres://paperclip:paperclip@127.0.0.1:54329";
const MYCELIUM_DB = process.env.MYCELIUM_DB_URL ?? `${PG}/mycelium`;
const GAOT_DB = process.env.GAOT_DB_URL ?? `${PG}/paperclip`;

const log = (...a) => console.log("[seed]", ...a);

async function canonicalOrganisation() {
  const sql = postgres(MYCELIUM_DB, { max: 1 });
  try {
    const rows = await sql`
      insert into org.organisations (name, slug, status, default_autonomy_level)
      values ('Genesis Holdings', 'genesis-holdings', 'ACTIVE', 'GUIDED')
      on conflict (slug) do update set name = excluded.name
      returning id
    `;
    return rows[0].id;
  } finally {
    await sql.end();
  }
}

async function gaotCompany() {
  const existing = await fetch(`http://127.0.0.1:${GAOT_PORT}/api/companies`).then((r) => r.json());
  const found = Array.isArray(existing) ? existing.find((c) => c.name === "Genesis Holdings") : undefined;
  if (found) return found.id;
  const created = await fetch(`http://127.0.0.1:${GAOT_PORT}/api/companies`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ name: "Genesis Holdings" }),
  }).then((r) => r.json());
  if (!created?.id) throw new Error(`company creation failed: ${JSON.stringify(created).slice(0, 200)}`);
  return created.id;
}

async function bind(companyId, canonicalId) {
  const sql = postgres(GAOT_DB, { max: 1 });
  try {
    // Re-point an existing binding: a stale canonical id is worse than none,
    // because reads would answer from a company that no longer exists.
    await sql`
      insert into genesis_projection_bindings
        (id, company_id, canonical_system, canonical_id, projection_kind,
         local_target_kind, local_target_id, canonical_version, source_hash,
         observed_at, created_at, updated_at)
      values
        (gen_random_uuid(), ${companyId}, 'mycelium', ${canonicalId}, 'company',
         'company', ${companyId}, '1', 'seed', now(), now(), now())
      on conflict (company_id, local_target_kind, local_target_id) do update
        set canonical_id = excluded.canonical_id,
            canonical_version = excluded.canonical_version,
            source_hash = excluded.source_hash,
            observed_at = now(),
            updated_at = now()
    `;
  } finally {
    await sql.end();
  }
}

const organisationId = await canonicalOrganisation();
const companyId = await gaotCompany();
await bind(companyId, organisationId);

log("canonical organisation", organisationId);
log("GAOT company         ", companyId);
log("binding written; verify with:");
log(`  curl http://127.0.0.1:${GAOT_PORT}/api/mycelium/companies/${companyId}`);
