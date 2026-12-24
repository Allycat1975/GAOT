---
name: secure-coding-standard-v1-ratified
type: decision
tags: [security, secure-coding, agentic-engineering, deny-rules, sandboxing, code-d1, code-d6, forest-pilot]
relevance: [ceo-genesis-holdings, board-cto-platform, security-auditor, senior-developer, company-secretary]
strength: 10
date: 2026-07-15
source-session: f7b8ce58
workspace: genesis_holdings
status: resolved
related: [[agora-deletion-incident-2026-07-14]], [[overwatch-halt-only-charter]], [[permission-prompts-are-not-a-security-control]], [[gcp-consolidation-initial-ip-access]]
---

# Genesis Secure Agentic Engineering Standard v1 — ratified 15/07/2026

## What was decided
Following the 14/07 AGORA deletion ([[agora-deletion-incident-2026-07-14]]), the Guardian ratified a
five-layer secure agentic engineering standard, synthesised from 11 external sources (Docker,
Cloudflare, LangChain, Anthropic Claude Code docs, Vercel Sandbox and others) plus a supplementary
pass on FOREST's real stack. It is a research study on the *optimal* solution, not a list of options,
and **FOREST is the anchor pilot**, generalised to other projects afterwards.

Board pack: `C:\Users\Laurien\Downloads\genesis_holdings\boards\SECURE_CODING_STANDARD_2026-07-15\`
— `02_OPTIMAL_SOLUTION_STUDY.md`, `03_OVERWATCH_CHARTER.md`,
`04_GUARDIAN_DECISIONS_2026-07-15.md`.

## The six rulings (CODE-D1 to CODE-D6, all decided 15/07/2026)
| ID | Plain outline | Ruling |
|---|---|---|
| **CODE-D1** | Ship the deny-rule pack — block destructive shell commands at the Claude Code settings layer | Approved ✓ |
| **CODE-D2** | Build the Overwatch enforcement hook | Approved ✓ — **with halt-only scope made a binding, audited requirement** |
| **CODE-D3** | Git + private remote from commit #1 on every project | Approved ✓ |
| **CODE-D4** | Where sandboxed execution lives | **Corrected by Guardian to GCP-consolidate** (not Modal/Vercel) — we already have GCP VM capacity, and gVisor, the user-space kernel isolation Modal sells, is Google's own technology already powering Cloud Run |
| **CODE-D5** | Run agents under a non-admin Windows account | Approved ✓ — `genesis-agent` Standard account created, confirmed non-admin |
| **CODE-D6** | Pilot project | **Corrected by Guardian to SOUK, not FOREST** |

## The core rules
Git + private remote from commit #1 · no agent deletion of project folders · stop on first error ·
backup-verification before any destructive act · human-gate the irreversible · inject credentials,
never expose them · isolate execution · bound the autonomy.

## Why this matters
The standard's organising sentence — *"permission prompts are not a security control"* — is the
14/07 incident stated as a principle ([[permission-prompts-are-not-a-security-control]]). The fix is
never "make the agent more careful"; it is **boundaries the agent cannot cross**. Day-1 controls went
live the same session and immediately caught a real violation
([[overwatch-halted-a-real-rm-rf]]).
