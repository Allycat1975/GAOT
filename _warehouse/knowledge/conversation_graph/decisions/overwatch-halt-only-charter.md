---
name: overwatch-halt-only-charter
type: decision
tags: [overwatch, governance, separation-of-duties, company-secretary, halt-only, security, code-d2]
relevance: [company-secretary, ceo-genesis-holdings, board-cto-platform, security-auditor, legal-counsel]
strength: 10
date: 2026-07-15
source-session: f7b8ce58
workspace: genesis_holdings
status: resolved
related: [[secure-coding-standard-v1-ratified]], [[agora-deletion-incident-2026-07-14]], [[overwatch-halted-a-real-rm-rf]]
---

# Overwatch — the observe/flag/halt function that sits outside the Genesis structure

## What the Guardian commissioned (15/07/2026)
An **Overwatch** function that sits *outside* the normal Genesis structure, watches activity across
the whole network continuously, and reports only to the Company Secretary — flagging violations.
Charter filed at
`C:\Users\Laurien\Downloads\genesis_holdings\boards\SECURE_CODING_STANDARD_2026-07-15\03_OVERWATCH_CHARTER.md`.

## The correction that defines it — "Overwatch, not Overdo"
The first draft included a "can intervene" clause. Claude pushed back: independent oversight
reporting to a governance role is textbook separation of duties, but a watcher that *acts on the
world* is exactly how 14/07 repeats itself at larger scale.

**The Guardian's clarification is the charter:** *"It sees the delete attempt, it freezes the entire
network until a human approves."* **Overwatch stops; it never does.**

## The three powers — and only these three
**Observe · Flag · Halt/freeze.** Against an absolute "Overwatch shall NEVER" list: write, delete,
execute, modify, deploy, or act. The prohibition extends to the halt itself — freeze or pause,
**never kill-with-data-loss**.

- **Halt-only scope is a binding, standing, audited requirement** (Guardian, CODE-D2): the hook can
  only ever return *allow* or *block*, must be technically incapable of executing/writing/acting, and
  its scope is audited.
- **Dual channel:** routine flags → Company Secretary; RED → the Guardian directly.
- **An agent may not clear its own halt.**

## Why this matters
This is the single control whose absence caused the AGORA deletion. It went from ratified to
catching a real violation within the same session — Claude's own `rm -rf` was frozen
([[overwatch-halted-a-real-rm-rf]]).
