import { sql } from "drizzle-orm";
import { index, jsonb, pgTable, text, timestamp, uniqueIndex, uuid } from "drizzle-orm/pg-core";
import { companies } from "./companies.js";

/**
 * Every accepted canonical command, as GAOT saw it.
 *
 * A receipt is evidence of what the canonical service acknowledged — never a
 * copy of canonical state and never a substitute for it. GAOT records the
 * acknowledgement it received; it cannot reconstruct or amend the effect.
 *
 * The row is written only after the canonical service returned a validated
 * `CommandReceipt`; a refusal is not stored here.
 */
export const genesisCommandReceipts = pgTable(
  "genesis_command_receipts",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    companyId: uuid("company_id")
      .notNull()
      .references(() => companies.id, { onDelete: "cascade" }),
    /** Named command as the contract declares it, e.g. `createGoal`. */
    commandName: text("command_name").notNull(),
    /** Canonical route the command was posted to, e.g. `goal/create`. */
    commandRoute: text("command_route").notNull(),
    /** `commandId` from the canonical acknowledgement. */
    commandId: text("command_id").notNull(),
    canonicalVersion: text("canonical_version").notNull(),
    acceptedAt: timestamp("accepted_at", { withTimezone: true }).notNull(),
    /** Who asked GAOT to issue it, as GAOT authenticated them. */
    actorType: text("actor_type"),
    actorId: text("actor_id"),
    /** Groups every command issued in one operator interaction. */
    correlationId: text("correlation_id"),
    /**
     * The caller's deduplication key. Present only for governed handoffs whose
     * contract requires a replay to return the original receipt; a repeat must
     * never produce a second canonical command.
     */
    idempotencyKey: text("idempotency_key"),
    /** When GAOT recorded the acknowledgement (not when the canonical service accepted it). */
    recordedAt: timestamp("recorded_at", { withTimezone: true }),
    /** The acknowledgement exactly as received, redacted of transport secrets. */
    receipt: jsonb("receipt").notNull(),
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (table) => ({
    commandUq: uniqueIndex("genesis_command_receipts_command_uq").on(
      table.companyId,
      table.commandId,
    ),
    /** One accepted command per (company, idempotencyKey). Partial: pre-existing rows have none. */
    idempotencyUq: uniqueIndex("genesis_command_receipts_idempotency_uq")
      .on(table.companyId, table.idempotencyKey)
      .where(sql`${table.idempotencyKey} is not null`),
    companyAcceptedIdx: index("genesis_command_receipts_company_accepted_idx").on(
      table.companyId,
      table.acceptedAt,
    ),
    correlationIdx: index("genesis_command_receipts_correlation_idx").on(table.correlationId),
  }),
);
