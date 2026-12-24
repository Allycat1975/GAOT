# NO-DELETION PRINCIPLE
## Nothing is deleted. Ever.

**Status:** HARD CONSTRAINT — Guardian ruling, 2026-08-18: *"we do not delete EVER."*
**Applies to:** every agent, every tool, every script, every automated runtime in
Genesis, at every level. No exceptions by role, urgency, or convenience.
**Supersedes:** nothing. Until today this principle existed only as practice and
institutional memory. It had never been written down.

---

## THE RULE

> **No agent, tool, or automated process removes data. Superseding, reverting, cleaning
> up, and rolling back are all done by MOVING, never by deleting.**

Deletion by a human Guardian, performed manually and deliberately, is outside this
protocol. **No agent may perform it, request an exception to it, or clear a halt raised
against it.**

---

## WHY THIS IS A HARD CONSTRAINT AND NOT A PREFERENCE

In July 2026 Genesis lost **AGORA — 64.66MB and its entire git history — and Temenos,
on the same day.** The maths survived only because it happened to exist in
`main.tex` elsewhere. Temenos was recovered at roughly 95-100% by reconstructing it
from a live GCP VM and a session transcript. That recovery was luck, not process.

The lesson recorded at the time, and restated in GAOT-1's own design: **a prompt asking
an agent not to delete things is not a control.** Instruction is not enforcement.

This rule exists because the loss already happened, not because it might.

---

## WHAT IS FORBIDDEN IN CODE

No tool written for or run by Genesis may call, or shell out to, any of:

| Language / shell | Forbidden |
|---|---|
| Python | `shutil.rmtree`, `Path.unlink`, `os.remove`, `os.rmdir`, `os.removedirs` |
| PowerShell | `Remove-Item` (with or without `-Recurse`), `rmdir`, `del` |
| POSIX shell | `rm`, `rm -rf`, `rmdir`, `find -delete`, `git clean` |
| Git | `git clean -fd`, `git reset --hard` where it discards untracked work |

Truncating a file to zero, overwriting a file with unrelated content, and force-pushing
over history are deletions wearing different clothes. They are covered by this rule.

---

## THE QUARANTINE PATTERN — what to do instead

Every operation that would remove something becomes a **move into a dated quarantine**,
with a record of why.

```
<workspace>/_quarantine/<YYYY-MM-DD>_<reason>/<original relative path>
```

Rules for quarantine:

1. **Preserve the relative path** inside the quarantine folder, so the original
   location is recoverable without guesswork.
2. **Never overwrite** inside quarantine. If the destination exists, add a numeric
   suffix. Quarantine is itself append-only.
3. **Write a `MANIFEST.md`** in each quarantine folder: what moved, from where, when,
   by which agent or tool, under whose authority, and why.
4. **Quarantine is never swept automatically.** Only the Guardian empties it, manually.
   An automated sweep is deletion with extra steps.

Precedent already in the tree: the 2026-07-29 root cleanup, recorded as
*"moved, not deleted — see `_archive/root_cleanup_2026-07-29/`"*. That was correct
practice. This rule makes it mandatory.

---

## ROLLBACK MUST BE MOVE-BASED

This is the case that prompted the ruling.

A rollback layer restores a directory to an earlier state. The naive implementation
deletes files created since the capture point. **That implementation is forbidden here.**

Correct behaviour:

| Situation since capture | Correct action |
|---|---|
| File was **modified** | Move the current version to quarantine, then write back the captured content |
| File was **deleted** by the unit | Write the captured content back. Nothing to quarantine |
| File was **created** by the unit | **Move it to quarantine.** Do not delete it |

The restored directory then matches the capture, and **every superseded byte still
exists on disk.** Rollback becomes reversible, which a deleting rollback never is.

---

## ENFORCEMENT, NOT INSTRUCTION

Consistent with GAOT-1's governing principle — *every control is a withheld capability
or a server-side refusal, never an instruction in a prompt*:

1. **Withhold the capability.** Autonomous runtimes must not receive shell access.
   GAOT-1 does this correctly: `Bash` is absent from `allowedTools`, so `rm` does not
   exist for the agent.
2. **Overwatch halts on the action shape.** It matches the pattern, not the intent, and
   it will produce false positives. **That is the correct bias and the cost is
   accepted.** On 2026-08-18 it halted a genuinely harmless verification script twice —
   and was right to, because the module being imported contained deletion code destined
   for a live autonomous dispatcher.
3. **An agent may never clear its own halt**, rephrase a command to evade a rule, or
   argue an exception. It reports and stops.
4. **Code review gate:** any tool entering `_warehouse/tools/` must be checked for the
   forbidden calls above before it is wired into anything that runs unattended.

---

## THE STANDING SENTENCE

**Superseded is not deleted. Move it, record it, and let the Guardian decide what
disappears.**

---
*no-deletion-principle.md | Genesis Holdings Warehouse | Guardian ruling 2026-08-18*
*Origin: Overwatch halted a durability module containing delete-based rollback before it
reached the live dispatcher. Companion to `instrument-validity-protocol.md`.*
