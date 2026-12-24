---
name: genesis-security-in-house-audit
type: decision
tags: [security, audit, ip-access, smart-contracts, mainnet-gate]
relevance: [guardian, claude]
strength: 9
date: 2026-08-10
workspace: genesis_holdings
status: approved
approved: 2026-08-11 Guardian
source: harvest_convert_ollama.py from QUEUE_2026-08-11_0619.md
---

# Built Genesis Security in-house; first audit of IP ACCESS contracts returned NO-GO with 19 findings, remediation packaged.

The Guardian ruled to build the security audit capability in-house, productising the existing security_auditor avatar as "Genesis Security" v2.0. Its first run on IP ACCESS smart contracts returned 19 findings (2 Critical, 5 High, 7 Medium, 5 Low) and a NO-GO for mainnet, including a governance-takeover/treasury-drain critical. A developer-ready remediation package closed all 7 Critical+High with concrete designs (snapshot voting via OZ ERC20Votes+Governor+Timelock, fractionaliser cap, proxy fixes). Definition of done to lift NO-GO: all Critical+High closed, PASS 2 re-audit, on-chain unknowns resolved, locked reproducible build, and an independent external audit (internal work scopes it down, doesn't replace it). Mainnet stays gated; Sepolia continues.
