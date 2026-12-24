import { describe, expect, it } from "vitest";
import { findRedactions, redactFreeText } from "@genesis/mycelium-contracts";

/**
 * Escalation questions and answers are free text: an agent writes the question,
 * a human replies. Either can carry a credential, so the projection scrubs it
 * before it crosses the read boundary. These tests state exactly what is
 * removed and — just as importantly — that ordinary prose is left alone.
 */
describe("redactFreeText", () => {
  it("redacts an Authorization bearer token but keeps the scheme readable", () => {
    const redacted = redactFreeText("I called it with Authorization: Bearer abcDEF1234567890ghi and it worked");
    expect(redacted).toBe("I called it with Authorization: Bearer [REDACTED] and it worked");
    expect(redacted).not.toContain("abcDEF1234567890ghi");
  });

  it("redacts credentials embedded in a connection string, keeping host and database", () => {
    const redacted = redactFreeText("use postgres://appuser:s3cr3t-pass@db.internal:5432/mycelium please");
    expect(redacted).toBe("use postgres://[REDACTED]@db.internal:5432/mycelium please");
    expect(redacted).not.toContain("s3cr3t-pass");
  });

  it("redacts named secret assignments and a provider key", () => {
    expect(redactFreeText("password=hunter2hunter2 and token: 9988776655")).toBe("password=[REDACTED] and token: [REDACTED]");
    const providerKey = redactFreeText("the key is sk-live-abcdefghijklmnop1234");
    expect(providerKey).toContain("[REDACTED:api_key]");
    expect(providerKey).not.toContain("abcdefghijklmnop1234");
  });

  it("redacts a JWT, a private key block, an AWS key id and a forge token", () => {
    expect(redactFreeText("jwt eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozjgNryP4J3jVmNHl0w5N_XgL0n3I9PlFUP0THsR8U")).toBe("jwt [REDACTED:jwt]");
    expect(redactFreeText("-----BEGIN RSA PRIVATE KEY-----\nMIIEow\n-----END RSA PRIVATE KEY-----")).toBe("[REDACTED:private_key]");
    expect(redactFreeText("AKIAIOSFODNN7EXAMPLE")).toBe("[REDACTED:aws_access_key_id]");
    expect(redactFreeText("ghp_1234567890abcdefghijABCDEFGHIJ1234")).toBe("[REDACTED:scm_token]");
  });

  it("leaves an ordinary question untouched, including a digest and the word token", () => {
    const question = "Should the run record the sha256 9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08, and which token budget applies?";
    expect(redactFreeText(question)).toBe(question);
    expect(findRedactions(question)).toEqual([]);
  });

  it("is idempotent, so reading twice cannot double-scrub", () => {
    const once = redactFreeText("Bearer abcDEF1234567890ghi");
    expect(redactFreeText(once)).toBe(once);
  });

  it("reports the kinds it removed, so an audit can see what a projection hid", () => {
    expect(findRedactions("password=hunter2hunter2 then Bearer abcDEF1234567890ghi")).toEqual([
      "authorization_header",
      "named_secret_assignment",
    ]);
  });
});
