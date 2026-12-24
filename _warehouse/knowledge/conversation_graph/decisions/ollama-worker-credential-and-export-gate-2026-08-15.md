---
name: ollama-worker-credential-and-export-gate-2026-08-15
type: decision
tags: [ollama, deepseek, credentials, windows-credential-manager, export-control]
relevance: [ceo_genesis_holdings, security-auditor, senior-developer]
strength: 9
date: 2026-08-15
source: Guardian-approved administrative remediation
workspace: genesis_holdings
status: resolved
---

# Ollama worker key uses Credential Manager; queue export is hash-gated

The Ollama API key resolves from per-process injection first and then the current Windows user's
Credential Manager entry `Genesis Holdings/Ollama API`; it is never stored in the repository or an
`.env` file. Raw conversation queues are not exported merely because regex redaction ran. Each file
requires a separate SHA-256-bound export-approval manifest with approver evidence before the cloud
converter can read or send it. Without that evidence, conversion remains local/reviewer-led.
