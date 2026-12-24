---
name: workspace-backup-protection-register
type: decision
tags: [backup, disaster-recovery, lex, ip-access, temenos, agora, infrastructure]
relevance: [ceo_genesis_holdings, security-auditor, ceo-lex, ceo-platform-web3]
strength: 8
date: 2026-08-15
source: boards/WORKSPACE_PROTECTION_REGISTER_2026-07-18.md reconciliation
workspace: genesis_holdings
status: active
related: [[temenos-deletion-forensic-verdict-final]], [[project_agora_deletion_bm5]]
---

# Workspace Backup/Protection Register — reconciled after the Temenos/AGORA incidents

The portfolio uses a versioned GCS mirror, Git remotes, and VM/deployment copies as independent
protection layers. A scheduled-task result alone is not backup evidence: the canonical runner must
return nonzero on any missing/failed source and retain diagnostics plus `BACKUP_ALERT.txt`.

As of 2026-08-15, LEX has a clean GitHub remote, IP ACCESS has a nested GitHub remote but 125
uncommitted changes, and live AGORA has been added to the cloud source list. Genesis Holdings has
no Git repository and therefore remains dependent on the currently degraded cloud backup until a
clean repaired run is observed. Full current evidence is maintained in
`boards/WORKSPACE_PROTECTION_REGISTER_2026-07-18.md`.
