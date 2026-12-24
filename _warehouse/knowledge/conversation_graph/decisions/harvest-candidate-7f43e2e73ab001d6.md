---
name: harvest-candidate-7f43e2e73ab001d6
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

Snapshots checked. The source is **not** lost â€” but I found why the site can't be reached, and it isn't the source. --- # ðŸ”´ theforest.digital is down. Root cause: GCP billing is disabled. ``` gcloud billing projects describe initial-ip-access billingAccountName: '' billingEnabled: false ``` Billing account state is **`absent`** â€” not suspended, not expired. There is no billing account attached to the project at all. **Verified, not inferred.** GCS returns the reason in plain text: > `The ...
