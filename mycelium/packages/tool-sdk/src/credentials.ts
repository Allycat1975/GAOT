import type { CredentialResolver, ResolvedSecret } from "@genesis/domain";

/**
 * Credential boundary (Build Bible §53; SEC-001).
 *
 * Agents receive `connectionId` and `capabilityKey`. They never receive an
 * OAuth token, API key, refresh token, password or DSN. `CredentialResolver`
 * exists only inside trusted tool execution infrastructure, and the resolved
 * secret is handed to the provider adapter — never returned to the runtime.
 */

export class InMemoryCredentialResolver implements CredentialResolver {
  private readonly secrets = new Map<string, ResolvedSecret>();

  constructor(entries: Record<string, string> = {}) {
    for (const [connectionId, value] of Object.entries(entries)) {
      this.secrets.set(connectionId, { value });
    }
  }

  async getSecret(connectionId: string): Promise<ResolvedSecret> {
    const secret = this.secrets.get(connectionId);
    if (secret === undefined) {
      throw new Error(`No credential is configured for connection "${connectionId}".`);
    }
    return secret;
  }

  set(connectionId: string, value: string, expiresAt?: string): void {
    this.secrets.set(
      connectionId,
      expiresAt === undefined ? { value } : { value, expiresAt },
    );
  }
}

/**
 * Redacts secret material from any value before it can reach telemetry or an
 * agent context (Build Bible §86).
 */
export function redactSecret(value: string): string {
  if (value.length <= 4) return "***";
  return `***${value.slice(-4)}`;
}
