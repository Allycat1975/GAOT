import { describe, expect, it } from "vitest";
import {
  AGENT_ID,
  CAPABILITY_REGISTRY,
  ORG_ID,
  constitution,
  croRoleVersion,
  usd,
} from "@genesis/test-kit";
import type { CompileRoleInput } from "@genesis/domain";
import { DefaultRoleCompiler } from "./compiler.js";
import { canonicalJson, contentHash } from "./hash.js";

function compileInput(
  overrides: Partial<CompileRoleInput> = {},
): CompileRoleInput {
  return {
    organisationId: ORG_ID,
    agentId: AGENT_ID,
    roleVersion: croRoleVersion(),
    constitution: constitution(),
    autonomyLevel: "AUTONOMOUS",
    capabilityRegistry: CAPABILITY_REGISTRY,
    taskInstruction: "Assess licensing opportunities in the US market.",
    issuedAt: "2026-01-01T00:00:00.000Z",
    ttlSeconds: 3600,
    ...overrides,
  };
}

describe("canonical hashing", () => {
  it("is stable regardless of key order", () => {
    expect(canonicalJson({ b: 1, a: 2 })).toBe(canonicalJson({ a: 2, b: 1 }));
  });

  it("ignores undefined values", () => {
    expect(canonicalJson({ a: 1, b: undefined })).toBe(canonicalJson({ a: 1 }));
  });

  it("produces a stable content hash", () => {
    expect(contentHash({ a: 1, b: [2, 3] })).toBe(
      contentHash({ b: [2, 3], a: 1 }),
    );
  });
});

describe("role compiler (§42)", () => {
  const compiler = new DefaultRoleCompiler();

  it("compiles an instruction package and authority manifest", async () => {
    const compiled = await compiler.compile(compileInput());

    expect(compiled.instructionPackage.mission).toContain("revenue");
    expect(compiled.instructionPackage.taskInstruction).toContain("licensing");
    expect(compiled.authorityManifest.agentId).toBe(AGENT_ID);
    expect(compiled.authorityManifest.roleVersionId).toBe(croRoleVersion().id);
  });

  it("includes the capability risk class from the registry", async () => {
    const compiled = await compiler.compile(compileInput());
    const email = compiled.authorityManifest.allowedCapabilities.find(
      (c) => c.capabilityKey === "email.send",
    );
    expect(email?.riskClass).toBe("R2");
    expect(email?.executionMode).toBe("APPROVAL_REQUIRED");
  });

  it("lists denied capabilities separately", async () => {
    const compiled = await compiler.compile(compileInput());
    expect(compiled.authorityManifest.deniedCapabilities).toContain(
      "payment.initiate",
    );
    expect(
      compiled.authorityManifest.allowedCapabilities.map((c) => c.capabilityKey),
    ).not.toContain("payment.initiate");
  });

  it("denies a grant for a capability missing from the registry", async () => {
    const compiled = await compiler.compile(
      compileInput({
        roleVersion: croRoleVersion({
          capabilities: [
            {
              capabilityKey: "ghost.capability",
              effect: "ALLOW",
              executionMode: "AUTO",
            },
          ],
        }),
      }),
    );
    expect(compiled.authorityManifest.deniedCapabilities).toContain(
      "ghost.capability",
    );
  });

  it("applies project policy denials", async () => {
    const compiled = await compiler.compile(
      compileInput({
        projectPolicy: {
          projectId: "55555555-5555-5555-5555-555555555555" as never,
          deniedCapabilityKeys: ["web.search"],
        },
      }),
    );
    expect(compiled.authorityManifest.deniedCapabilities).toContain("web.search");
  });

  it("carries financial limits from the role budget", async () => {
    const compiled = await compiler.compile(
      compileInput({
        roleVersion: croRoleVersion({
          autonomousSpendLimit: usd(1000),
          taskSpendLimit: usd(5000),
        }),
      }),
    );
    expect(compiled.authorityManifest.financialLimits).toMatchObject({
      currency: "USD",
      maySpend: true,
      autonomousSpendLimitMinorUnits: 1000,
      taskSpendLimitMinorUnits: 5000,
    });
  });

  it("sets manifest expiry from the TTL", async () => {
    const compiled = await compiler.compile(compileInput({ ttlSeconds: 60 }));
    expect(compiled.authorityManifest.expiresAt).toBe(
      "2026-01-01T00:01:00.000Z",
    );
  });

  it("is deterministic: identical inputs produce identical hashes", async () => {
    const a = await compiler.compile(compileInput());
    const b = await compiler.compile(compileInput());
    expect(a.roleVersionHash).toBe(b.roleVersionHash);
    expect(a.authorityManifest.manifestHash).toBe(
      b.authorityManifest.manifestHash,
    );
  });

  it("changes the manifest hash when authority changes", async () => {
    const a = await compiler.compile(compileInput());
    const b = await compiler.compile(compileInput({ autonomyLevel: "GUIDED" }));
    expect(a.authorityManifest.manifestHash).not.toBe(
      b.authorityManifest.manifestHash,
    );
  });

  it("inherits Constitution principles into the instruction package", async () => {
    const compiled = await compiler.compile(compileInput());
    expect(compiled.instructionPackage.principles).toContain(
      "Prefer cooperation over unnecessary adversarial competition.",
    );
  });
});
