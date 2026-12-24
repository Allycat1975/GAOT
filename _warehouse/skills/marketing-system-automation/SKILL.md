---
name: marketing-system-automation
description: "Build, audit, or upgrade AI-assisted marketing systems using the Claude Code marketing course methodology: diagnose the RACE bottleneck, convert proven marketing SOPs from prompts to skills to loops to cloud routines, and implement the five functions of creative generation, personalized copy, speed-to-lead, tracking dashboards, and follow-ups. Use when the CMO, growth, paid media, lifecycle CRM, marketing ops, or design/web team needs a repeatable campaign automation, ad creative factory, dashboard, outreach enrichment flow, or marketing role process."
---

# Marketing System Automation

## Load First

Read `references/course-methodology.md` when a task asks for the video-derived method, a new marketing automation, a role-process upgrade, or a design/creative production overlap.

Also load:
- `_warehouse/processes/marketing-system-automation-standard.md`
- `_warehouse/skills/creative-quality-gate/SKILL.md` for creative, copy, video, dashboard, or public-facing output
- `_warehouse/skills/conversion-copywriter/SKILL.md` for campaign copy
- `_warehouse/skills/premium-web-design/SKILL.md` when the output includes pages, dashboards, or web UI

## Core Method

Start every engagement with bottleneck diagnosis. Use RACE:
- Reach: impressions, views, brand exposure
- Acquire: opt-ins, form fills, meetings, newsletter signups, intent capture
- Close: sales conversion, usually owned by sales
- Expand: retention, upsell, lifetime value, usually owned by sales/customer success

For Genesis marketing work, prioritize Reach and Acquire unless the CMO explicitly scopes a sales/lifecycle collaboration.

## The Five Functions

Implement only the function that relieves the current bottleneck:

| Function | Primary owner | Output |
|---|---|---|
| Creative generation | `performance_paid_media` with Design | Ad/static/video variant factory |
| Personalized copy | `lifecycle_crm`, `seo_content_marketing`, `pr_comms_lead` | Newsletter, cold email, DM, nurture variables |
| Speed-to-lead | `growth_marketing_lead` with CRM/ops | Triggered email/SMS/voice response |
| Tracking and dashboards | `marketing_analytics_ops` with Design | Multi-source data model and dashboard |
| Follow-ups | `lifecycle_crm` with sales/ops | CRM-driven email/SMS follow-up flow |

## Automation Ladder

Use the same promotion path for every function:

1. Prompt: run the process manually while the SOP is still being discovered.
2. Skill: codify a repeated prompt/process once it is used more than once.
3. Loop: schedule a tested skill locally for monitoring, scraping, or batch checks.
4. Routine: move stable, daily production into a cloud routine with secrets, triggers, and logging.

Do not skip stages. A brittle prompt should not become a routine.

## Build Rules

- Bring an existing human SOP or whiteboarded process. Do not let AI invent the process, execute it, and grade itself.
- Minimize probabilistic steps. Let AI perform the middle task; keep process design and final judgment human-owned.
- Test on small batches before scaling.
- Use human review before any public send, paid spend, client communication, or brand-defining creative.
- Attach error logging to every loop or routine.
- Stop or escalate when the automation touches budget, legal claims, production infrastructure, platform policy, personal data, or relationship-sensitive moments.

## Design Overlap

Use this skill with Design when:
- Building an ad creative factory from proven formats and brand tokens
- Turning a campaign template into static or video variants
- Designing a dashboard after the data model is assembled
- Reviewing generated creative through `creative-quality-gate`

Design owns visual system integrity. Marketing owns bottleneck, offer, audience, and performance readout. Neither role should ship externally without the relevant review gate.

## Deliverable Format

For each automation, produce:

```text
MARKETING SYSTEM SPEC
Source bottleneck:
RACE stage:
Function:
Owner:
Human SOP:
Inputs:
Outputs:
Prompt prototype:
Skill boundary:
Loop trigger:
Routine trigger:
Review gate:
Data/PII constraints:
Error logging:
Scale gate:
```

## Red Lines

- Do not automate a bad or unproven process.
- Do not automate client/prospect relationships end-to-end.
- Do not send outreach that contains unsubstantiated numbers, fake case studies, or unverifiable claims.
- Do not run paid creative without human review and spend approval.
- Do not design dashboards before the data sources and joins are understood.
- Do not create routines without observable error reporting.
