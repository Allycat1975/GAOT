import { readdir, readFile } from "node:fs/promises";
import { existsSync } from "node:fs";
import { join, resolve } from "node:path";
import { Client } from "pg";

/**
 * Migration runner (Build Bible §112).
 *
 * Migration files are authoritative. Never use automatic ORM schema
 * synchronisation in production.
 *
 * Uses the `pg` simple query protocol directly so that a migration file may
 * contain multiple statements and dollar-quoted function bodies.
 */
export async function runMigrations(connectionString: string): Promise<void> {
  const client = new Client({ connectionString });
  await client.connect();

  try {
    await client.query(`
      CREATE TABLE IF NOT EXISTS _migrations (
        name text PRIMARY KEY,
        applied_at timestamptz NOT NULL DEFAULT now()
      )
    `);

    // `pnpm --filter @genesis/database migrate` runs with this package as the
    // working directory, while the canonical migration ledger lives at the
    // workspace root. Keep a package-local option for standalone consumers,
    // then resolve the checked-in root set used by the Genesis workspace.
    const migrationsDir = [
      resolve(process.cwd(), "migrations"),
      resolve(process.cwd(), "../../migrations"),
    ].find((candidate) => {
      return existsSync(candidate);
    });
    if (!migrationsDir) throw new Error("No canonical migrations directory found.");
    const files = (await readdir(migrationsDir))
      .filter((f) => f.endsWith(".sql"))
      .sort();

    const applied = await client.query<{ name: string }>(
      "SELECT name FROM _migrations",
    );
    const appliedSet = new Set(applied.rows.map((r) => r.name));

    for (const file of files) {
      if (appliedSet.has(file)) continue;
      const contents = await readFile(join(migrationsDir, file), "utf8");
      await client.query("BEGIN");
      try {
        await client.query(contents);
        await client.query("INSERT INTO _migrations (name) VALUES ($1)", [file]);
        await client.query("COMMIT");
        console.log(`Applied migration: ${file}`);
      } catch (err) {
        await client.query("ROLLBACK");
        throw err;
      }
    }
  } finally {
    await client.end();
  }
}

// CLI entrypoint
if (
  process.argv[1]?.endsWith("migrate.ts") ||
  process.argv[1]?.endsWith("migrate.js")
) {
  const url = process.env.DATABASE_URL;
  if (!url) {
    console.error("DATABASE_URL is required to run migrations.");
    process.exit(1);
  }
  runMigrations(url).catch((err) => {
    console.error(err);
    process.exit(1);
  });
}
