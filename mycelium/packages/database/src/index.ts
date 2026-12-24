import { Kysely, PostgresDialect } from "kysely";
import { Pool } from "pg";
import type { Database } from "./types.js";

/**
 * Connection factory (Build Bible §7).
 *
 * PostgreSQL is the system of record. All writes occur through aggregate /
 * application services rather than arbitrary table updates.
 */
export function createDatabase(connectionString: string): Kysely<Database> {
  const pool = new Pool({ connectionString, max: 10 });
  return new Kysely<Database>({
    dialect: new PostgresDialect({ pool }),
  });
}

export type { Database } from "./types.js";
