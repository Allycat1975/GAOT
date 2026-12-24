---
name: in-house-security-audit-genesis-security
type: decision
tags: [security, audit, ip-access, smart-contracts, build-vs-buy]
relevance: [guardian, claude, security_auditor]
strength: 9
date: 2026-08-09
workspace: genesis_holdings
status: approved
approved: 2026-08-11 Guardian
source: harvest_convert_ollama.py from QUEUE_2026-08-10_0700.md
---

# Security audit built in-house and productised as "Genesis Security" — first run found 19 issues and earned its keep on day one.

The Guardian ruled to build the security audit capability in-house rather than buy it, productising the existing security_auditor avatar as "Genesis Security" and running it. The avatar was upgraded to v2.0, folding in awesome-audits-checklists (11 smart-contract domains) and Awesome-Security-Repos (SAST, SCA, secrets, cloud tool taxonomy). First run audited IP ACCESS smart contracts: 19 findings (2 Critical, 5 High, 7 Medium, 5 Low), verdict NO-GO for mainnet. An independent external audit remains a gate — internal work scopes it down, doesn't replace it.
