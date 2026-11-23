import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { afterEach, describe, expect, it } from "vitest";

import {
  createFileToolAuthorisationNonceStore,
  signToolAuthorisationEnvelope,
  verifyToolAuthorisationEnvelope,
  type ToolAuthorisationEnvelope,
} from "./tool-authorisation-envelope.js";

const SECRET = "envelope-secret-for-tests-0123456789";
const OTHER_SECRET = "a-different-secret-0123456789abcdefgh";

const NOW = new Date("2026-11-23T12:00:00.000Z");

function envelope(overrides: Partial<ToolAuthorisationEnvelope> = {}): ToolAuthorisationEnvelope {
  const unsigned: ToolAuthorisationEnvelope = {
    organisationId: "org-1",
    workUnitId: "wu-1",
    runId: "run-1",
    capabilityKey: "github.create_issue",
    riskClass: "R1",
    payloadHash: "sha256:payload",
    issuedAt: "2026-11-23T11:59:00.000Z",
    expiresAt: "2026-11-23T12:05:00.000Z",
    nonce: "nonce-1",
    signature: "",
    ...overrides,
  };
  return {
    ...unsigned,
    // A tampered field must be re-signed to isolate the binding check from the
    // signature check, so signing always happens over the final field values.
    signature: signToolAuthorisationEnvelope(unsigned, SECRET),
  };
}

const now = () => NOW;

function verify(value: ToolAuthorisationEnvelope, expectBindings = {}) {
  return verifyToolAuthorisationEnvelope(value, {
    secret: SECRET,
    now,
    expect: {
      organisationId: "org-1",
      capabilityKey: "github.create_issue",
      payloadHash: "sha256:payload",
      ...expectBindings,
    },
  });
}

describe("verifyToolAuthorisationEnvelope", () => {
  it("accepts a current envelope that is signed by Mycelium and bound to the action", () => {
    expect(verify(envelope())).toEqual({ valid: true });
  });

  it("refuses a missing envelope before anything else", () => {
    expect(verifyToolAuthorisationEnvelope(undefined, { secret: SECRET, now })).toEqual({
      valid: false,
      code: "AUTHORISATION_ENVELOPE_REQUIRED",
      message: expect.any(String),
    });
  });

  it("refuses a signed envelope issued for a different payload", () => {
    const verdict = verify(envelope({ payloadHash: "sha256:other-payload" }));
    expect(verdict).toMatchObject({ valid: false, code: "AUTHORISATION_ENVELOPE_MISMATCH" });
  });

  it("refuses a correctly shaped envelope whose signature came from another key", () => {
    const forged = { ...envelope(), signature: "" };
    forged.signature = signToolAuthorisationEnvelope(forged, OTHER_SECRET);
    expect(verify(forged)).toMatchObject({ valid: false, code: "ENVELOPE_SIGNATURE_INVALID" });
  });

  it("refuses a field changed after signing, even though it is still well formed", () => {
    const tampered = envelope();
    tampered.runId = "run-2";
    expect(verify(tampered)).toMatchObject({
      valid: false,
      code: "ENVELOPE_SIGNATURE_INVALID",
    });
  });

  it("refuses an expired envelope", () => {
    const verdict = verify(envelope({ expiresAt: "2026-11-23T11:59:30.000Z" }));
    expect(verdict).toMatchObject({ valid: false, code: "AUTHORISATION_ENVELOPE_EXPIRED" });
  });

  it("refuses an envelope dated in the future", () => {
    const verdict = verify(envelope({ issuedAt: "2026-11-23T12:01:00.000Z" }));
    expect(verdict).toMatchObject({ valid: false, code: "AUTHORISATION_ENVELOPE_EXPIRED" });
  });

  it("fails closed when no signing secret is configured", () => {
    expect(verifyToolAuthorisationEnvelope(envelope(), { secret: "too-short", now })).toMatchObject({
      valid: false,
      code: "AUTHORISATION_ENVELOPE_UNVERIFIABLE",
    });
  });

  it("refuses an unknown risk class", () => {
    const bad = envelope();
    (bad as { riskClass: string }).riskClass = "R9";
    expect(verify(bad)).toMatchObject({
      valid: false,
      code: "AUTHORISATION_ENVELOPE_MALFORMED",
    });
  });
});

describe("createFileToolAuthorisationNonceStore", () => {
  let directory: string | undefined;

  afterEach(() => {
    if (directory) rmSync(directory, { recursive: true, force: true });
    directory = undefined;
  });

  it("burns a nonce once and refuses the replay", async () => {
    directory = mkdtempSync(path.join(tmpdir(), "gaot-nonce-"));
    const store = createFileToolAuthorisationNonceStore(directory);

    await expect(store.consume("nonce-1", "2099-01-01T00:00:00.000Z")).resolves.toBe(true);
    await expect(store.consume("nonce-1", "2099-01-01T00:00:00.000Z")).resolves.toBe(false);
  });

  it("lets exactly one of two concurrent callers win", async () => {
    directory = mkdtempSync(path.join(tmpdir(), "gaot-nonce-"));
    const store = createFileToolAuthorisationNonceStore(directory);

    const results = await Promise.all([
      store.consume("race", "2099-01-01T00:00:00.000Z"),
      store.consume("race", "2099-01-01T00:00:00.000Z"),
    ]);
    expect(results.filter(Boolean)).toHaveLength(1);
  });

  it("survives a restart, so a replay still fails after a redeploy", async () => {
    directory = mkdtempSync(path.join(tmpdir(), "gaot-nonce-"));
    await createFileToolAuthorisationNonceStore(directory).consume(
      "durable",
      "2099-01-01T00:00:00.000Z",
    );

    const restarted = createFileToolAuthorisationNonceStore(directory);
    await expect(restarted.consume("durable", "2099-01-01T00:00:00.000Z")).resolves.toBe(false);
  });

  it("reclaims a nonce whose envelope has already expired", async () => {
    directory = mkdtempSync(path.join(tmpdir(), "gaot-nonce-"));
    const store = createFileToolAuthorisationNonceStore(directory);

    await expect(store.consume("stale", "2020-01-01T00:00:00.000Z")).resolves.toBe(true);
    await expect(store.consume("stale", "2099-01-01T00:00:00.000Z")).resolves.toBe(true);
  });
});
