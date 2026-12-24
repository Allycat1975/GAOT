import { createHmac, createPublicKey, timingSafeEqual, verify as verifySignature, type KeyObject } from "node:crypto";
import { sql, type Kysely } from "kysely";
import type { Database } from "@genesis/database";
import type { CanonicalId, MyceliumActor } from "@genesis/mycelium-contracts";

/**
 * The actor a token proves, plus every tenant that token may act in.
 *
 * Read routes need the second half: their tenant must be the caller's own, so
 * a read is scoped by who asked rather than by the `:companyId` in the URL.
 */
export interface MyceliumActorScope {
  actor: MyceliumActor;
  /** Never empty for a valid token; an empty list authorises no tenant. */
  organisationIds: CanonicalId[];
}

export interface MyceliumActorAuthenticator {
  authenticate(accessToken: string | undefined): Promise<MyceliumActor | undefined>;
  /**
   * `authenticate` plus the tenants the token is bound to. Optional: an
   * authenticator that cannot answer makes tenant-scoped reads fail closed
   * (503), never answer them unscoped.
   */
  authenticateScoped?(accessToken: string | undefined): Promise<MyceliumActorScope | undefined>;
}

/** Verifies a Supabase access token and resolves its active canonical actor. */
export class SupabaseActorAuthenticator implements MyceliumActorAuthenticator {
  private readonly jwksUrl: string | undefined;
  private readonly jwksJson: string | undefined;
  private jwksCache: { expiresAt: number; keys: Map<string, KeyObject> } | undefined;

  constructor(
    private readonly db: Kysely<Database>,
    private readonly jwtSecret: string | undefined,
    private readonly now: () => number = () => Math.floor(Date.now() / 1000),
    jwksUrl?: string,
    jwksJson?: string,
  ) { this.jwksUrl = jwksUrl?.trim() || undefined; this.jwksJson = jwksJson?.trim() || undefined; }

  async authenticate(accessToken: string | undefined): Promise<MyceliumActor | undefined> {
    const payload = await this.verifiedPayload(accessToken);
    if (!payload) return undefined;
    const metadata = payload.app_metadata;
    if (isRecord(metadata) && metadata.mycelium_actor_type === "AGENT") {
      const actorId = metadata.mycelium_actor_id;
      const organisationId = metadata.mycelium_organisation_id;
      if (typeof actorId !== "string" || typeof organisationId !== "string") return undefined;
      const agent = await this.db.transaction().execute(async (trx) => {
        if (typeof (trx as unknown as { executeQuery?: unknown }).executeQuery === "function") {
          await sql`select set_organisation(${organisationId}::uuid)`.execute(trx);
        }
        return trx.selectFrom("agents.instances").select("id")
          .where("id", "=", actorId)
          .where("organisation_id", "=", organisationId)
          .where("status", "!=", "RETIRED")
          .executeTakeFirst();
      });
      return agent ? { type: "AGENT", id: agent.id as CanonicalId } : undefined;
    }
    const user = await this.db.selectFrom("identity.users").select("id").where("auth_subject", "=", payload.sub as string).where("status", "=", "ACTIVE").executeTakeFirst();
    return user ? { type: "HUMAN", id: user.id as CanonicalId } : undefined;
  }

  /**
   * The tenant-scoped twin of `authenticate`. An agent's token names its
   * tenant in `app_metadata`; a human's tenancy is its ACTIVE memberships, so a
   * human who belongs to two companies may read in both and neither token can
   * reach a company it holds no membership in.
   */
  async authenticateScoped(accessToken: string | undefined): Promise<MyceliumActorScope | undefined> {
    const payload = await this.verifiedPayload(accessToken);
    if (!payload) return undefined;
    const metadata = payload.app_metadata;
    if (isRecord(metadata) && metadata.mycelium_actor_type === "AGENT") {
      const actorId = metadata.mycelium_actor_id;
      const organisationId = metadata.mycelium_organisation_id;
      if (typeof actorId !== "string" || typeof organisationId !== "string") return undefined;
      const agent = await this.db.transaction().execute(async (trx) => {
        if (typeof (trx as unknown as { executeQuery?: unknown }).executeQuery === "function") {
          await sql`select set_organisation(${organisationId}::uuid)`.execute(trx);
        }
        return trx.selectFrom("agents.instances").select("id")
          .where("id", "=", actorId)
          .where("organisation_id", "=", organisationId)
          .where("status", "!=", "RETIRED")
          .executeTakeFirst();
      });
      return agent ? { actor: { type: "AGENT", id: agent.id as CanonicalId }, organisationIds: [organisationId as CanonicalId] } : undefined;
    }
    const memberships = await this.db.selectFrom("org.memberships as m")
      .innerJoin("identity.users as u", "u.id", "m.user_id")
      .select(["m.user_id", "m.organisation_id"])
      .where("u.auth_subject", "=", payload.sub as string)
      .where("u.status", "=", "ACTIVE")
      .where("m.status", "=", "ACTIVE")
      .execute();
    if (memberships.length === 0) return undefined;
    const organisationIds = [...new Set(memberships.map((row) => row.organisation_id as CanonicalId))];
    return { actor: { type: "HUMAN", id: memberships[0]!.user_id as CanonicalId }, organisationIds };
  }

  /**
   * Proof, and only proof: the signature, the expiry, and the base64 payload.
   * Both authenticators start here so a scoped read is verified exactly as
   * strictly as a command.
   */
  private async verifiedPayload(accessToken: string | undefined): Promise<Record<string, unknown> | undefined> {
    if (!accessToken || (!this.jwtSecret && !this.jwksUrl && !this.jwksJson)) return undefined;
    const parts = accessToken.split(".");
    if (parts.length !== 3) return undefined;
    const encodedHeader = parts[0];
    const encodedPayload = parts[1];
    const encodedSignature = parts[2];
    if (!encodedHeader || !encodedPayload || !encodedSignature) return undefined;
    const header = decodeJson(encodedHeader);
    const payload = decodeJson(encodedPayload);
    if (!isRecord(header) || !isRecord(payload)) return undefined;
    if (typeof payload.sub !== "string" || typeof payload.exp !== "number" || payload.exp <= this.now()) return undefined;
    const supplied = decodeBase64Url(encodedSignature);
    if (!supplied || !(await this.verify(header, `${encodedHeader}.${encodedPayload}`, supplied))) return undefined;
    return payload;
  }

  private async verify(header: Record<string, unknown>, signingInput: string, signature: Buffer): Promise<boolean> {
    if (header.alg === "HS256" && this.jwtSecret && this.jwtSecret.length >= 32) {
      const expected = createHmac("sha256", this.jwtSecret).update(signingInput).digest();
      return signature.length === expected.length && timingSafeEqual(signature, expected);
    }
    if (!(header.alg === "RS256" || header.alg === "ES256") || typeof header.kid !== "string" || (!this.jwksUrl && !this.jwksJson)) return false;
    try {
      const keys = await this.getJwks();
      const key = keys.get(header.kid);
      const encoded = header.alg === "ES256" ? joseSignatureToDer(signature) : signature;
      return Boolean(key && encoded && verifySignature(header.alg === "ES256" ? "SHA256" : "RSA-SHA256", Buffer.from(signingInput), key, encoded));
    } catch { return false; }
  }

  private async getJwks(): Promise<Map<string, KeyObject>> {
    const now = Date.now();
    if (this.jwksCache && this.jwksCache.expiresAt > now) return this.jwksCache.keys;
    const body = this.jwksJson
      ? JSON.parse(this.jwksJson) as { keys?: Array<Record<string, unknown>> }
      : await (async () => { const response = await fetch(this.jwksUrl!); if (!response.ok) throw new Error(`JWKS request failed: ${response.status}`); return await response.json() as { keys?: Array<Record<string, unknown>> }; })();
    const keys = new Map<string, KeyObject>();
    for (const jwk of body.keys ?? []) {
      if (typeof jwk.kid !== "string" || (jwk.kty !== "RSA" && jwk.kty !== "EC")) continue;
      if (jwk.kty === "RSA" && (typeof jwk.n !== "string" || typeof jwk.e !== "string")) continue;
      if (jwk.kty === "EC" && (typeof jwk.crv !== "string" || typeof jwk.x !== "string" || typeof jwk.y !== "string")) continue;
      keys.set(jwk.kid, createPublicKey({ key: jwk, format: "jwk" }));
    }
    this.jwksCache = { expiresAt: now + 300_000, keys };
    return keys;
  }
}

function decodeBase64Url(value: string): Buffer | undefined {
  try {
    const decoded = Buffer.from(value, "base64url");
    return decoded.length > 0 ? decoded : undefined;
  } catch {
    return undefined;
  }
}

function joseSignatureToDer(signature: Buffer): Buffer | undefined {
  if (signature.length !== 64) return undefined;
  const integer = (part: Buffer): Buffer => {
    const trimmed = (part[0] ?? 0) & 0x80 ? Buffer.concat([Buffer.from([0]), part]) : part;
    let start = 0;
    while (start < trimmed.length - 1 && trimmed[start] === 0 && !(trimmed[start + 1]! & 0x80)) start += 1;
    return trimmed.subarray(start);
  };
  const r = integer(signature.subarray(0, 32));
  const s = integer(signature.subarray(32));
  const body = Buffer.concat([Buffer.from([0x02, r.length]), r, Buffer.from([0x02, s.length]), s]);
  return Buffer.concat([Buffer.from([0x30, body.length]), body]);
}

function decodeJson(value: string): unknown {
  const bytes = decodeBase64Url(value);
  if (!bytes) return undefined;
  try { return JSON.parse(bytes.toString("utf8")) as unknown; } catch { return undefined; }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}
