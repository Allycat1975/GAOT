import type {
  CredentialResolver,
  OrganisationId,
  ToolActionId,
  ToolExecutionContext,
} from "@genesis/domain";

/**
 * Tool execution context (Build Bible §50; Foundation Spec 03 §19).
 *
 * The context is constructed by the Tool Gateway, never by the agent runtime.
 */
export interface BuildToolExecutionContextInput {
  organisationId: OrganisationId;
  actionId: ToolActionId;
  connectionId: string;
  correlationId: string;
  credentials: CredentialResolver;
  timeoutMs: number;
}

export function buildToolExecutionContext(
  input: BuildToolExecutionContextInput,
): ToolExecutionContext {
  return {
    organisationId: input.organisationId,
    actionId: input.actionId,
    connectionId: input.connectionId,
    correlationId: input.correlationId,
    credentials: input.credentials,
    abortSignal: AbortSignal.timeout(input.timeoutMs),
  };
}
