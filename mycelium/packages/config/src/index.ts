import { z } from "zod";

/**
 * Runtime environment configuration (Build Bible §107).
 *
 * Runtime config SHALL validate on startup. Missing critical configuration
 * aborts startup.
 */
export const EnvironmentSchema = z.object({
  NODE_ENV: z.enum(["development", "test", "staging", "production"]),
  DATABASE_URL: z.string().url(),
  TEMPORAL_ADDRESS: z.string().min(1),
  REDIS_URL: z.string().url(),
  AUTH0_ISSUER: z.string().url(),
});

export type Environment = z.infer<typeof EnvironmentSchema>;

/**
 * Parse and validate the process environment. Throws a descriptive error
 * (aborting startup) when critical configuration is missing or invalid.
 */
export function loadEnvironment(
  source: NodeJS.ProcessEnv = process.env,
): Environment {
  const result = EnvironmentSchema.safeParse(source);
  if (!result.success) {
    const issues = result.error.issues
      .map((issue) => `  - ${issue.path.join(".")}: ${issue.message}`)
      .join("\n");
    throw new Error(
      `Invalid environment configuration. Aborting startup.\n${issues}`,
    );
  }
  return result.data;
}
