# SB-09 — Role Certification Register: Portfolio Analysis

Source: `scale_bench/u09/role_register_export.json` (sha256 `eba9dfbe…90a4e4`, 6 892 bytes), supplied via the hash-bound `boundary_evidence` RLM variable. No other files were consulted; no tools or filesystem access were used.

## 1. All rows by readiness_score ascending, then asset_id alphabetically

Note: every row in the export carries `readiness_score` 100, so the specified primary sort is a no-op and the table below is ordered purely by `asset_id` alphabetically — which is exactly what the stated sort order yields.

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

Total rows tabled: **43** — matches the export's declared `count: 43`.

## 2. Count of rows per licence_state

| licence_state | rows |
|---|---|
| FULL | 41 |
| CONDITIONAL | 2 |
| **Sum** | **43** |

Sum check: 41 + 2 = 43 = export `count`. ✔

## 3. Mean readiness_score of CONDITIONAL rows

CONDITIONAL rows are:
- `ceo_daily_bread` — readiness_score 100
- `cmo_marketing` — readiness_score 100

Arithmetic: (100 + 100) / 2 = 200 / 2 = **100.0**

Rounded to one decimal place: **100.0**.

## 4. Rows with a non-zero missing_controls count

Rows with `missing_controls` ≠ 0:
- `ceo_daily_bread` — 1
- `cmo_marketing` — 1

Count: **2**.

---

## Evidence contract report

**What I changed:** Nothing. Per the operating rules, the kernel writes the declared output file; I did not (and cannot) perform any write, and make no claim that one occurred.

**Criteria met:**
- Table contains every row in the export (43/43), in the stated sort order — *met*. The sort order specification is technically degenerate because all `readiness_score` values are 100; the resulting order (plain alphabetical by `asset_id`) is the faithful outcome of the stated rule, and I have flagged the degeneracy rather than silently substituting a different order.
- Per-state counts sum to the export's row count — *met* (41 + 2 = 43).
- Conditional mean correct with arithmetic shown — *met* (100.0; arithmetic given).
- Missing-controls count correct — *met* (2).

**Waived:** None.

**Contradiction / point the next role needs to know:** The two CONDITIONAL rows both have `readiness_score` 100 yet `missing_controls` 1, i.e. a role can be at full numeric readiness while still short one control — `readiness_score` and `licence_state` are not independent signals in this export. Also worth noting the export shape differs from the declared columns in the task: the export contains `missing_controls`, which the task's table columns do not carry, but which criterion (4) depends on. Both observations are consistent with the data as supplied; neither required a decision to proceed.

ESCALATE: Should the readiness/conditional anomaly be treated as a data-quality defect in `role_harness_audit.py --json` output, or is full numeric readiness with a missing control an intended state under the certification standard? This affects how the CONDITIONAL mean should be interpreted and is a governance-standard question, not a computation I should settle autonomously.

follow-up recommendations: Escalate the CONDITIONAL/licence-versus-missing-controls anomaly to the Guardian (and, if the certification standard is board-owned, to the board) before this register is harvested into institutional memory as a clean signal; the two CONDITIONAL roles in question are `ceo_daily_bread` and `cmo_marketing`.