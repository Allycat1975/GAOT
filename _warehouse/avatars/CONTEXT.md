# AVATARS — CONTEXT
## Genesis Holdings | Warehouse — Avatar Role Packages
### Layer 3: Subfolder Context | JvC Compliant

---

## PURPOSE

This folder holds the full agent personas ("avatars") deployed across the Genesis System — the
CEOs, board specialists, functional leads, and craft roles that operate on behalf of companies and
the holding itself. Each avatar is a self-contained `.md` file (identity, scope, reporting line,
responsibilities, behaviour rules); most also have a matching knowledge base in `KB/<avatar-name>/`.

Avatars are deployed into `.claude/agents/` via `_warehouse/tools/avatar_deploy/deploy_avatars.ps1`
(see `processes/PROCESS_INDEX.md` tooling table) — this folder is the warehoused source, not the
live deployment.

**Load first:** the avatar file itself for identity/scope, then its `KB/<name>/KB_INDEX.md` (if
present) for domain knowledge before acting in that role.

---

## WHAT'S HERE (verified 2026-07-31)

**41 avatar files**, roughly grouped:

| Group | Avatars |
|---|---|
| Board / governance | `board_cto_platform`, `board_domain_expert`, `board_domain_expert_m2m_ai`, `board_ip_specialist`, `company_secretary`, `legal_counsel`, `lex_board_counsel` |
| Holding & company CEOs | `ceo_genesis_holdings`, `ceo_agora_protocol`, `ceo_lex`, `ceo_platform_web3`, `ceo_temenos`, `ceo_scaleup_specialist`, `ceo_startup_specialist` |
| Finance | `cfo_portfolio`, `cfo_web3` |
| Brand / creative | `creative_director_brand_strategy`, `creative_director_brand_ux`, `brand_content_social`, `brand_graphic_designer`, `filmmaker`, `motion_interaction_designer`, `web_design_lead`, `logo-designer` (see `skills/`, not here) |
| Marketing / growth | `cmo_marketing`, `growth_marketing_lead`, `lifecycle_crm`, `marketing_analytics_ops`, `marketing_protocol_web3`, `performance_paid_media`, `pr_comms_lead`, `seo_content_marketing` |
| Product / delivery | `product_onboarding_cx`, `market_development`, `chief_information_officer`, `intelligencer`, `ip_researcher`, `market_analyst` |
| Engineering | `senior_developer`, `code_reviewer`, `security_auditor` |

`KB/` now contains **41 subfolders**. Every current avatar has a KB contract, whether that KB is a
deep accumulated memory surface or a newly-created certification contract.

---

## ROUTING TABLE

| Task | File | Notes |
|---|---|---|
| Holding-level strategy / Guardian-facing synthesis | `ceo_genesis_holdings.md` | The Guardian's single point of contact per its own charter |
| Brand strategy / FOREST rebrand | `creative_director_brand_strategy.md` + `KB/creative_director_brand_strategy/KB_INDEX.md` | Per root CLAUDE.md routing table |
| Temenos brand / financial-product UX | `creative_director_brand_ux.md` | Per root CLAUDE.md routing table |
| Web3 platform (IP ACCESS/FOREST) CEO decisions | `ceo_platform_web3.md` | |
| Temenos trading-product CEO decisions | `ceo_temenos.md` | |
| LEX (in-house legal) CEO decisions | `ceo_lex.md` | |
| AGORA/SOUK protocol CEO decisions | `ceo_agora_protocol.md` | |
| Security review before deploy | `security_auditor.md` | |
| Code review | `code_reviewer.md` | |
| Any avatar's accumulated domain knowledge | `KB/<avatar_name>/KB_INDEX.md` | Present for every current avatar |

---

## OUTPUT / STRUCTURE RULES

- One avatar = one `.md` file, named `<role_name>.md` (snake_case).
- Each avatar file opens with an IDENTITY section (background, known-for) then ROLE/scope.
- KB folders are named identically to the avatar file (minus `.md`) under `KB/`.
- Every avatar now has a role-package counterpart under `_warehouse/roles/`.
- Deployment to live agents is a separate step (`tools/avatar_deploy/deploy_avatars.ps1`) — editing
  a file here does not automatically update the deployed agent.

---
*CONTEXT.md | `_warehouse/avatars/` | Written 2026-07-29, updated 2026-07-31 | Warehouse now fully paired and fully certified.*
