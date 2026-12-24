import { createHash } from "node:crypto";
import { sql, type Kysely } from "kysely";
import type { Database } from "@genesis/database";
import type { CommandReceipt, MyceliumActor } from "@genesis/mycelium-contracts";
import {
  PolicyEngineCommandAuthorizer,
  PostgresMyceliumAuthorityResolver,
  PostgresMyceliumPolicyContextSource,
  type CommandAuthorizer,
} from "@genesis/mycelium-control-plane";

/**
 * Command idempotency, PRD §4.
 *
 * Scope is `(organisation_id, actor, idempotency_key)`. Two properties matter,
 * and both are decided here rather than in the route:
 *
 * 1. **The key is claimed before the effect.** `claim` is one atomic statement
 *    that either takes the key or reports who already holds it, and the row is
 *    written as `IN_PROGRESS` *before* `dispatch()` runs. A concurrent
 *    duplicate sees the in-flight record and is refused with
 *    `409 idempotency_in_progress` instead of executing the command a second
 *    time; the receipt is bound afterwards by `complete`. Recording the receipt
 *    only after dispatch — the earlier shape of this module — let two
 *    concurrent `budget/reserve` calls both pass the lookup and both reserve.
 *
 * 2. **The key belongs to one actor.** `actor_type`/`actor_id` are part of the
 *    primary key and of the request hash, so two callers can never share a key,
 *    and a lookup can only ever find the caller's own record. The hash also
 *    covers the command type, so a key cannot be carried from one command to
 *    another while keeping its receipt.
 *
 * The canonical hash is taken over the actor, the command type and the
 * validated body, so a request that differs only in key order is the same
 * request.
 *
 * Authorising a *replay* is not this module's job: this module decides whether
 * a key has already been answered, and the route runs the same policy decision
 * the command service would have run before it returns the stored receipt.
 */

export const IDEMPOTENCY_HEADER = "idempotency-key";

/** Retention window from PRD §4; an older key is free to be used again. */
export const IDEMPOTENCY_RETENTION_HOURS = 24;

/**
 * How long an `IN_PROGRESS` claim may sit before another request may take it
 * over. A command that dies between the claim and the completion would
 * otherwise hold its key for the whole retention window and answer every retry
 * with `idempotency_in_progress`, turning one crash into 24 hours of refused
 * retries. The lease is longer than any governed command can legitimately run,
 * so it only frees keys whose owner is gone.
 */
export const IDEMPOTENCY_CLAIM_LEASE_SECONDS = 300;

/** Raised when a command that requires the header arrives without it. */
export class IdempotencyKeyMissingError extends Error {
  constructor() {
    super("Idempotency-Key header is required on this command");
  }
}

/** Raised when a key is replayed with a payload that does not match the original. */
export class IdempotencyKeyReuseError extends Error {
  constructor(organisationId: string, idempotencyKey: string, commandType: string) {
    super(`Idempotency-Key ${idempotencyKey} was already used in organisation ${organisationId} for ${commandType} with a different payload`);
  }
}

/**
 * Raised when the identical request is already executing under this key. The
 * caller is told to retry rather than handed a receipt for an effect that may
 * not have happened yet.
 */
export class IdempotencyInProgressError extends Error {
  constructor(organisationId: string, idempotencyKey: string, commandType: string) {
    super(`Idempotency-Key ${idempotencyKey} in organisation ${organisationId} is still executing for ${commandType}`);
  }
}

/** The identity of one idempotency scope: tenant, actor, command and key. */
export interface IdempotencyScope {
  organisationId: string;
  actorType: MyceliumActor["type"];
  actorId: string;
  idempotencyKey: string;
  /** The wire name of the command. */
  commandType: string;
}

/** One row of `mycelium.command_idempotency`. */
export interface IdempotencyRecord extends IdempotencyScope {
  /** SHA-256 over actor + command type + validated body. */
  payloadHash: string;
  state: "IN_PROGRESS" | "COMPLETED";
  /** Present once the command has succeeded; absent while it is in flight. */
  receipt?: CommandReceipt;
  claimedAt: string;
  completedAt?: string;
}

/** A claim request: the scope plus the hash the caller computed. */
export interface IdempotencyClaimRequest extends IdempotencyScope {
  payloadHash: string;
}

/** What a claim found: the key was free, is held in flight, or is answered. */
export type IdempotencyClaimResult =
  | { outcome: "CLAIMED" }
  | { outcome: "IN_PROGRESS"; record: IdempotencyRecord }
  | { outcome: "COMPLETED"; record: IdempotencyRecord };

/**
 * The persistence boundary the middleware needs. Implemented over
 * `mycelium.command_idempotency` below; fakes in tests implement the same three
 * methods.
 */
export interface IdempotencyStore {
  /**
   * Atomically take the key for this scope. Resolves the existing record when
   * the key is live (a lost race, not an error) — this is the only read the
   * middleware performs, so there is no window between "is the key free" and
   * "take it".
   */
  claim(request: IdempotencyClaimRequest): Promise<IdempotencyClaimResult>;
  /** Bind the receipt to a claim this request owns. */
  complete(request: IdempotencyClaimRequest & { receipt: CommandReceipt }): Promise<void>;
  /** Give the key back after a failed command, so a genuine retry can take it. */
  release(request: IdempotencyClaimRequest): Promise<void>;
}

/** What `beginIdempotentCommand` hands back to the route. */
export interface IdempotentCommand {
  /**
   * Present when this key already recorded the identical request: return it
   * instead of executing. `organisationId` is the tenant the effect happened
   * in, taken from the record rather than from the request.
   */
  replay?: { receipt: CommandReceipt; organisationId: string };
  /** Bind the receipt of a command that just succeeded to the claim. */
  record(receipt: CommandReceipt): Promise<void>;
  /** Abandon the claim after a failure, so the caller can retry the command. */
  release(): Promise<void>;
}

export interface BeginIdempotentCommandInput {
  store: IdempotencyStore;
  /** The authenticated actor. Part of the scope, never taken from the body. */
  actor: MyceliumActor;
  organisationId: string;
  idempotencyKey: string;
  /** The wire name of the command, recorded and hashed. */
  commandType: string;
  /** The validated request body. */
  payload: unknown;
}

/**
 * Stable JSON: object keys sorted, `undefined` members dropped. Two bodies that
 * differ only in key order hash identically, so a retry is recognised as one.
 */
export function canonicalJson(value: unknown): string {
  if (value === null || value === undefined) return "null";
  if (typeof value !== "object") return JSON.stringify(value) ?? "null";
  if (Array.isArray(value)) return `[${value.map((item) => canonicalJson(item)).join(",")}]`;
  const record = value as Record<string, unknown>;
  const entries = Object.keys(record)
    .filter((key) => record[key] !== undefined)
    .sort((left, right) => (left < right ? -1 : left > right ? 1 : 0))
    .map((key) => `${JSON.stringify(key)}:${canonicalJson(record[key])}`);
  return `{${entries.join(",")}}`;
}

/**
 * SHA-256 over the actor identity, the command type and the validated body.
 *
 * The actor is inside the hash rather than beside it: the hash *is* the
 * request's identity, so two actors can never produce the same hash for the
 * same body and can never be mistaken for each other on a retry.
 */
export function commandHash(input: { actor: MyceliumActor; commandType: string; payload: unknown }): string {
  return createHash("sha256")
    .update(canonicalJson({
      actor: { type: input.actor.type, id: input.actor.id },
      commandType: input.commandType,
      payload: input.payload,
    }))
    .digest("hex");
}

/**
 * Claim the key, then decide what the command `POST` should do.
 *
 * Throws {@link IdempotencyKeyMissingError} for a blank key,
 * {@link IdempotencyKeyReuseError} when the key is bound to another actor,
 * command or payload, and {@link IdempotencyInProgressError} when the identical
 * request is still executing.
 */
export async function beginIdempotentCommand(input: BeginIdempotentCommandInput): Promise<IdempotentCommand> {
  const idempotencyKey = input.idempotencyKey;
  if (!idempotencyKey.trim()) throw new IdempotencyKeyMissingError();

  const scope: IdempotencyScope = {
    organisationId: input.organisationId,
    actorType: input.actor.type,
    actorId: input.actor.id,
    idempotencyKey,
    commandType: input.commandType,
  };
  const payloadHash = commandHash({ actor: input.actor, commandType: input.commandType, payload: input.payload });
  const claimed = await input.store.claim({ ...scope, payloadHash });

  if (claimed.outcome === "CLAIMED") {
    return {
      // Strip a store-level replay flag: this record is the *first* answer, so a
      // caller seeing `idempotentReplay` here would take it for a retry.
      record: async (receipt) => {
        const stored = { ...receipt };
        delete stored.idempotentReplay;
        await input.store.complete({ ...scope, payloadHash, receipt: stored });
      },
      release: async () => {
        await input.store.release({ ...scope, payloadHash });
      },
    };
  }

  const existing = claimed.record;
  // The key is bound to one command for one actor. Both are already in the
  // scope and the hash; comparing the stored command explicitly refuses a key
  // carried across commands rather than trusting the hash alone.
  if (existing.commandType !== scope.commandType) {
    throw new IdempotencyKeyReuseError(scope.organisationId, idempotencyKey, existing.commandType);
  }
  if (existing.payloadHash !== payloadHash) {
    throw new IdempotencyKeyReuseError(scope.organisationId, idempotencyKey, existing.commandType);
  }
  if (claimed.outcome === "IN_PROGRESS" || existing.state === "IN_PROGRESS" || !existing.receipt) {
    throw new IdempotencyInProgressError(scope.organisationId, idempotencyKey, existing.commandType);
  }
  return {
    replay: { receipt: { ...existing.receipt, idempotentReplay: true }, organisationId: existing.organisationId },
    // A replay owns no claim: it must not complete or release the winner's row.
    record: async () => {},
    release: async () => {},
  };
}

/**
 * The production replay authority: the same `PolicyEngineCommandAuthorizer` the
 * command service consults before it writes.
 *
 * A replay returns a receipt without executing anything, so without this check
 * the route would hand a caller a receipt for a command their role no longer
 * allows — and, before the scope became actor-bound, for a tenant they were
 * never part of.
 */
export function createPostgresReplayAuthorizer(db: Kysely<Database>): CommandAuthorizer {
  const contextSource = new PostgresMyceliumPolicyContextSource(db);
  return new PolicyEngineCommandAuthorizer(new PostgresMyceliumAuthorityResolver(db, contextSource));
}

interface IdempotencyRow {
  actor_type: string;
  actor_id: string;
  idempotency_key: string;
  command_type: string;
  payload_hash: string;
  state: string;
  receipt: unknown;
  claimed_at: Date | string;
  completed_at: Date | string | null;
}

const toRecord = (row: IdempotencyRow, organisationId: string): IdempotencyRecord => ({
  organisationId,
  actorType: row.actor_type as MyceliumActor["type"],
  actorId: row.actor_id,
  idempotencyKey: row.idempotency_key,
  commandType: row.command_type,
  payloadHash: row.payload_hash,
  state: row.state === "COMPLETED" ? "COMPLETED" : "IN_PROGRESS",
  ...(row.receipt === null || row.receipt === undefined ? {} : { receipt: row.receipt as CommandReceipt }),
  claimedAt: new Date(row.claimed_at).toISOString(),
  ...(row.completed_at === null ? {} : { completedAt: new Date(row.completed_at).toISOString() }),
});

/**
 * `mycelium.command_idempotency` store.
 *
 * Raw SQL because the claim is a single statement with a conditional conflict
 * clause, and because `packages/database`'s generated table type still
 * describes the pre-two-phase shape of the table. The tenant predicate is set
 * per transaction exactly as the read port does, so row-level security applies.
 *
 * The conflict target is the table's primary key,
 * `(organisation_id, actor_type, actor_id, idempotency_key)` (migration 000026),
 * which is what makes two actors' identical keys independent rows.
 */
export function createPostgresIdempotencyStore(db: Kysely<Database>): IdempotencyStore {
  return {
    async claim(request) {
      // A lost race is not a failure: the conflict clause takes the row over
      // only when it has expired or its claim lease has lapsed, and otherwise
      // the holder is read back. A release between the two statements means the
      // key is free again, so the claim is retried.
      for (let attempt = 0; attempt < 3; attempt += 1) {
        const { rows } = await db.transaction().execute(async (trx) => {
          await sql`select set_organisation(${request.organisationId}::uuid)`.execute(trx);
          return sql<IdempotencyRow>`
            insert into mycelium.command_idempotency as record
              (organisation_id, actor_type, actor_id, idempotency_key, command_type, payload_hash,
               state, receipt, created_at, claimed_at, completed_at)
            values
              (${request.organisationId}::uuid, ${request.actorType}, ${request.actorId}, ${request.idempotencyKey},
               ${request.commandType}, ${request.payloadHash}, 'IN_PROGRESS', null, now(), now(), null)
            on conflict (organisation_id, actor_type, actor_id, idempotency_key) do update
              set command_type = excluded.command_type,
                  payload_hash = excluded.payload_hash,
                  state = 'IN_PROGRESS',
                  receipt = null,
                  created_at = excluded.created_at,
                  claimed_at = now(),
                  completed_at = null
              where record.created_at <= now() - make_interval(hours => ${IDEMPOTENCY_RETENTION_HOURS})
                 or (record.state = 'IN_PROGRESS'
                     and record.claimed_at <= now() - make_interval(secs => ${IDEMPOTENCY_CLAIM_LEASE_SECONDS}))
            returning actor_type, actor_id, idempotency_key, command_type, payload_hash,
                      state, receipt, claimed_at, completed_at
          `.execute(trx);
        });
        if (rows.length > 0) return { outcome: "CLAIMED" };

        const existing = await db.transaction().execute(async (trx) => {
          await sql`select set_organisation(${request.organisationId}::uuid)`.execute(trx);
          return sql<IdempotencyRow>`
            select actor_type, actor_id, idempotency_key, command_type, payload_hash,
                   state, receipt, claimed_at, completed_at
            from mycelium.command_idempotency
            where organisation_id = ${request.organisationId}::uuid
              and actor_type = ${request.actorType}
              and actor_id = ${request.actorId}
              and idempotency_key = ${request.idempotencyKey}
          `.execute(trx);
        });
        const row = existing.rows[0];
        if (!row) continue;
        const record = toRecord(row, request.organisationId);
        return record.state === "COMPLETED"
          ? { outcome: "COMPLETED", record }
          : { outcome: "IN_PROGRESS", record };
      }
      throw new Error(`Idempotency-Key ${request.idempotencyKey} could not be claimed in organisation ${request.organisationId}`);
    },

    async complete(request) {
      const { rows } = await db.transaction().execute(async (trx) => {
        await sql`select set_organisation(${request.organisationId}::uuid)`.execute(trx);
        return sql<{ idempotency_key: string }>`
          update mycelium.command_idempotency
             set state = 'COMPLETED',
                 receipt = ${JSON.stringify(request.receipt)}::jsonb,
                 completed_at = now()
           where organisation_id = ${request.organisationId}::uuid
             and actor_type = ${request.actorType}
             and actor_id = ${request.actorId}
             and idempotency_key = ${request.idempotencyKey}
             and command_type = ${request.commandType}
             and payload_hash = ${request.payloadHash}
             and state = 'IN_PROGRESS'
          returning idempotency_key
        `.execute(trx);
      });
      // The claim was taken over by a retry after this command's lease lapsed.
      // The effect happened, so the caller is still answered with its own
      // receipt; the takeover owner's record is left alone.
      if (rows.length === 0) {
        console.warn(`Idempotency-Key ${request.idempotencyKey} was no longer held at completion time`);
      }
    },

    async release(request) {
      await db.transaction().execute(async (trx) => {
        await sql`select set_organisation(${request.organisationId}::uuid)`.execute(trx);
        return sql`
          delete from mycelium.command_idempotency
           where organisation_id = ${request.organisationId}::uuid
             and actor_type = ${request.actorType}
             and actor_id = ${request.actorId}
             and idempotency_key = ${request.idempotencyKey}
             and command_type = ${request.commandType}
             and payload_hash = ${request.payloadHash}
             and state = 'IN_PROGRESS'
        `.execute(trx);
      });
    },
  };
}
