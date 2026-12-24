/**
 * Evidence attestations (E5): the trust root of option (iii).
 *
 * The finding this suite exists for is recorded in
 * `docs/2026-10-26-evidence-integrity-decision.md`. After Part A, canonical could
 * tell "the hash is arithmetically what the caller claimed", but not "the bytes
 * exist" — it never sees bytes it was not handed, and it never dereferences a
 * uri. Option (iii), approved by the Guardian, does not pretend otherwise: a
 * *registered party* asserts the digest under its own ed25519 key, canonical
 * proves the assertion was made by that key over that exact statement, and the
 * Guardian's summary is computed from those attestations.
 *
 * What is proved here, against the production admission rule:
 *
 *   - the canonical signed payload is exactly
 *     `v1|org|run|workUnit|kind|contentHash|signedAt`, with `signedAt`
 *     normalised and the hash lowercased, so signer and verifier cannot drift;
 *   - a valid signature is admitted and recorded once;
 *   - a signature that does not verify is `attestation_signature_invalid` (403);
 *   - an unknown verifier and a revoked verifier are `verifier_not_registered`
 *     (403), with different reasons;
 *   - a duplicate attestation is idempotent — one row, not two — because the
 *     store inserts `on conflict (organisation_id, run_id, artefact_kind,
 *     content_hash, verifier_id) do nothing`.
 *
 * The in-memory `AttestationLedger` below models the store's transaction: it
 * calls the SAME `admitAttestation` the store calls and keys rows by the same
 * tuple as the SQL constraint. The SQL itself is proved separately in
 * `scripts/validate-migrations.mjs` against PGlite (unique violation on the
 * second insert, append-only refusal on update and delete), because this package
 * still has no PostgreSQL harness — the same limitation `harness-commands.test.ts`
 * states in its header.
 */

import { generateKeyPairSync, sign as signPayload, type KeyObject } from "node:crypto";
import { describe, expect, it } from "vitest";
import type { AttestEvidenceCommand, CanonicalId, EvidenceKind, MyceliumActor } from "@genesis/mycelium-contracts";
import {
  ATTESTATION_CLOCK_SKEW_SECONDS,
  ATTESTATION_PAYLOAD_VERSION,
  admitAttestation,
  buildAttestationPayload,
  normaliseSignedAt,
  summariseEvidenceVerification,
  type VerifierKeyRow,
} from "./harness-rules.js";
import { AttestationRefusedError } from "./errors.js";
import { CommandPreconditionError, GovernedMyceliumCommandService } from "./service.js";
import type {
  CommandAuthorizer,
  MyceliumCommandStore,
  StoredAttestationReceipt,
  StoredCommandReceipt,
} from "./ports.js";

const id = (value: string) => value as CanonicalId;
const org = "00000000-0000-4000-8000-000000000001";
const workUnitId = "00000000-0000-4000-8000-000000000002";
const runId = "00000000-0000-4000-8000-000000000003";
const criticId = "00000000-0000-4000-8000-0000000000c1";
const strangerId = "00000000-0000-4000-8000-0000000000s1";

const critic: MyceliumActor = { type: "AGENT", id: criticId as MyceliumActor["id"] };
const human: MyceliumActor = { type: "HUMAN", id: "00000000-0000-4000-8000-0000000000h1" as MyceliumActor["id"] };

/** sha256("pass") — the attack's hash, still worthless, now attributable. */
const contentHash = "8f9c1b0e1f2f4b0f9f0f2a3d4c5b6a79887766554433221100ffeeddccbbaa99";
const signedAt = "2026-10-27T00:00:00.000Z";
const normalisedSignedAt = "2026-10-27T00:00:00.000Z";
const artefactKind: EvidenceKind = "MANIFEST";

/** A real ed25519 key pair, generated per test — no fixture key is trusted. */
function keypair(): { publicKey: KeyObject; privateKey: KeyObject; publicKeyPem: string } {
  const { publicKey, privateKey } = generateKeyPairSync("ed25519");
  return { publicKey, privateKey, publicKeyPem: publicKey.export({ type: "spki", format: "pem" }).toString() };
}

const signWith = (privateKey: KeyObject, payload: string): string =>
  signPayload(null, Buffer.from(payload, "utf8"), privateKey).toString("base64");

const P = { organisationId: org, runId, workUnitId, artefactKind };

const canonicalStatement = (overrides: Partial<typeof P> & { hash?: string; at?: string } = {}): string =>
  buildAttestationPayload({ ...P, ...overrides, contentHash: overrides.hash ?? contentHash, signedAt: overrides.at ?? signedAt });

const registryKey = (verifierId: string, publicKeyPem: string, status: "ACTIVE" | "REVOKED" = "ACTIVE", revokedAt: Date | null = null): VerifierKeyRow => ({
  id: `key-${verifierId}-${status}`,
  verifierId,
  publicKeyPem,
  status,
  revokedAt,
});

/**
 * The store's transaction, reduced to the parts that decide an outcome: admit
 * through the production rule, then write once per tuple. A second submission
 * for the same tuple returns the first row with `idempotentReplay: true`.
 */
class AttestationLedger {
  readonly rows = new Map<string, { verifierId: string; verifierKeyId: string; signedPayloadHash: string; canonicalPayload: string }>();

  constructor(readonly keys: readonly VerifierKeyRow[] = []) {}

  submit(command: { runId: string; workUnitId: string; artefactKind: EvidenceKind; contentHash: string; signedAt: string; signature: string; signerId: string }): { idempotentReplay: boolean } {
    const admission = admitAttestation({
      organisationId: org,
      runId: command.runId,
      workUnitId: command.workUnitId,
      artefactKind: command.artefactKind,
      contentHash: command.contentHash,
      signedAt: command.signedAt,
      signature: command.signature,
      signerId: command.signerId,
      keys: this.keys,
      now: new Date("2026-10-27T00:00:01.000Z"),
    });
    // The SQL unique key, verbatim.
    const rowKey = [org, command.runId, command.artefactKind, command.contentHash, admission.verifierId].join("|");
    if (this.rows.has(rowKey)) return { idempotentReplay: true };
    this.rows.set(rowKey, admission);
    return { idempotentReplay: false };
  }
}

const refusal = (run: () => unknown): AttestationRefusedError => {
  try {
    run();
  } catch (error) {
    if (error instanceof AttestationRefusedError) return error;
    throw error;
  }
  throw new Error("expected an AttestationRefusedError");
};

describe("the canonical signed payload", () => {
  it("is v1|org|run|workUnit|kind|contentHash|signedAt, positionally", () => {
    expect(ATTESTATION_PAYLOAD_VERSION).toBe("v1");
    expect(canonicalStatement()).toBe(`v1|${org}|${runId}|${workUnitId}|MANIFEST|${contentHash}|${normalisedSignedAt}`);
    expect(canonicalStatement()).toBe(
      ["v1", org, runId, workUnitId, "MANIFEST", contentHash, normalisedSignedAt].join("|"),
    );
  });

  it("normalises signedAt to ISO-8601 UTC with milliseconds, and the hash to lowercase", () => {
    expect(canonicalStatement({ at: "2026-10-27T00:00:00Z" })).toContain("|2026-10-27T00:00:00.000Z");
    expect(canonicalStatement({ at: "2026-10-27T02:00:00+02:00" })).toContain("|2026-10-27T00:00:00.000Z");
    expect(canonicalStatement({ hash: contentHash.toUpperCase() })).toContain(`|${contentHash}|`);
    expect(normaliseSignedAt("2026-10-27T00:00:00Z")).toBe("2026-10-27T00:00:00.000Z");
  });

  it("refuses a field that could re-split the statement instead of escaping it", () => {
    expect(() => buildAttestationPayload({ ...P, artefactKind: "MANIFEST|extra", contentHash, signedAt })).toThrow(/must not contain/);
  });

  it("refuses an unparseable or far-future signedAt", () => {
    expect(() => normaliseSignedAt("not-a-date")).toThrow(CommandPreconditionError);
    const soon = new Date(Date.now() + (ATTESTATION_CLOCK_SKEW_SECONDS + 60) * 1000).toISOString();
    expect(() => normaliseSignedAt(soon)).toThrow(/in the future/);
    // Inside the skew allowance is accepted: clocks disagree by seconds.
    expect(() => normaliseSignedAt(new Date(Date.now() + 30_000).toISOString())).not.toThrow();
  });
});

describe("verifier/attest admission", () => {
  it("stores an attestation when the signature verifies", () => {
    const { privateKey, publicKeyPem } = keypair();
    const ledger = new AttestationLedger([registryKey(criticId, publicKeyPem)]);
    const signature = signWith(privateKey, canonicalStatement());

    const result = ledger.submit({ runId, workUnitId, artefactKind, contentHash, signedAt, signature, signerId: criticId });

    expect(result.idempotentReplay).toBe(false);
    expect(ledger.rows.size).toBe(1);
    const [row] = [...ledger.rows.values()];
    expect(row?.verifierId).toBe(criticId);
    expect(row?.canonicalPayload).toBe(canonicalStatement());
    // The stored fingerprint is sha256 of the payload, never of the signature.
    expect(row?.signedPayloadHash).toMatch(/^[a-f0-9]{64}$/);
    expect(row?.signedPayloadHash).not.toBe(contentHash);
  });

  it("refuses a signature that does not verify (403 attestation_signature_invalid)", () => {
    const { publicKeyPem } = keypair();
    const other = keypair();
    const ledger = new AttestationLedger([registryKey(criticId, publicKeyPem)]);

    const error = refusal(() => ledger.submit({
      runId, workUnitId, artefactKind, contentHash, signedAt,
      signature: signWith(other.privateKey, canonicalStatement()),
      signerId: criticId,
    }));

    expect(error.code).toBe("attestation_signature_invalid");
    expect(ledger.rows.size).toBe(0);
  });

  it("refuses a signature over a different statement (the hash is bound, not decorative)", () => {
    const { privateKey, publicKeyPem } = keypair();
    const ledger = new AttestationLedger([registryKey(criticId, publicKeyPem)]);
    // The verifier signed the ATTACK's hash; the command claims another one.
    const signature = signWith(privateKey, canonicalStatement({ hash: "b".repeat(64) }));

    const error = refusal(() => ledger.submit({ runId, workUnitId, artefactKind, contentHash, signedAt, signature, signerId: criticId }));
    expect(error.code).toBe("attestation_signature_invalid");
    expect(ledger.rows.size).toBe(0);
  });

  it("refuses a signature over another run's statement (no cross-run replay)", () => {
    const { privateKey, publicKeyPem } = keypair();
    const ledger = new AttestationLedger([registryKey(criticId, publicKeyPem)]);
    const signature = signWith(privateKey, canonicalStatement({ runId: "00000000-0000-4000-8000-0000000000ff" }));

    const error = refusal(() => ledger.submit({ runId, workUnitId, artefactKind, contentHash, signedAt, signature, signerId: criticId }));
    expect(error.code).toBe("attestation_signature_invalid");
  });

  it("refuses a signature made over an unnormalised signedAt", () => {
    // The contract is explicit that the verifier signs the normalised instant.
    // Signing the raw string must be a refusal, not a silent near-miss — so this
    // signature is over a hand-built payload that keeps `Z` instead of `.000Z`.
    const { privateKey, publicKeyPem } = keypair();
    const ledger = new AttestationLedger([registryKey(criticId, publicKeyPem)]);
    const raw = `v1|${org}|${runId}|${workUnitId}|MANIFEST|${contentHash}|2026-10-27T00:00:00Z`;
    const signature = signWith(privateKey, raw);

    const error = refusal(() => ledger.submit({ runId, workUnitId, artefactKind, contentHash, signedAt, signature, signerId: criticId }));
    expect(error.code).toBe("attestation_signature_invalid");
  });

  it("refuses an unknown verifier (403 verifier_not_registered)", () => {
    const { privateKey } = keypair();
    const ledger = new AttestationLedger([]);

    const error = refusal(() => ledger.submit({
      runId, workUnitId, artefactKind, contentHash, signedAt,
      signature: signWith(privateKey, canonicalStatement()),
      signerId: strangerId,
    }));

    expect(error.code).toBe("verifier_not_registered");
    expect(error.detail).toMatch(/no verifier key is registered/);
    expect(ledger.rows.size).toBe(0);
  });

  it("refuses a revoked verifier, and says it was revoked rather than unknown (403 verifier_not_registered)", () => {
    const { privateKey, publicKeyPem } = keypair();
    const ledger = new AttestationLedger([registryKey(criticId, publicKeyPem, "REVOKED", new Date("2026-10-26T23:00:00.000Z"))]);

    const error = refusal(() => ledger.submit({
      runId, workUnitId, artefactKind, contentHash, signedAt,
      signature: signWith(privateKey, canonicalStatement()),
      signerId: criticId,
    }));

    expect(error.code).toBe("verifier_not_registered");
    expect(error.detail).toMatch(/revoked/);
    expect(error.detail).toMatch(/forward-looking/);
    expect(ledger.rows.size).toBe(0);
  });

  it("does not fall back to a revoked key when a rotated ACTIVE key exists", () => {
    const old = keypair();
    const current = keypair();
    const ledger = new AttestationLedger([
      registryKey(criticId, old.publicKeyPem, "REVOKED", new Date("2026-10-26T00:00:00.000Z")),
      { ...registryKey(criticId, current.publicKeyPem), id: "key-current" },
    ]);

    // Signed with the retired key: refused, even though a valid key exists.
    const withOld = refusal(() => ledger.submit({ runId, workUnitId, artefactKind, contentHash, signedAt, signature: signWith(old.privateKey, canonicalStatement()), signerId: criticId }));
    expect(withOld.code).toBe("attestation_signature_invalid");

    // Signed with the current key: admitted.
    ledger.submit({ runId, workUnitId, artefactKind, contentHash, signedAt, signature: signWith(current.privateKey, canonicalStatement()), signerId: criticId });
    expect(ledger.rows.size).toBe(1);
    expect([...ledger.rows.values()][0]?.verifierKeyId).toBe("key-current");
  });

  it("is idempotent: the same attestation twice is one row, not two", () => {
    const { privateKey, publicKeyPem } = keypair();
    const ledger = new AttestationLedger([registryKey(criticId, publicKeyPem)]);
    const signature = signWith(privateKey, canonicalStatement());

    const first = ledger.submit({ runId, workUnitId, artefactKind, contentHash, signedAt, signature, signerId: criticId });
    const second = ledger.submit({ runId, workUnitId, artefactKind, contentHash, signedAt, signature, signerId: criticId });

    expect(first.idempotentReplay).toBe(false);
    expect(second.idempotentReplay).toBe(true);
    expect(ledger.rows.size).toBe(1);
  });

  it("does not confuse two verifiers attesting the same artefact: both rows exist", () => {
    const criticKey = keypair();
    const otherKey = keypair();
    const ledger = new AttestationLedger([
      registryKey(criticId, criticKey.publicKeyPem),
      registryKey(strangerId, otherKey.publicKeyPem),
    ]);
    ledger.submit({ runId, workUnitId, artefactKind, contentHash, signedAt, signature: signWith(criticKey.privateKey, canonicalStatement()), signerId: criticId });
    ledger.submit({ runId, workUnitId, artefactKind, contentHash, signedAt, signature: signWith(otherKey.privateKey, canonicalStatement()), signerId: strangerId });

    // Two signatures over the SAME statement, filed separately, because the
    // idempotency tuple includes the verifier: both parties did attest.
    expect(ledger.rows.size).toBe(2);
    expect([...ledger.rows.values()].map((row) => row.verifierId).sort()).toEqual([criticId, strangerId].sort());
  });
});

describe("the Guardian summary distinguishes the three evidence states", () => {
  it("counts hash-matched, attested, and unattested separately", () => {
    const summary = summariseEvidenceVerification([
      // (a) and (b): canonical hashed the bytes AND a verifier attested them.
      { id: "e1", verified: true, attested: true },
      // (b) only: a verifier attested bytes canonical never saw.
      { id: "e2", verified: false, attested: true },
      // (a) only: canonical hashed the bytes, nobody attested.
      { id: "e3", verified: true, attested: false },
      // (c): attached, unverified, unattested — the original hole.
      { id: "e4", verified: false, attested: false },
    ]);

    expect(summary).toEqual({
      total: 4,
      verified: 2,
      unverified: 2,
      unverifiedIds: ["e2", "e4"],
      attested: 2,
      unattested: 2,
      unattestedIds: ["e3", "e4"],
    });
    // The partition that must always hold; `verified` deliberately overlaps it.
    expect(summary.attested + summary.unattested).toBe(summary.total);
  });

  it("reports every cited row unattested when no attestation was observed", () => {
    const summary = summariseEvidenceVerification([{ id: "e1", verified: true }, { id: "e2", verified: false }]);
    expect(summary.attested).toBe(0);
    expect(summary.unattested).toBe(2);
    expect(summary.unattestedIds).toEqual(["e1", "e2"]);
  });

  it("is empty for a verdict that cites nothing, and fails closed on a truthy non-true flag", () => {
    expect(summariseEvidenceVerification([])).toEqual({
      total: 0, verified: 0, unverified: 0, unverifiedIds: [],
      attested: 0, unattested: 0, unattestedIds: [],
    });
    const summary = summariseEvidenceVerification([{ id: "e1", verified: true, attested: "yes" as unknown as boolean }]);
    expect(summary.attested).toBe(0);
    expect(summary.unattested).toBe(1);
  });
});

describe("verifier/attest through the command service", () => {
  class AttestationStore implements MyceliumCommandStore {
    readonly calls: string[] = [];
    seen: AttestEvidenceCommand | undefined;
    async attestEvidence(command: AttestEvidenceCommand): Promise<StoredAttestationReceipt> {
      this.calls.push("attestEvidence");
      this.seen = command;
      return {
        id: id("attestation-1"), version: 1, acceptedAt: new Date("2026-10-27T00:00:01.000Z"),
        attestationId: id("attestation-1"), verifierId: command.requestedBy.id as unknown as string,
        verifierKeyId: id("key-1"), runId: command.runId, workUnitId: command.workUnitId,
        artefactKind: command.artefactKind, contentHash: command.contentHash,
        signedPayloadHash: "c".repeat(64), idempotentReplay: false,
      };
    }
    // Everything else is unreachable from these tests and must stay so.
    private unreachable(): never { throw new Error("the store must not be reached"); }
    async bootstrapMembership(): Promise<StoredCommandReceipt> { return this.unreachable(); }
    async authorizeProvisioning(): Promise<StoredCommandReceipt> { return this.unreachable(); }
    async registerWorker(): Promise<StoredCommandReceipt> { return this.unreachable(); }
    async createWorkUnit(): Promise<StoredCommandReceipt> { return this.unreachable(); }
    async startWorkUnitRun(): Promise<StoredCommandReceipt> { return this.unreachable(); }
    async completeWorkUnitRun(): Promise<StoredCommandReceipt> { return this.unreachable(); }
    async createIntent(): Promise<StoredCommandReceipt> { return this.unreachable(); }
    async createGoal(): Promise<StoredCommandReceipt> { return this.unreachable(); }
    async getGoal() { return this.unreachable(); }
    async updateGoal(): Promise<StoredCommandReceipt> { return this.unreachable(); }
    async achieveGoal(): Promise<StoredCommandReceipt> { return this.unreachable(); }
    async getPlan() { return this.unreachable(); }
    async confirmPlan(): Promise<StoredCommandReceipt> { return this.unreachable(); }
    async getWorkUnit() { return this.unreachable(); }
    async dispatchWorkUnit(): Promise<StoredCommandReceipt> { return this.unreachable(); }
    async getRun() { return this.unreachable(); }
    async getCriticReview() { return this.unreachable(); }
    async submitCriticReview(): Promise<StoredCommandReceipt> { return this.unreachable(); }
    async submitGuardianVerdict() { return this.unreachable(); }
    async claimWorkUnit() { return this.unreachable(); }
    async failWorkUnitRun() { return this.unreachable(); }
    async openEscalation() { return this.unreachable(); }
    async answerEscalation() { return this.unreachable(); }
    async attachEvidence() { return this.unreachable(); }
    async reserveBudget() { return this.unreachable(); }
  }

  class RecordingAuthorizer implements CommandAuthorizer {
    readonly seen: string[] = [];
    constructor(private readonly outcome: "ALLOW" | "DENY" = "ALLOW") {}
    async authorize(request: { commandType: string }): Promise<{ outcome: "ALLOW" } | { outcome: "DENY"; reason: string }> {
      this.seen.push(request.commandType);
      return this.outcome === "ALLOW" ? { outcome: "ALLOW" } : { outcome: "DENY", reason: "the role version does not grant evidence.attest" };
    }
  }

  const command = (overrides: Partial<AttestEvidenceCommand> = {}): AttestEvidenceCommand => ({
    organisationId: id(org),
    runId: id(runId),
    workUnitId: id(workUnitId),
    artefactKind,
    contentHash,
    signature: Buffer.alloc(64, 7).toString("base64"),
    signedAt,
    requestedBy: critic,
    ...overrides,
  });

  it("authorises mycelium.verifier.attest before writing, and forwards the normalised fields", async () => {
    const store = new AttestationStore();
    const authorizer = new RecordingAuthorizer();
    const receipt = await new GovernedMyceliumCommandService(authorizer, store).attestEvidence(
      command({ contentHash: contentHash.toUpperCase(), signedAt: "2026-10-27T00:00:00Z" }),
    );

    expect(authorizer.seen).toEqual(["mycelium.verifier.attest"]);
    expect(store.calls).toEqual(["attestEvidence"]);
    expect(store.seen?.contentHash).toBe(contentHash);
    expect(store.seen?.signedAt).toBe("2026-10-27T00:00:00.000Z");
    expect(receipt).toMatchObject({ attestationId: "attestation-1", verifierId: criticId, idempotentReplay: false });
  });

  it("never reaches the store when the policy denies evidence.attest", async () => {
    const store = new AttestationStore();
    await expect(new GovernedMyceliumCommandService(new RecordingAuthorizer("DENY"), store).attestEvidence(command()))
      .rejects.toThrow(/denied/);
    expect(store.calls).toEqual([]);
  });

  it("refuses a non-AGENT signer before any policy decision", async () => {
    const store = new AttestationStore();
    const authorizer = new RecordingAuthorizer();
    await expect(new GovernedMyceliumCommandService(authorizer, store).attestEvidence(command({ requestedBy: human })))
      .rejects.toBeInstanceOf(CommandPreconditionError);
    expect(authorizer.seen).toEqual([]);
    expect(store.calls).toEqual([]);
  });

  it("validates the artefact kind, the hash and the timestamp before the policy call", async () => {
    const authorizer = new RecordingAuthorizer();
    const service = new GovernedMyceliumCommandService(authorizer, new AttestationStore());
    await expect(service.attestEvidence(command({ artefactKind: "NONSENSE" as EvidenceKind }))).rejects.toBeInstanceOf(CommandPreconditionError);
    await expect(service.attestEvidence(command({ contentHash: "not-a-hash" }))).rejects.toBeInstanceOf(CommandPreconditionError);
    await expect(service.attestEvidence(command({ signedAt: "yesterday" }))).rejects.toBeInstanceOf(CommandPreconditionError);
    expect(authorizer.seen).toEqual([]);
  });
});
