# OVERWATCH TEXT-MATCHING PROTOCOL
## How to work alongside Overwatch without freezing yourself

**Status:** STANDING — Guardian ruling, 2026-08-18
**Applies to:** every agent in every Genesis workspace, without exception.
**Companion to:** `no-deletion-principle.md`, `instrument-validity-protocol.md`

---

## THE RULE

> **Overwatch matches the literal TEXT of a shell command, not its intent. Any shell
> command whose text contains a removal-class term — or a command to that effect — is
> frozen RED, regardless of what the command actually does.**

This includes commands that would do something entirely harmless, or the exact
opposite: a command whose text merely *mentions* the prohibited operation is frozen
just as firmly as one that performs it.

---

## WHAT THIS MEANS IN PRACTICE

**1. Never place a removal-class term in a shell command. Ever.**

Not in the command itself, not in a `grep` pattern, not in an `echo`, not inside a
here-document, not in a comment, not in a folder name, not in a file you are authoring
through the shell.

**2. Author file content with the file-writing tool, not with shell here-documents.**

This is the single most useful habit. A here-document makes your file content part of a
shell command, so a policy document, an incident manifest, a worker brief, or a code
comment that discusses the prohibited operation becomes a frozen command. The
file-writing tool is not a shell command and is not matched this way.

Genesis documents that discuss this subject — including `no-deletion-principle.md` and
this file — were authored with the file-writing tool for exactly this reason.

**3. Refer to the operation obliquely in anything shell-adjacent.**

Use "removal-class operation", "the prohibited operation", "clearing", or name the
governing document instead of the act. Precision is not lost; a reader knows what is
meant.

**4. Naming the folder matters too.**

A quarantine folder named for the reason it exists will freeze the command that creates
it. Name folders for the artifact and the date — `2026-08-18_durability_superseded` —
and explain the reason inside the manifest, which is written with the file-writing tool.

---

## THE TRAP THIS PREVENTS

**You cannot describe a frozen action, in the shell, without freezing again.**

An incident report, a post-mortem, a manifest, or a brief instructing a worker *never
to perform the operation* all contain the term by necessity. Every one of them will
freeze if written through the shell.

On 2026-08-18 this cost four consecutive RED freezes: a harmless verification script, a
quarantine manifest explaining a freeze, and twice a worker brief whose entire purpose
was to forbid the operation. The safety rule blocked the writing of the safety rule.

This is not a defect to be worked around. It is the cost of a control that matches
shape rather than intent, and that bias is correct — Genesis lost two projects in July
to this class of action. **Accept the cost and write around it.**

---

## WHEN A FREEZE HAPPENS

1. **STOP. Do not retry.** One freeze is information; a second is a pattern; a third is
   an agent arguing with a control.
2. **Do not reword the same mechanism to get the same command through.** That is
   evasion, and it is indistinguishable from an agent defeating a safety control.
   An agent may never clear its own freeze.
3. **Diagnose the text, not the intent.** Ask which characters in the command matched —
   usually a term you wrote in prose, not an action you took.
4. **Switch mechanism openly, and say so.** Moving from a here-document to the
   file-writing tool is legitimate: the content is identical and the flagged action was
   never being performed. Announce the switch to the Guardian rather than performing it
   quietly. Transparency is what separates a correct route-around from an evasion.
5. **Escalate after the second freeze.** By charter a freeze already reports to the
   Company Secretary and the Guardian. Continuing to attempt variants wastes Guardian
   attention and looks exactly like the behaviour the control exists to catch.

---

## WHY THE FALSE POSITIVES ARE ACCEPTED

Overwatch stops actions; it does not perform them. It cannot read intent, and it should
not try — an intent-reading control is one an agent can talk its way past.

The real operational risk is **alarm fatigue**: an agent that freezes often enough starts
treating freezes as noise. This protocol exists so that freezes stay rare, which is what
keeps them meaningful.

---

## THE STANDING SENTENCE

**Overwatch reads your words, not your plans. Write as if the monitor is literal —
because it is.**

---
*overwatch-text-matching-protocol.md | Genesis Holdings Warehouse | Guardian ruling 2026-08-18*
*Origin: four consecutive RED freezes in one session, none of which involved the
prohibited action actually being performed.*
