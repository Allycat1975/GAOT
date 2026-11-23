/**
 * The one governed canonical write GENIE's B5 handoff needs.
 *
 * `HttpMyceliumCommandClient` stays refused (PRD §7.1, invariant 2: the console
 * originates no command). This module is a different thing: a *named* surface
 * with exactly one method, reachable only from
 * `routes/mycelium-work-unit-handoff.ts`, which validates the immutable packet
 * before it is sent and refuses anything the canonical policy engine would have
 * to interpret.
 *
 * Nothing here decides whether the work is authorised — the canonical service
 * is the only authority that may accept the command. GAOT records the
 * acknowledgement it received and never invents one.
 */
import { MyceliumApiError } from "./client.js";

/** The capability key GENIE's packet dispatches, and the receipt's `route`. */
export const HANDOFF_CAPABILITY = "gaot-work-unit-dispatch";

/** Actions this route may dispatch. A packet naming another one is refused. */
export const HANDOFF_SUPPORTED_ACTIONS: readonly string[] = ["publish", "create_work_unit"];

export interface GovernedWorkUnitActor {
  type: "HUMAN" | "AGENT" | "SYSTEM";
  id: string;
}

export interface GovernedWorkUnitCommand {
  organisationId: string;
  requestedBy: GovernedWorkUnitActor;
  title: string;
  description: string;
  /** The immutable packet, forwarded whole so the canonical engine sees it. */
  outputContract: Record<string, unknown>;
}

export interface GovernedWorkUnitReceipt {
  commandId: string;
  acceptedAt: string;
  canonicalVersion: number;
  /** Present only when the canonical service echoes the correlation it accepted. */
  correlationId?: string;
}

export interface GovernedWorkUnitCommandPort {
  createWorkUnit(command: GovernedWorkUnitCommand, actorAccessToken: string): Promise<GovernedWorkUnitReceipt>;
}

export interface HttpGovernedWorkUnitClientOptions {
  baseUrl: string;
  bearerToken: string;
  fetchImplementation?: typeof fetch;
}

const LOOPBACK_HOSTS = new Set(["127.0.0.1", "localhost", "::1"]);

export class HttpGovernedWorkUnitClient implements GovernedWorkUnitCommandPort {
  private readonly baseUrl: URL;
  private readonly fetchImplementation: typeof fetch;

  public constructor(private readonly options: HttpGovernedWorkUnitClientOptions) {
    const normalised = options.baseUrl.endsWith("/") ? options.baseUrl : `${options.baseUrl}/`;
    this.baseUrl = new URL(normalised);
    if (this.baseUrl.protocol !== "https:" && !LOOPBACK_HOSTS.has(this.baseUrl.hostname)) {
      throw new Error("Mycelium command API must use HTTPS outside loopback.");
    }
    if (options.bearerToken.length < 32) {
      throw new Error("Mycelium API bearer token must be at least 32 characters.");
    }
    this.fetchImplementation = options.fetchImplementation ?? fetch;
  }

  public async createWorkUnit(
    command: GovernedWorkUnitCommand,
    actorAccessToken: string,
  ): Promise<GovernedWorkUnitReceipt> {
    if (!actorAccessToken.trim()) throw new MyceliumApiError(401, "actor_unauthorized");

    let response: Response;
    try {
      response = await this.fetchImplementation(new URL("v1/commands/work-unit/create", this.baseUrl), {
        method: "POST",
        headers: {
          accept: "application/json",
          authorization: `Bearer ${this.options.bearerToken}`,
          "content-type": "application/json",
          "x-supabase-access-token": actorAccessToken,
        },
        body: JSON.stringify(command),
      });
    } catch {
      throw new MyceliumApiError(503, "canonical_command_unavailable");
    }

    const payload: unknown = await response.json().catch(() => ({}));
    if (!response.ok) {
      // 404 is named separately: a canonical deployment that does not implement
      // the create route must not be reported as an authorisation refusal.
      if (response.status === 404) throw new MyceliumApiError(502, "canonical_command_route_missing");
      const code = isRecord(payload) && typeof payload.error === "string"
        ? payload.error
        : "canonical_command_rejected";
      throw new MyceliumApiError(response.status, code);
    }
    if (!isRecord(payload)
      || typeof payload.commandId !== "string" || payload.commandId.trim().length === 0
      || typeof payload.acceptedAt !== "string" || Number.isNaN(Date.parse(payload.acceptedAt))
      || typeof payload.canonicalVersion !== "number"
      || !Number.isInteger(payload.canonicalVersion) || payload.canonicalVersion < 1
      || (payload.correlationId !== undefined && typeof payload.correlationId !== "string")) {
      // A 2xx without a canonical acknowledgement is not execution evidence.
      throw new MyceliumApiError(502, "invalid_canonical_command_receipt");
    }
    return payload as unknown as GovernedWorkUnitReceipt;
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}
