#!/usr/bin/env node
/**
 * Contract surface guard.
 *
 * Refuses any change that removes an exported identifier from the contract
 * package. Additions are allowed and reported; removals fail the check.
 *
 *   node scripts/check-contract-surface.mjs           # verify
 *   node scripts/check-contract-surface.mjs --update  # accept current surface
 *
 * The baseline lives in scripts/contract-surface-baseline.json and is committed,
 * so "nothing was lost" is a test rather than a promise.
 */
import { readFileSync, writeFileSync, existsSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(here, "..");
const baselinePath = path.join(here, "contract-surface-baseline.json");

/** Files whose exported surface is guarded. */
const TARGETS = [
  "packages/mycelium-contracts/src/index.ts",
];

const EXPORT_PATTERN = /^export\s+(?:declare\s+)?(?:interface|type|const|function|class|enum)\s+([A-Za-z0-9_]+)/gm;
const NAMESPACE_PATTERN = /^export\s+\*\s+as\s+([A-Za-z0-9_]+)/gm;
const REEXPORT_PATTERN = /^export\s+(?:type\s+)?\{([^}]+)\}/gm;

function exportsOf(filePath) {
  const source = readFileSync(filePath, "utf8");
  const names = new Set();
  for (const match of source.matchAll(EXPORT_PATTERN)) names.add(match[1]);
  for (const match of source.matchAll(NAMESPACE_PATTERN)) names.add(match[1]);
  for (const match of source.matchAll(REEXPORT_PATTERN)) {
    for (const part of match[1].split(",")) {
      const name = part.trim().split(/\s+as\s+/).pop();
      if (name) names.add(name.trim());
    }
  }
  return [...names].sort();
}

const current = {};
for (const relative of TARGETS) {
  const absolute = path.join(repoRoot, relative);
  if (!existsSync(absolute)) {
    console.error(`[contract-surface] missing target: ${relative}`);
    process.exit(1);
  }
  current[relative] = exportsOf(absolute);
}

if (process.argv.includes("--update")) {
  writeFileSync(baselinePath, `${JSON.stringify(current, null, 2)}\n`, "utf8");
  const total = Object.values(current).reduce((n, list) => n + list.length, 0);
  console.log(`[contract-surface] baseline written: ${total} exports across ${TARGETS.length} file(s)`);
  process.exit(0);
}

if (!existsSync(baselinePath)) {
  console.error("[contract-surface] no baseline; run with --update once");
  process.exit(1);
}

const baseline = JSON.parse(readFileSync(baselinePath, "utf8"));
let removed = 0;
let added = 0;

for (const [relative, expected] of Object.entries(baseline)) {
  const actual = current[relative] ?? [];
  const actualSet = new Set(actual);
  const expectedSet = new Set(expected);
  const gone = expected.filter((name) => !actualSet.has(name));
  const fresh = actual.filter((name) => !expectedSet.has(name));
  if (gone.length) {
    removed += gone.length;
    console.error(`[contract-surface] REMOVED from ${relative}:`);
    for (const name of gone) console.error(`  - ${name}`);
  }
  if (fresh.length) {
    added += fresh.length;
    console.log(`[contract-surface] added to ${relative}: ${fresh.join(", ")}`);
  }
}

if (removed > 0) {
  console.error(`[contract-surface] FAIL — ${removed} identifier(s) removed. Restore them or alias them; do not drop contract surface.`);
  process.exit(1);
}

const total = Object.values(current).reduce((n, list) => n + list.length, 0);
console.log(`[contract-surface] PASS — ${total} exports, ${added} added, 0 removed`);
