import { spawnSync } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const vitestEntryPoint = path.join(repoRoot, "node_modules", "vitest", "vitest.mjs");

export function vitestCommand(args) {
  return {
    command: process.execPath,
    args: [vitestEntryPoint, ...args],
  };
}

export function spawnVitest(args, options) {
  const invocation = vitestCommand(args);
  return spawnSync(invocation.command, invocation.args, options);
}
