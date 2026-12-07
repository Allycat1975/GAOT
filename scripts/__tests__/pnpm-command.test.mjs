import assert from "node:assert/strict";
import test from "node:test";

import { vitestCommand } from "../pnpm-command.mjs";

test("uses the repository's installed Vitest entry point", () => {
  const invocation = vitestCommand(["run"]);
  assert.equal(invocation.command, process.execPath);
  assert.deepEqual(invocation.args.slice(-1), ["run"]);
  assert.match(invocation.args[0], /node_modules[\\/]vitest[\\/]vitest\.mjs$/);
});

test("forwards Vitest arguments without a shell wrapper", () => {
  const invocation = vitestCommand(["run", "server/src/a test.ts"]);
  assert.deepEqual(invocation.args.slice(-2), ["run", "server/src/a test.ts"]);
  assert.equal(invocation.args.length, 3);
  assert.equal(invocation.command, process.execPath);
});
