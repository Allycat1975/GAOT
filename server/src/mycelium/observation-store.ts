import { and, eq } from "drizzle-orm";
import { myceliumObservations, type Db } from "@paperclipai/db";
import type { ObservationArtifact } from "./observation-capture.js";

/**
 * Durable observations, keyed by (company, idempotencyKey).
 *
 * The row holds only what GAOT captured. A repeat of the same key in the same
 * company returns this row unchanged — including its original `captured_at` —
 * which is what makes "one observation, one fetch" true even under a retry
 * storm: the unique index decides, and the loser replays the winner.
 */
export interface ObservationRecord {
  correlationId: string;
  capturedAt: string;
  url: string;
  title: string | null;
  statusCode: number | null;
  artifacts: ObservationArtifact[];
}

export interface RecordObservationInput {
  companyId: string;
  correlationId: string;
  idempotencyKey: string;
  capturedAt: Date;
  url: string;
  title: string | null;
  statusCode: number | null;
  artifacts: ObservationArtifact[];
}

export interface ObservationStore {
  findByIdempotencyKey(companyId: string, idempotencyKey: string): Promise<ObservationRecord | null>;
  /** Returns false when another writer won the race for the same key. */
  record(input: RecordObservationInput): Promise<boolean>;
  /** Count, for tests and operator views. Never used to decide anything. */
  count(companyId: string): Promise<number>;
}

export function createObservationStore(db: Db): ObservationStore {
  return {
    async findByIdempotencyKey(companyId, idempotencyKey) {
      const [row] = await db
        .select({
          correlationId: myceliumObservations.correlationId,
          capturedAt: myceliumObservations.capturedAt,
          url: myceliumObservations.url,
          title: myceliumObservations.title,
          statusCode: myceliumObservations.statusCode,
          artifacts: myceliumObservations.artifacts,
        })
        .from(myceliumObservations)
        .where(and(
          eq(myceliumObservations.companyId, companyId),
          eq(myceliumObservations.idempotencyKey, idempotencyKey),
        ))
        .limit(1);
      if (!row) return null;
      return {
        correlationId: row.correlationId,
        capturedAt: row.capturedAt.toISOString(),
        url: row.url,
        title: row.title,
        statusCode: row.statusCode,
        artifacts: (row.artifacts ?? []) as ObservationArtifact[],
      };
    },

    async record(input) {
      const inserted = await db
        .insert(myceliumObservations)
        .values({
          companyId: input.companyId,
          correlationId: input.correlationId,
          idempotencyKey: input.idempotencyKey,
          capturedAt: input.capturedAt,
          url: input.url,
          title: input.title,
          statusCode: input.statusCode,
          artifacts: input.artifacts as unknown as Record<string, unknown>[],
        })
        .onConflictDoNothing()
        .returning({ id: myceliumObservations.id });
      return inserted.length > 0;
    },

    async count(companyId) {
      const rows = await db
        .select({ id: myceliumObservations.id })
        .from(myceliumObservations)
        .where(eq(myceliumObservations.companyId, companyId));
      return rows.length;
    },
  };
}
