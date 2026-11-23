import { sql } from "drizzle-orm";
import { index, integer, jsonb, pgTable, text, timestamp, uniqueIndex, uuid } from "drizzle-orm/pg-core";
import { companies } from "./companies.js";

/**
 * One observation GAOT actually made (GENIE B6).
 *
 * This table stores what GAOT *saw*, never what a caller claimed: the request
 * carries a URL, GAOT fetches it once, and only the fetched fields plus GAOT's
 * own `capturedAt` are written here. There is no caller-supplied title, status
 * code or artefact list in the schema because there is no path that would
 * accept one.
 *
 * A refusal (no fetch capability, unlinked correlation, ineligible capability,
 * refused URL) writes no row: a refusal must not occupy the idempotency
 * identity a legitimate retry needs.
 *
 * `captured_at` is the moment GAOT observed, not when the request arrived and
 * not the caller's `requestedAt`. A repeat of the same `idempotency_key` in the
 * same company replays this row unchanged — same `captured_at` — and performs
 * no second fetch, which is what the unique index below guarantees.
 */
export const myceliumObservations = pgTable(
  "mycelium_observations",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    companyId: uuid("company_id")
      .notNull()
      .references(() => companies.id, { onDelete: "cascade" }),
    /** The dispatch correlation this observation is evidence for. */
    correlationId: text("correlation_id").notNull(),
    /** Caller's deduplication key; unique per company. */
    idempotencyKey: text("idempotency_key").notNull(),
    /** The URL that was actually loaded, with any userinfo redacted. */
    url: text("url").notNull(),
    title: text("title"),
    statusCode: integer("status_code"),
    /** When GAOT captured, from GAOT's clock. */
    capturedAt: timestamp("captured_at", { withTimezone: true }).notNull(),
    /** References to captured artefacts: `{kind, uri, contentHash?}`. */
    artifacts: jsonb("artifacts").notNull().default([]),
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (table) => ({
    /** One observation per (company, idempotencyKey) — a repeat replays, it does not re-fetch. */
    idempotencyUq: uniqueIndex("mycelium_observations_idempotency_uq").on(
      table.companyId,
      table.idempotencyKey,
    ),
    companyCapturedIdx: index("mycelium_observations_company_captured_idx").on(
      table.companyId,
      table.capturedAt,
    ),
    correlationIdx: index("mycelium_observations_correlation_idx").on(
      table.companyId,
      table.correlationId,
    ),
  }),
);

/**
 * The single ACTIVE capability registry GAOT publishes (GENIE B5/B6).
 *
 * Eligibility is a declaration in *one* active registry, not a manifest field
 * and not the newest row by `created_at`: a retired or candidate version must
 * never grant observation, and two active versions are an ambiguous block
 * rather than a preference.
 */
export const myceliumCapabilityRegistryVersions = pgTable(
  "mycelium_capability_registry_versions",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    version: integer("version").notNull(),
    /** `active` | `retired` | `candidate`. Exactly one `active` row may exist. */
    status: text("status").notNull(),
    /** Capability declarations, `{capability, capabilityClass, supportedActions, observationEligible}[]`. */
    capabilities: jsonb("capabilities").notNull(),
    activatedAt: timestamp("activated_at", { withTimezone: true }).notNull().defaultNow(),
    retiredAt: timestamp("retired_at", { withTimezone: true }),
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (table) => ({
    versionUq: uniqueIndex("mycelium_capability_registry_versions_version_uq").on(table.version),
    /** At most one ACTIVE registry row: two is an ambiguous block, not a preference. */
    singleActiveUq: uniqueIndex("mycelium_capability_registry_versions_single_active_uq")
      .on(table.status)
      .where(sql`${table.status} = 'active'`),
  }),
);
