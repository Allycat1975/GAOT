import type { CapabilityAdapter } from "@genesis/domain";
import type { ZodType } from "zod";

/**
 * Capability adapter helper (Build Bible §50; Foundation Spec 03 §18).
 *
 * Provider integrations implement `CapabilityAdapter`. `defineCapability`
 * binds a Zod input schema to an adapter so that `validateInput` is always
 * schema-driven and never hand-written per provider.
 */

export interface DefineCapabilityOptions<TInput, TOutput> {
  capabilityKey: string;
  inputSchema: ZodType<TInput>;
  execute: (
    context: Parameters<CapabilityAdapter<TInput, TOutput>["execute"]>[0],
    input: TInput,
  ) => Promise<TOutput>;
  reconcile?: CapabilityAdapter<TInput, TOutput>["reconcile"];
}

export function defineCapability<TInput, TOutput>(
  options: DefineCapabilityOptions<TInput, TOutput>,
): CapabilityAdapter<TInput, TOutput> {
  const adapter: CapabilityAdapter<TInput, TOutput> = {
    capabilityKey: options.capabilityKey,
    validateInput(input: unknown): TInput {
      return options.inputSchema.parse(input);
    },
    execute: options.execute,
  };

  if (options.reconcile !== undefined) {
    adapter.reconcile = options.reconcile;
  }

  return adapter;
}
