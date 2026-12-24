# GENESIS SECURITY — AUDIT METHODOLOGY LIBRARY
## Companion to the `security_auditor` avatar (v2.0) | Created 2026-08-09
## Synthesised from: awesome-audits-checklists · Awesome-Security-Repos · SentinelOne audit-tools · CodeSentinel

> This is the working checklist + tool library the auditor runs against a target. It is a living
> document — extend it as new classes are found (the IP ACCESS pilot already contributed the
> "governance without vote-snapshot" and "uncapped fractional mint" patterns below).

---

## 1. SMART-CONTRACT CHECKLIST LIBRARY (run the relevant sections exhaustively)

**1.1 General SC** — reentrancy (checks-effects-interactions), access control / privilege (owner/roles,
who can call each mutating fn), arithmetic (over/underflow, precision/rounding, unchecked blocks),
external-call safety (return-value checks, gas, untrusted callees), DoS (unbounded loops, gas griefing),
event-log integrity, tx-ordering/front-running/MEV, timestamp/block dependence.

**1.2 ERC standards & edge cases** — ERC20 non-standard behaviours (fee-on-transfer, rebasing, missing
return), ERC721 safe-transfer/reentrancy, **ERC4626 vault rounding & inflation attack**, ERC4337
account-abstraction validation.

**1.3 Proxy / upgrade** — UUPS/Transparent proxy admin, **initializer disabled on implementation**,
`initialize()` re-call protection, storage-layout compatibility across upgrades, `delegatecall` safety.

**1.4 Governance** — **vote-weight source (snapshot vs live balanceOf — LIVE balanceOf is exploitable:
transfer + re-vote to manufacture weight → IP ACCESS F1)**, token lock/checkpoint (ERC20Votes),
proposal execution scope (arbitrary-call proposals rewriting quorum/threshold or draining treasury),
timelock on execution, flash-loan governance attacks, quorum/threshold math.

**1.5 Tokens & supply** — **mint controls & caps (uncapped, caller-chosen mint → IP ACCESS F2)**, burn,
per-asset vs shared-token accounting for fractionalisation, revenue-distribution rounding/dust-drain,
pull-over-push payout.

**1.6 Oracles & pricing** — price-feed manipulation, single-source oracle, staleness checks, Schelling/
consensus-oracle bounds (MAD/outlier), **unpriced-asset handling (never coerce "no price" to 0)**.

**1.7 Integration / cross-chain** — bridge trust assumptions (LayerZero/CCIP/Wormhole), external-protocol
dependency risk, AMM/CDP/LSD/liquidation mechanics, slippage/precision loss.

**1.8 Signatures & crypto** — replay protection (nonce/domain/chainId), signature malleability, ecrecover
zero-address, EIP-712 domain separation.

**1.9 Gas-sponsorship / paymaster** — abuse of sponsored gas (GasFeeSupplyDAO-class): rate limits,
eligibility gating, drain resistance.

---

## 2. WEB / API CHECKLIST (OWASP Top 10 + ASVS)

A01 broken access control (IDOR, function-level authz) · A02 crypto failures (at-rest/in-transit,
weak algos) · A03 injection (SQL/command/**prompt**) · A04 insecure design · A05 misconfiguration ·
A06 vulnerable/outdated components (→ §4) · A07 authn/session failures · A08 integrity failures
(deserialisation, unsigned updates) · A09 logging/monitoring gaps · A10 SSRF. Use **OWASP ASVS** as the
verification standard; PayloadsAllTheThings for payload coverage.

## 3. CLOUD / INFRA CHECKLIST

CIS benchmarks (Prowler-class, 240+ controls: CIS/PCI-DSS/ISO27001/GDPR/HIPAA) · IAM privilege-escalation
paths (PurplePanda-class) · public storage exposure (S3Scanner-class) · container/image hygiene + base-image
CVEs · secrets in IaC/config · multi-cloud posture (ScoutSuite-class).

## 4. SUPPLY-CHAIN / DEPENDENCY PIPELINE (CodeSentinel)

Parse & dedupe manifests (package.json, requirements.txt, pom.xml, go.mod, Cargo.toml, Dockerfile) →
scan **NVD + OSV.dev + GitHub Advisory** within the audit window → flag vulnerable versions/known exploits
→ **OSINT sweep** (exploit/PoC/malware chatter) → pinned/upgrade recommendations (flag breaking changes) →
risk-score. Tooling: Dependency-Track, SecureCodeBox; retry-parse if dep count looks low.

## 5. SECRETS

TruffleHog-class credential discovery across history; Keyhacks-class leaked-key validation; ensure no keys
in code/config/CI logs; rotation on any exposure.

## 6. AI / AGENT

Prompt injection via untrusted content (MCP tool results, scraped/user data) · tool permission scope
(least privilege) · model-output sanitisation before log/display/execute · MCP server supply-chain trust ·
agent authority-envelope enforcement.

## 7. CRYPTO / ZK

ZK soundness/completeness/zero-knowledge · trusted-setup assumptions · hash collision resistance · key
mgmt/rotation · TLS config + cert pinning.

---

## 8. TOOL TAXONOMY (reference — from Awesome-Security-Repos + SentinelOne)

- **SAST:** Semgrep, Graudit, SonarQube; enterprise: Checkmarx, Veracode, Coverity, Fortify, HCL AppScan.
- **DAST/IAST:** (enterprise) AppScan, Contrast Security.
- **SCA / supply chain:** Dependency-Track, SecureCodeBox, GitLab Ultimate; feeds NVD/OSV/GitHub Advisory.
- **Secrets:** TruffleHog, Keyhacks.
- **Cloud:** Prowler, ScoutSuite, PurplePanda, S3Scanner.
- **Recon/OSINT:** reconFTW, reNgine, HakOriginFinder.
- **Vuln/exploit:** JWT Tool, log4j-scan, tplmap, byp4xx, Nemesis.
- **Payloads/wordlists:** PayloadsAllTheThings, OneListForAll.
- **Standards:** OWASP ASVS, OWASP Top 10, CWE, SWC Registry, awesome-audits-checklists (SC library).
- **XDR/EDR + compliance (enterprise runtime):** SentinelOne Singularity, WhiteHat/NTT.

> Genesis is a static-review-first shop (Read/Grep/Glob); dynamic/enterprise tools above are the
> methodology reference for what a full engagement covers and for scoping an external audit — not all are
> wired into the avatar's runtime. Name the tool class in findings so the external audit can go deeper.

---
*Genesis Security methodology library | extend on every engagement | v1.0 2026-08-09*
