import postgres from "postgres";
const sql = postgres("postgres://paperclip:paperclip@127.0.0.1:54329/paperclip", { max: 1 });
try {
  const t = await sql`select table_name from information_schema.tables where table_schema='public' and (table_name like '%observation%' or table_name like 'genesis_%')`;
  console.log("TABLES:", t.map(r=>r.table_name).join(","));
  const c = await sql`select column_name from information_schema.columns where table_name='genesis_command_receipts' order by ordinal_position`;
  console.log("RECEIPT COLS:", c.map(r=>r.column_name).join(","));
  const m = await sql`select count(*)::int as n from drizzle.__drizzle_migrations`;
  console.log("MIGRATIONS APPLIED:", JSON.stringify(m));
  const last = await sql`select hash, created_at from drizzle.__drizzle_migrations order by id desc limit 3`;
  console.log("LAST:", JSON.stringify(last));
} catch (e) { console.log("ERR", e.message); } finally { await sql.end(); }
