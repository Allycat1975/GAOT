import { mkdir, writeFile } from "node:fs/promises";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { roleVersionJsonSchema } from "../dist/index.js";

/**
 * Emits the canonical Role Version JSON Schema (Build Bible §41).
 * Run after `pnpm build` in this package.
 */
const here = dirname(fileURLToPath(import.meta.url));
const target = resolve(here, "../../../schemas/roles/role-version.v1.json");

const schema = {
  $id: "https://genesis.local/schema/role-version.v1.json",
  title: "Genesis Role Version",
  ...roleVersionJsonSchema(),
};

await mkdir(dirname(target), { recursive: true });
await writeFile(target, `${JSON.stringify(schema, null, 2)}\n`, "utf8");
console.log(`Wrote ${target}`);
