---
name: root-of-trust-chain-plus-provider-2026-10-27
type: decision
tags: [gaot, evidence, root-of-trust, icp, internet-computer, ledger, provider-receipt, non-repudiation, guardian-ruling]
relevance: [ceo_genesis_holdings, senior_developer, board_cto_platform, security_auditor]
strength: 10
date: 2026-10-27
source-session: guardian-session
workspace: genesis_holdings
status: resolved
related: [[graph-is-advisory-code-is-record-2026-10-27]], [[rulings-must-be-findable-in-code-2026-10-27]], [[rollback-capture-always-restore-manually-2026-08-18]]
binds:
  - _warehouse/tools/gaot1_durability/anchor.py::CanisterAnchor
  - factory/oracle/authenticity.py::_seal
---

# Root of trust: on-chain anchor plus provider receipt — two independent parties

## Ruling

Guardian, 2026-10-27, following the adversarial review that proved GAOT's evidence chain is self-consistent but forgeable:

> "Chain + provider = two independent parties — approved"

GAOT's evidence gains **two external witnesses**, replacing the proposed local HMAC key as the load-bearing mechanism:

1. **Chain anchor (ICP).** The run's head hash is committed to an Internet Computer canister. The verifier reads it as a *certified response* and validates the certificate against the IC root key, which is public and held by the NNS. Client verification therefore does not require trusting the node it queried, this machine, or GAOT.
2. **Provider receipt.** At least one provider-side record corroborates that the model was actually called.

Neither is sufficient alone. The chain proves a record existed and is unaltered; the provider proves an event occurred. Two parties that do not coordinate.

## Why the local HMAC was rejected

An HMAC is a keyed hash: `entry_hash = hmac_sha256(KEY, prev_hash + body)`. It defeats the demonstrated forgery — an attacker can recompute a plain sha256 because both inputs are in the file they are editing, but cannot compute the tag without the key.

**But a key on this machine is not a seal.** GAOT runs as the same user that would hold the key; it can read it. On a single Windows host there is no trust boundary, so an HMAC there is a speed bump that produces a false sense of assurance. It needs a different trust domain, which is exactly what a canister provides.

HMAC is therefore **demoted, not deleted**: still the right tool for the hop between the worker and the anchor, so a local record cannot be swapped before it is anchored. It is no longer load-bearing.

## What each witness proves, and what neither proves

| Witness | Proves | Does not prove |
|---|---|---|
| Chain anchor | this record existed, unaltered, at this point in the chain; no backdating, no replay, no silent truncation | that the work was good, complete, or that a model was called |
| Provider receipt | the model was actually invoked, with these tokens, at this time | that the work was any good, or that the record is unaltered |

**Completeness is still the contract's job.** An agent can anchor a *partial* record and the chain will faithfully preserve the incompleteness. The 13 checks remain; the chain makes their verdict non-repudiable, it does not make them sufficient.

**Provenance, not truth.** This is the sentence that must survive into every document: a PASS means *the record is consistent and externally attested at that point*. It does not mean the work is correct.

## Design consequences

- **Anchor granularity:** one 32-byte head hash per run, or a Merkle root per batch of runs. Never content on-chain — hashes only, for cost and for disclosure.
- **Cost:** ICP update calls cost cycles and finalise in seconds. Per-run anchoring is affordable; per-tool-call is not, and should not be attempted.
- **What it fixes from the review:** the unkeyed-chain forgery, the truncation-to-resumable hole, the manifest-swap hole, and replay-by-duplicating-the-run-directory. All four become visible to a third party who never touches this machine.
- **Verifier path changes:** certification check against the root key, then hash the local bundle, then compare against the anchor. Recomputation alone is no longer sufficient.
- **Caveat, recorded honestly:** the exact `ic-certification` / HTTP certification interface must be checked against current ICP documentation before the design is committed to it. The shape — canister-held state, certified responses, subnet threshold signatures, public root key — is settled; the API surface is not.

## Approved 2026-10-27 — the oracle panel

> "and build the oracle - more is better here"

The reviewer/oracle agent is **approved**, as a **panel** rather than a single gate. Spec: `wayfinder/genesis-factory/specs/ORACLE_SPEC.md`. Build target: `genesis_holdings/factory/oracle/`.

Five mandates (authenticity, completeness, correctness, containment, adversarial) plus a second model family repeating one judgement mandate, because heterogeneity is what makes the panel independent rather than a chorus.

**Independence restated 2026-10-27:**

> "they can have different models - so astra 6 can be the reviewer/oracle and deepseek the worker"

The load-bearing rule is **judge ≠ producer** — enforced as a hard block, not a preference. A run produced by DeepSeek may not be judged by DeepSeek; the oracle runs on a different family (Astra 6 in this configuration). Oracle diversity across one judge family is a warning, not a block: different mandates give different views, and one judge family is not a chorus provided it is not the producer. Deterministic oracles have no model and are exempt from the count.

Two rules bind it:

1. **Review before anchor.** Anchoring first writes the producer's claims immutably and *then* reviews them — a lie made permanent and timestamped. The anchor must carry the reviewed bundle, every verdict, and every oracle identity.
2. **The verdict must carry an unspoofable identity.** The review found `produced_by` in the attestation is unvalidated free text. A canister-held signing key makes the oracle's testimony attributable — the one thing the existing attestation fails at.

Any oracle returning `fail` or `unsupported` blocks; disagreement between oracles escalates to the Guardian and is never averaged.

## Evidence

`_warehouse/.../wayfinder/genesis-factory/evidence/ADVERSARIAL_REVIEW_2026-10-27.md` §0, §1, §2, §11 — the forgery (ledger rewritten from `provider_failure` to `completed_unaided`, all hashes recomputed, `verify_chain()` True), the truncation (delete `run/end`, finished run accepts `--resume`), and the fabrication path (six files, zero provider calls, exit 0, "COMPLETENESS: PASS").
