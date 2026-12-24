---
name: harvest-candidate-5a7354cf58c72d70
type: decision
tags: [harvest-candidate, guardian-signal]
relevance: [ceo-genesis-holdings]
strength: 4
date: 2026-09-03
source-session: [CLAUDE] fd41bdb6 2026-09-02
source-queue: QUEUE_2026-09-03_0600.md
status: pending-approval
---

# Harvest candidate (decision)

All four encodes done, with measured numbers. And I found the snapshots. --- # ðŸ“¸ Snapshots â€” found, dated, and intact They're not GCE disk snapshots. The backup script (`_warehouse/tools/backup/daily_backup.ps1`) uses `gcloud storage rsync` into a **versioned bucket** â€” so every daily run leaves the previous version behind. That versioning *is* the snapshot mechanism. ``` gs://genesis-workspace-backups/ versioning: Enabled lifecycle: none â† nothing auto-expires, ever ``` **`genesis_hold...
