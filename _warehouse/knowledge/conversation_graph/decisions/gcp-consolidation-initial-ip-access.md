---
name: gcp-consolidation-initial-ip-access
type: decision
tags: [gcp, infrastructure, sandboxing, gvisor, cloud-run, code-d4, cost, initial-ip-access]
relevance: [board-cto-platform, ceo-genesis-holdings, cfo-portfolio, senior-developer, security-auditor]
strength: 9
date: 2026-07-15
source-session: f7b8ce58
workspace: genesis_holdings
status: resolved
related: [[secure-coding-standard-v1-ratified]], [[genesis-daily-backup-gcs-versioned]], [[agora-recovery-three-sources]]
---

# GCP consolidation — `initial-ip-access` is the Genesis cloud home (CODE-D4)

## The decision
**Guardian, 15/07/2026:** *"we have GCP VM capacity — as CTO you need to..."* — the sandboxed-execution
layer of the Secure Coding Standard consolidates on **Google Cloud, project `initial-ip-access`**,
rather than adopting Modal or Vercel Sandbox as the study first proposed. Movable later; pragmatic
for now, and it is where SOUK already lives.

- **Project:** `initial-ip-access` · **Region:** `us-central1` · **Auth:** `allycat010775@gmail.com`
- **Live Cloud Run services:** `souk-rest-api`, `souk-mcp-server`, `trusti-score-api`, `genie`

## Why this is better, not merely cheaper
**gVisor — the user-space kernel isolation that Modal and others sell as their differentiator — is
Google's own technology.** It already powers Cloud Run and GKE Sandbox. Consolidating on GCP buys the
same isolation primitive from the company that built it, inside infrastructure Genesis already pays
for and already runs production on.

## What this unlocked immediately
Consolidating on GCP opened recovery avenues that did not exist on the local disk, and they proved
decisive within hours — the Cloud Run deploy-from-source archives held the byte-exact production
source of SOUK ([[agora-recovery-three-sources]]). It also gave the backup strategy its target: a
private, versioned, IAM-controlled GCS bucket ([[genesis-daily-backup-gcs-versioned]]).

## Note on the disk that forced it
The machine has **only a `C:` drive** — no second drive, no external, no network share. With one
physical disk, the only real off-machine backup is cloud. That constraint made the GCP decision
clean rather than merely preferable.
