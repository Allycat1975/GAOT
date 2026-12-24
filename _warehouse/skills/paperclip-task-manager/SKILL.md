# SKILL: paperclip-task-manager
## Version: 1.0 | Warehouse path: skills/paperclip-task-manager/
## Compatible with: Claude Code (claude_local adapter)

---

## Purpose

This skill enables a Claude Code agent to interact with the Paperclip orchestration server. It covers: understanding the assigned task from Paperclip context, reporting progress, and writing Bead cross-references at session end.

---

## When to invoke this skill

Invoke at the START of every Paperclip-assigned session:
1. Read the task context provided by the Paperclip heartbeat
2. Note the issue ID from the task
3. Proceed with MWP stages within the scope of the assigned task
4. At session END: write a Bead with the paperclip_issue_id cross-reference

---

## Session opening protocol

When Paperclip assigns a task to this agent, the task context will appear in the conversation. Extract:

| Field | Where to find it | Example |
|---|---|---|
| Issue ID | Task header or Paperclip context | `42` or `issue-abc123` |
| Task title | Task description | "Phase 0: verify Beads logging" |
| Parent project | Task ancestry | "ip_access_platform > Phase 0" |
| Budget remaining | Paperclip sidebar | "$4.80 of $5.00" |

If no Paperclip context is present, use FIRST_MESSAGE.md as fallback.

---

## Session closing protocol

At the end of every session, log a Bead using beads_log.ps1:

```powershell
# PowerShell — run from anywhere
& "C:\Users\Laurien\Downloads\genesis_holdings\_warehouse\skills\paperclip-task-manager\scripts\beads_log.ps1" `
  -Level "COMPANY" `
  -Node "ip_access_platform" `
  -PaperclipIssueId "42" `
  -Tags "phase0,foundation,paperclip" `
  -Content "Session summary: [what was done] | Decisions: [any decisions made] | Next: [what comes next]"
```

**Bead levels by context:**
- MICRO: individual task completed
- PROJECT: sprint or milestone completed
- COMPANY: significant company-level decision or state change
- GROUP: cross-company or group-level event
- HOLDING: holding-level architectural decision (rare)

---

## Paperclip dashboard

- Local: http://localhost:3100
- If unavailable: work manually using FIRST_MESSAGE.md

---

## Budget awareness

If the Paperclip context shows budget < 20% remaining:
1. Complete the current atomic task
2. Write the session Bead
3. Report status and stop — do not start new tasks
4. Guardian will review budget and extend or close the issue

---

## Fallback

If Paperclip is unavailable:
- Use FIRST_MESSAGE.md as entry point
- Work through MWP stages normally
- Log a Bead but leave paperclip_issue_id empty: `""`
- Add note to Bead content: "Paperclip unavailable — session logged manually"
