import { createHmac, timingSafeEqual } from "node:crypto";
import type { ToolAuthorisationEnvelope } from "@genesis/mycelium-contracts";
import { canonicalJson } from "./hash.js";
import type { EnvelopeVerification, ToolAuthorisationEnvelopeVerifier } from "./ports.js";

export interface EnvelopeSigningKeyProvider {
  getSigningKey(): Promise<string | Uint8Array | undefined>;
}

/**
 * Production verifier for a Mycelium-issued envelope. The key remains behind
 * the provider boundary (secret manager/KMS); the gateway only receives a
 * verification result. HMAC input is canonical and excludes the signature.
 */
export class HmacToolAuthorisationEnvelopeVerifier implements ToolAuthorisationEnvelopeVerifier {
  constructor(private readonly keys: EnvelopeSigningKeyProvider) {}

  async verify(envelope: ToolAuthorisationEnvelope): Promise<EnvelopeVerification> {
    const key = await this.keys.getSigningKey();
    if (key === undefined || key.length < 32) {
      return { valid: false, code: "ENVELOPE_VERIFIER_UNAVAILABLE", message: "No valid envelope verification key is configured." };
    }
    const expected = signEnvelope(envelope, key);
    const provided = Buffer.from(envelope.signature, "base64url");
    const expectedBytes = Buffer.from(expected, "base64url");
    if (provided.length !== expectedBytes.length || !timingSafeEqual(provided, expectedBytes)) {
      return { valid: false, code: "ENVELOPE_SIGNATURE_INVALID", message: "The Mycelium envelope signature is invalid." };
    }
    return { valid: true };
  }
}

/** Shared signing function for the trusted Mycelium issuer. */
export function signEnvelope(envelope: Omit<ToolAuthorisationEnvelope, "signature"> | ToolAuthorisationEnvelope, key: string | Uint8Array): string {
  const { signature: _signature, ...unsigned } = envelope as ToolAuthorisationEnvelope;
  return createHmac("sha256", key).update(canonicalJson(unsigned), "utf8").digest("base64url");
}
