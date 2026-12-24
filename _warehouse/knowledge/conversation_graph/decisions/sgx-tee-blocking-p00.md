---
name: sgx-tee-blocking-p00
type: decision
tags: [sgx, tee, amd-sev-snp, nitro-enclaves, p00, arxiv, f8-zk-infeasible, blocking]
relevance: [ceo_genesis_holdings, board_ip_specialist, board_cto_platform]
strength: 10
date: 2026-06-09
source-session: genesis_holdings-prb-round2
workspace: genesis_holdings
status: resolved
resolved: 2026-06-16
related: [[arxiv-publication-sequence]], [[prb-round1-critical-fixes]]
---

# SGX/TEE Decision — RESOLVED 2026-06-16 — Dual TEE Abstract Model

## Decision Required
F8-ZK-INFEASIBLE flag on P00 (the arXiv preprint). Two options:

**Option A:** Switch attestation oracle to AMD SEV-SNP or AWS Nitro Enclaves.
- Pros: Avoids known SGX vulnerabilities (Spectre/LVI/ÆPIC). Cleaner academic claim.
- Cons: Requires rewriting the attestation oracle implementation sections in P00.

**Option B:** Keep SGX but add explicit security parameter acknowledging residual risk.
- Pros: Less rewriting. SGX widely deployed and understood.
- Cons: Reviewers may flag the residual Spectre/LVI vulnerabilities.

## Resolution (approved 2026-06-16)

**Option C — Dual TEE Compliance (Abstract TEE Model).** Guardian approved: "Write the formal proofs against the abstract TEE model, add a short 'Implementation' appendix noting SGX and AMD SEV-SNP as both conforming realizations."

TEE Abstract Model requirements:
1. **Isolation** — hardware-enforced enclave; host OS cannot read enclave memory
2. **Hardware key generation** — keys generated inside enclave, not exportable
3. **Remote attestation** — verifiable cryptographic proof of which code runs where

Both Intel SGX and AMD SEV-SNP satisfy the model. Both listed as valid realizations in an "Implementation Notes" appendix. ~1-2 additional paper pages. Formal proofs unchanged. Standard academic approach — proves protocol properties, not chip properties.

**P00 arXiv submission is now UNBLOCKED.**

## Original Context
F8-ZK-INFEASIBLE flag raised by PRB Round 2. SGX has documented vulnerabilities (Spectre/LVI/ÆPIC). AMD SEV-SNP is newer, VM-level isolation, broader cloud adoption. Abstract model covers both without choosing.
