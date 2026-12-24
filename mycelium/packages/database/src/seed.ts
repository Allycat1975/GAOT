import { sql } from "kysely";
import { createDatabase } from "./index.js";

/**
 * Development seed (Build Bible §111).
 *
 * Demo Organisation, Human Owner, Genesis CEO, Group CRO/COO/CTO, Governance
 * Officer, one demo project, sample tasks, example role versions, safe mock
 * capabilities.
 */
export async function seed(connectionString: string): Promise<void> {
  const db = createDatabase(connectionString);

  // Demo organisation
  const org = await sql<{ id: string }>`
    INSERT INTO org.organisations (name, slug, status, default_autonomy_level)
    VALUES ('Demo Organisation', 'demo', 'ACTIVE', 'GUIDED')
    RETURNING id
  `.execute(db);
  const organisationId = org.rows[0]?.id;
  if (!organisationId) throw new Error("Failed to seed organisation");

  // Human owner
  const user = await sql<{ id: string }>`
    INSERT INTO identity.users (auth_subject, email, display_name, status)
    VALUES ('demo-owner', 'owner@demo.example', 'Demo Owner', 'ACTIVE')
    RETURNING id
  `.execute(db);
  const userId = user.rows[0]?.id;
  if (!userId) throw new Error("Failed to seed user");

  await sql`
    INSERT INTO org.memberships (organisation_id, user_id, role, status)
    VALUES (${organisationId}, ${userId}, 'OWNER', 'ACTIVE')
  `.execute(db);

  // Safe mock capabilities (Build Bible §103)
  const capabilityKeys = [
    "memory.search",
    "web.search",
    "project.read",
    "task.read",
    "task.create",
    "document.read",
    "document.create",
    "email.draft",
    "email.send",
    "calendar.read",
    "calendar.create",
    "relationship.search",
    "relationship.create",
    "code.workspace.read",
    "code.workspace.modify",
    "code.test",
    "notification.create",
  ];

  for (const key of capabilityKeys) {
    await sql`
      INSERT INTO tools.capabilities (key, name, description, category, risk_class, input_schema_ref, output_schema_ref, enabled)
      VALUES (${key}, ${key}, ${`Mock capability ${key}`}, 'READ', 'R0', 'schemas/tools/input.json', 'schemas/tools/output.json', true)
      ON CONFLICT (key) DO NOTHING
    `.execute(db);
  }

  console.log(`Seeded demo organisation ${organisationId}`);
  await db.destroy();
}

// CLI entrypoint
if (process.argv[1]?.endsWith("seed.ts") || process.argv[1]?.endsWith("seed.js")) {
  const url = process.env.DATABASE_URL;
  if (!url) {
    console.error("DATABASE_URL is required to seed.");
    process.exit(1);
  }
  seed(url).catch((err) => {
    console.error(err);
    process.exit(1);
  });
}
