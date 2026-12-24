import { randomUUID } from "node:crypto";
import type { Transaction } from "kysely";
import type { DomainEvent } from "@genesis/domain";
import type { Database } from "@genesis/database";

/**
 * Transactional outbox (Foundation Spec 01 §35; Build Bible §98).
 *
 * A state mutation and its domain event SHALL commit atomically. Never commit
 * the database and then publish the event without outbox protection.
 */
export interface OutboxWriter {
  write<T>(
    trx: Transaction<Database>,
    event: DomainEvent<T>,
  ): Promise<void>;
}

export interface OutboxReader {
  readPending(limit: number): Promise<DomainEvent[]>;
  markPublished(eventId: string): Promise<void>;
  markFailed(eventId: string, error: string): Promise<void>;
}

/**
 * Writes a domain event and its outbox record within the same transaction.
 */
export function writeOutboxEvent<T>(
  trx: Transaction<Database>,
  event: DomainEvent<T>,
): Promise<void> {
  return trx
    .insertInto("events.domain_events")
    .values({
      id: event.id,
      organisation_id: event.organisationId,
      type: event.type,
      version: event.version,
      aggregate_type: event.aggregateType,
      aggregate_id: event.aggregateId,
      actor_type: event.actor.type,
      actor_id: event.actor.id,
      correlation_id: event.correlationId ?? null,
      causation_id: event.causationId ?? null,
      payload: event.payload as never,
    })
    .execute()
    .then(() =>
      trx
        .insertInto("events.outbox")
        .values({
          id: randomUUID(),
          organisation_id: event.organisationId,
          event_id: event.id,
          event_type: event.type,
          payload: event.payload as never,
          status: "PENDING",
        })
        .execute(),
    )
    .then(() => undefined);
}
