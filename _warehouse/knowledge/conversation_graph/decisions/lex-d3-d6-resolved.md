---
name: lex-d3-d6-resolved
type: decision
tags: [lex, vault, cp-abe, zk-proof, audit-chain, security, phase-4, phase-5]
relevance: [lex_board_counsel, legal_counsel, ceo_genesis_holdings, board_ip_specialist]
strength: 8
date: 2026-06-04
source-session: 04f025ce-eec7-4981-9da0-f7e9e520b110
workspace: genesis_holdings
status: resolved
related: [[genesis-system-phase-state]]
---

# LEX D.3–D.6 Architecture Decisions — All Resolved

Resolved in the 2026-06-04 Board Session 001.

## D.3 — Vault Hosting
**Decision: HashiCorp Vault, self-hosted.**

## D.4 — ABE Layer
**Decision: CP-ABE (Ciphertext-Policy Attribute-Based Encryption) on ALL privileged documents.**
**Gate: Phase 4 mandatory completion — this cannot be deferred past Phase 4. Hard gate.**
Reason: Legal document access control is the core security guarantee of LEX. Deferring past Phase 4 creates material legal risk.

## D.5 — ZK Wall Proof Timing
**Decision: Phase 5, built alongside TRUSTI.**
Rationale: ZK Wall Proof requires gnark circuits + TRUSTI's proof infrastructure. Building it in Phase 4 means constructing complex ZK circuits before that infrastructure exists — requires a rebuild. Phase 5 with TRUSTI = one clean build.
**Gate: Phase 5 cannot close without ZK Wall Proof delivered.**
Security note: Phase 4 wall is fully secure via KMS + CP-ABE + Merkle audit chain without the ZK proof.

## D.6 — Audit Chain
**Decision: IP ACCESS on-chain audit chain.**

## Impact
LEX is fully unblocked as of 2026-06-04. LEX-1 (PostgreSQL + Apache AGE setup) can start in the next LEX session.
