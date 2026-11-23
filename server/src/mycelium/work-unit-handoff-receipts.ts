/**
 * Durable idempotency for the GENIE WorkUnit handoff.
 *
 * The row is the *whole* response body GENIE received, so a repeat of the same
 * `idempotencyKey` replays the first receipt — including its original
 * `recordedAt` — instead of accepting a second canonical command. A refusal
 * never writes a row: the skill's rule is that a refusal must not occupy the
 * success identity, or every later legitimate retry is blocked by it.
 */
import { and, eq } from "drizzle-orm";
import { genesisCommandReceipts, type Db } from "@paperclipai/db";

/** The one response object GENIE validates against both guards. */
export interface WorkUnitHandoffBody {
  handoff: string;
  receipt: {
    commandId: string;
    canonicalVersion: number;
    acceptedAt: string;
    route: string;
    correlationId: string;
    result: "succeeded" | "failed" | "partial" | "no_effect";
    recordedAt: string;
    evidence: string[];
    criterionKeys: string[];
    effectSummary?: string;
  };
}

export interface StoredWorkUnitHandoff {
  body: WorkUnitHandoffBody;
  correlationId: string;
  recordedAt: Date;
}

export interface RecordWorkUnitHandoffInput {
  companyId: string;
  idempotencyKey: string;
  body: WorkUnitHandoffBody;
  actorType?: string;
  actorId?: string;
}

export interface WorkUnitHandoffReceiptStore {
  findByIdempotencyKey(companyId: string, idempotencyKey: string): Promise<StoredWorkUnitHandoff | null>;
  findByCorrelation(companyId: string, correlationId: string): Promise<StoredWorkUnitHandoff | null>;
  /** Returns false when another writer won the race for the same key. */
  record(input: RecordWorkUnitHandoffInput): Promise<boolean>;
}

export function createWorkUnitHandoffReceiptStore(db: Db): WorkUnitHandoffReceiptStore {
  return {
    async findByIdempotencyKey(companyId, idempotencyKey) {
      return readOne(db, companyId, eq(genesisCommandReceipts.idempotencyKey, idempotencyKey));
    },

    async findByCorrelation(companyId, correlationId) {
      return readOne(db, companyId, eq(genesisCommandReceipts.correlationId, correlationId));
    },

    async record(input) {
      const recordedAt = new Date(input.body.receipt.recordedAt);
      if (Number.isNaN(recordedAt.getTime())) {
        throw new Error("refusing to record a handoff with an unparseable recordedAt");
      }
      const acceptedAt = new Date(input.body.receipt.acceptedAt);
      const inserted = await db
        .insert(genesisCommandReceipts)
        .values({
          companyId: input.companyId,
          commandName: "createWorkUnit",
          commandRoute: "work-unit/create",
          commandId: input.body.receipt.commandId,
          canonicalVersion: String(input.body.receipt.canonicalVersion),
          acceptedAt,
          recordedAt,
          idempotencyKey: input.idempotencyKey,
          actorType: input.actorType ?? null,
          actorId: input.actorId ?? null,
          correlationId: input.body.receipt.correlationId,
          receipt: input.body as unknown as Record<string, unknown>,
        })
        .onConflictDoNothing()
        .returning({ id: genesisCommandReceipts.id });
      return inserted.length > 0;
    },
  };
}

async function readOne(
  db: Db,
  companyId: string,
  predicate: ReturnType<typeof eq>,
): Promise<StoredWorkUnitHandoff | null> {
  const [row] = await db
    .select({
      receipt: genesisCommandReceipts.receipt,
      correlationId: genesisCommandReceipts.correlationId,
      recordedAt: genesisCommandReceipts.recordedAt,
    })
    .from(genesisCommandReceipts)
    .where(and(
      eq(genesisCommandReceipts.companyId, companyId),
      eq(genesisCommandReceipts.commandRoute, "work-unit/create"),
      predicate,
    ))
    .limit(1);
  if (!row) return null;
  const body = row.receipt as unknown as WorkUnitHandoffBody;
  return {
    body,
    correlationId: row.correlationId ?? body.receipt.correlationId,
    recordedAt: row.recordedAt ?? new Date(body.receipt.recordedAt),
  };
}
