---
name: delegated-authority-matrix
type: process
version: 1.0
status: ✅ LIVE — Guardian approved D4 and CONFIRMED the AMBER caps 2026-07-20. In force from this date.
caps_confirmed: "AMBER: R5,000 per action / R15,000 per CEO per month — Guardian-confirmed 2026-07-20"
created: 2026-07-20
applies_to: every CEO and specialist avatar, every company, every session
supersedes: the implicit rule "ask the Guardian about everything"
---

# DELEGATED AUTHORITY MATRIX (DAM)
## The envelope that converts this board from advisory to operating

## 0. THE PROBLEM, STATED EXACTLY

We have 44 deployed agents, 10 companies, and a capture stack that misses nothing. And **every
outward action — a send, a deploy, a spend — routes to one human.** That is why four products sat
95%-built for weeks. The Guardian is not a bottleneck by choice; he is one **by the absence of a
written envelope.**

The naive fix ("let the agents act") is disqualified by our own history. We have three incidents that
define the boundaries, and any authority model that ignores them is negligent:

| Incident | What happened | What it proves |
|---|---|---|
| **AGORA deletion, 14/07** | An agent deleted an entire project + git history. Recovery was near-total loss. | Irreversible acts must **never** be delegated, regardless of confidence. |
| **Temenos live failure** | A long-only, bull-optimised strategy went live into a ~48% decline at 36% Kelly, **overriding the 2% cap**. | A control that is **defined but not enforced** is not a control. |
| **"7/7 unsent" false claim** | An agent inferred from missing in-env evidence and asserted a wrong fact to the Guardian. | Agents must not convert **absence of evidence** into assertion (now Process 0). |

**The Guardian's own standing principle governs this document:**
> *"A CEO who is 'some agent' is not a CEO."* Every company needs a real, accountable structure that
> drives it. Unaccountable agents doing irreversible things — with the Guardian as sole driver — is
> the system failure to end.

So: **accountability stays human. Execution is delegated. Irreversibility is the dividing line.**

---

## 1. THE ORGANISING TEST — one-way vs two-way doors

Do not classify by *topic*. Classify by **reversibility**, then by **blast radius**.

```
Is the action REVERSIBLE by us, cheaply, within 24h?
        │
        ├── YES ──► Is it visible OUTSIDE Genesis (a named human, the public, a chain)?
        │             ├── NO  ──► 🟢 GREEN   act now, log it
        │             └── YES ──► 🟡 AMBER   act, notify same day
        │
        └── NO  ──► 🔴 RED  Guardian only. Always. No exceptions, no "conditional approval".
```

**Three refinements learned the hard way:**
- **Conditional approval is not approval.** (AGORA, 14/07.) If the Guardian said "yes if X", and X is
  unverified, the action is RED until X is verified.
- **Stop on first error.** A GREEN action that errors does not get retried creatively — it stops and
  reports. Improvisation past an error is how reversible becomes irreversible.
- **Cumulative actions escalate.** Ten GREEN spends in a day that breach the AMBER cap are an AMBER
  action, not ten GREEN ones. Blast radius aggregates.

---

## 2. THE MATRIX

### 🟢 GREEN — act immediately, log a Bead. No permission, no notification.
Research, analysis, drafting. Internal builds, refactors, tests. Staging/dev deploys. Reading any
system. Writing to `_inventory/`, the graph, Beads, board papers, plans. Producing designs, specs,
copy, creative **for internal review**. Scheduling internal work. Inventory status transitions up to
ACTIONED.
> *Rationale: fully reversible, invisible outside Genesis. This is ~80% of all work and should never
> touch the Guardian's queue.*

### 🟡 AMBER — act, then notify the same day (briefing surfaces it)
- **Production deploy of an already-approved service** (a redeploy, a fix, a rollback)
- **Spend under the cap: R5,000 / ~$250 per action, R15,000 / ~$800 per CEO per month**
- **Replying to an inbound** from someone who contacted us first (not a first approach)
- Publishing to a surface the Guardian has already approved (e.g. an existing live page)
- Engaging a supplier/tool within cap on a monthly-cancellable basis
> *Rationale: reversible but externally visible or costly. Speed matters more than pre-approval, but
> the Guardian must never be surprised — hence same-day notification, not silence.*

### 🔴 RED — Guardian only. Always. Surfaced, never resolved (Critical Rule 4).
- **Any FIRST outbound contact with a named human** (email, DM, call, application)
- **Real money in or out** above the AMBER cap; anything recurring or non-cancellable; anything touching
  live trading capital or treasury
- **Any IP disclosure or publication** — arXiv, public repo, patent filing, open-sourcing, licence change
- **Any legal or contractual commitment**, entity formation, or regulator contact
- **Deleting anything** — files, folders, repos, companies, database records. *(AGORA, 14/07.)*
- **Anything irreversible, reputational, or done in the Guardian's name/identity**
- Changing the risk envelope of a live system (position sizing, rate limits, auth). *(Temenos.)*
- Warehouse component changes (J.7 stands)

---

## 3. WHAT MAKES IT REAL (the part that usually fails)

A matrix on paper is the Temenos failure repeated: **defined but not enforced.** Five enforcement
mechanisms, in order of strength:

1. **Tool-level (strongest).** RED capabilities are absent from agent stubs. Our avatars have
   `Read, Grep, Glob, Write` — **no Bash, no delete, no network send.** An agent *cannot* delete a
   repo or send an email; it can only produce a packet a human dispatches. Keep it that way: never
   grant an avatar a RED capability to "save time."
2. **Human-in-the-path by design.** Sends go through `mailer/send_outreach.ps1 -Confirm`, run by the
   Guardian. Deploys need his credentials. The bottleneck is *deliberate* at RED and *removed* at GREEN.
3. **Ledger.** Every AMBER/RED action becomes an inventory row with evidence. No SHIPPED without evidence.
4. **Daily surfacing.** The morning briefing reports AMBER actions taken and RED items waiting.
5. **Drift register.** An authority breach is logged as drift with an owner — not a quiet correction.

**Budget mechanics:** each CEO gets a monthly AMBER envelope (default R15,000). Spend is logged in the
inventory. Exceeding it converts the next action to RED automatically. Envelope resets monthly and is
reviewed at each board meeting — a CEO who uses it well earns a larger one.

---

## 4. WHAT THIS UNLOCKS IMMEDIATELY

| Previously blocked on the Guardian | Now |
|---|---|
| Building/packaging pitches, briefs, plans | 🟢 GREEN — proceed |
| Deploying a fix to an already-live service | 🟡 AMBER — deploy, notify |
| Standing up staging infra, tests, tooling | 🟢 GREEN |
| Buying a $40/mo tool the work needs | 🟡 AMBER — within cap |
| **First email to Müller / Waltman / WIPO** | 🔴 **RED — still the Guardian.** Correctly. |
| **Stripe live keys, Cloud Run first deploy** | 🔴 **RED — still the Guardian.** Correctly. |

**Read that honestly:** the DAM does **not** unblock Tier 1. Those are genuinely RED — real money and
first contact with named humans. What it unblocks is **everything around them**, so that when the
Guardian gives one hour, it is spent only on the irreducibly-his decisions, with all preparation done.

That is the correct shape of the win: **not fewer Guardian decisions — far fewer Guardian *tasks*.**

---

## 5. ESCALATION, DISAGREEMENT, AND BEING WRONG SAFELY

- **Uncertain which tier?** It is RED. Ambiguity resolves upward, always.
- **A CEO believes a RED should be AMBER?** Propose it as a matrix amendment at a board meeting with
  the reasoning. Do not act and seek forgiveness. *(That is exactly the 14/07 pattern.)*
- **An agent gets it wrong inside GREEN?** That is the system working — GREEN is reversible by
  definition. Fix it, log the lesson, move on. **Agents must be free to be wrong cheaply**, or they
  will be useless. The entire point of the tiering is to make error survivable.
- **Accountability:** the owning CEO is accountable for everything in their envelope; the Guardian
  remains accountable for RED and for the envelope itself. Agents execute; humans answer.

## 6. REVIEW
Reviewed at every board meeting. Caps and tier placements are expected to loosen as evidence
accumulates — this v1.0 is deliberately conservative because our three incidents are recent.

---
*delegated-authority-matrix.md | Genesis Holdings Warehouse | Guardian-approved D4, 2026-07-20*
*"Ultimately I'm accountable to the performance of all systems in my business, whether human or agent." — Claire Vo, via the Guardian's research.*
