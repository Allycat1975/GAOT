# SKILL: security-and-hardening
## Security is not a phase. It is a lens applied at every phase.
### Version: 1.0 | Date: 2026-06-14
### Warehouse: genesis_holdings/_warehouse/skills/security-and-hardening/
### Source: addyosmani/agent-skills (MIT)
### Status: ACTIVE — Tier 1, available to all avatars with technical or data-handling functions

---

## WHAT THIS SKILL DOES

Applies security thinking at every stage of work. Identifies attack surfaces, validates trust boundaries, enforces least-privilege, and ensures that sensitive data (IP, legal documents, API keys, ZK proofs, trading algorithms) is protected at rest, in transit, and in use.

**Genesis is a high-security environment.** TRUSTI handles legal attestation. IP ACCESS handles financial transactions and IP records. Prometheus handles live trading. LEX handles privileged legal intelligence. Security failures in any of these are existential, not inconvenient.

---

## SECURITY DOMAINS BY NODE

| Node | Primary security concerns |
|---|---|
| IP ACCESS platform | Smart contract exploits (reentrancy, access control, integer overflow), $SAP token manipulation, IPFS/Arweave integrity, wallet signature validation |
| TRUSTI | ZK proof soundness and completeness, attestation validity, oracle manipulation, legal record tampering |
| Prometheus / Temenos | Algorithm leakage, trading signal manipulation, API key exposure, latency-sensitive attack surfaces |
| LEX | Privileged legal intelligence exposure, data residency, AI output liability, corpus access control |
| All nodes | Secret management, API key rotation, dependency vulnerabilities, MCP server trust, prompt injection |

---

## SECURITY CHECKLIST (run at Stage 04 Review for any technical task)

### Input Validation
- [ ] All external inputs (API, user, webhook, MCP result) are validated before use
- [ ] SQL/command injection surfaces identified and parameterised
- [ ] File path inputs sanitised against directory traversal
- [ ] JSON/data deserialization does not execute untrusted code

### Authentication & Authorisation
- [ ] Every endpoint/function has an explicit authorisation check — not implicit
- [ ] Least privilege: agents/services have only the permissions they need
- [ ] API keys and secrets stored in Paperclip Secrets, not in code or CONTEXT.md files
- [ ] No hardcoded credentials anywhere in the codebase

### Smart Contract Specifics (IP ACCESS / TRUSTI)
- [ ] Reentrancy: state updated before external calls (checks-effects-interactions)
- [ ] Access control: all privileged functions have `onlyOwner` or equivalent
- [ ] Integer overflow/underflow: using SafeMath or Solidity 0.8+ native overflow protection
- [ ] Oracle manipulation: price feeds from multiple sources or time-weighted averages
- [ ] Flash loan attacks: state changes that depend on balances validated correctly

### Data Protection
- [ ] PII and sensitive data minimised — do not store what is not needed
- [ ] Encryption at rest for sensitive data (legal records, ZK proofs, trade algorithms)
- [ ] TLS/HTTPS for all external communication
- [ ] Logs do not contain secrets, API keys, or sensitive user data

### Dependency & Supply Chain
- [ ] Dependencies pinned to specific versions, not floating ranges
- [ ] Known vulnerabilities checked (`npm audit`, `pip audit`) before deployment
- [ ] New MCP server sources vetted before adding to Warehouse configuration
- [ ] Third-party API integrations reviewed for data sharing implications

### Prompt Injection (AI-specific)
- [ ] Untrusted content (user input, web scrape results, MCP returns) not directly concatenated into prompts
- [ ] Agent outputs that include untrusted content are sanitised before being logged as Beads
- [ ] MCP tool descriptions verified to be from trusted sources

---

## CRITICAL FINDINGS PROTOCOL

If a critical or high security finding is discovered:
1. **Stop current work** — do not continue implementation over an open critical finding
2. **Document the finding** immediately: what it is, where it is, what the exploit path is, what the impact is
3. **Escalate to board_cto_platform (CTO)** immediately — do not patch quietly
4. **Log a priority:critical Bead** tagged `security:critical`
5. Wait for CTO direction before remediation — the fix must be reviewed, not just applied

---

## ANTI-RATIONALISATIONS

| Excuse | Response |
|---|---|
| "We'll add security later." | There is no later. Security retrofitted is security theater. |
| "It's an internal tool." | Internal tools are the pivot point for lateral movement in breaches. |
| "Nobody knows about this endpoint." | Security through obscurity is not security. |
| "The audit will catch it." | Audits catch known patterns. Security discipline catches unknown ones. |

---

*security-and-hardening | v1.0 | Warehouse Tier 1 | 2026-06-14*
*Source: addyosmani/agent-skills (MIT). Available to all avatars with technical or data-handling functions.*
