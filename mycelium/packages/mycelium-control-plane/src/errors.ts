import type { GovernedCommandType } from "./ports.js";

/**
 * Command-level refusals, kept in their own module so the store and the
 * service raise the *same* error types. `apps/mycelium-api` maps
 * `CommandDeniedError` to 403 and `CommandPreconditionError` to 409, so where
 * an error is raised decides its wire status.
 *
 * They are re-exported from `service.ts`; that re-export is the package's
 * public surface for them and must not be removed.
 */
export class CommandDeniedError extends Error {
  constructor(readonly commandType: GovernedCommandType, readonly reason: string) {
    super(`Mycelium command denied: ${commandType}: ${reason}`);
  }
}

export class CommandPreconditionError extends Error {}

/**
 * A refusal that is neither a policy denial nor a malformed body: the caller
 * presented a signed assertion canonical will not record. Both codes are 403,
 * because in both cases the caller asked to speak as a verifier canonical does
 * not trust — the distinction is only whether the key or the signature failed.
 *
 *   `verifier_not_registered`   — no ACTIVE registered key for this signer, or
 *                                 the one on file is revoked / unusable;
 *   `attestation_signature_invalid` — the signature does not verify over the
 *                                 canonical payload with the registered key.
 *
 * It is a distinct type rather than a `CommandPreconditionError` because the
 * HTTP layer must not answer 409 for it: a retry with the same body will never
 * succeed.
 */
export class AttestationRefusedError extends Error {
  constructor(readonly code: AttestationRefusalCode, readonly detail: string) {
    super(`${code}: ${detail}`);
  }
}

/** The two refusal codes `verifier/attest` can answer with. */
export const ATTESTATION_REFUSAL_CODES = [
  "verifier_not_registered",
  "attestation_signature_invalid",
] as const;

export type AttestationRefusalCode = (typeof ATTESTATION_REFUSAL_CODES)[number];
