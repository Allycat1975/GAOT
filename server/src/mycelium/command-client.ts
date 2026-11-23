/**
 * Named, governed writes to the canonical Mycelium service.
 *
 * This module deliberately has no Express route and performs no local GAOT
 * projection write. A caller must supply an authenticated actor token and the
 * canonical service is the sole authority that may accept the command.
 *
 * Every method maps onto a route the canonical server actually implements
 * (`apps/mycelium-api/src/http.ts`). Routes live in one table so a caller
 * cannot invent a command, and every body carries `organisationId`, the field
 * name the canonical server validates; `companyId` is rejected with
 * 400 invalid_command_body.
 */
import { refuseConsoleAuthority } from "../console-authority-removed.js";
import { MyceliumApiError } from "./client.js";

const LOOPBACK_HOSTS = new Set(["127.0.0.1", "localhost", "::1"]);

/** Routes implemented by the canonical service today. */
export type MyceliumWriteRoute =
  | "intent"
  | "plan/confirm"
  | "work-unit/dispatch"
  | "critic/review"
  | "guardian/verdict"
  | "goal/create"
  | "goal/update"
  | "goal/achieve";

export interface CanonicalCommandReceipt {
  commandId: string;
  acceptedAt: string;
  canonicalVersion: number;
}

export interface CreateWorkUnitCommand {
  organisationId: string;
  title: string;
  description: string;
  outputContract?: unknown;
}

export interface ConfirmIntentCommand {
  organisationId: string;
  text: string;
  confirmedBy: string;
}

export interface ConfirmExecutionPlanCommand {
  organisationId: string;
  planId: string;
  confirmedBy: string;
}

export interface DispatchWorkUnitCommand {
  organisationId: string;
  workUnitId: string;
  workerId: string;
  requestedBy: string;
}

export interface SubmitCriticReviewCommand {
  organisationId: string;
  workUnitId: string;
  runId: string;
  criticWorkerId: string;
  outcome: "PASS" | "REVISE" | "ESCALATE";
  rationale: string;
}

export interface SubmitGuardianVerdictCommand {
  organisationId: string;
  workUnitId: string;
  runId?: string;
  outcome: "ACCEPT" | "REVISE" | "ESCALATE" | "REJECT";
  rationale: string;
  evidenceIds: string[];
}

export type GoalScope = "ORGANISATION" | "DEPARTMENT" | "PROJECT" | "TEAM";

export interface CreateGoalCommand {
  organisationId: string;
  title: string;
  description: string;
  scope: GoalScope;
  parentGoalId?: string;
  projectId?: string;
  successMeasures?: string[];
  targetAt?: string;
}

export interface UpdateGoalCommand extends Partial<Omit<CreateGoalCommand, "organisationId">> {
  organisationId: string;
  goalId: string;
  status?: "PLANNED" | "ACTIVE" | "FAILED" | "CANCELLED";
}

export interface AchieveGoalCommand {
  organisationId: string;
  goalId: string;
  rationale: string;
}

export interface HttpMyceliumCommandClientOptions {
  baseUrl: string;
  bearerToken: string;
  fetchImplementation?: typeof fetch;
}

/** A deliberately small interface: named commands only, never an HTTP proxy. */
export class HttpMyceliumCommandClient {
  private readonly baseUrl: URL;
  private readonly fetchImplementation: typeof fetch;

  public constructor(private readonly options: HttpMyceliumCommandClientOptions) {
    // A trailing slash keeps `new URL("v1/commands/…", base)` from discarding a
    // base path such as `https://host/api`.
    const normalised = options.baseUrl.endsWith("/") ? options.baseUrl : `${options.baseUrl}/`;
    this.baseUrl = new URL(normalised);
    const isLoopback = LOOPBACK_HOSTS.has(this.baseUrl.hostname);
    if (this.baseUrl.protocol !== "https:" && !isLoopback) {
      throw new Error("Mycelium command API must use HTTPS outside loopback.");
    }
    if (options.bearerToken.length < 32) {
      throw new Error("Mycelium API bearer token must be at least 32 characters.");
    }
    this.fetchImplementation = options.fetchImplementation ?? fetch;
  }

  public async createWorkUnit(command: CreateWorkUnitCommand, actorAccessToken: string): Promise<CanonicalCommandReceipt> {
    // PRD §7.1: "exported `createWorkUnit` / `dispatchWorkUnit` … route tests
    // are blind to exported functions". The console may not mint a WorkUnit.
    return refuseConsoleAuthority<CanonicalCommandReceipt>(
      "HttpMyceliumCommandClient.createWorkUnit",
      "9",
      "Only Mycelium mints work; the harness claims a confirmed WorkUnit.",
    );
  }

  public async confirmIntent(command: ConfirmIntentCommand, actorAccessToken: string): Promise<CanonicalCommandReceipt> {
    return refuseConsoleAuthority<CanonicalCommandReceipt>(
      "HttpMyceliumCommandClient.confirmIntent",
      "2",
      "Commands belong to the harness; the console may not confirm canonical intent.",
    );
  }

  public async confirmExecutionPlan(command: ConfirmExecutionPlanCommand, actorAccessToken: string): Promise<CanonicalCommandReceipt> {
    return refuseConsoleAuthority<CanonicalCommandReceipt>(
      "HttpMyceliumCommandClient.confirmExecutionPlan",
      "2",
      "Commands belong to the harness; the console may not confirm a canonical plan.",
    );
  }

  public async dispatchWorkUnit(command: DispatchWorkUnitCommand, actorAccessToken: string): Promise<CanonicalCommandReceipt> {
    // PRD §7.1: dispatch belongs to the harness, not the console (invariant 5).
    return refuseConsoleAuthority<CanonicalCommandReceipt>(
      "HttpMyceliumCommandClient.dispatchWorkUnit",
      "5",
      "Dispatch is the harness's claim; the console holds no dispatch authority.",
    );
  }

  public async submitCriticReview(command: SubmitCriticReviewCommand, actorAccessToken: string): Promise<CanonicalCommandReceipt> {
    return refuseConsoleAuthority<CanonicalCommandReceipt>(
      "HttpMyceliumCommandClient.submitCriticReview",
      "3",
      "A critic verdict over a run is canonical judgement; the console may not submit one.",
    );
  }

  public async submitGuardianReview(command: SubmitGuardianVerdictCommand, actorAccessToken: string): Promise<CanonicalCommandReceipt> {
    return refuseConsoleAuthority<CanonicalCommandReceipt>(
      "HttpMyceliumCommandClient.submitGuardianReview",
      "6",
      "Only a Guardian verdict accepts work; the console cannot mint one.",
    );
  }

  public async createGoal(command: CreateGoalCommand, actorAccessToken: string): Promise<CanonicalCommandReceipt> {
    return refuseConsoleAuthority<CanonicalCommandReceipt>(
      "HttpMyceliumCommandClient.createGoal",
      "2",
      "Goals are canonical; the console may not originate one.",
    );
  }

  public async updateGoal(command: UpdateGoalCommand, actorAccessToken: string): Promise<CanonicalCommandReceipt> {
    return refuseConsoleAuthority<CanonicalCommandReceipt>(
      "HttpMyceliumCommandClient.updateGoal",
      "2",
      "Goals are canonical; the console may not mutate one.",
    );
  }

  public async achieveGoal(command: AchieveGoalCommand, actorAccessToken: string): Promise<CanonicalCommandReceipt> {
    return refuseConsoleAuthority<CanonicalCommandReceipt>(
      "HttpMyceliumCommandClient.achieveGoal",
      "2",
      "Goals are canonical; the console may not mark one achieved.",
    );
  }

  private async postCommand(
    path: MyceliumWriteRoute | "work-unit/create",
    body: object,
    actorAccessToken: string,
  ): Promise<CanonicalCommandReceipt> {
    // Last line of defence. Every public method above refuses first; this stops
    // a future method from reaching the canonical service by falling through to
    // the single network call in this file.
    refuseConsoleAuthority<void>("HttpMyceliumCommandClient.postCommand", "2");
    if (!actorAccessToken.trim()) {
      throw new MyceliumApiError(401, "actor_unauthorized");
    }

    let response: Response;
    try {
      response = await this.fetchImplementation(new URL(`v1/commands/${path}`, this.baseUrl), {
        method: "POST",
        headers: {
          accept: "application/json",
          authorization: `Bearer ${this.options.bearerToken}`,
          "content-type": "application/json",
          "x-supabase-access-token": actorAccessToken,
        },
        body: JSON.stringify(body),
      });
    } catch {
      throw new MyceliumApiError(503, "canonical_command_unavailable");
    }
    const payload: unknown = await response.json().catch(() => ({}));
    if (!response.ok) {
      const code = isRecord(payload) && typeof payload.error === "string" ? payload.error : "canonical_command_rejected";
      throw new MyceliumApiError(response.status, code);
    }
    if (!isCommandReceipt(payload)) {
      throw new MyceliumApiError(502, "invalid_canonical_command_receipt");
    }
    return payload;
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isCommandReceipt(value: unknown): value is CanonicalCommandReceipt {
  return isRecord(value)
    && typeof value.commandId === "string" && value.commandId.length > 0
    && typeof value.acceptedAt === "string" && !Number.isNaN(Date.parse(value.acceptedAt))
    && typeof value.canonicalVersion === "number" && Number.isInteger(value.canonicalVersion) && value.canonicalVersion > 0;
}
