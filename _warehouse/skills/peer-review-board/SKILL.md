# WAREHOUSE SKILL: PEER REVIEW BOARD (PRB)
## Genesis Holdings Standard Practice — Academic Publication Gating
## Version: 1.0 | 2026-06-09

---

## WHAT THIS SKILL DOES

The PRB is the mandatory quality gate for all Genesis Holdings academic papers before public release. It attacks papers from 6 independent angles, scores them on 5 dimensions, and produces a fitness score. No paper proceeds to arXiv, SSRN, or any public venue without PRB certification and Guardian sign-off.

**Standard practice:** Call the PRB whenever a new paper is drafted. Run it before any public discussion of the paper.

---

## HOW TO INVOKE

Load the following files to activate the board:

```
genesis_holdings/_peer_review/PRB_SYSTEM_INDEX.md     ← System overview
genesis_holdings/_peer_review/REVIEWER_PERSONAS.md    ← The 6 reviewer profiles
genesis_holdings/_peer_review/REVIEW_RUBRIC.md        ← Scoring system
genesis_holdings/_peer_review/REVIEW_PROTOCOL.md      ← 3-round process
genesis_holdings/_peer_review/PAPER_REGISTER.md       ← All papers + status
genesis_holdings/_peer_review/CASCADE_PROGRESSION_TREE.md  ← Dependency map
```

Then load the paper under review.

---

## THE 6 REVIEWERS (QUICK REFERENCE)

| # | Persona | Domain | Attack angle |
|---|---------|--------|-------------|
| 1 | Prof. E — Empiricist | ML / Social Science | Is every number real or honestly labelled as simulated? |
| 2 | Prof. M — Mathematician | Theoretical CS | Is every proof complete? Every formula correct? |
| 3 | Dr. P — Patent Attorney | IP Law (US/EU/UK) | Are all legal claims accurate and defensible? |
| 4 | Prof. I — Info Theorist | Information Theory | Are KL/entropy/Kolmogorov concepts correctly applied? |
| 5 | Prof. W — DeSci Skeptic | Mechanism Design / Cryptoeconomics | Is the mechanism incentive-compatible? ZK feasible? |
| 6 | Prof. G — Academic Gatekeeper | Journal Editor / arXiv | Does this meet publication standards? |

---

## THE 5 SCORING DIMENSIONS

| Dimension | Weight | Pass floor |
|-----------|--------|-----------|
| CL — Claim Novelty | 25% | 6.0 |
| EC — Empirical Coherence | 25% | 6.0 |
| FI — Formal Integrity | 20% | 6.0 |
| AD — Attribution Depth | 15% | 6.0 |
| RV — Reproducibility | 15% | 6.0 |

**Pass:** Weighted average ≥ 7.5 + all dimensions ≥ 6.0 + zero Fatal flags.

---

## FATAL FLAGS (HARD BLOCKS)

| Code | Meaning |
|------|---------|
| F1-EMPIRICAL | Simulated data presented as real-data result |
| F2-PROOF | "We prove X" but X is not proven in the paper |
| F3-CITATION | Internal document cited as if published |
| F4-MATHBUG | Core formula error that changes conclusions |
| F5-AUTHOR | Author line doesn't meet arXiv standard |
| F6-PRIOR-ART | Key competing work not cited |
| F7-INCENTIVE | Mechanism is not incentive-compatible |
| F8-ZK-INFEASIBLE | ZK circuit infeasible at claimed scale |

---

## UNIVERSAL FIXES (Apply to ALL Genesis papers before arXiv)

These findings apply to every paper produced in the ARIA research programme. Apply them as a pre-check before detailed review:

1. **Author line:** Individual human author(s) only. Claude Code → Acknowledgements section. Standard text: *"The author used Claude Code (Anthropic, claude-sonnet-4-6) as a research assistant during the preparation of this manuscript. Intellectual responsibility for all content and conclusions remains with the author."*

2. **Internal citations:** Any citation to an internal ARIA document must become either (a) a simultaneous arXiv submission with an ID, or (b) "Finlayson-King, A. (2026). [Title]. TRUSTI Protocol Foundation. Manuscript in preparation."

3. **"Theoretically explains X% of expert variance":** Add qualifier "theoretical estimate, pending calibration" every time this appears.

4. **Validation datasets:** If any validation was performed on simulated data, label it as "synthetic" throughout.

5. **Gas costs:** Always specify the L2 (Base) gas price, not Ethereum mainnet. At Base: 200,000 gas ≈ $0.001, not $15-50.

6. **arXiv license:** Select CC BY 4.0 at submission. "All Rights Reserved" headers must be removed.

---

## PAPER REGISTER QUICK STATUS (As of 2026-06-09)

| Paper | Fitness | Status |
|-------|---------|--------|
| P00 arXiv Preprint | 6.4 (post-fix: ~7.0) | R1 complete — fixes applied |
| P-A NC v2.0 | 6.9 | R1 complete — Fatal flags outstanding |
| P06v2 TRUSTI Protocol | 7.1 | R1 complete — Fatal flags outstanding |
| P04v2 Novelty Attribution | 7.3 | R1 complete |
| P05v2 Contribution Proof | 6.8 | R1 complete — hardness proof missing |
| P07 NC-PoK | 6.2 | R1 complete — NC_MMR bug + author |
| P08 KSA-KTP | 6.9 | R1 complete |
| P09 ZK-KNA | 6.1 | R1 complete — gas cost bug + proof |
| T9 papers (3) | TBD | Pending |
| UX papers (3) | TBD | Pending |
| AGORA Stage 06 (23) | TBD | Lower priority |

---

## THE CASCADE RULE

When any paper is improved, walk the CASCADE_PROGRESSION_TREE.md downward. Flag every downstream paper with UPSTREAM_UPDATE_REQUIRED and schedule a targeted re-review of the affected sections.

**The most impactful cascade:** Calibrate NC v2.0 parameters (Paper A) → improves Papers 4, 6, 7, 8 → improves T9 deal structures → strengthens Maple Finance, Gauntlet, Aave commercial proposals.

---

*PRB Warehouse Skill | genesis_holdings/_warehouse/skills/peer-review-board/SKILL.md*
*Version 1.0 | 2026-06-09*
