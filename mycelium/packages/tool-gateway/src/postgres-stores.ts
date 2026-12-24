import type { Kysely } from "kysely";
import type { Database } from "@genesis/database";
import type { GuardianApprovalEvidenceLookup, ToolAuthorisationNonceStore } from "./ports.js";

/** Atomic, durable nonce consumption for Mycelium-issued envelopes. */
export class PostgresToolAuthorisationNonceStore implements ToolAuthorisationNonceStore {
  constructor(private readonly db: Kysely<Database>, private readonly now: () => Date = () => new Date()) {}

  async consume(nonce: string, expiresAt: string): Promise<boolean> {
    if (nonce.trim().length < 16) return false;
    const expiry = new Date(expiresAt);
    const now = this.now();
    if (Number.isNaN(expiry.valueOf()) || expiry <= now) return false;
    const row = await this.db.insertInto("mycelium.tool_authorisation_nonces")
      .values({ nonce, expires_at: expiry, consumed_at: now })
      .onConflict((oc) => oc.column("nonce").doNothing())
      .returning("nonce")
      .executeTakeFirst();
    return row !== undefined;
  }
}

/**
 * Resolves R3 approval from canonical Guardian decisions and immutable
 * evidence. Evidence metadata must bind both capabilityKey and payloadHash;
 * a donor approval or a matching work-unit alone is insufficient.
 */
export class PostgresGuardianApprovalEvidenceLookup implements GuardianApprovalEvidenceLookup {
  constructor(private readonly db: Kysely<Database>) {}

  async isCurrent(input: {
    organisationId: string;
    workUnitId: string;
    runId: string;
    capabilityKey: string;
    payloadHash: string;
  }): Promise<boolean> {
    const decision = await this.db.selectFrom("mycelium.guardian_decisions")
      .select(["evidence_ids"])
      .where("organisation_id", "=", input.organisationId)
      .where("work_unit_id", "=", input.workUnitId)
      .where("run_id", "=", input.runId)
      .where("outcome", "=", "ACCEPT")
      .executeTakeFirst();
    if (!decision || !Array.isArray(decision.evidence_ids)) return false;
    const evidenceIds = decision.evidence_ids.filter((value): value is string => typeof value === "string");
    if (evidenceIds.length !== decision.evidence_ids.length || evidenceIds.length === 0) return false;
    if (evidenceIds.length !== new Set(evidenceIds).size) return false;
    const rows = await this.db.selectFrom("mycelium.evidence")
      .select(["id", "run_id", "metadata"])
      .where("organisation_id", "=", input.organisationId)
      .where("work_unit_id", "=", input.workUnitId)
      .where("run_id", "=", input.runId)
      .where("id", "in", evidenceIds)
      .execute();
    if (rows.length !== evidenceIds.length) return false;
    return rows.some((row) => {
      const metadata = row.metadata;
      return typeof metadata === "object" && metadata !== null && !Array.isArray(metadata)
        && (metadata as Record<string, unknown>).capabilityKey === input.capabilityKey
        && (metadata as Record<string, unknown>).payloadHash === input.payloadHash;
    });
  }
}
