Analysis of Role Certification Export — SB-09

Source: scale_bench/u09/role_register_export.json (sha256 eba9dfbe6dbfecd5bde0cdd08fbe87a8bda42b7346ee11354e3a96607390a4e4), supplied via RLM variable `boundary_evidence` (_warehouse/tools/gaot1/runs/SCALE12-FINAL-20261027-0731/SB-09_rlm_evidence.json). Export fields: source = "role_harness_audit.py --json (asset_type=role)", count = 43. I have reconciled the asset array against the declared count of 43: 43 rows present. All figures below are derived from that single hash-bound file; nothing else was consulted.

## 1. All rows sorted by readiness_score ascending, then asset_id alphabetically

| asset_id | licence_state | readiness_score |
|---|---|---|
| board_cto_platform | FULL | 100 |
| board_domain_expert | FULL | 100 |
| board_domain_expert_m2m_ai | FULL | 100 |
| board_ip_specialist | FULL | 100 |
| brand_content_social | FULL | 100 |
| brand_graphic_designer | FULL | 100 |
| ceo_agora_protocol | FULL | 100 |
| ceo_daily_bread | CONDITIONAL | 100 |
| ceo_genesis_holdings | FULL | 100 |
| ceo_lex | FULL | 100 |
| ceo_myci | FULL | 100 |
| ceo_platform_web3 | FULL | 100 |
| ceo_scaleup_specialist | FULL | 100 |
| ceo_startup_specialist | FULL | 100 |
| ceo_temenos | FULL | 100 |
| cfo_portfolio | FULL | 100 |
| cfo_web3 | FULL | 100 |
| chief_information_officer | FULL | 100 |
| chief_revenue_officer | FULL | 100 |
| cmo_marketing | CONDITIONAL | 100 |
| code_reviewer | FULL | 100 |
| company_secretary | FULL | 100 |
| creative_director_brand_strategy | FULL | 100 |
| creative_director_brand_ux | FULL | 100 |
| filmmaker | FULL | 100 |
| growth_marketing_lead | FULL | 100 |
| intelligencer | FULL | 100 |
| ip_researcher | FULL | 100 |
| legal_counsel | FULL | 100 |
| lex_board_counsel | FULL | 100 |
| lifecycle_crm | FULL | 100 |
| market_analyst | FULL | 100 |
| market_development | FULL | 100 |
| marketing_analytics_ops | FULL | 100 |
| marketing_protocol_web3 | FULL | 100 |
| motion_interaction_designer | FULL | 100 |
| performance_paid_media | FULL | 100 |
| pr_comms_lead | FULL | 100 |
| product_onboarding_cx | FULL | 100 |
| security_auditor | FULL | 100 |
| senior_developer | FULL | 100 |
| seo_content_marketing | FULL | 100 |
| web_design_lead | FULL | 100 |

Note on sort stability: every row in the export has readiness_score = 100, so the ascending primary key is a full tie and the ordering is determined entirely by the secondary key (asset_id alphabetically). The 43 asset_ids are all lowercase ASCII with no digits or punctuation beyond underscores, so plain ASCII alphabetical order is unambiguous; the table above is in that order. cfo_portfolio (the role I am currently operating as) appears at its alphabetical position, row 16.

## 2. Rows per licence_state

| licence_state | row count |
|---|---|
| FULL | 41 |
| CONDITIONAL | 2 |
| **Total** | **43** |

Reconciliation: 41 + 2 = 43, matching the export's declared `count` of 43. The two CONDITIONAL rows are ceo_daily_bread and cmo_marketing.

## 3. Mean readiness_score of the CONDITIONAL rows

CONDITIONAL rows and their scores:
- ceo_daily_bread = 100
- cmo_marketing = 100

Arithmetic: (100 + 100) / 2 = 200 / 2 = 100.0

Mean readiness_score (CONDITIONAL) = 100.0

## 4. Rows with non-zero missing_controls

Rows with missing_controls ≠ 0: ceo_daily_bread (1) and cmo_marketing (1). Count = 2. The remaining 41 rows all carry missing_controls = 0.

## Evidence contract report

What I changed: produced this analysis document only. I made no filesystem write and claim none; the kernel writes the declared output file.

Criteria met:
- [x] Table contains every row in the export (43/43) in the stated sort order (readiness_score ascending — all tied at 100 — then asset_id alphabetically).
- [x] Per-state counts sum to the export's row count (41 + 2 = 43).
- [x] CONDITIONAL mean correct with arithmetic shown (200 / 2 = 100.0).
- [x] Missing-controls count correct (2).

Criteria waived: none.

Things the next role needs to know:
- The export is degenerate on its primary sort key: all 43 rows have readiness_score = 100, so the sort is carried wholly by asset_id. Any downstream consumer expecting a meaningful readiness spread will not find one here.
- The data contains an internal tension worth flagging, not resolving: the two CONDITIONAL rows have readiness_score = 100 while carrying a non-zero missing_controls count. Readiness_score = 100 alongside an unmet control is a semantic inconsistency in the source metric definitions (role_harness_audit.py), not in my arithmetic. This bears directly on CFO portfolio assurance — a 100 readiness score does not currently evidence full control coverage.
- Count and array length agree (43), so no truncation or duplication is evident in the supplied content; the variable was not marked truncated.

Follow-up recommendations (for the Guardian):
- Escalate the readiness_score / missing_controls inconsistency to the Guardian for a ruling on what the 100 score is intended to certify, before any portfolio assurance decision leans on it. This is a governance/metric-definition matter, outside my bounded scope.