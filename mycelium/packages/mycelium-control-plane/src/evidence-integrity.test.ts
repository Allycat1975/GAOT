/**
 * Evidence integrity (E4).
 *
 * The finding this suite exists for: any agent with an active role could claim a
 * unit, start a run under a legitimate authority manifest, then call
 * `evidence/attach` with `uri: "s3://nothing"` and `contentHash: sha256("pass")`
 * — and a Critic PASS plus a Guardian ACCEPT would follow, because evidence sat
 * on the right run and unit, the hash was never recomputed anywhere, the uri was
 * never dereferenced, and `attachEvidence` checked only organisation and work
 * unit. No caller, no lease, no run status.
 *
 * What is proved here is the rule, not the SQL: `assertEvidenceAttachmentAuthority`
 * decides who may write and `verifyEvidenceContent` decides what `verified`
 * means, and `attachEvidence` applies both inside the transaction that holds the
 * run and unit row locks. The lock order itself is only provable against a real
 * PostgreSQL server, which this package still has no harness for — the same
 * limitation `harness-commands.test.ts` states in its header.
 */

import { describe, expect, it } from "vitest";
import type { MyceliumActor, RunStatus } from "@genesis/mycelium-contracts";
import {
  EVIDENCE_UNVERIFIED_BASIS,
  EVIDENCE_VERIFIED_BY,
  TERMINAL_RUN_STATUSES,
  assertEvidenceAttachmentAuthority,
  isTerminalRunStatus,
  summariseEvidenceVerification,
  verifyEvidenceContent,
} from "./harness-rules.js";

const agentA = "00000000-0000-4000-8000-0000000000a1";
const agentB = "00000000-0000-4000-8000-0000000000b2";
const agentC = "00000000-0000-4000-8000-0000000000c3";
const human = "00000000-0000-4000-8000-0000000000d4";

const asAgent = (id: string): MyceliumActor => ({ type: "AGENT", id: id as MyceliumActor["id"] });
const actorC = asAgent(agentC);
const actorA = asAgent(agentA);
const humanActor: MyceliumActor = { type: "HUMAN", id: human as MyceliumActor["id"] };

const NOW = new Date("2026-10-26T09:00:00.000Z");
const live = new Date("2026-10-26T09:15:00.000Z");
const expired = new Date("2026-10-26T08:59:59.000Z");

/** Lease tokens are opaque uuids; only their identity matters here. */
const tokenA = "11111111-1111-4111-8111-111111111111";
const tokenB = "22222222-2222-4222-8222-222222222222";
/** The token A is issued when it takes the unit over from B. */
const tokenATakeover = "33333333-3333-4333-8333-333333333333";

/** A run A is executing: A started it, holds the lease, and the unit is assigned to A. */
const aRunsIt = {
  runStatus: "RUNNING" as RunStatus,
  runWorkerId: agentA,
  assignedWorkerId: agentA,
  leasedByAgentId: agentA,
  leaseExpiresAt: live,
  heldLeaseToken: tokenA,
  presentedLeaseToken: tokenA,
};

// sha256("pass") — the exact hash the reported attack paired with s3://nothing.
const PASS_HASH = "d74ff0ee8da3b9806b18c877dbf29bbde50b5bd8e4dad7a3a725000feb82e8f1";
const PASS_BASE64 = "cGFzcw==";

describe("assertEvidenceAttachmentAuthority", () => {
  it("refuses the reported attack: a stranger agent writing s3://nothing onto A's RUNNING run", () => {
    expect(() => assertEvidenceAttachmentAuthority({ ...aRunsIt, actor: actorC, now: NOW })).toThrow(/lease_required/);
  });

  it("allows the live lease holder who presents that lease's token", () => {
    expect(() => assertEvidenceAttachmentAuthority({ ...aRunsIt, actor: actorA, now: NOW })).not.toThrow();
  });

  it("refuses the live lease holder that presents no token", () => {
    expect(() =>
      assertEvidenceAttachmentAuthority({ ...aRunsIt, presentedLeaseToken: undefined, actor: actorA, now: NOW }),
    ).toThrow(/lease_token_required/);
  });

  it("refuses the live lease holder that presents somebody else's token", () => {
    expect(() =>
      assertEvidenceAttachmentAuthority({ ...aRunsIt, presentedLeaseToken: tokenB, actor: actorA, now: NOW }),
    ).toThrow(/lease_token_mismatch/);
  });

  it("refuses the assigned worker that holds no lease, however it is named on the unit", () => {
    // The assignment is not authority: it survives a takeover, so an agent the
    // unit was dispatched to can be named on it while somebody else runs it.
    expect(() =>
      assertEvidenceAttachmentAuthority({ ...aRunsIt, leasedByAgentId: null, leaseExpiresAt: null, heldLeaseToken: null, presentedLeaseToken: undefined, actor: actorA, now: NOW }),
    ).toThrow(/lease_required/);
  });

  it("refuses the assigned worker against another agent's live lease", () => {
    // The unit is still assigned to B; A took the lease over and is running it.
    expect(() =>
      assertEvidenceAttachmentAuthority({
        runStatus: "RUNNING",
        runWorkerId: agentA,
        assignedWorkerId: agentB,
        leasedByAgentId: agentA,
        leaseExpiresAt: live,
        heldLeaseToken: tokenATakeover,
        presentedLeaseToken: tokenATakeover,
        actor: asAgent(agentB),
        now: NOW,
      }),
    ).toThrow(/lease_required.*assignment survives a takeover/);
  });

  it("refuses the reported takeover sequence: B leases, B's lease expires, A takes over and runs, B attaches", () => {
    // Step 1 — B legitimately holds the unit and writes evidence under its token.
    const bHolds = {
      runStatus: "RUNNING" as RunStatus,
      runWorkerId: agentB,
      assignedWorkerId: agentB,
      leasedByAgentId: agentB,
      leaseExpiresAt: live,
      heldLeaseToken: tokenB,
      presentedLeaseToken: tokenB,
    };
    expect(() => assertEvidenceAttachmentAuthority({ ...bHolds, actor: asAgent(agentB), now: NOW })).not.toThrow();

    // Step 2 — B's lease expires and A takes the unit over: the holder column,
    // the token and the open run all move to A. `assigned_worker_id` stays B,
    // because a takeover does not re-dispatch the unit.
    const aHasTakenOver = {
      runStatus: "RUNNING" as RunStatus,
      runWorkerId: agentA,
      assignedWorkerId: agentB,
      leasedByAgentId: agentA,
      leaseExpiresAt: live,
      heldLeaseToken: tokenATakeover,
    };
    const afterExpiry = new Date("2026-10-26T10:00:00.000Z");
    const liveForA = new Date("2026-10-26T10:15:00.000Z");

    // Step 3 — B attaches to A's RUNNING run with the dead token it still holds.
    expect(() =>
      assertEvidenceAttachmentAuthority({
        ...aHasTakenOver,
        leaseExpiresAt: liveForA,
        presentedLeaseToken: tokenB,
        actor: asAgent(agentB),
        now: afterExpiry,
      }),
    ).toThrow(/lease_required/);

    // ...and with no token at all, and with A's token, which B cannot have:
    expect(() =>
      assertEvidenceAttachmentAuthority({ ...aHasTakenOver, leaseExpiresAt: liveForA, presentedLeaseToken: undefined, actor: asAgent(agentB), now: afterExpiry }),
    ).toThrow(/lease_required/);
    expect(() =>
      assertEvidenceAttachmentAuthority({ ...aHasTakenOver, leaseExpiresAt: liveForA, presentedLeaseToken: tokenATakeover, actor: asAgent(agentB), now: afterExpiry }),
    ).toThrow(/lease_required/);

    // A, the actual holder, may write — with the token A was issued.
    expect(() =>
      assertEvidenceAttachmentAuthority({ ...aHasTakenOver, leaseExpiresAt: liveForA, presentedLeaseToken: tokenATakeover, actor: actorA, now: afterExpiry }),
    ).not.toThrow();

    // And B never regains the right by reusing its old token after A's lease
    // lapses too: with no live lease nobody may write, including B.
    expect(() =>
      assertEvidenceAttachmentAuthority({ ...aHasTakenOver, leaseExpiresAt: expired, presentedLeaseToken: tokenB, actor: asAgent(agentB), now: NOW }),
    ).toThrow(/lease_required/);
  });

  it("refuses the run's own executor once its lease has expired", () => {
    // Authority on a RUNNING run is the lease, and it is checked live: an
    // executor whose lease lapsed revives it (re-claim) or stops the run.
    expect(() =>
      assertEvidenceAttachmentAuthority({ ...aRunsIt, leaseExpiresAt: expired, actor: actorA, now: NOW }),
    ).toThrow(/lease_required.*executes this run but holds no live lease/);
  });

  it("refuses a former holder whose lease expired when it is neither executor nor assignee", () => {
    expect(() =>
      assertEvidenceAttachmentAuthority({
        runStatus: "RUNNING",
        runWorkerId: agentA,
        assignedWorkerId: null,
        leasedByAgentId: agentC,
        leaseExpiresAt: expired,
        heldLeaseToken: tokenATakeover,
        presentedLeaseToken: tokenATakeover,
        actor: actorC,
        now: NOW,
      }),
    ).toThrow(/lease_required/);
  });

  it("treats the lease expiry edge as expired", () => {
    expect(() =>
      assertEvidenceAttachmentAuthority({
        runStatus: "RUNNING",
        runWorkerId: agentB,
        assignedWorkerId: null,
        leasedByAgentId: agentC,
        leaseExpiresAt: NOW,
        heldLeaseToken: tokenATakeover,
        presentedLeaseToken: tokenATakeover,
        actor: actorC,
        now: NOW,
      }),
    ).toThrow(/lease_required/);
  });

  it("refuses a HUMAN on a RUNNING run, naming the actor type", () => {
    expect(() => assertEvidenceAttachmentAuthority({ ...aRunsIt, actor: humanActor, now: NOW })).toThrow(/requires the executing AGENT; HUMAN/);
  });

  it("allows the executor to finish its account on a terminal run", () => {
    for (const runStatus of TERMINAL_RUN_STATUSES) {
      // No lease and no token: the run is over, and its executor owns the account.
      expect(() =>
        assertEvidenceAttachmentAuthority({ ...aRunsIt, runStatus, leasedByAgentId: null, leaseExpiresAt: null, heldLeaseToken: null, presentedLeaseToken: undefined, actor: actorA, now: NOW }),
      ).not.toThrow();
    }
    expect(isTerminalRunStatus("SUCCEEDED")).toBe(true);
    expect(isTerminalRunStatus("RUNNING")).toBe(false);
  });

  it("refuses anyone else on a terminal run", () => {
    expect(() =>
      assertEvidenceAttachmentAuthority({ runStatus: "SUCCEEDED", runWorkerId: agentA, assignedWorkerId: agentC, leasedByAgentId: null, leaseExpiresAt: null, heldLeaseToken: null, presentedLeaseToken: undefined, actor: actorC, now: NOW }),
    ).toThrow(/may only be recorded by the actor that ran it/);
    expect(() =>
      assertEvidenceAttachmentAuthority({ runStatus: "SUCCEEDED", runWorkerId: agentA, assignedWorkerId: agentC, leasedByAgentId: null, leaseExpiresAt: null, heldLeaseToken: null, presentedLeaseToken: undefined, actor: humanActor, now: NOW }),
    ).toThrow(/may only be recorded by the actor that ran it/);
  });

  it("refuses a run that has produced nothing", () => {
    expect(() =>
      assertEvidenceAttachmentAuthority({ ...aRunsIt, runStatus: "QUEUED", actor: actorA, now: NOW }),
    ).toThrow(/run is QUEUED/);
  });
});

describe("verifyEvidenceContent", () => {
  it("records a uri-only hash as an unverified claim, never as checked", () => {
    const result = verifyEvidenceContent({ contentHash: PASS_HASH, bytes: 4 });
    expect(result).toEqual({ contentHash: PASS_HASH, verified: false, bytes: 4, basis: EVIDENCE_UNVERIFIED_BASIS });
  });

  it("reports no measured length when the caller supplied neither bytes nor content", () => {
    expect(verifyEvidenceContent({ contentHash: PASS_HASH }).bytes).toBeNull();
  });

  it("accepts an uppercase hash by normalising it and records it lowercase", () => {
    expect(verifyEvidenceContent({ contentHash: PASS_HASH.toUpperCase() }).contentHash).toBe(PASS_HASH);
  });

  it("verifies when the supplied bytes hash to the claimed digest, and measures them itself", () => {
    const result = verifyEvidenceContent({ contentHash: PASS_HASH, contentBase64: PASS_BASE64, bytes: 4 });
    expect(result).toEqual({ contentHash: PASS_HASH, verified: true, bytes: 4, basis: EVIDENCE_VERIFIED_BY });
  });

  it("measures the bytes rather than trusting the claim", () => {
    expect(verifyEvidenceContent({ contentHash: PASS_HASH, contentBase64: PASS_BASE64 }).bytes).toBe(4);
  });

  it("refuses content that does not hash to the claim, naming both digests", () => {
    const other = "ledger: 42\n";
    const otherHash = "4f1037ec52322e838a3d86f5ae3edae7bf7b25f3bb068918ba3902c9ec534248";
    expect(otherHash).not.toBe(PASS_HASH);
    expect(() => verifyEvidenceContent({ contentHash: PASS_HASH, contentBase64: Buffer.from(other).toString("base64") })).toThrow(
      /evidence_content_hash_mismatch/,
    );
  });

  it("refuses a byte count that contradicts the supplied content", () => {
    expect(() => verifyEvidenceContent({ contentHash: PASS_HASH, contentBase64: PASS_BASE64, bytes: 99 })).toThrow(/evidence_bytes_mismatch/);
  });

  it("refuses malformed base64 instead of hashing whatever Buffer guessed", () => {
    expect(() => verifyEvidenceContent({ contentHash: PASS_HASH, contentBase64: "cGFzcw" })).toThrow(/standard padded base64/);
    expect(() => verifyEvidenceContent({ contentHash: PASS_HASH, contentBase64: "cGFz*cw==" })).toThrow(/standard padded base64/);
  });

  it("refuses non-canonical trailing bits, which otherwise decode to other bytes", () => {
    // "AB==" decodes to the same byte as "AA=="; a lenient decoder would call
    // this verified while the caller's own base64 string said something else.
    expect(() => verifyEvidenceContent({ contentHash: PASS_HASH, contentBase64: "AB==" })).toThrow(/canonical base64/);
  });

  it("refuses an empty content body rather than verifying nothing", () => {
    expect(() => verifyEvidenceContent({ contentHash: PASS_HASH, contentBase64: "   " })).toThrow(/content is empty/);
  });

  it("refuses a negative or fractional byte claim", () => {
    expect(() => verifyEvidenceContent({ contentHash: PASS_HASH, bytes: -1 })).toThrow(/whole number/);
    expect(() => verifyEvidenceContent({ contentHash: PASS_HASH, bytes: 1.5 })).toThrow(/whole number/);
  });
});

describe("summariseEvidenceVerification", () => {
  it("counts verified against unverified and names the unchecked ids", () => {
    const summary = summariseEvidenceVerification([
      { id: "e1", verified: true },
      { id: "e2", verified: false },
      { id: "e3", verified: false },
    ]);
    // `attested` is the 000027 dimension: these rows carry no attestation, so
    // every one of them is unattested. The 000025 counts are unchanged.
    expect(summary).toEqual({ total: 3, verified: 1, unverified: 2, unverifiedIds: ["e2", "e3"], attested: 0, unattested: 3, unattestedIds: ["e1", "e2", "e3"] });
  });

  it("is empty for a verdict that cites nothing", () => {
    expect(summariseEvidenceVerification([])).toEqual({ total: 0, verified: 0, unverified: 0, unverifiedIds: [], attested: 0, unattested: 0, unattestedIds: [] });
  });

  it("does not treat the string 'false' or a missing flag as verified", () => {
    const summary = summariseEvidenceVerification([
      { id: "e1", verified: "false" as unknown as boolean },
      { id: "e2", verified: undefined as unknown as boolean },
    ]);
    expect(summary.unverified).toBe(2);
  });
});
