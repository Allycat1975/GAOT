---
name: aria-study-ii-rl-track-approved
type: decision
tags: [temenos, ARIA, research, RL, jenkins, gann, confluence, aria_study_ii]
relevance: [ceo-temenos, senior-developer]
strength: 7
date: 2026-08-01
source-session: fd9838b4
workspace: temenos
status: active
related: [[source-corpus-reinvention-risk]]
---

# ARIA Study II — Independent RL Track Approved

## Decision
Guardian approved a new 5-phase research track at `Temenos Platform/research/aria_study_ii/`,
distinct from the existing `research/aria_study/` (Track A, 13 formalized Jenkins/Gann strategies
+ 7 untested ideas). Scope: (1) scaffold the new track, (2) acquire long-history market data —
Shiller S&P monthly from 1871, Dow from 1992, Gold from 2000, four FX majors from 1971, BTC
daily/H1 — (3) independently re-formalize Jenkins and Gann rules from raw primary sources rather
than reusing the existing Track A inventory, (4) build a true RL environment/agent by
generalizing the existing bar-stepper backtest engine into a `gymnasium`-style `env.step()/reset()`
API, (5) train curriculum-style across timeframes with walk-forward validation.

## RL library choice
Claude recommended, Guardian approved: `gymnasium` + `stable-baselines3` (PyTorch/PPO, CPU) — no
ML/RL stack existed in the repo, so this was a from-scratch choice; `stable-baselines3` gives
well-tested, actively maintained PPO/DQN implementations.

## Open item flagged, not resolved
Guardian's approval comment mentioned "confluence." Claude treated this as: formalize the
CONF-001 time+price squaring concept and the open `GUARDIAN_FLAG_001` confluence-gate question
explicitly as its own deliverable in the independent read, rather than folding it into the
Jenkins doc — flagged for Guardian confirmation rather than resolved unilaterally.

## Status at session end
Phases 0–2 complete: track scaffolded, all 10 data series fetched and manifested, independent
Jenkins/Gann formalization + cross-domain thread analysis + confluence/GUARDIAN_FLAG_001 evidence
writeup + diff against Track A inventory done. Phase 3 (RL library install) was blocked by repeated
pip/torch install failures — see [[pip-install-tail-masked-failure]].

## Update 2026-08-01 — curriculum run complete, no learned edge found
Phase 3 (RL environment) was built and verified (33 tests passing), and the full curriculum run
executed across all 4 timeframe tiers (monthly since 1871, weekly, daily, hourly) — **all four
failed the PF≥1.5 gate.** Investigation found the underlying task was a confound, not a genuine
trading question: swing pivots alternate HIGH/LOW roughly 80% of the time purely as a structural
artifact of how swing detection works, which is suspiciously close to the 70–83% "accuracy" PPO
was achieving everywhere. A honest chronological 70/15/15 split on BTC daily (PPO, 20k timesteps)
confirmed it: train accuracy 84.0% (+0.91% avg PnL) vs held-out test 74.1% but **−0.76% avg PnL** —
a real train/test gap, but negative expected value out of sample. A follow-up head-to-head test
(reversal-bar-kind prediction) converged exactly to the naive "same as previous" baseline (57.6%
accuracy) — no learned edge at all. **Net finding: this RL approach, as currently framed, has not
found a genuine predictive edge in Jenkins/Gann turning-point structure** — a negative result,
reported honestly rather than reframed as a partial win.

## Why it matters
This is a second, independent formalization pass over the same primary sources Track A already
covers — a deliberate cross-check, not a duplicate. [[source-corpus-reinvention-risk]] previously
flagged the risk of reinventing Jenkins/Gann from scratch when working code exists; this track
is framed as independent-by-design (re-derive from primary sources, then diff against Track A),
which mitigates that risk rather than repeating the mistake.

## Update 2026-08-15 — redesigned task finds one profitable tier; new sibling workspace stood up
Two task redesigns were tested head-to-head on BTC daily (PPO, 2 seeds each) after the 08-01
negative result: (1) reversal-bar-kind prediction — converged exactly to the naive 57.6% baseline,
no edge; (2) measured-move magnitude (undershoot/match/overshoot next swing) — this became the
new default task. Re-run across all 4 timeframe tiers on the redesigned task: **GBPUSD weekly is
the first tier ever to beat its naive baseline and turn net profitable** (naive PF 1.029 → PPO PF
1.133, best seed 1.26; longest real-OHLC series, 1971+). SP500 monthly failed and is flagged
data-compromised (Shiller series has no real OHLC, so target/stop simulation is degenerate). BTC
daily and BTC H1 both still failed the PF≥1.5 gate net-profitability bar, though BTC H1 showed a
marginal PPO-vs-naive improvement (+0.18). Net: still no tier clears the ≥1.5 gate, but the
redesigned task produced the first tier with genuine edge over naive and real profitability.

A new, separate Temenos-hosted research workspace `research/aria_gann_jenkins/` was also stood up
same session (Guardian instruction: same ARIA-study format as `aria_sino`, but lives in Temenos,
not genesis_holdings) — full 9-stage-pipeline skeleton mirroring `kolmogorov_workspace`, Stage 01
survey done across 7 threads, and a working knowledge graph built from the **full source PDFs**
(previously only lossy excerpts were available): 906,162 words, 141 documents, 4,548 searchable
chunks, SQLite+FTS5 (`kg.sqlite3`, `kg_query.py` CLI), superseding an earlier ad-hoc SQLite build.
Key finding surfaced from the full-text corpus: Jenkins' ASC/MC-to-Square-of-Nine linkage is one
360° circle read at two speeds (ASC/MC ~1°/4min intraday; transiting planet longitude ~1°/day+),
documented in `research/aria_gann_jenkins/papers/P1_ASTRO_SQ9_UNIFIED_SYSTEM_MAP.md`. This is a
distinct workspace from `research/aria_study_ii/` (this node) — both now active in Temenos
alongside `research/aria_study/` (Track A).
