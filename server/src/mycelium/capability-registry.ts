import { eq } from "drizzle-orm";
import { myceliumCapabilityRegistryVersions, type Db } from "@paperclipai/db";

/**
 * GAOT's capability registry — the one place that declares whether a capability
 * may be observed.
 *
 * The skill's rule is blunt: **eligibility is the provider's declaration in the
 * single ACTIVE registry**. Not a manifest field, not a request-body flag, not
 * the newest row by `created_at`. So this module reads exactly one row with
 * `status = 'active'`:
 *
 *  - zero active rows  → `capability_registry_unavailable` (no fallback)
 *  - two active rows   → `capability_registry_ambiguous` (an ambiguous block is
 *    not a preference; the partial unique index makes this unreachable in a
 *    healthy database, and the check stays so a hand-edited database refuses
 *    instead of picking a winner)
 *
 * Retired/candidate rows are read for one reason only: to name *why* a
 * capability that used to be eligible is refused, instead of a silent 404 that
 * looks like a missing route.
 */
export interface CapabilityDeclaration {
  capability: string;
  capabilityClass?: string;
  supportedActions?: string[];
  requiresAuthority?: boolean;
  healthState?: string;
  /** The provider's own statement that this capability may be observed. */
  observationEligible: boolean;
}

export interface ActiveCapabilityRegistry {
  version: number;
  capabilities: ReadonlyArray<CapabilityDeclaration>;
}

export interface CapabilityRegistryRead {
  active: ActiveCapabilityRegistry | null;
  /** Declarations from non-active versions, used only to name a refusal. */
  inactive?: ReadonlyArray<CapabilityDeclaration & { status: string; version: number }>;
  /** `zero_active` | `multiple_active` — both are refusals, never fallbacks. */
  problem?: "zero_active" | "multiple_active";
}

export interface CapabilityRegistryPort {
  read(): Promise<CapabilityRegistryRead>;
}

export type ObservationEligibility =
  | { ok: true; capability: string; version: number }
  | { ok: false; code: string };

/**
 * Decide whether `capability` may be observed, refusing **by name**.
 *
 * The codes carry the capability so an operator (and GENIE) can read the real
 * cause rather than "404".
 */
export function observationEligibility(
  registry: CapabilityRegistryRead,
  capability: string,
): ObservationEligibility {
  if (!registry.active) {
    return {
      ok: false,
      code: registry.problem === "multiple_active"
        ? "capability_registry_ambiguous"
        : "capability_registry_unavailable",
    };
  }
  const declaration = registry.active.capabilities.find((item) => item.capability === capability);
  if (declaration) {
    if (declaration.observationEligible !== true) {
      return { ok: false, code: `observation_capability_not_eligible:${capability}` };
    }
    return { ok: true, capability, version: registry.active.version };
  }
  const retired = registry.inactive?.find((item) => item.capability === capability);
  if (retired) {
    // A retired or candidate version must never grant observation. Naming the
    // status is what stops this from looking like a missing endpoint.
    return { ok: false, code: `observation_capability_${retired.status}:${capability}` };
  }
  return { ok: false, code: `observation_capability_unregistered:${capability}` };
}

function parseDeclarations(value: unknown): CapabilityDeclaration[] {
  if (!Array.isArray(value)) return [];
  const declarations: CapabilityDeclaration[] = [];
  for (const entry of value) {
    if (typeof entry !== "object" || entry === null) continue;
    const record = entry as Record<string, unknown>;
    if (typeof record.capability !== "string" || !record.capability.trim()) continue;
    declarations.push({
      capability: record.capability,
      capabilityClass: typeof record.capabilityClass === "string" ? record.capabilityClass : undefined,
      supportedActions: Array.isArray(record.supportedActions)
        ? record.supportedActions.filter((action): action is string => typeof action === "string")
        : undefined,
      requiresAuthority: typeof record.requiresAuthority === "boolean" ? record.requiresAuthority : undefined,
      healthState: typeof record.healthState === "string" ? record.healthState : undefined,
      // Only a literal `true` grants eligibility; anything else (missing, false,
      // "yes") is a refusal.
      observationEligible: record.observationEligible === true,
    });
  }
  return declarations;
}

export function createCapabilityRegistry(db: Db): CapabilityRegistryPort {
  return {
    async read() {
      const rows = await db
        .select({
          version: myceliumCapabilityRegistryVersions.version,
          status: myceliumCapabilityRegistryVersions.status,
          capabilities: myceliumCapabilityRegistryVersions.capabilities,
        })
        .from(myceliumCapabilityRegistryVersions)
        .where(eq(myceliumCapabilityRegistryVersions.status, "active"));

      const others = await db
        .select({
          version: myceliumCapabilityRegistryVersions.version,
          status: myceliumCapabilityRegistryVersions.status,
          capabilities: myceliumCapabilityRegistryVersions.capabilities,
        })
        .from(myceliumCapabilityRegistryVersions);

      if (rows.length !== 1) {
        return {
          active: null,
          problem: rows.length === 0 ? "zero_active" : "multiple_active",
          inactive: others
            .filter((row) => row.status !== "active")
            .flatMap((row) => parseDeclarations(row.capabilities).map((item) => ({
              ...item,
              status: row.status,
              version: row.version,
            }))),
        };
      }

      const active = rows[0]!;
      return {
        active: { version: active.version, capabilities: parseDeclarations(active.capabilities) },
        inactive: others
          .filter((row) => row.status !== "active")
          .flatMap((row) => parseDeclarations(row.capabilities).map((item) => ({
            ...item,
            status: row.status,
            version: row.version,
          }))),
      };
    },
  };
}
