import type {
  ActionPolicyRequest,
  AuthorityDecision,
  DelegationPolicyRequest,
  DomainCommandPolicyRequest,
  PolicyEngine,
} from "@genesis/domain";
import { resolveAuthority } from "./authority.js";
import { evaluateDelegation } from "./delegation.js";
import { evaluateDomainCommand } from "./domain-command.js";

/**
 * The authority decision point (Build Bible §47).
 *
 * Every evaluation is auditable: each decision carries the policyRefs that
 * produced it.
 */
export class DefaultPolicyEngine implements PolicyEngine {
  async evaluateAction(
    request: ActionPolicyRequest,
  ): Promise<AuthorityDecision> {
    return resolveAuthority(request);
  }

  async evaluateDelegation(
    request: DelegationPolicyRequest,
  ): Promise<AuthorityDecision> {
    return evaluateDelegation(request);
  }

  async evaluateDomainCommand(
    request: DomainCommandPolicyRequest,
  ): Promise<AuthorityDecision> {
    return evaluateDomainCommand(request);
  }
}
