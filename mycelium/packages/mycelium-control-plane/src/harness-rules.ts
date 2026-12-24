import { createHash, createPublicKey, verify as verifySignature } from "node:crypto";
import type { EvidenceKind, MyceliumActor, RunFailureOutcome, RunReceiptInput, RunStatus } from "@genesis/mycelium-contracts";
import { AttestationRefusedError, CommandPreconditionError } from "./errors.js";

/**
 * The harness contract's fixed rules, in one place.
 *
 * Both the store and the service import from here so that a bound can never
 * be enforced twice with two different numbers. Nothing in this module touches
 * storage or policy; it is pure validation and mapping.
 */

/** PRD §3.1: default 900, minimum 60, maximum 3600. */
export const LEASE_SECONDS_DEFAULT = 900;
export const LEASE_SECONDS_MIN = 60;
export const LEASE_SECONDS_MAX = 3600;

export function resolveLeaseSeconds(value: number | undefined): number {
  const seconds = value ?? LEASE_SECONDS_DEFAULT;
  if (!Number.isInteger(seconds)) throw new CommandPreconditionError("leaseSeconds must be a whole number of seconds");
  if (seconds < LEASE_SECONDS_MIN || seconds > LEASE_SECONDS_MAX) {
    throw new CommandPreconditionError(`leaseSeconds must be between ${LEASE_SECONDS_MIN} and ${LEASE_SECONDS_MAX}`);
  }
  return seconds;
}

/**
 * A lease is live strictly after `now`; an equality edge counts as expired.
 *
 * Defined once, here, because both the claim decision and every token-fenced
 * command must agree on the edge: two definitions a millisecond apart is a
 * lease that is simultaneously live and expired.
 */
export function leaseIsLive(expiresAt: Date | null | undefined, now: Date): boolean {
  return expiresAt !== null && expiresAt !== undefined && expiresAt.getTime() > now.getTime();
}

/**
 * PRD §3.1 — who may claim a unit that already carries an assigned worker.
 *
 * Returns the refusal message, or `undefined` when the claim may proceed.
 * The dispatched worker owns the first claim; another agent may only take the
 * unit over once that worker's own lease has EXPIRED (`lease_expires_at` set
 * and not live), which is the recorded `LEASE_EXPIRED` takeover. A unit that
 * has never been leased to the assigned worker is therefore not claimable by
 * anyone else — that is the difference between a takeover and a theft.
 */
export function claimAssignmentRefusal(input: {
  assignedWorkerId: string | null;
  claimerId: string;
  leaseExpiresAt: Date | null;
  now: Date;
}): string | undefined {
  const { assignedWorkerId, claimerId, leaseExpiresAt, now } = input;
  if (assignedWorkerId === null || assignedWorkerId === claimerId) return undefined;
  if (leaseExpiresAt !== null && !leaseIsLive(leaseExpiresAt, now)) return undefined;
  return `lease_assigned: work unit is assigned to ${assignedWorkerId}; only the assigned worker may claim it before its lease expires`;
}

/**
 * E1 attack 3 — `lease_token` is the fence, not the actor id.
 *
 * `leased_by_agent_id` says who held the lease when it was written; the token
 * says which lease the caller is actually acting under. After an expiry and a
 * takeover both the holder column and the token have moved on, so a revoked
 * holder that still knows its own id is refused by token comparison alone.
 *
 * `command` is the wire name ("run/fail", "escalation/open", "run/start") so
 * the refusal says which command was fenced instead of "some command".
 */
export function assertLeaseToken(presented: string | undefined, held: string | null, command: string): void {
  if (presented === undefined || presented.trim().length === 0) {
    throw new CommandPreconditionError(`lease_token_required: ${command} must present the live leaseToken issued by work-unit/claim`);
  }
  if (held === null) {
    throw new CommandPreconditionError(`lease_token_mismatch: ${command} presented a lease token but the work unit holds no lease`);
  }
  if (presented !== held) {
    throw new CommandPreconditionError(`lease_token_mismatch: ${command} presented a lease token that is not the live token on this work unit`);
  }
}

/**
 * PRD §3.4 — the lease length granted when an answered escalation hands the
 * unit back to the worker whose run is still open. The lease is revived, not
 * re-acquired: the holder and its token do not change, only the expiry does.
 */
export const ESCALATION_RESUME_LEASE_SECONDS = LEASE_SECONDS_DEFAULT;

/**
 * PRD §3.2/§3.4 — the reason recorded on an escalation that is closed because
 * the run it belongs to stopped. 000023 has no `closed_reason` column, so the
 * text goes in `answer` behind an explicit `CLOSED:` marker: an escalation that
 * was closed is never mistakable for one that was answered.
 */
export function escalationClosureReason(outcome: string, reasonCode: string, reason: string): string {
  return `CLOSED: run stopped (${outcome}/${reasonCode}): ${reason.trim()}`;
}

/** PRD §3.2: the five terminal, non-success outcomes. */
export const RUN_FAILURE_OUTCOMES = ["FAILED", "TIMEOUT", "BLOCKED", "REFUSED", "CANCELLED"] as const satisfies readonly RunFailureOutcome[];

export function assertRunFailureOutcome(value: string): asserts value is RunFailureOutcome {
  if (!(RUN_FAILURE_OUTCOMES as readonly string[]).includes(value)) {
    throw new CommandPreconditionError(`outcome must be one of ${RUN_FAILURE_OUTCOMES.join(", ")}`);
  }
}

/**
 * The run status the schema holds for each failure outcome.
 *
 * Migration 000024 widened `mycelium.runs.status` to
 * `QUEUED | RUNNING | SUCCEEDED | FAILED | TIMEOUT | BLOCKED | REFUSED | CANCELLED`
 * precisely so that the outcome that stopped a run survives on the run row:
 * a TIMEOUT is not a FAILED, a REFUSED is not a BLOCKED. Each outcome therefore
 * maps to itself. The map is a `Record` over the closed outcome set, so adding
 * an outcome without deciding its status is a compile error rather than a silent
 * collapse to FAILED.
 */
const RUN_STATUS_BY_FAILURE_OUTCOME = {
  FAILED: "FAILED",
  TIMEOUT: "TIMEOUT",
  BLOCKED: "BLOCKED",
  REFUSED: "REFUSED",
  CANCELLED: "CANCELLED",
} as const satisfies Record<RunFailureOutcome, RunStatus>;

export function runStatusForFailureOutcome(outcome: RunFailureOutcome): RunStatus {
  return RUN_STATUS_BY_FAILURE_OUTCOME[outcome];
}

/** The work unit status each failure outcome leaves behind (PRD §3.2). */
export function workUnitStatusForFailureOutcome(outcome: RunFailureOutcome): "BLOCKED" | "CANCELLED" {
  return outcome === "CANCELLED" ? "CANCELLED" : "BLOCKED";
}

/** PRD §3.2: receipts a caller may supply. `LEASE_EXPIRED` is service-written. */
export const RUN_RECEIPT_KINDS = ["LICENCE", "BUDGET", "TIMEOUT", "ROLLBACK"] as const satisfies readonly RunReceiptInput["kind"][];

export function assertRunReceipts(receipts: readonly RunReceiptInput[] | undefined): readonly RunReceiptInput[] {
  if (receipts === undefined) return [];
  return receipts.map((receipt) => {
    if (!(RUN_RECEIPT_KINDS as readonly string[]).includes(receipt.kind)) {
      throw new CommandPreconditionError(`receipt kind must be one of ${RUN_RECEIPT_KINDS.join(", ")}`);
    }
    if (typeof receipt.status !== "string" || receipt.status.trim().length === 0) {
      throw new CommandPreconditionError("receipt status is required");
    }
    return receipt;
  });
}

/** PRD §3.3: a question is at most 4000 characters, measured after trim. */
export const ESCALATION_QUESTION_MAX_LENGTH = 4000;

/** PRD §3.4: the reason recorded when an actor answers its own escalation. */
export const SELF_ANSWER_REASON = "self_answer_forbidden";

/** PRD §3.5: evidence content hashes are SHA-256 hex, compared lowercase. */
export function normaliseContentHash(value: string): string {
  const hash = value.trim().toLowerCase();
  if (!/^[a-f0-9]{64}$/.test(hash)) throw new CommandPreconditionError("evidence content hash must be SHA-256 hex");
  return hash;
}

/** PRD §3.6: a reservation is a whole number of cost units over a whole window. */
export function assertReservation(units: number, windowSeconds: number): void {
  if (!Number.isInteger(units) || units < 0) throw new CommandPreconditionError("budget units must be a whole number of zero or more");
  if (!Number.isInteger(windowSeconds) || windowSeconds <= 0) throw new CommandPreconditionError("budget windowSeconds must be a whole number greater than zero");
}

// ---------------------------------------------------------------------------
// Evidence integrity (PRD §3.5). Two separate questions, two separate answers:
//   who may write evidence onto a run   -> assertEvidenceAttachmentAuthority
//   whether the bytes behind it were checked -> verifyEvidenceContent
// ---------------------------------------------------------------------------

/** Every status a run can no longer leave (000024 widened the set). */
export const TERMINAL_RUN_STATUSES = ["SUCCEEDED", "FAILED", "TIMEOUT", "BLOCKED", "REFUSED", "CANCELLED"] as const satisfies readonly RunStatus[];

export function isTerminalRunStatus(status: RunStatus): boolean {
  return (TERMINAL_RUN_STATUSES as readonly string[]).includes(status);
}

/**
 * Who may attach evidence to a run.
 *
 * Before this rule `evidence/attach` checked only organisation + work unit, so
 * any agent with any active role could write a row — including a fabricated
 * `s3://nothing` + `sha256("pass")` pair that the Critic and Guardian would then
 * treat as the run's evidence. Evidence is an attestation by the party that did
 * the work, so the writer must be that party:
 *
 *   RUNNING  — an AGENT that holds the **live lease** on the unit and presents
 *              that lease's `leaseToken`. Nothing weaker: being named on the
 *              unit proves nothing about who holds it now.
 *   terminal — only the actor that ran it (`run.worker_id`). A finished run's
 *              evidence is the executor's account of what it produced; nobody
 *              else may add to that account after the fact, and no lease is
 *              needed because the run is over.
 *   anything else (QUEUED) — refused: a run that has produced nothing cannot
 *              receive artefacts.
 *
 * The lease-token fence (the same `assertLeaseToken` the other leased commands
 * use) exists because the holder column and the token move together: after
 * an expiry and a takeover, `leased_by_agent_id` and `lease_token` both belong
 * to the new holder. A former holder that still knows its own id — and even the
 * `assigned_worker_id` that was never updated by the takeover — is refused by
 * comparison alone. That is the reachable sequence this closes:
 *
 *   B leases the unit and starts a run; B's lease expires; A takes the unit
 *   over (a recorded `LEASE_EXPIRED` receipt) and runs it; B posts evidence onto
 *   A's RUNNING run. B is neither the holder nor the executor, and the token B
 *   still has is the dead one — refused `lease_required`.
 *
 * A RUNNING run's executor gets no bypass either: its authority is the lease it
 * holds, so a lapsed lease must be revived (re-claim while LEASED, or stop the
 * run with `run/fail`, which deliberately needs no live lease) before it may
 * write. `lease_expires_at` equality counts as expired, via `leaseIsLive`.
 */
export function assertEvidenceAttachmentAuthority(input: {
  runStatus: RunStatus;
  runWorkerId: string;
  assignedWorkerId: string | null;
  leasedByAgentId: string | null;
  leaseExpiresAt: Date | null;
  /** The unit's current `lease_token`; `null` when no lease is held. */
  heldLeaseToken: string | null;
  /** The `leaseToken` the caller presented, if any. */
  presentedLeaseToken: string | undefined;
  actor: MyceliumActor;
  now: Date;
}): void {
  const { runStatus, runWorkerId, assignedWorkerId, leasedByAgentId, leaseExpiresAt, heldLeaseToken, presentedLeaseToken, actor, now } = input;

  if (runStatus === "RUNNING") {
    if (actor.type !== "AGENT") {
      throw new CommandPreconditionError(`evidence/attach on a RUNNING run requires the executing AGENT; ${actor.type} actors do not run work`);
    }
    const holdsLease = leasedByAgentId === actor.id && leaseIsLive(leaseExpiresAt, now);
    if (!holdsLease) {
      // Named-but-not-holding is the interesting refusal: the assigned worker
      // and the run's own executor are exactly who an attacker would be, so
      // each gets a message that says why the name is not enough.
      if (runWorkerId === actor.id) {
        throw new CommandPreconditionError(
          `lease_required: evidence/attach on a RUNNING run needs the live lease; ${actor.id} executes this run but holds no live lease — revive or re-claim the lease, or stop the run with run/fail`,
        );
      }
      if (assignedWorkerId === actor.id) {
        throw new CommandPreconditionError(
          `lease_required: evidence/attach on a RUNNING run needs the live lease; ${actor.id} is the unit's assigned worker but holds no live lease on this run — an assignment survives a takeover and proves nothing`,
        );
      }
      throw new CommandPreconditionError(
        `lease_required: evidence/attach on a RUNNING run requires the live lease holder; ${actor.id} holds no live lease on this run`,
      );
    }
    // The token, not the actor id: the lease this row describes is only the
    // caller's to act under if the caller can prove which lease it is.
    assertLeaseToken(presentedLeaseToken, heldLeaseToken, "evidence/attach");
    return;
  }

  if (isTerminalRunStatus(runStatus)) {
    if (runWorkerId !== actor.id) {
      throw new CommandPreconditionError(
        `evidence/attach on a ${runStatus} run may only be recorded by the actor that ran it; ${actor.id} did not run ${runWorkerId}'s run`,
      );
    }
    return;
  }

  throw new CommandPreconditionError(
    `run is ${runStatus}; evidence may be attached to a RUNNING run, or by its executor once the run is terminal`,
  );
}

/** The metadata value recorded when canonical itself recomputed the digest. */
export const EVIDENCE_VERIFIED_BY = "canonical.sha256";
/** The metadata value recorded for a uri-only row: nothing was checked. */
export const EVIDENCE_UNVERIFIED_BASIS = "no_content_supplied";

export interface EvidenceVerification {
  /** The hash that will be stored: recomputed when bytes were supplied. */
  contentHash: string;
  /** True only when canonical hashed the supplied bytes and they matched. */
  verified: boolean;
  /** Byte length canonical measured, or the caller's claim when it had none. */
  bytes: number | null;
  /** `canonical.sha256` or `no_content_supplied`; written to evidence.metadata. */
  basis: string;
}

/**
 * Decide whether a hash is checkable, and check it when it is.
 *
 * A hash of bytes canonical never saw is a claim. This function makes the
 * difference explicit and expensive to fake:
 *
 *   no `contentBase64` — the row is recorded `verified: false` with the basis
 *     `no_content_supplied`. The uri may or may not resolve; canonical does not
 *     say it does.
 *   `contentBase64` supplied — canonical decodes the bytes, recomputes SHA-256
 *     over them and refuses a mismatch with the caller's `contentHash` or
 *     `bytes`. Only then is the row `verified: true`. Refusing rather than
 *     silently overwriting the claim keeps both the lie and the bug visible.
 */
export function verifyEvidenceContent(input: { contentHash: string; contentBase64?: string; bytes?: number }): EvidenceVerification {
  const claimed = normaliseContentHash(input.contentHash);
  if (input.bytes !== undefined && (!Number.isInteger(input.bytes) || input.bytes < 0)) {
    throw new CommandPreconditionError("evidence bytes must be a whole number of zero or more");
  }
  if (input.contentBase64 === undefined) {
    return { contentHash: claimed, verified: false, bytes: input.bytes ?? null, basis: EVIDENCE_UNVERIFIED_BASIS };
  }

  const content = decodeCanonicalBase64(input.contentBase64);
  const recomputed = createHash("sha256").update(content).digest("hex");
  if (recomputed !== claimed) {
    throw new CommandPreconditionError(
      `evidence_content_hash_mismatch: contentHash claims ${claimed} but the supplied content hashes to ${recomputed}`,
    );
  }
  if (input.bytes !== undefined && input.bytes !== content.byteLength) {
    throw new CommandPreconditionError(
      `evidence_bytes_mismatch: bytes claims ${input.bytes} but the supplied content is ${content.byteLength} bytes`,
    );
  }
  return { contentHash: recomputed, verified: true, bytes: content.byteLength, basis: EVIDENCE_VERIFIED_BY };
}

/**
 * Decode standard (padded) base64, refusing anything that does not round-trip.
 *
 * `Buffer.from(x, "base64")` silently ignores invalid characters, so a
 * malformed body would otherwise be hashed as some other string's bytes and
 * recorded as verified. The round-trip check is what makes "verified" mean "the
 * bytes you sent", not "the bytes I guessed you meant".
 */
function decodeCanonicalBase64(value: string): Buffer {
  const compact = value.trim();
  if (compact.length === 0) {
    throw new CommandPreconditionError("evidence content is empty; omit contentBase64 to attach a uri-only claim");
  }
  if (!/^[A-Za-z0-9+/]+={0,2}$/.test(compact) || compact.length % 4 !== 0) {
    throw new CommandPreconditionError("evidence content must be standard padded base64");
  }
  const bytes = Buffer.from(compact, "base64");
  if (bytes.toString("base64") !== compact) {
    throw new CommandPreconditionError("evidence content is not canonical base64 (trailing bits or padding are wrong)");
  }
  return bytes;
}

/**
 * What the Guardian is shown about the evidence it cited.
 *
 * Three states are counted, and they are not all disjoint:
 *
 *   (a) `verified`  — attached AND hash-matched: canonical recomputed the
 *       digest from bytes it was given (000025). An arithmetical statement
 *       about a payload canonical held, not about the artefact at its uri.
 *   (b) `attested`  — attached AND attested by a registered verifier (000027):
 *       some keyed party said the bytes hash to this digest, and canonical
 *       proved the statement was made and has not been altered.
 *   (c) `unattested` — attached with no attestation at all. `attested` +
 *       `unattested` = `total`; `verified` overlaps either, because a row can
 *       be both hash-matched by canonical and attested by a verifier.
 *
 * Kept alongside the 000025 fields rather than replacing them: `requireVerifiedEvidence`
 * still reads `verified`, and ACCEPT semantics are unchanged.
 */
export interface EvidenceVerificationSummary {
  total: number;
  verified: number;
  unverified: number;
  /** Ids the Guardian cited but canonical never checked, in the order cited. */
  unverifiedIds: string[];
  /** (b) Attached and carrying at least one registered verifier's attestation. */
  attested: number;
  /** (c) Attached with no attestation at all. `attested + unattested = total`. */
  unattested: number;
  /** Ids with no attestation, in the order cited. This is the gap list. */
  unattestedIds: string[];
}

/**
 * What the Guardian is shown about the evidence it cited. Recorded on the
 * decision and in the verdict event so an ACCEPT of unverified or unattested
 * evidence is legible afterwards — never used to change what ACCEPT itself
 * means.
 *
 * `attested` is read from the row and defaults to false: a caller that knows
 * nothing about attestations (every pre-000027 call site) therefore reports
 * `unattested = total`, which is the honest reading of "no attestation was
 * observed", not an assumption that one exists.
 */
export function summariseEvidenceVerification(rows: readonly { id: string; verified: boolean; attested?: boolean }[]): EvidenceVerificationSummary {
  // Fail closed: only a literal `true` counts as verified/attested, so a driver
  // that hands back the string "false" can never inflate either count.
  const unverifiedIds = rows.filter((row) => row.verified !== true).map((row) => row.id);
  const unattestedIds = rows.filter((row) => row.attested !== true).map((row) => row.id);
  return {
    total: rows.length,
    verified: rows.length - unverifiedIds.length,
    unverified: unverifiedIds.length,
    unverifiedIds,
    attested: rows.length - unattestedIds.length,
    unattested: unattestedIds.length,
    unattestedIds,
  };
}

// ---------------------------------------------------------------------------
// Evidence attestations (000027, decision paper option iii)
// ---------------------------------------------------------------------------

/**
 * The canonical signed payload. This is the whole contract between a verifier
 * and canonical, so it is stated once, here, and nowhere else:
 *
 *   v1|<organisationId>|<runId>|<workUnitId>|<artefactKind>|<contentHash>|<signedAt>
 *
 * - seven positional fields, single `|` separators, no escaping and no JSON:
 *   every field is a uuid, a member of `EVIDENCE_KINDS`, lowercase sha-256 hex
 *   or an ISO-8601 UTC instant, so none of them can contain the separator. A
 *   value that does is refused rather than escaped, because two encodings of one
 *   statement is how signature schemes drift;
 * - `v1` is a literal version tag. A future field order or added field MUST take
 *   a new tag, so an old signature can never be reinterpreted under new rules;
 * - `signedAt` is the payload's ONLY timestamp and is normalised to
 *   `new Date(x).toISOString()` (`YYYY-MM-DDTHH:mm:ss.sssZ`) before signing.
 *   The verifier signs the normalised string, not the one it sent;
 * - `contentHash` is lowercase hex, normalised by `normaliseContentHash`.
 *
 * What the signature therefore binds: one tenant, one run, one work unit, one
 * artefact kind, one digest, one instant. It does not bind the uri (canonical
 * never dereferences one) and it is not a statement that the bytes are
 * *sufficient* evidence — only that they hashed to this digest at this time.
 */
export const ATTESTATION_PAYLOAD_VERSION = "v1";

/** `signedAt` may not be further than this into the future (clock skew allowance). */
export const ATTESTATION_CLOCK_SKEW_SECONDS = 300;

/** An ed25519 signature is exactly 64 bytes. */
const ED25519_SIGNATURE_BYTES = 64;

/**
 * Normalise the asserted observation instant, refusing what cannot be signed.
 *
 * A future `signedAt` is refused beyond a small skew allowance: it would let a
 * verifier pre-sign an attestation for evidence that does not exist yet. There
 * is deliberately no lower bound — an attestation about older bytes is the
 * normal case, and the row records when canonical received it as `created_at`.
 */
export function normaliseSignedAt(value: string, now: Date = new Date()): string {
  const instant = canonicalInstant(value);
  if (new Date(instant).getTime() > now.getTime() + ATTESTATION_CLOCK_SKEW_SECONDS * 1000) {
    throw new CommandPreconditionError(
      `signedAt is more than ${ATTESTATION_CLOCK_SKEW_SECONDS} seconds in the future; a verifier may not attest bytes it has not observed yet`,
    );
  }
  return instant;
}

/**
 * `signedAt` in the one form that gets signed: `YYYY-MM-DDTHH:mm:ss.sssZ`.
 *
 * A valid instant in any ISO-8601 spelling normalises to this, and a signature
 * over any other spelling would be unverifiable. The clock rule lives in
 * `normaliseSignedAt`; this is the pure canonicalisation, so building a payload
 * for a timestamp does not silently depend on when it is built.
 */
function canonicalInstant(value: string): string {
  const trimmed = value.trim();
  if (!trimmed) throw new CommandPreconditionError("signedAt is required");
  const parsed = new Date(trimmed);
  if (Number.isNaN(parsed.getTime())) throw new CommandPreconditionError("signedAt must be an ISO-8601 instant");
  return parsed.toISOString();
}

/** Build the canonical signed payload. `signedAt` may be any ISO-8601 instant. */
export function buildAttestationPayload(input: {
  organisationId: string;
  runId: string;
  workUnitId: string;
  artefactKind: EvidenceKind | string;
  contentHash: string;
  signedAt: string;
}): string {
  const fields = [
    ATTESTATION_PAYLOAD_VERSION,
    input.organisationId,
    input.runId,
    input.workUnitId,
    input.artefactKind,
    normaliseContentHash(input.contentHash),
    canonicalInstant(input.signedAt),
  ];
  for (const field of fields) {
    if (field.length === 0) throw new CommandPreconditionError("an attestation payload field is empty");
    if (field.includes("|")) {
      throw new CommandPreconditionError("an attestation payload field must not contain '|'");
    }
  }
  return fields.join("|");
}

/** SHA-256 (hex) of the exact canonical payload — what the row stores. */
export function attestationPayloadHash(payload: string): string {
  return createHash("sha256").update(payload, "utf8").digest("hex");
}

/**
 * Decode a detached ed25519 signature: standard (padded) base64, exactly 64
 * bytes. Strict for the same reason `verifyEvidenceContent` is: a lenient
 * decoder would let a malformed signature be "checked" as some other byte
 * string and reported as verified.
 */
export function decodeAttestationSignature(value: string): Buffer {
  const compact = value.trim();
  if (compact.length === 0) throw new AttestationRefusedError("attestation_signature_invalid", "signature is empty");
  if (!/^[A-Za-z0-9+/]+={0,2}$/.test(compact) || compact.length % 4 !== 0) {
    throw new AttestationRefusedError("attestation_signature_invalid", "signature must be standard padded base64");
  }
  const bytes = Buffer.from(compact, "base64");
  if (bytes.toString("base64") !== compact) {
    throw new AttestationRefusedError("attestation_signature_invalid", "signature is not canonical base64");
  }
  if (bytes.byteLength !== ED25519_SIGNATURE_BYTES) {
    throw new AttestationRefusedError(
      "attestation_signature_invalid",
      `an ed25519 signature is ${ED25519_SIGNATURE_BYTES} bytes; this one decodes to ${bytes.byteLength}`,
    );
  }
  return bytes;
}

/**
 * Prove the signature is the registered verifier's, over this exact payload.
 *
 * `verify(null, ...)` is the ed25519 form: the digest algorithm is implicit in
 * the key type, and passing a hash name is an error for ed25519. A key that does
 * not parse, or is not ed25519, is a registration defect and fails closed as
 * `verifier_not_registered` — the caller cannot fix it by re-signing.
 */
export function assertAttestationSignature(input: { payload: string; signature: string; publicKeyPem: string; verifierId: string }): void {
  const signature = decodeAttestationSignature(input.signature);
  let key;
  try {
    key = createPublicKey(input.publicKeyPem);
  } catch {
    throw new AttestationRefusedError(
      "verifier_not_registered",
      `the registered public key for verifier ${input.verifierId} is not a parseable public key; re-register the verifier`,
    );
  }
  if (key.asymmetricKeyType !== "ed25519") {
    throw new AttestationRefusedError(
      "verifier_not_registered",
      `the registered key for verifier ${input.verifierId} is ${key.asymmetricKeyType}, not ed25519`,
    );
  }
  let valid = false;
  try {
    valid = verifySignature(null, Buffer.from(input.payload, "utf8"), key, signature);
  } catch {
    valid = false;
  }
  if (!valid) {
    throw new AttestationRefusedError(
      "attestation_signature_invalid",
      `the signature does not verify over ${input.payload} with the registered key for verifier ${input.verifierId}`,
    );
  }
}

/** One `mycelium.verifier_keys` row, as the admission rule needs it. */
export interface VerifierKeyRow {
  id: string;
  verifierId: string;
  publicKeyPem: string;
  status: "ACTIVE" | "REVOKED";
  revokedAt?: Date | null;
}

/**
 * Pick the one key that may verify a new attestation for this signer.
 *
 * The verifier identity is the authenticated actor, never a body field, so this
 * both selects the key and proves the caller may speak as that verifier. An
 * unknown verifier and a revoked one answer with the same code and different
 * reasons: the caller learns nothing it did not already know, and the operator
 * reading the audit trail learns which it was.
 */
export function selectActiveVerifierKey(keys: readonly VerifierKeyRow[], verifierId: string): VerifierKeyRow {
  const mine = keys.filter((candidate) => candidate.verifierId === verifierId);
  const active = mine.find((candidate) => candidate.status === "ACTIVE");
  if (active) return active;
  if (mine.length > 0) {
    const revoked = [...mine].sort((left, right) => (right.revokedAt?.getTime() ?? 0) - (left.revokedAt?.getTime() ?? 0))[0]!;
    throw new AttestationRefusedError(
      "verifier_not_registered",
      `verifier ${verifierId} has no ACTIVE key; its key ${revoked.id} was revoked${revoked.revokedAt ? ` at ${revoked.revokedAt.toISOString()}` : ""}. Revocation is forward-looking: existing attestations stand, new ones are refused`,
    );
  }
  throw new AttestationRefusedError(
    "verifier_not_registered",
    `no verifier key is registered for ${verifierId} in this organisation; the Guardian must register one before this actor may attest`,
  );
}

export interface AttestationAdmission {
  verifierId: string;
  verifierKeyId: string;
  canonicalPayload: string;
  signedPayloadHash: string;
}

/**
 * The whole admission decision for `verifier/attest`, in one pure function so
 * the store cannot make it twice with two different answers:
 *
 *   1. the signer must have an ACTIVE registered key   -> 403 verifier_not_registered
 *   2. the signature must verify over the payload      -> 403 attestation_signature_invalid
 *
 * Idempotency is NOT decided here: it is the database's
 * `evidence_attestations_once` constraint, applied by the store's
 * `on conflict do nothing`.
 */
export function admitAttestation(input: {
  organisationId: string;
  runId: string;
  workUnitId: string;
  artefactKind: EvidenceKind | string;
  contentHash: string;
  signedAt: string;
  signature: string;
  signerId: string;
  keys: readonly VerifierKeyRow[];
  now?: Date;
}): AttestationAdmission {
  const key = selectActiveVerifierKey(input.keys, input.signerId);
  const signedAt = normaliseSignedAt(input.signedAt, input.now ?? new Date());
  const canonicalPayload = buildAttestationPayload({
    organisationId: input.organisationId,
    runId: input.runId,
    workUnitId: input.workUnitId,
    artefactKind: input.artefactKind,
    contentHash: input.contentHash,
    signedAt,
  });
  assertAttestationSignature({
    payload: canonicalPayload,
    signature: input.signature,
    publicKeyPem: key.publicKeyPem,
    verifierId: key.verifierId,
  });
  return {
    verifierId: key.verifierId,
    verifierKeyId: key.id,
    canonicalPayload,
    signedPayloadHash: attestationPayloadHash(canonicalPayload),
  };
}
