import type {
  Capability,
  CapabilityAdapter,
  CapabilityRegistry,
} from "@genesis/domain";

/**
 * Capability and adapter registries (Build Bible §24, §104).
 *
 * The capability registry holds metadata (including the risk class) that the
 * policy engine needs. The adapter registry holds the provider implementations
 * that the Tool Gateway invokes.
 */

export class InMemoryCapabilityRegistry implements CapabilityRegistry {
  private readonly capabilities = new Map<string, Capability>();

  constructor(capabilities: Capability[] = []) {
    for (const capability of capabilities) {
      this.capabilities.set(capability.key, capability);
    }
  }

  async get(capabilityKey: string): Promise<Capability | undefined> {
    return this.capabilities.get(capabilityKey);
  }

  async list(): Promise<Capability[]> {
    return [...this.capabilities.values()];
  }

  register(capability: Capability): void {
    this.capabilities.set(capability.key, capability);
  }
}

export class AdapterRegistry {
  private readonly adapters = new Map<string, CapabilityAdapter>();

  constructor(adapters: CapabilityAdapter[] = []) {
    for (const adapter of adapters) {
      this.adapters.set(adapter.capabilityKey, adapter);
    }
  }

  register(adapter: CapabilityAdapter): void {
    this.adapters.set(adapter.capabilityKey, adapter);
  }

  get(capabilityKey: string): CapabilityAdapter | undefined {
    return this.adapters.get(capabilityKey);
  }

  has(capabilityKey: string): boolean {
    return this.adapters.has(capabilityKey);
  }

  list(): CapabilityAdapter[] {
    return [...this.adapters.values()];
  }
}
