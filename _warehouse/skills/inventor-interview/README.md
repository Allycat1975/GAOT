# Inventor Interview Skills
## Genesis Holdings Warehouse | IP ACCESS Platform

This folder contains two complementary interview skills that define the **canonical inventor
onboarding flow** for the IP ACCESS platform, as specified in the UBER PRD.

---

## THE CORRECT INVENTOR FLOW

```
Submit Idea
    ↓
[INITIAL INTERVIEW] ← This skill (light, ~10-15 min, network-funded)
    ↓
GFS Review (Gas Fee Sponsors evaluate idea_brief.json)
    ↓
Sponsorship Confirmed
    ↓
[FULL INTERVIEW] ← This skill (deep, ~30-90 min, GFS-funded)
    ↓
AI Processing Pipeline (WorkflowPage stages)
    ↓
IP Package Ready
```

---

## SKILLS IN THIS FOLDER

| File | Purpose | Duration | Trigger |
|---|---|---|---|
| `initial-inventor-interview.md` | Flesh out raw submission into structured brief | 10–15 min | Immediately post-submission |
| `full-inventor-interview.md` | Deep 13-phase reverse engineering of all IP documents | 30–90 min | After GFS approval |

---

## SOURCE DOCUMENTS

- **UBER PRD - 14-5-2025.pdf** — Canonical product flow (IP ACCESS)
- **Prompt Chain for Reverse Engineering App Development.docx** — 13-phase interview framework adapted for Full Interview
- **awesomeskill.ai/skill/parcadei-continuous-claude-v3-discovery-interview** — Discovery interview methodology (reference)

---

## STATUS

| Skill | Status | Integrated into WorkflowPage |
|---|---|---|
| Initial Inventor Interview | ✅ Written, ready to integrate | `initial_interview` stage |
| Full Inventor Interview | ✅ Written, ready to integrate | `full_interview` stage |

**WorkflowPage update needed:** Add `initial_interview`, `gfs_review`, and `full_interview` stages
before the existing AI processing stages. See board notification for details.

---

*Created: 2026-06-06 | Guardian: Alastair Finlayson-King*
