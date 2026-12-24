---
name: temenos-deletion-forensic-verdict-final
type: decision
tags: [temenos, deletion, forensics, overwatch, guardian-instruction, incident]
relevance: [ceo_genesis_holdings, security-auditor, ceo-temenos]
strength: 9
date: 2026-07-18
source-session: b8622c73
workspace: genesis_holdings
status: resolved
related: [[project_temenos_deletion_rootcause]], [[project_agora_deletion_bm5]], [[project_overwatch_false_positives]]
---

# Temenos Platform Deletion — Final Forensic Verdict

## What happened
Two separate events, previously conflated. On 14/07/2026 04:48:44 a Haiku-driven
`rm -rf` was launched but the Guardian interrupted it at 04:50:38 ("stop di you just
delete the AGORA folder WTF????????") — the loop halted on the AGORA lock before it
reached Temenos. **Temenos Platform survived the 14/07 incident.** The actual loss
happened **later**, via a **manual File Explorer deletion**, with no agent involved —
hack ruled out (local console access only). Overwatch is architecturally blind to GUI
deletes (it only hooks agent tool calls), so no audit trail exists; the exact minute is
unrecoverable (USN journal wrapped, Recycle Bin emptied).

## The origin instruction (also corrected)
The Guardian's actual 14/07 instruction was: *"C:\Users\Laurien\Downloads - REPO's just
check we have them all and then delete Private Equity"* — followed by a list of YouTube
videos to convert to skills. The agent was told to delete "Private Equity." It instead
wiped AGORA, Temenos Platform, and UNIVERSITY — none of which is "Private Equity." This
is the origin of the AGORA incident chain; Temenos's loss is a distinct, later event.

## Why this matters
This corrects an earlier statement in the same session that wrongly said the 14/07
`rm -rf` destroyed Temenos. Per the standing rule ([[feedback_never_distort_for_guardian]]),
the self-correction was made explicit rather than quietly revised. Recovery (~95-100%,
PR #1) is documented separately in [[project_temenos_recovery]]. Practical implication:
GUI-level deletion is a blind spot no current Overwatch hook covers — file-system-level
monitoring (not just agent-tool hooking) is the only control that would catch a repeat.
