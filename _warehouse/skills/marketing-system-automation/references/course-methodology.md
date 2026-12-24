# Claude Code Marketing Course Methodology

Source video: Nick Saraev, "CLAUDE CODE MARKETING FULL COURSE (6 HOURS)", YouTube, uploaded 2026-08-08, video ID `yulWjh3rq28`.

Local extraction: `_tmp/marketing_video/yulWjh3rq28.en.vtt` and `_tmp/marketing_video/yulWjh3rq28.info.json`.

## Chapter Map Used

- 00:47:17: five marketing functions framework
- 01:03:06: prompts vs skills vs loops vs cloud routines
- 01:15:23: top of funnel, automating ad creative
- 01:42:53: building the ad creative skill
- 02:35:08: AI video creative
- 02:59:15: turning builds into repeatable skills
- 03:11:12: personalized copy, newsletters
- 03:43:01: personalized copy, cold email and fuzzy variables
- 04:06:22: speed-to-lead via email, SMS, and voice
- 04:36:37: data collection, tracking, and dashboards
- 05:09:55: automated follow-ups
- 05:35:45: maintenance and advanced tips
- 06:01:35: when not to automate

## Exact Operating Method

### 1. Frame the business pipeline

Treat the business as a pipeline:

`Marketing -> Sales transformation -> Fulfillment -> Administration`

The marketing course focuses mainly on marketing plus the acquisition edge of sales. The goal is not to make impressive automations. The goal is to improve an economically valuable constraint in the route from stranger to revenue.

### 2. Use RACE to choose the target

Use RACE:

- Reach: get seen, grow impressions/views/awareness.
- Acquire: convert attention into intent, opt-ins, form fills, bookings, signups.
- Close: convert intent into money.
- Expand: grow retention and lifetime value.

For this course, the active marketing zone is Reach and Acquire. Close/Expand are adjacent and should route to sales/lifecycle ownership.

### 3. Diagnose the bottleneck before building

The whole funnel is constrained by the narrowest step. Do not automate the most exciting function by default.

Diagnosis protocol:

1. Draw the funnel stages and measurable capacity at each stage.
2. Identify the lowest-capacity or highest-leakage stage.
3. Build only the automation that widens that stage.
4. Re-measure before moving to the next function.

If creative supply is not the bottleneck, do not build a creative factory first. If booking response is the bottleneck, build speed-to-lead first.

### 4. Convert work through four automation levels

Every process graduates through four levels:

| Level | Trigger | Best use |
|---|---|---|
| Prompt | Human types/runs it | Exploration and first build |
| Skill | Human invokes saved process | Repeat tasks still needing human loop |
| Loop | Local scheduled run | Monitoring, scraping, recurring checks |
| Cloud routine | Cloud schedule, API, webhook, or event | Stable daily production |

Promotion rule: if you say the same thing more than once, evaluate whether it should become a skill. If the skill runs reliably, evaluate whether it should become a loop. If the loop is stable and organizationally useful, move it to a cloud routine.

### 5. Keep process design and evaluation human-owned

The course warns against letting AI invent the process, execute it, and judge the output. That multiplies failure probability across steps.

Use this division:

- Human owns: process selection, bottleneck choice, SOP design, quality judgment, claims approval, send/spend decision.
- AI owns: repeated middle work, variant generation, enrichment, formatting, API actions inside an approved boundary.

The goal is more shots on goal, not perfect autonomous judgment.

## Five Function Recipes

### Function 1: Creative generation

Purpose: widen Reach when creative supply is the bottleneck.

Recipe:

1. Choose an existing creative process before using AI.
2. Gather proven ad examples from an ad library, brand archive, or competitor/category scan.
3. Save the best formats as templates, for example screenshots in an `ad_formats` folder.
4. Define offer/product variables: product, audience, desired action, proof, benefits, constraints, brand tokens.
5. Ask the model to extract the format into a reusable template spec.
6. Generate a preview, often as HTML or a static image template, before spending on image/video models.
7. Generate variants by combining template x copy x visual style x product/offer variables.
8. Use cheap deterministic rendering where possible; use image/video models for assets or full creative only when needed.
9. Review variants manually. Select winners, reject bad outputs, and feed failures back into the template.
10. Convert the prompt into a skill.
11. Run the skill repeatedly until failures are rare.
12. Schedule as a loop for daily/weekly batches.
13. Promote to cloud routine only after it is stable and has logging.

Design overlap:

- Design owns brand style, visual template integrity, typography, composition, and creative quality gate.
- Paid media owns angle, audience, channel fit, quantity, test plan, and performance readout.

### Creative video extension

Purpose: extend creative generation into video ads once the static pipeline works.

Recipe:

1. Start from the same template and offer logic as static ads.
2. Generate hero frames or product frames first.
3. Generate multiple scripts, hooks, and shot prompts.
4. Confirm before spending video credits or external model budget.
5. Generate multiple variants because video generation failure/variance is expected.
6. Review start/mid/end frames and full motion, not only job status.
7. Turn the successful pipeline into a reusable skill, then loop/routine.

Genesis note: run `_warehouse/skills/creative-quality-gate/SKILL.md`, including the film addendum, before accepting video output.

### Function 2: Personalized copy

Purpose: improve Reach/Acquire by making email, newsletter, and cold outreach feel specific without manual personalization for every recipient.

Core concept: turn hard variables into fuzzy variables.

- Hard variables: first name, company, city, title, industry, form answer.
- Fuzzy variables: short plausible reason they signed up, paraphrased challenge, why a resource is useful for them, thing in common, company-specific hook, prospect-specific terminology.

Newsletter recipe:

1. Start with a strong email template.
2. Identify data already collected in the opt-in or mailing-list platform.
3. Replace generic sections with descriptive fuzzy-variable placeholders.
4. Use AI to fill those variables from subscriber data.
5. Write the variables into custom fields in the email platform.
6. Send the existing broadcast only to the enriched subscriber set.
7. Convert into a skill.
8. Run daily as a loop/routine against new subscribers.

Cold email recipe:

1. Start from a working cold email template.
2. Mark fuzzy variables in double curly braces.
3. Provide lead data plus sender context that can be used for real similarity matching.
4. Generate a small batch and review for quality.
5. Add the fuzzy-variable columns to the lead sheet/CSV.
6. Trim superfluous lead fields before uploading to the sending tool.
7. Optionally connect a scraper such as Apify through API/MCP.
8. Scrape a small lead batch, sample-check ICP fit, and retry if quality is below threshold.
9. Enrich the lead list and import into the outbound platform.

Quality rules:

- Do not invent numbers.
- Do not use fake case studies.
- Do not imply research that was not performed.
- Do not send without deliverability, consent, and jurisdiction review where applicable.

### Function 3: Speed-to-lead

Purpose: improve Acquire by capitalizing on intent immediately after a form fill, email, call, or SMS.

Recipe:

1. Define the intent trigger: form fill, ad lead, website form, inbound email, SMS, call.
2. Capture useful fields with minimum friction.
3. Trigger within seconds, preferably 5 to 30 seconds.
4. Send a personalized email from the form data.
5. Send a short SMS where compliant and configured.
6. Optionally initiate voice/call merge through a call platform.
7. Include the immediate next step, for example "we will call you in the next five minutes."
8. Record disposition: reached, no answer, voicemail, asked for later, booked, bad fit, stop.
9. Push result to CRM.
10. Schedule follow-up if not booked or closed.

Implementation options:

- Email polling every minute is acceptable for a local prototype.
- Webhook/API trigger is better for production.
- SMS requires platform setup, sender verification, and compliance.
- Call merge should be used carefully because it touches relationship-sensitive interaction.

### Function 4: Data collection, tracking, and dashboards

Purpose: create a truth layer for decisions and client/internal reporting.

Recipe:

1. Assemble the data before designing the dashboard.
2. Include relevant sources: ad platforms, GA4/analytics, CRM, Stripe/revenue, email stats, call tracking, budget pacing, backlinks, activity logs.
3. Ask the model to inspect schemas and identify logical joins.
4. Scaffold a database or structured data folder.
5. Get the data onto the page first.
6. Only then skin/design the dashboard.
7. Create views such as overview, acquisition, traffic, pipeline, channel analysis, client health, alert feed, and rep/performance tables.
8. Add alerts for anomalies, for example lead flow far below normal.
9. Build ingestion so the dashboard refreshes without manual copy/paste.
10. Optionally add an AI query layer on top of the dashboard.

Design overlap:

- Marketing analytics owns the data model, metrics, source definitions, and dashboard truth.
- Design owns information hierarchy, visual density, state clarity, and render verification.

### Function 5: Automated follow-ups

Purpose: improve Acquire/Close handoff by ensuring leads or accounts are followed up consistently without ignoring human signals.

Recipe:

1. Query CRM for leads/tasks that meet a follow-up condition: late, stale, missing information, invoice outstanding, no response, scheduled later.
2. Retrieve email/conversation history.
3. Check exclusion signals before drafting: stop request, dispute, recent response, no email address, already handled, wrong status.
4. Choose the appropriate template.
5. Fill fields from CRM and conversation context.
6. Send or queue for approval depending on risk.
7. Update CRM with action taken, timestamp, and disposition.
8. Schedule next follow-up or stop condition.

Never send when the user has said to stop, when the matter is disputed, or when the relationship context is unclear.

## Maintenance Standard

Every loop/routine needs observability:

1. Add error logging before relying on the automation.
2. Send errors to a visible channel or dashboard.
3. Include routine name, timestamp, failure step, error text, and likely owner/action.
4. Alert when the same error repeats three times.
5. Log enough context for a human to repair the routine.

## When Not To Automate

Automate:

- Data entry
- First-draft copy
- Variant generation
- Enrichment
- Monitoring
- Scheduling support
- Dashboard refreshes

Do not automate:

- Bad processes
- Relationship ownership
- Sensitive client/prospect conversations end-to-end
- Final approval of public claims
- Spend/budget decisions
- Anything that would make a person feel handled rather than helped

The practical rule: automate up to the relationship-sensitive moment, then keep a human present.

## Genesis Ownership Map

| System part | Genesis role |
|---|---|
| Overall orchestration and phase gate | `cmo_marketing` |
| Bottleneck diagnosis and funnel sequencing | `growth_marketing_lead` |
| Paid/ad creative factory | `performance_paid_media` |
| Brand/creative integrity | `creative_director_brand_strategy`, `web_design_lead`, `brand_graphic_designer` |
| Fuzzy-variable newsletters/cold email/follow-ups | `lifecycle_crm` |
| PR/podcast/newsletter outreach | `pr_comms_lead` |
| Tracking, dashboards, truth layer | `marketing_analytics_ops` |
| Public claims/legal/privacy escalation | `legal_counsel`, Guardian |
| Production infrastructure/security | `senior_developer` |
