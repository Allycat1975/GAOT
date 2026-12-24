import { generateKeyPairSync, sign } from "node:crypto";
import { describe, expect, it, vi } from "vitest";
import { SupabaseActorAuthenticator } from "./supabase-auth.js";

type TestJwk = Record<string, unknown> & { kid: string };
function token(extraPayload: Record<string, unknown> = {}): { value: string; jwk: TestJwk } {
  const { privateKey, publicKey } = generateKeyPairSync("ec", { namedCurve: "prime256v1" });
  const jwk = { ...publicKey.export({ format: "jwk" }), kid: "test-key", alg: "ES256", use: "sig" } as TestJwk;
  const header = Buffer.from(JSON.stringify({ alg: "ES256", kid: jwk.kid, typ: "JWT" })).toString("base64url");
  const payload = Buffer.from(JSON.stringify({ sub: "auth-user", exp: Math.floor(Date.now() / 1000) + 600, ...extraPayload })).toString("base64url");
  const input = `${header}.${payload}`;
  const der = sign("sha256", Buffer.from(input), privateKey);
  const sequence = der.subarray(2);
  const read = (offset: number): Buffer => { const len = sequence[offset + 1]!; return sequence.subarray(offset + 2, offset + 2 + len); };
  const r = read(0); const sOffset = 2 + r.length; const s = read(sOffset);
  const raw = Buffer.concat([r.length === 32 ? r : r.subarray(1), s.length === 32 ? s : s.subarray(1)]);
  return { value: `${input}.${raw.toString("base64url")}`, jwk };
}

describe("SupabaseActorAuthenticator JWKS", () => {
  it("accepts a managed ES256 token and resolves the active human", async () => {
    const generated = token();
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ keys: [generated.jwk] }), { status: 200 })));
    const db = { selectFrom: () => ({ select: () => ({ where: () => ({ where: () => ({ executeTakeFirst: async () => ({ id: "actor-1" }) }) }) }) }) } as never;
    const actor = await new SupabaseActorAuthenticator(db, undefined, undefined, "https://example.test/jwks").authenticate(generated.value);
    expect(actor).toEqual({ type: "HUMAN", id: "actor-1" });
  });

  it("resolves an active organisation-scoped agent only from signed app metadata", async () => {
    const generated = token({ app_metadata: { mycelium_actor_type: "AGENT", mycelium_actor_id: "worker-1", mycelium_organisation_id: "org-1" } });
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ keys: [generated.jwk] }), { status: 200 })));
    const calls: unknown[] = [];
    const trx = { selectFrom: (table: string) => ({ select: () => ({ where: (...args1: unknown[]) => ({ where: (...args2: unknown[]) => ({ where: (...args3: unknown[]) => ({ executeTakeFirst: async () => { calls.push([table, args1, args2, args3]); return { id: "worker-1" }; } }) }) }) }) }) };
    const db = { transaction: () => ({ execute: async (work: (value: typeof trx) => Promise<unknown>) => work(trx) }) } as never;
    const actor = await new SupabaseActorAuthenticator(db, undefined, undefined, "https://example.test/jwks").authenticate(generated.value);
    expect(actor).toEqual({ type: "AGENT", id: "worker-1" });
    expect(calls[0]).toEqual(["agents.instances", ["id", "=", "worker-1"], ["organisation_id", "=", "org-1"], ["status", "!=", "RETIRED"]]);
  });
});
