export * from "./ports.js";
export * from "./errors.js";
export * from "./service.js";
export * from "./goals.js";
export * from "./postgres-store.js";
export * from "./policy-authorizer.js";
export * from "./harness-rules.js";
export * from "./postgres-authority-resolver.js";
export * from "./cost-ledger.js";

import type { Kysely } from "kysely";
import type { Database } from "@genesis/database";
import { GovernedMyceliumCommandService } from "./service.js";
import { PostgresMyceliumCommandStore } from "./postgres-store.js";
import { PolicyEngineCommandAuthorizer } from "./policy-authorizer.js";
import { PostgresMyceliumAuthorityResolver, PostgresMyceliumPolicyContextSource } from "./postgres-authority-resolver.js";

/**
 * Deployment composition root for canonical commands. The returned service
 * is the only write surface; callers receive no table repositories.
 */
export function createPostgresMyceliumCommandService(db: Kysely<Database>): GovernedMyceliumCommandService {
  const contextSource = new PostgresMyceliumPolicyContextSource(db);
  const resolver = new PostgresMyceliumAuthorityResolver(db, contextSource);
  const authorizer = new PolicyEngineCommandAuthorizer(resolver);
  return new GovernedMyceliumCommandService(authorizer, new PostgresMyceliumCommandStore(db));
}
