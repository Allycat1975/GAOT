#!/usr/bin/env node
/**
 * Apply the canonical migrations to the development database.
 *
 * The embedded PostgreSQL build ships without `pgvector`, so two canonical
 * migrations cannot apply unmodified:
 *   - 000001_extensions.sql  `CREATE EXTENSION vector`
 *   - 000009_memory.sql      `embedding vector(1536)`
 *
 * This script writes patched copies into `.local-state/migrations-dev` (the
 * extension line dropped, the column typed `jsonb`) and applies those, using the
 * same `_migrations` ledger as the canonical runner so a later canonical run
 * skips what is already applied. The canonical migration files are never edited.
 *
 *   DATABASE_URL=... node scripts/dev-migrate.mjs
 */
import { readFileSync, readdirSync, writeFileSync, mkdirSync, existsSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";

const here = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(here, "..");
const require = createRequire(path.join(repoRoot, "server", "package.json"));
const postgres = require("postgres");

const myciDir = process.env.MYCI_DIR ?? path.join(process.env.HOME ?? "", "Downloads", "MYCI Company");
const migrationsDir = path.join(myciDir, "migrations");
const patchedDir = path.join(repoRoot, ".local-state", "migrations-dev");
const databaseUrl = process.env.DATABASE_URL;

if (!databaseUrl) {
  console.error("[dev-migrate] DATABASE_URL is required");
  process.exit(2);
}
if (!existsSync(migrationsDir)) {
  console.error(`[dev-migrate] no migrations at ${migrationsDir}`);
  process.exit(2);
}

mkdirSync(patchedDir, { recursive: true });

const files = readdirSync(migrationsDir).filter((f) => f.endsWith(".sql")).sort();
let patched = 0;
for (const file of files) {
  const original = readFileSync(path.join(migrationsDir, file), "utf8");
  const next = original
    .replace(/^\s*CREATE EXTENSION IF NOT EXISTS vector;\s*$/gm, "-- pgvector absent in the embedded build: extension skipped\n")
    .replace(/vector\(\s*1536\s*\)/g, "jsonb");
  if (next !== original) patched += 1;
  writeFileSync(path.join(patchedDir, file), next, "utf8");
}

const sql = postgres(databaseUrl, { max: 1, onnotice: () => {} });

try {
  await sql`create table if not exists _migrations (name text primary key, applied_at timestamptz not null default now())`;
  const applied = new Set((await sql`select name from _migrations`).map((r) => r.name));

  let count = 0;
  let failed = false;
  for (const file of files) {
    if (applied.has(file)) continue;
    const body = readFileSync(path.join(patchedDir, file), "utf8");
    try {
      await sql.begin(async (tx) => {
        await tx.unsafe(body);
        await tx`insert into _migrations (name) values (${file})`;
      });
      count += 1;
    } catch (error) {
      console.error(`[dev-migrate] FAILED ${file}: ${error.message}`);
      failed = true;
      break;
    }
  }

  console.log(`[dev-migrate] applied ${count} of ${files.length} migrations (${patched} patched for missing pgvector)`);
  if (!failed && count === 0) console.log("[dev-migrate] schema already current");
  if (failed) process.exitCode = 1;
} finally {
  await sql.end({ timeout: 5 });
}
