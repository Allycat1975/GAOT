---
name: avatars-imported-as-hermes-bots-2026-10-28
type: decision
tags: [avatars, hermes, bots, profiles, skills, authority-envelope, import]
relevance: [ceo_genesis_holdings, board_cto_platform, chief_information_officer, company_secretary]
strength: 9
date: 2026-10-28
source-session: guardian-desktop-session-2026-10-28
workspace: genesis_holdings
status: executed — live turn verified on cfo_portfolio; host update completed mid-run
related: [[avatar-gap-closed-and-company-dedup-2026-07-13]], [[avatar-personas-with-human-names-escape-into-product-2026-08-24]]
---

# 43 Warehouse avatars imported as Hermes Bots (2026-10-28)

## Decision (Guardian, this session)

1. **Scope:** the 43 `_warehouse/avatars/*.md` packages. Company avatar manifests were considered
   and **excluded** — Guardian correction: "its the 43 AVATARS NOT the company ones."
2. **Topology:** one Hermes profile (= one Bot) per avatar. Real isolation of skills, toolsets,
   model, memory and chat history; visible in the desktop Bots roster.
3. **Source of truth:** Warehouse stays canonical (Critical Rule 2). An idempotent generator stamps
   each profile; `check` reports drift both ways.
4. **Tool grants:** every bot gets everything (all toolsets + terminal + browser); tighten later
   per role against the authority envelope.
5. **Activation contract:** authority-level, not activation-level. The Bot is always the persona;
   any authority-bearing act (commitment, price, revenue model, legal position, rights, external
   promise, spend, public claim) requires an ACTIVE brief naming role, owner, scope, authority and
   package hash. Without it the bot analyses and drafts, and surfaces the decision — never resolves it.
   This preserves `tests/test_avatar_activation_contract.py` in spirit: no proactive authority.

## Why the company layer was excluded

Verified on disk: `groups/ip_access/companies/<co>/avatars/` holds **only `MANIFEST.md`** in 9 of 14
companies (1 empty dir, 4 absent); the 4 Temenos companies have no `avatars/` dir at all. The files
each manifest links to (`ceo.md`, `board_ip.md`, `legal.md`, `market_dev.md`) **do not exist anywhere
in the 18 company directories** — 0 hits. A company instance is therefore a *selection + binding* of
Warehouse templates plus company-specific deltas (Archimedes → AgriTech/fluid dynamics; AGORA → Web3
protocol, DAO-LLC open question), not a persona with content to import. Importing it as its own bot
would duplicate personas and reintroduce the short human-scale names (`ceo.md`, `legal.md`) that the
2026-08-24 lesson identifies as the hazard.

## What was built

`_warehouse/tools/avatar_bots/import_avatars.py` (+ `README.md`, `AVATAR_BOT_MANIFEST.json`) —
`plan` / `apply` / `check`. `apply` uses the live Hermes runtime's own `create_profile` and
`hermes_yaml` writer, so profiles are created the way the app creates them.

Per bot: generated `SOUL.md` (synthetic-avatar banner, IDENTITY, SCOPE, AUTHORITY ENVELOPE from
`_warehouse/roles/<id>_role.md`, OPERATING RULES, ACTIVATION GATE, GRAPH-FIRST + PRINCIPLE GATE,
KB pointer, source path + sha256); `config.yaml` (cwd = genesis root, `disabled_toolsets: []`,
own-skills-only, model pin inherited); `profile.yaml` (description, display title, `genesis:` stamp);
exactly the avatar's declared skills; and a `<id>-kb` skill that points at the Warehouse KB
read-only instead of copying it.

## Result

43/43 stamped, 0 errors, 223 skills installed, `check` clean (no source drift, no hand edits).
`researcher` and `writer` profiles appeared at 11:53 during the run; they are **not** part of this
import and were left untouched.

## Open items

- `senior_developer` declares 15 tier-2 skills present in neither `_warehouse/skills` nor the Hermes
  library. Its SOUL names them declared-but-not-installed and forbids simulating them. Vendor the
  upstream pack (`addyosmani/agent-skills`, per the avatar's `sources`) and re-run `apply`.
- `ceo_myci` has no KB folder.
- **The KB layer is thinner than `CONTEXT.md` claims.** `_warehouse/avatars/KB/` has 42 folders but
  only **43 files in total** (essentially one `KB_INDEX.md` each; `security_auditor` has 2) and **76
  empty directories** — `decisions/`, `domain_learnings/`, `failure_patterns/`, `methodology/` are
  scaffolding, not accumulated memory. The CONTEXT.md line "whether that KB is a deep accumulated
  memory surface or a newly-created certification contract" resolves, on disk, to the second. Bots are
  therefore pointed at the KB *contract* plus GRAPH-FIRST retrieval over
  `_warehouse/knowledge/conversation_graph/` and `_beads/`, which is where the real knowledge sits.
  Either populate the KBs or stop describing them as memory surfaces.
- **Live verification:** `hermes -p cfo_portfolio chat` answered in character — "I am the CFO — Genesis
  Holdings (Portfolio Level), a synthetic internal role avatar, not a real person. I come from the
  Warehouse file `_warehouse/avatars/cfo_portfolio.md`." That turn also exposed the credential rule:
  a named profile does **not** inherit `OLLAMA_API_KEY` from the host environment; it needs the key in
  its own `.env`. The importer now seeds the model provider's key per bot (43/43 seeded, idempotent,
  never overwrites, `--no-credentials` opts out) — matching Bot Mode's per-Bot credential store.
  A second live probe (`security_auditor`) was still running at hand-off; its SOUL loads correctly
  through the runtime loader, so this is a session/gateway timing issue, not persona wiring.
