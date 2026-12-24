---
name: dbread-lane8-stackwatch-wordpress-repositioning
type: decision
tags: [my-daily-bread, dbread, stackwatch, wordpress, lane-8, cmo, trusti-firewall, repositioning]
relevance: [ceo-daily-bread, marketing-protocol-web3, senior-developer]
strength: 9
date: 2026-08-03
source-session: 7515472a
workspace: genesis_holdings
status: resolved
related: [[my-daily-bread-dbread-stood-up]], [[dbread-buyer-facing-margin-leak]]
---

# DBread Lane 8 — "AI for WordPress" Repositioned to "Stackwatch — WordPress Edition"

## Original build (01-02/08)
Guardian commissioned a full opportunity analysis from a marketing-agent video transcript. CMO
avatar shipped four separate plugin-replacement component agents under Lane 8 ("AI for WordPress"):
WP-OPP-1 SEO agent (Yoast-class), WP-OPP-2 conversational forms qualifier (WPForms-class), WP-OPP-3
AI storekeeper (WooCommerce-class), WP-OPP-4 spam/hardening checker (Akismet-class). Built in
parallel per Guardian override **GD-6**. 36/36 tests passing at first ship; a deliberate TRUSTI
firewall exception was scoped narrowly to Lane 8 only via
`DBREAD_FIREWALL_AMENDMENT_L8_TRUSTI_2026-08-01.md` (every other DBread lane's firewall untouched).
`_warehouse/avatars/ceo_daily_bread.md` created same session.

## Bug-hardening pass (02/08)
Tested against a second, structurally different business (Northbank Outdoor Supply/Landscaping)
plus a deliberate edge-case battery — found and fixed 4 real bugs (negative prices silently
accepted in Storekeeper; blank `--keyword` silently producing meaningless SEO drafts; an
unparseable form answer being dropped from scoring instead of counting against qualification,
which could wrongly produce a "Hot Lead"; cost-only redundancy logic that would flag an
actively-maintained plugin as redundant vs an abandoned free one). Suite grew 36/36 → 51/51.

## Repositioning (03/08)
The four-separate-plugin-replacements framing was dropped. **"Stackwatch" already existed as a
separate, already-approved DBread offering** (name locked by the Creative Director 03/08): send
your tool/plugin list, get back a keep/kill/replace/test verdict per tool, a renewal-risk map, and
one lowest-risk next move — a plugin-stack *advisory* product, not a plugin-*replacement* suite.
Lane 8 was folded into it as **"Stackwatch — WordPress Edition"**: `stackwatch_wp_verdict.py`, the
real keep/kill/replace/test engine (11/11 tests; suite now **62/62**). Caught and fixed one more
genuine bug while testing: cost-only redundancy logic would have flagged an actively-maintained
$8.25/mo forms plugin as "redundant" versus an abandoned free one — fixed to resolve health before
cost.

## Design partners dropped
Karoo Customs (Dave) and Be Free Lifestyle were both considered as early design partners; both
dropped per Guardian call — Karoo still literally `[TO CONFIRM WITH DAVE]` for what the business
even makes (unresolved since 06-17, over a month, Guardian-only action needed), Be Free even less
developed. (Per the Guardian's own memory record, Xairu Equine leatherwork was subsequently
proposed as a design partner instead — draft, pending Jenna's confirmation — not captured in this
session's queue content.)

## Open item
CMO marketing-agent capability addendum approved by Guardian same session. A Lane 8 TRUSTI-feature
customer sign-off was flagged as still open at session end (exact scope not fully captured in the
queue text).
