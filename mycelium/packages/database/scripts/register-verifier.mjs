#!/usr/bin/env node
/**
 * Verifier register — the human gate on the evidence trust root.
 *
 * `verifier/attest` (migration 000027) lets a party canonical cannot double-check
 * assert that an artefact hashes to a digest. Canonical verifies the signature
 * against a key in `mycelium.verifier_keys`, so the whole scheme is exactly as
 * trustworthy as the act of inserting that row. That act is HUMAN authority, and
 * this script is the only supported way to do it: it refuses to write unless the
 * caller names a user who is an ACTIVE member of the organisation, and it
 * refuses to touch an existing key except to revoke it.
 *
 * Three subcommands:
 *
 *   generate  create an ed25519 key pair and print the public key. No database.
 *   register  insert the public key for a verifier (HUMAN membership required).
 *   revoke    mark a verifier's ACTIVE key REVOKED (HUMAN membership required).
 *   list      show the register for one organisation.
 *
 * Run it from the database package so `pg` resolves:
 *
 *   pnpm --filter @genesis/database exec node scripts/register-verifier.mjs generate --out-dir ./verifier-keys
 *   DATABASE_URL=postgres://... pnpm --filter @genesis/database exec node scripts/register-verifier.mjs \
 *     register --org <organisation-uuid> --verifier-id <agent-uuid> --public-key ./verifier-keys/verifier.pub.pem \
 *     --human <user-uuid>
 *
 * `--verifier-id` is the id canonical files attestations under: the *authenticated
 * actor id* of the signing agent (`requestedBy.id`). It is not a free-form label —
 * an attestation signed by agent A and registered under agent B's id can never
 * verify, because canonical loads the key by the actor that sent the command.
 */

import { chmodSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { generateKeyPairSync } from "node:crypto";
import { join, resolve } from "node:path";

const USAGE = `verifier-register — register the ed25519 key a verifier attests with

  generate  --out-dir <dir> [--name <stem>]
  register  --org <uuid> --verifier-id <actor-id> --public-key <file> --human <user-uuid>
  revoke    --org <uuid> --verifier-id <actor-id> --human <user-uuid>
  list      --org <uuid>

Database commands read DATABASE_URL (or --database-url). The human id must be an
ACTIVE member of the organisation; without one the script refuses to write.
`;

const args = process.argv.slice(2);
const command = args[0];
const flag = (name) => {
  const index = args.indexOf(`--${name}`);
  return index === -1 ? undefined : args[index + 1];
};
const required = (name) => {
  const value = flag(name);
  if (value === undefined || value.trim() === "") {
    console.error(`missing --${name}\n\n${USAGE}`);
    process.exit(2);
  }
  return value.trim();
};

function generate() {
  const outDir = resolve(flag("out-dir") ?? ".");
  const stem = flag("name") ?? "verifier";
  mkdirSync(outDir, { recursive: true });

  const { publicKey, privateKey } = generateKeyPairSync("ed25519");
  const publicPem = publicKey.export({ type: "spki", format: "pem" }).toString();
  const privatePem = privateKey.export({ type: "pkcs8", format: "pem" }).toString();

  const privatePath = join(outDir, `${stem}.private.pem`);
  const publicPath = join(outDir, `${stem}.public.pem`);
  writeFileSync(privatePath, privatePem, { mode: 0o600 });
  writeFileSync(publicPath, publicPem, { mode: 0o644 });
  // The private key is the verifier's identity from here on: tighten and say so.
  chmodSync(privatePath, 0o600);

  console.log(`private key: ${privatePath}  (mode 600 — never commit, never send)`);
  console.log(`public key:  ${publicPath}`);
  console.log("\nregister it with:\n");
  console.log(
    `  pnpm --filter @genesis/database exec node scripts/register-verifier.mjs register \\\n` +
    `    --org <organisation-uuid> --verifier-id <signer-actor-uuid> --public-key ${publicPath} --human <user-uuid>\n`,
  );
  console.log("the verifier signs this exact string (see ATTESTATION_PAYLOAD_VERSION):\n");
  console.log("  v1|<organisationId>|<runId>|<workUnitId>|<artefactKind>|<contentHash>|<signedAt>\n");
  console.log("where signedAt is new Date(x).toISOString() — milliseconds and a trailing Z.\n");
  console.log(publicPem);
}

async function connect() {
  const connectionString = flag("database-url") ?? process.env.DATABASE_URL;
  if (!connectionString) {
    console.error("DATABASE_URL (or --database-url) is required for this command");
    process.exit(2);
  }
  // Imported lazily so `generate` works on a machine with no database package.
  const { Client } = await import("pg");
  const client = new Client({ connectionString });
  await client.connect();
  return client;
}

/** The gate: a named human, ACTIVE in this organisation. Nothing else will do. */
async function assertHumanMember(client, organisationId, userId) {
  const { rows } = await client.query(
    `select m.user_id, u.status as user_status
       from org.memberships m
       join identity.users u on u.id = m.user_id
      where m.organisation_id = $1 and m.user_id = $2 and m.status = 'ACTIVE'`,
    [organisationId, userId],
  );
  if (rows.length === 0) {
    throw new Error(`actor ${userId} is not an ACTIVE member of organisation ${organisationId}; verifier registration is human authority`);
  }
  if (rows[0].user_status !== "ACTIVE") {
    throw new Error(`user ${userId} is ${rows[0].user_status}; a disabled identity cannot admit a key to the trust root`);
  }
}

async function register() {
  const organisationId = required("org");
  const verifierId = required("verifier-id");
  const publicKeyPath = required("public-key");
  const human = required("human");
  const pem = readFileSync(resolve(publicKeyPath), "utf8").trim();
  if (!pem.startsWith("-----BEGIN PUBLIC KEY-----")) {
    throw new Error(`${publicKeyPath} is not a PEM public key (expected -----BEGIN PUBLIC KEY-----)`);
  }
  // Refuse anything that is not the algorithm the schema admits, before the
  // database says so less helpfully.
  const { createPublicKey } = await import("node:crypto");
  const key = createPublicKey(pem);
  if (key.asymmetricKeyType !== "ed25519") throw new Error(`key is ${key.asymmetricKeyType}; only ed25519 is admitted`);

  const client = await connect();
  try {
    await client.query("begin");
    await assertHumanMember(client, organisationId, human);
    const existing = await client.query(
      `select id, status from mycelium.verifier_keys where organisation_id = $1 and verifier_id = $2 and status = 'ACTIVE'`,
      [organisationId, verifierId],
    );
    if (existing.rowCount > 0) {
      throw new Error(`verifier ${verifierId} already has an ACTIVE key (${existing.rows[0].id}); revoke it before registering a replacement`);
    }
    const inserted = await client.query(
      `insert into mycelium.verifier_keys (organisation_id, verifier_id, public_key_pem, algorithm, status, registered_by_actor_type, registered_by_actor_id)
       values ($1, $2, $3, 'ed25519', 'ACTIVE', 'HUMAN', $4)
       returning id, created_at`,
      [organisationId, verifierId, pem, human],
    );
    await client.query("commit");
    console.log(`registered verifier ${verifierId} key ${inserted.rows[0].id} in ${organisationId}`);
    console.log(`registered by HUMAN ${human} at ${inserted.rows[0].created_at.toISOString()}`);
  } catch (error) {
    await client.query("rollback");
    throw error;
  } finally {
    await client.end();
  }
}

async function revoke() {
  const organisationId = required("org");
  const verifierId = required("verifier-id");
  const human = required("human");
  const client = await connect();
  try {
    await client.query("begin");
    await assertHumanMember(client, organisationId, human);
    const updated = await client.query(
      `update mycelium.verifier_keys
          set status = 'REVOKED', revoked_at = now()
        where organisation_id = $1 and verifier_id = $2 and status = 'ACTIVE'
        returning id, revoked_at`,
      [organisationId, verifierId],
    );
    if (updated.rowCount === 0) throw new Error(`verifier ${verifierId} has no ACTIVE key to revoke`);
    await client.query("commit");
    console.log(`revoked verifier ${verifierId} key ${updated.rows[0].id} at ${updated.rows[0].revoked_at.toISOString()}`);
    // Say the consequence out loud: history is untouched, new attestations stop.
    console.log("existing attestations remain readable; this verifier can no longer attest anything new");
  } catch (error) {
    await client.query("rollback");
    throw error;
  } finally {
    await client.end();
  }
}

async function list() {
  const organisationId = required("org");
  const client = await connect();
  try {
    const { rows } = await client.query(
      `select k.verifier_id, k.id, k.status, k.created_at, k.revoked_at, k.registered_by_actor_id,
              (select count(*) from mycelium.evidence_attestations a where a.verifier_key_id = k.id) as attestations
         from mycelium.verifier_keys k
        where k.organisation_id = $1
        order by k.verifier_id, k.created_at desc`,
      [organisationId],
    );
    if (rows.length === 0) {
      console.log(`no verifier keys registered in ${organisationId}`);
      return;
    }
    for (const row of rows) {
      console.log(
        `${row.verifier_id}  key=${row.id}  ${row.status}  attestations=${row.attestations}  ` +
        `registered_by=${row.registered_by_actor_id}  created=${row.created_at.toISOString()}` +
        (row.revoked_at ? `  revoked=${row.revoked_at.toISOString()}` : ""),
      );
    }
  } finally {
    await client.end();
  }
}

async function main() {
  switch (command) {
    case "generate": return generate();
    case "register": return register();
    case "revoke": return revoke();
    case "list": return list();
    default:
      console.error(USAGE);
      process.exit(command === undefined ? 0 : 2);
  }
}

main().catch((error) => {
  console.error(`refused: ${error.message}`);
  process.exit(1);
});
