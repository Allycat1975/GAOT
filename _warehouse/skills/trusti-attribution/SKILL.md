# SKILL: trusti-attribution
## Fair IP Attribution Research and Algorithm Application
## Genesis Holdings Warehouse | Restored: 2026-09-04 | Source deployed: 2026-06-06

---

## Trigger This Skill When

- A project asks: "How should tokens be distributed among IP project contributors?"
- A project needs fair allocation for an IP-related token.
- A project is reviewing whether its current attribution system is fair.
- A project wants to compute a Novelty Coefficient for an invention.
- A project is setting up a Project Registration Agreement for IP.
- A Genesis Holdings project needs to override the joint ownership legal default.

---

## What This Skill Delivers

1. TRUSTI Allocation Formula application for the specific project.
2. Novelty Coefficient estimate for the invention.
3. ContributionMatrix setup for the contributor set.
4. PRA template text customized for the jurisdiction.
5. Smart-contract reference map for TRUSTI deployment.
6. Allocation audit against the 7 Laws.

---

## Core Algorithm

### Step 1: Compute NC

```text
NC = 0.50 x ClaimNovelty + 0.30 x MethodNovelty + 0.20 x ApplicationNovelty
```

- `ClaimNovelty`: semantic distance from closest prior-art claims `[0,1]`.
- `MethodNovelty`: novelty of technical method and combination `[0,1]`.
- `ApplicationNovelty`: novelty of application domain `[0,1]`.

### Step 2: Compute Inventor Pool

```text
InventorFraction = 0.10 + 0.60 x NC
InventorPool = RemainingTokens x InventorFraction
```

Reference scale:

| NC | InventorFraction |
|---:|---:|
| 1.00 | 70% |
| 0.75 | 55% |
| 0.50 | 40% |
| 0.25 | 25% |
| 0.00 | 10% |

### Step 3: Compute Collaborator / Investor Split

```text
NonInventorPool = RemainingTokens - InventorPool
CollaboratorPool = NonInventorPool x 0.55
InvestorPool = NonInventorPool x 0.45
```

The 55/45 split is the default. Change it only with an explicit project decision and evidence.

### Step 4: Individual Allocation

```text
IndividualShare_i =
  (ContributionScore_i x VQMultiplier_i) / sum(all scores in pool)
  x PoolSize
```

For investors, apply temporal risk weighting:

```text
RiskPremium(milestone) = FinalSuccessProbability / MilestoneSuccessProbability
```

Indicative reference scale:

| Milestone | Risk premium |
|---|---:|
| Pre-filing | about 40x |
| Post-filing | about 8x |
| Post-proof-of-concept | about 3x |
| Series A | about 1.5x |
| Launch | about 1.0x |

---

## The 7 Laws

1. **Novelty Primacy:** inventor share must scale with NC, not be fixed.
2. **Shapley Fairness:** individual shares must reflect verified marginal contribution.
3. **Temporal Risk:** early contributors must receive risk-adjusted premium.
4. **Invisible Work:** enabling and supporting contributions count; document them.
5. **Reform Mandate:** PRA must override joint ownership statutory defaults.
6. **Verification Floor:** minimum VQ3 for any contribution credit.
7. **Anti-Exploitation:** check for ghost inventors, early-stage inflation, and late-stage capture.

---

## Audit Checklist

```text
[ ] Is the inventor's share NC-scaled, or is it a fixed percentage?
[ ] Is there a Project Registration Agreement overriding joint-ownership defaults?
[ ] Do all contribution claims have VQ3+ verification?
[ ] Are early contributors' shares risk-adjusted with temporal weighting?
[ ] Are enabling and supporting contributions credited?
[ ] Has the system been checked for ghost inventors?
[ ] Are allocation decisions published on-chain or otherwise auditable?
[ ] Is there a dispute-resolution mechanism for contested contributions?
```

---

## Contribution Matrix Dimensions

### Inventor Dimensions

| Code | Description | Default Weight |
|---|---|---:|
| `IP_CLAIMS_CORE` | Independent claim contributions | 0.40 |
| `IP_CLAIMS_DEPENDENT` | Dependent claim contributions | 0.15 |
| `PRIOR_ART_TRAVERSAL` | Differentiation from prior art | 0.20 |
| `EMBODIMENT_DESIGN` | Specification design | 0.15 |
| `CLAIMS_STRATEGY` | Strategic claim structure | 0.10 |

### Collaborator Dimensions

| Code | Description | Default Weight |
|---|---|---:|
| `TECHNICAL_VALIDATION` | Empirical testing/prototyping | 0.30 |
| `RESEARCH_ENABLING` | Enabling scientific research | 0.25 |
| `IP_PROSECUTION` | Patent drafting/prosecution | 0.20 |
| `PRIOR_ART_SEARCH` | Prior-art analysis | 0.15 |
| `NEGATIVE_RESULT_CREDIT` | Proved what does not work | 0.10 |

### Investor Dimensions

| Code | Description | Risk Premium Applied |
|---|---|---|
| `CAPITAL_SEED` | Pre-filing capital | yes |
| `CAPITAL_POST_FILING` | Post-filing capital | yes |
| `NETWORK_COMMERCIAL` | Commercial network value | yes |
| `MARKET_VALIDATION` | Customer/market research | yes |
| `STRATEGIC_GUIDANCE` | Board-level direction | yes |

---

## Verification Quality Multipliers

| VQ Level | Method | Score Multiplier |
|---|---|---:|
| VQ5 | ZK proof or blockchain-timestamped IPFS | 1.00 |
| VQ4 | IPFS artifact without on-chain timestamp | 0.90 |
| VQ3 | CRC governance vote | 0.75 |
| VQ2 | Multi-party attestation | 0.65 |
| VQ1 | Single-party claim | 0.40 |
| VQ0 | No evidence | 0.00 |

VQ3 is the minimum acceptable level for contribution credit.

---

## Contract Reference Map

```text
TRUSTIRegistry.sol       - project registration and PRA recording
ContributionMatrix.sol   - contribution claims and VQ tracking
NCOracle.sol             - Novelty Coefficient storage
TRUSTIAllocation.sol     - core formula computation
TRUSTIVesting.sol        - vesting schedule management
CRCGovernance.sol        - Contribution Review Committee
TRUSTIDispute.sol        - dispute escalation
TRUSTITreasury.sol       - token pool management
```

---

## Research References

Recovered source points to `Pheromind-main/docs/aria-attribution-study/`:

- `Stream_1_Novelty_Science.md` - NC algorithm foundations.
- `Stream_2_Game_Theory_Attribution.md` - Shapley value theory.
- `Stream_3_Contribution_Economics.md` - sweat equity and temporal risk.
- `Stream_4_IP_Law_Economics.md` - legal default override.
- `Stream_5_Decentralized_Verification.md` - ZK proofs and DAO governance.
- `Stream_6_TRUSTI_Protocol_Design.md` - full protocol specification.
- `ARIA_Paper_4_Novelty_Weighted_Attribution.md` - NC mathematical proofs.
- `ARIA_Paper_5_Contribution_Proof_Problem.md` - verification theory.
- `ARIA_Paper_6_TRUSTI_Protocol.md` - complete protocol paper.

---

## Outreach Note

For Tim-facing outreach, this skill supplies the Novelty Coefficient and fair-attribution angle. Do not present NC as externally validated or publication-cleared until `FINAL_ROLLOUT` resolves the P-A path drift, claim register, and outreach gate.

---

## Provenance

Restored from:

`C:\Users\Laurien\Downloads\_genesis_dev\ip_access_founding\IP ACCESS build\Pheromind-IP ACCESS 1-6-2025\genesis_holdings\_warehouse\skills\trusti-attribution\SKILL.md`

Restoration evidence is tracked in:

- `boards/final_rollout/FINAL_ROLLOUT_GROUND_TRUTH.md`
- `boards/final_rollout/evidence/kg_nodes.jsonl`
- `boards/final_rollout/evidence/recovered_assets_register.csv`

