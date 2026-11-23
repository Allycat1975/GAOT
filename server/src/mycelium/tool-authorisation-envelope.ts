import { createHash, createHmac, timingSafeEqual } from "node:crypto";
import { mkdirSync, readFileSync, unlinkSync, writeFileSync } from "node:fs";
import path from "node:path";

/**
 * The Tool Gateway's two missing pieces (intent-vs-build audit 2026-10-26 §3.1:
 * "Tool Gateway — absent: `ToolAuthorisationEnvelope` declared in contracts; no
 * validator, no nonce store, no verifier").
 *
 * An envelope is minted by the canonical Mycelium service and is the only
 * evidence that a tool action was authorised there. This module answers one
 * question — is this envelope current, unspent, bound to this action and really
 * Mycelium's — and nothing else: it resolves no credential and runs no effect.
 */

const SIGNATURE_VERSION = "mycelium-tool-envelope-v1";
const MIN_SECRET_LENGTH = 32;

export type ToolAuthorisationRiskClass = "R0" | "R1" | "R2" | "R3";

/** Mirrors `ToolAuthorisationEnvelope` in `packages/mycelium-contracts`. */
export interface ToolAuthorisationEnvelope {
  organisationId: string;
  workUnitId: string;
  runId: string;
  capabilityKey: string;
  riskClass: ToolAuthorisationRiskClass;
  payloadHash: string;
  issuedAt: string;
  expiresAt: string;
  nonce: string;
  signature: string;
}

export type EnvelopeVerification =
  | { valid: true }
  | { valid: false; code: string; message: string };

const RISK_CLASSES: ReadonlySet<string> = new Set(["R0", "R1", "R2", "R3"]);

const REQUIRED_FIELDS = [
  "organisationId",
  "workUnitId",
  "runId",
  "capabilityKey",
  "payloadHash",
  "issuedAt",
  "expiresAt",
  "nonce",
  "signature",
] as const;

function canonical(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(canonical).join(",")}]`;
  if (value && typeof value === "object") {
    return `{${Object.entries(value as Record<string, unknown>)
      .sort(([a], [b]) => a.localeCompare(b))
      .map(([key, item]) => `${JSON.stringify(key)}:${canonical(item)}`)
      .join(",")}}`;
  }
  return JSON.stringify(value);
}

/** Everything but the signature itself, so a signature cannot cover itself. */
function signedMaterial(envelope: ToolAuthorisationEnvelope): Record<string, unknown> {
  const { signature: _signature, ...rest } = envelope;
  return rest;
}

export function signToolAuthorisationEnvelope(
  envelope: ToolAuthorisationEnvelope,
  secret: string,
): string {
  if (secret.length < MIN_SECRET_LENGTH) {
    throw new Error(
      `Tool envelope signing secret must be at least ${MIN_SECRET_LENGTH} characters.`,
    );
  }
  const digest = createHmac("sha256", secret)
    .update(`${SIGNATURE_VERSION}:${canonical(signedMaterial(envelope))}`)
    .digest("hex");
  return `${SIGNATURE_VERSION}.${digest}`;
}

export interface VerifyEnvelopeOptions {
  /** Mycelium's signing secret. Absent or short means nothing can be proven. */
  secret: string | undefined;
  /** The action being attempted: the envelope must bind exactly these values. */
  expect?: {
    organisationId?: string;
    capabilityKey?: string;
    payloadHash?: string;
  };
  now?: () => Date;
}

export function verifyToolAuthorisationEnvelope(
  envelope: ToolAuthorisationEnvelope | undefined | null,
  options: VerifyEnvelopeOptions,
): EnvelopeVerification {
  const fail = (code: string, message: string): EnvelopeVerification => ({
    valid: false,
    code,
    message,
  });

  if (envelope === undefined || envelope === null) {
    return fail(
      "AUTHORISATION_ENVELOPE_REQUIRED",
      "A Mycelium tool authorisation envelope is required.",
    );
  }
  for (const field of REQUIRED_FIELDS) {
    const value = envelope[field];
    if (typeof value !== "string" || value.trim() === "") {
      return fail(
        "AUTHORISATION_ENVELOPE_MALFORMED",
        `Envelope field ${field} must be a non-empty string.`,
      );
    }
  }
  if (!RISK_CLASSES.has(envelope.riskClass)) {
    return fail(
      "AUTHORISATION_ENVELOPE_MALFORMED",
      "Envelope riskClass must be R0, R1, R2 or R3.",
    );
  }

  const issuedAt = Date.parse(envelope.issuedAt);
  const expiresAt = Date.parse(envelope.expiresAt);
  if (!Number.isFinite(issuedAt) || !Number.isFinite(expiresAt)) {
    return fail(
      "AUTHORISATION_ENVELOPE_MALFORMED",
      "Envelope issuedAt and expiresAt must be ISO 8601 timestamps.",
    );
  }
  const now = (options.now ?? (() => new Date()))().getTime();
  if (issuedAt > now || expiresAt <= now) {
    return fail(
      "AUTHORISATION_ENVELOPE_EXPIRED",
      "The Mycelium authorisation envelope is not currently valid.",
    );
  }

  const expected = options.expect ?? {};
  const binds =
    (expected.organisationId === undefined ||
      expected.organisationId === envelope.organisationId) &&
    (expected.capabilityKey === undefined ||
      expected.capabilityKey === envelope.capabilityKey) &&
    (expected.payloadHash === undefined || expected.payloadHash === envelope.payloadHash);
  if (!binds) {
    return fail(
      "AUTHORISATION_ENVELOPE_MISMATCH",
      "The Mycelium envelope does not bind this organisation, capability and payload.",
    );
  }

  const secret = options.secret?.trim();
  if (!secret || secret.length < MIN_SECRET_LENGTH) {
    // Fail closed: with no signing secret, no envelope can be proven genuine.
    return fail(
      "AUTHORISATION_ENVELOPE_UNVERIFIABLE",
      "The tool envelope signing secret is not configured.",
    );
  }
  const expectedSignature = Buffer.from(signToolAuthorisationEnvelope(envelope, secret));
  const actualSignature = Buffer.from(envelope.signature);
  if (
    expectedSignature.length !== actualSignature.length ||
    !timingSafeEqual(expectedSignature, actualSignature)
  ) {
    return fail("ENVELOPE_SIGNATURE_INVALID", "Envelope signature is invalid.");
  }

  return { valid: true };
}

/** Atomic, durable nonce consumption. Returns false when already consumed. */
export interface ToolAuthorisationNonceStore {
  consume(nonce: string, expiresAt: string): Promise<boolean>;
}

/**
 * One file per consumed nonce, created with `wx` so the filesystem decides the
 * race: concurrent callers cannot both win, and the record survives a restart
 * (an in-memory set would allow a replay after every deploy).
 *
 * shortcut: a file is reclaimed only when the same nonce comes back after its
 * expiry; there is no sweeper. Upgrade to a table with a periodic delete when
 * the directory passes ~100k files.
 */
export function createFileToolAuthorisationNonceStore(
  directory: string,
): ToolAuthorisationNonceStore {
  const consume = async (nonce: string, expiresAt: string): Promise<boolean> => {
    if (!nonce.trim()) return false;
    // The filename is a digest, so a caller cannot choose the path it writes.
    const file = path.join(
      directory,
      `${createHash("sha256").update(nonce).digest("hex")}.nonce`,
    );
    mkdirSync(directory, { recursive: true, mode: 0o700 });
    try {
      writeFileSync(file, expiresAt, { flag: "wx", mode: 0o600 });
      return true;
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code !== "EEXIST") throw error;
    }
    // Already consumed. Past its expiry the envelope is dead anyway (verify()
    // refuses it first), so the nonce proves nothing and may be reclaimed.
    const prior = readFileSync(file, "utf8").trim();
    const priorExpiry = Date.parse(prior);
    if (Number.isFinite(priorExpiry) && priorExpiry <= Date.now()) {
      unlinkSync(file);
      return consume(nonce, expiresAt);
    }
    return false;
  };

  return { consume };
}
