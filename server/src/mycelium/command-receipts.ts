/**
 * Durable record of canonical command acknowledgements.
 *
 * A receipt proves what the canonical service accepted. It is not canonical
 * state: GAOT never reads it back as truth, never infers a WorkUnit status from
 * it, and never writes one on a refusal. The unique key is
 * (company, commandId), so a retried acknowledgement is recorded once.
 */
import { and, desc, eq } from "drizzle-orm";
import { genesisCommandReceipts, type Db } from "@paperclipai/db";

export interface CanonicalReceipt {
  commandId: string;
  acceptedAt: string;
  canonicalVersion: number;
}

export interface RecordCommandReceiptInput {
  companyId: string;
  /** Contract method name, e.g. `createGoal`. */
  commandName: string;
  /** Canonical route, e.g. `goal/create`. */
  commandRoute: string;
  receipt: CanonicalReceipt;
  actorType?: string;
  actorId?: string;
  correlationId?: string;
}

export interface CommandReceiptStore {
  record(input: RecordCommandReceiptInput): Promise<void>;
  list(companyId: string, limit?: number): Promise<Array<{
    commandName: string;
    commandRoute: string;
    commandId: string;
    canonicalVersion: string;
    acceptedAt: Date;
    actorType: string | null;
    correlationId: string | null;
  }>>;
}

export function createCommandReceiptStore(db: Db): CommandReceiptStore {
  return {
    async record(input) {
      const acceptedAt = new Date(input.receipt.acceptedAt);
      if (Number.isNaN(acceptedAt.getTime())) {
        throw new Error("refusing to record a receipt with an unparseable acceptedAt");
      }
      await db
        .insert(genesisCommandReceipts)
        .values({
          companyId: input.companyId,
          commandName: input.commandName,
          commandRoute: input.commandRoute,
          commandId: input.receipt.commandId,
          canonicalVersion: String(input.receipt.canonicalVersion),
          acceptedAt,
          actorType: input.actorType ?? null,
          actorId: input.actorId ?? null,
          correlationId: input.correlationId ?? null,
          receipt: {
            commandId: input.receipt.commandId,
            acceptedAt: input.receipt.acceptedAt,
            canonicalVersion: input.receipt.canonicalVersion,
          },
        })
        .onConflictDoNothing();
    },

    async list(companyId, limit = 50) {
      return db
        .select({
          commandName: genesisCommandReceipts.commandName,
          commandRoute: genesisCommandReceipts.commandRoute,
          commandId: genesisCommandReceipts.commandId,
          canonicalVersion: genesisCommandReceipts.canonicalVersion,
          acceptedAt: genesisCommandReceipts.acceptedAt,
          actorType: genesisCommandReceipts.actorType,
          correlationId: genesisCommandReceipts.correlationId,
        })
        .from(genesisCommandReceipts)
        .where(and(eq(genesisCommandReceipts.companyId, companyId)))
        .orderBy(desc(genesisCommandReceipts.acceptedAt))
        .limit(limit);
    },
  };
}
