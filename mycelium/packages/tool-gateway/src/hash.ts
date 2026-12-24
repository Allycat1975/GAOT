import { createHash } from "node:crypto";

/**
 * Deterministic hashing for tool payloads and authorisation snapshots.
 *
 * The payload hash binds an approval to the exact bytes that were approved
 * (SEC-005). It must be stable across processes and key orderings.
 */

/** Canonical JSON: object keys are sorted recursively. */
export function canonicalJson(value: unknown): string {
  return JSON.stringify(sortValue(value));
}

function sortValue(value: unknown): unknown {
  if (Array.isArray(value)) {
    return value.map(sortValue);
  }
  if (value !== null && typeof value === "object") {
    const entries = Object.entries(value as Record<string, unknown>)
      .filter(([, v]) => v !== undefined)
      .sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0));
    const result: Record<string, unknown> = {};
    for (const [key, v] of entries) {
      result[key] = sortValue(v);
    }
    return result;
  }
  return value;
}

export function sha256Hex(input: string): string {
  return createHash("sha256").update(input, "utf8").digest("hex");
}

/** Stable content hash of any JSON-serialisable value. */
export function contentHash(value: unknown): string {
  return sha256Hex(canonicalJson(value));
}
