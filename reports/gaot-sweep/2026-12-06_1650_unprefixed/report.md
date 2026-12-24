# GAOT UI sweep — 2026-12-06_1650_unprefixed

Commit `1795a2d0b` on branch `genesis/mycelium-surface`. Instance: http://127.0.0.1:3198 (throwaway PAPERCLIP_HOME).
Prefix: _none — paths opened unprefixed_. Routes swept: 86. Buttons found: 515.

## Numbers

| measure | count |
| --- | --- |
| routes swept | 86 |
| routes rendered | 86 |
| routes stuck on "Loading…" | 0 |
| routes blank (no text, no controls) | 0 |
| routes showing an error page | 52 |
| routes returning HTTP >= 400 | 0 |
| routes with console/page errors | 83 |
| routes with API responses >= 400 | 83 |
| buttons found | 515 |
| buttons clicked | 496 |
| buttons that errored | 56 |
| buttons excluded as OS dialog/download | 0 |
| buttons with no visible effect | 20 |
| buttons missing on re-visit | 19 |

## Routes that failed to render

_none_

## Routes stuck on "Loading…"

_none_

## Routes that rendered an error page instead of the screen

- `/dashboard` — NOT FOUND (landed http://127.0.0.1:3197/dashboard)
- `/dashboard/live` — NOT FOUND (landed http://127.0.0.1:3197/dashboard/live)
- `/mycelium` — NOT FOUND (landed http://127.0.0.1:3197/mycelium)
- `/timeline` — NOT FOUND (landed http://127.0.0.1:3197/timeline)
- `/org` — NOT FOUND (landed http://127.0.0.1:3197/org)
- `/search` — NOT FOUND (landed http://127.0.0.1:3197/search)
- `/goals` — NOT FOUND (landed http://127.0.0.1:3197/goals)
- `/approvals/pending` — NOT FOUND (landed http://127.0.0.1:3197/approvals/pending)
- `/approvals/all` — NOT FOUND (landed http://127.0.0.1:3197/approvals/all)
- `/activity/runs` — NOT FOUND (landed http://127.0.0.1:3197/activity/runs)
- `/activity/costs` — NOT FOUND (landed http://127.0.0.1:3197/activity/costs)
- `/activity/budgets` — NOT FOUND (landed http://127.0.0.1:3197/activity/budgets)
- `/activity/timeline` — NOT FOUND (landed http://127.0.0.1:3197/activity/timeline)
- `/apps` — NOT FOUND (landed http://127.0.0.1:3197/apps)
- `/apps/byo` — NOT FOUND (landed http://127.0.0.1:3197/apps/byo)
- `/apps/connect` — NOT FOUND (landed http://127.0.0.1:3197/apps/connect)
- `/apps/review` — NOT FOUND (landed http://127.0.0.1:3197/apps/review)
- `/apps/gateways` — NOT FOUND (landed http://127.0.0.1:3197/apps/gateways)
- `/apps/advanced` — NOT FOUND (landed http://127.0.0.1:3197/apps/advanced)
- `/company/settings` — NOT FOUND (landed http://127.0.0.1:3197/company/settings)
- `/company/settings/members` — NOT FOUND (landed http://127.0.0.1:3197/company/settings/members)
- `/company/settings/instance/profile` — NOT FOUND (landed http://127.0.0.1:3197/company/settings/instance/profile)
- `/company/settings/instance/environments` — NOT FOUND (landed http://127.0.0.1:3197/company/settings/instance/environments)
- `/company/settings/instance/experimental` — NOT FOUND (landed http://127.0.0.1:3197/company/settings/instance/experimental)
- `/company/settings/instance/plugins` — NOT FOUND (landed http://127.0.0.1:3197/company/settings/instance/plugins)
- `/company/settings/instance/adapters` — NOT FOUND (landed http://127.0.0.1:3197/company/settings/instance/adapters)
- `/company/settings/secrets` — NOT FOUND (landed http://127.0.0.1:3197/company/settings/secrets)
- `/company/export` — NOT FOUND (landed http://127.0.0.1:3197/company/export)
- `/board-chat` — NOT FOUND (landed http://127.0.0.1:3197/board-chat)
- `/company/settings/instance/access` — NOT FOUND (landed http://127.0.0.1:3197/company/settings/instance/access)
- `/apps/browse` — NOT FOUND (landed http://127.0.0.1:3197/apps/browse)
- `/apps/connections` — NOT FOUND (landed http://127.0.0.1:3197/apps/connections)
- `/apps/vercel-connect` — NOT FOUND (landed http://127.0.0.1:3197/apps/vercel-connect)
- `/apps/attention` — NOT FOUND (landed http://127.0.0.1:3197/apps/attention)
- `/apps/chat/connect` — NOT FOUND (landed http://127.0.0.1:3197/apps/chat/connect)
- `/apps/advanced/gateways` — NOT FOUND (landed http://127.0.0.1:3197/apps/advanced/gateways)
- `/apps/advanced/profiles/new` — NOT FOUND (landed http://127.0.0.1:3197/apps/advanced/profiles/new)
- `/apps/advanced/audit` — NOT FOUND (landed http://127.0.0.1:3197/apps/advanced/audit)
- `/apps/advanced/run-your-own` — NOT FOUND (landed http://127.0.0.1:3197/apps/advanced/run-your-own)
- `/company/settings/environments` — NOT FOUND (landed http://127.0.0.1:3197/company/settings/environments)
- `/company/settings/cloud-upstream` — NOT FOUND (landed http://127.0.0.1:3197/company/settings/cloud-upstream)
- `/company/settings/access` — NOT FOUND (landed http://127.0.0.1:3197/company/settings/access)
- `/company/settings/invites` — NOT FOUND (landed http://127.0.0.1:3197/company/settings/invites)
- `/company/import` — NOT FOUND (landed http://127.0.0.1:3197/company/import)
- `/company/settings/tools` — NOT FOUND (landed http://127.0.0.1:3197/company/settings/tools)
- `/tools` — NOT FOUND (landed http://127.0.0.1:3197/tools)
- `/company/settings/instance` — NOT FOUND (landed http://127.0.0.1:3197/company/settings/instance)
- `/company/settings/instance/general` — NOT FOUND (landed http://127.0.0.1:3197/company/settings/instance/general)
- `/company/settings/instance/heartbeats` — NOT FOUND (landed http://127.0.0.1:3197/company/settings/instance/heartbeats)
- `/inbox/mine` — NOT FOUND (landed http://127.0.0.1:3197/inbox/mine)
- `/inbox/requests` — NOT FOUND (landed http://127.0.0.1:3197/inbox/requests)
- `/design-guide` — NOT FOUND (landed http://127.0.0.1:3197/design-guide)

## Blank routes

_none_

## Routes with console or page errors

- `/` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/dashboard` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/dashboard/live` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/mycelium` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/timeline` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/companies` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/org` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/agents/all` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/agents/new` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/projects` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/workspaces` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/issues` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/search` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/routines` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/cases` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/status` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/review-queue` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/learnings` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/pipelines` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/goals` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/artifacts` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/approvals/pending` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/approvals/all` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/activity` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/activity/runs` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/activity/costs` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/activity/budgets` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/activity/timeline` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/decisions` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/apps` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/apps/byo` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/apps/connect` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/apps/review` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/apps/gateways` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/apps/advanced` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/skills/studio` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/company/settings` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/company/settings/members` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/company/settings/instance/profile` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/company/settings/instance/environments` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/company/settings/instance/experimental` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/company/settings/instance/plugins` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/company/settings/instance/adapters` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/company/settings/secrets` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/company/export` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/board-chat` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/company/settings/instance/access` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/status-cards` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/tasks` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/audit` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/runs` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/costs` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/budgets` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/apps/browse` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/apps/connections` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/apps/vercel-connect` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/apps/attention` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/apps/chat/connect` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/apps/advanced/gateways` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/apps/advanced/profiles/new` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/apps/advanced/audit` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/apps/advanced/run-your-own` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/company/settings/environments` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/company/settings/cloud-upstream` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/company/settings/access` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/company/settings/invites` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/company/import` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/company/settings/tools` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/tools` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/company/settings/instance` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/company/settings/instance/general` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/company/settings/instance/heartbeats` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/skills/studio/new` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/skills` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/issues/all` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/issues/active` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/issues/backlog` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/issues/done` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/issues/recent` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/agents` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/inbox/mine` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/inbox/requests` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/design-guide` — Failed to load resource: the server responded with a status of 404 (Not Found)

## API calls with status >= 400, by route

- `/` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/dashboard` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/dashboard/live` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/mycelium` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/timeline` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/companies` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/org` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/agents/all` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/agents/new` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/projects` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/workspaces` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/issues` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/search` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/routines` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/cases` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/status` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/review-queue` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/learnings` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/pipelines` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/goals` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/artifacts` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/approvals/pending` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/approvals/all` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/activity` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/activity/runs` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/activity/costs` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/activity/budgets` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/activity/timeline` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/decisions` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/apps` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/apps/byo` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/apps/connect` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/apps/review` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/apps/gateways` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/apps/advanced` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/skills/studio` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/company/settings` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/company/settings/members` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/company/settings/instance/profile` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/company/settings/instance/environments` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/company/settings/instance/experimental` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/company/settings/instance/plugins` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/company/settings/instance/adapters` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/company/settings/secrets` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/company/export` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/board-chat` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/company/settings/instance/access` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/status-cards` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/tasks` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/audit` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/runs` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/costs` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/budgets` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/apps/browse` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/apps/connections` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/apps/vercel-connect` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/apps/attention` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/apps/chat/connect` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/apps/advanced/gateways` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/apps/advanced/profiles/new` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/apps/advanced/audit` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/apps/advanced/run-your-own` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/company/settings/environments` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/company/settings/cloud-upstream` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/company/settings/access` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/company/settings/invites` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/company/import` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/company/settings/tools` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/tools` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/company/settings/instance` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/company/settings/instance/general` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/company/settings/instance/heartbeats` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/skills/studio/new` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/skills` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/issues/all` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/issues/active` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/issues/backlog` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/issues/done` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/issues/recent` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/agents` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/inbox/mine` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/inbox/requests` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/design-guide` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals

## Buttons that errored

| route | button | error |
| --- | --- | --- |
| `/` | E E2E Test Company | locator.click: Timeout 3000ms exceeded. |
| `/` | New Task | locator.click: Timeout 3000ms exceeded. |
| `/` | Collapse Work | locator.click: Timeout 3000ms exceeded. |
| `/` | Collapse Org | locator.click: Timeout 3000ms exceeded. |
| `/` | BO Board | locator.click: Timeout 3000ms exceeded. |
| `/` | Create one here | locator.click: Timeout 3000ms exceeded. |
| `/agents/new` | E E2E Test Company | locator.click: Timeout 3000ms exceeded. |
| `/agents/new` | New Task | locator.click: Timeout 3000ms exceeded. |
| `/agents/new` | Collapse Work | locator.click: Timeout 3000ms exceeded. |
| `/agents/new` | Collapse Org | locator.click: Timeout 3000ms exceeded. |
| `/agents/new` | BO Board | locator.click: Timeout 3000ms exceeded. |
| `/workspaces` | E E2E Test Company | locator.click: Timeout 3000ms exceeded. |
| `/workspaces` | New Task | locator.click: Timeout 3000ms exceeded. |
| `/workspaces` | Collapse Work | locator.click: Timeout 3000ms exceeded. |
| `/workspaces` | Collapse Org | locator.click: Timeout 3000ms exceeded. |
| `/workspaces` | BO Board | locator.click: Timeout 3000ms exceeded. |
| `/cases` | E E2E Test Company | locator.click: Timeout 3000ms exceeded. |
| `/cases` | New Task | locator.click: Timeout 3000ms exceeded. |
| `/cases` | Collapse Work | locator.click: Timeout 3000ms exceeded. |
| `/cases` | Collapse Org | locator.click: Timeout 3000ms exceeded. |
| `/cases` | BO Board | locator.click: Timeout 3000ms exceeded. |
| `/status` | E E2E Test Company | locator.click: Timeout 3000ms exceeded. |
| `/status` | Collapse Work | locator.click: Timeout 3000ms exceeded. |
| `/status` | Collapse Org | locator.click: Timeout 3000ms exceeded. |
| `/status` | BO Board | locator.click: Timeout 3000ms exceeded. |
| `/review-queue` | E E2E Test Company | locator.click: Timeout 3000ms exceeded. |
| `/review-queue` | New Task | locator.click: Timeout 3000ms exceeded. |
| `/review-queue` | Collapse Work | locator.click: Timeout 3000ms exceeded. |
| `/review-queue` | Collapse Org | locator.click: Timeout 3000ms exceeded. |
| `/review-queue` | BO Board | locator.click: Timeout 3000ms exceeded. |
| `/learnings` | E E2E Test Company | locator.click: Timeout 3000ms exceeded. |
| `/learnings` | New Task | locator.click: Timeout 3000ms exceeded. |
| `/learnings` | Collapse Work | locator.click: Timeout 3000ms exceeded. |
| `/learnings` | Collapse Org | locator.click: Timeout 3000ms exceeded. |
| `/learnings` | BO Board | locator.click: Timeout 3000ms exceeded. |
| `/pipelines` | E E2E Test Company | locator.click: Timeout 3000ms exceeded. |
| `/pipelines` | New Task | locator.click: Timeout 3000ms exceeded. |
| `/pipelines` | Collapse Work | locator.click: Timeout 3000ms exceeded. |
| `/pipelines` | Collapse Org | locator.click: Timeout 3000ms exceeded. |
| `/pipelines` | BO Board | locator.click: Timeout 3000ms exceeded. |
| `/status-cards` | E E2E Test Company | locator.click: Timeout 3000ms exceeded. |
| `/status-cards` | New Task | locator.click: Timeout 3000ms exceeded. |
| `/status-cards` | Collapse Work | locator.click: Timeout 3000ms exceeded. |
| `/status-cards` | Collapse Org | locator.click: Timeout 3000ms exceeded. |
| `/status-cards` | BO Board | locator.click: Timeout 3000ms exceeded. |
| `/company/import` | New Task | 404 GET http://127.0.0.1:3198/api/companies/11111111-1111-4111-8111-111111111111/approvals |
| `/company/settings/tools` | New Task | 404 GET http://127.0.0.1:3198/api/companies/11111111-1111-4111-8111-111111111111/approvals |
| `/tools` | Collapse Work | 404 GET http://127.0.0.1:3198/api/companies/11111111-1111-4111-8111-111111111111/approvals |
| `/company/settings/instance` | Collapse Work | 404 GET http://127.0.0.1:3198/api/companies/11111111-1111-4111-8111-111111111111/approvals |
| `/company/settings/instance/general` | New Task | 404 GET http://127.0.0.1:3198/api/companies/11111111-1111-4111-8111-111111111111/approvals |
| `/company/settings/instance/heartbeats` | Collapse Work | 404 GET http://127.0.0.1:3198/api/companies/11111111-1111-4111-8111-111111111111/approvals |
| `/issues/recent` | E E2E Test Company | 404 GET http://127.0.0.1:3198/api/companies/11111111-1111-4111-8111-111111111111/approvals |
| `/agents` | Collapse Org | 404 GET http://127.0.0.1:3198/api/companies/11111111-1111-4111-8111-111111111111/approvals |
| `/inbox/mine` | Collapse Org | 404 GET http://127.0.0.1:3198/api/companies/11111111-1111-4111-8111-111111111111/approvals |
| `/inbox/requests` | BO Board | 404 GET http://127.0.0.1:3198/api/companies/11111111-1111-4111-8111-111111111111/approvals |
| `/design-guide` | New Task | 404 GET http://127.0.0.1:3198/api/companies/11111111-1111-4111-8111-111111111111/approvals |

### Top five erroring buttons by name

- New Task — locator.click: Timeout 3000ms exceeded. (12 clicks)
- Collapse Work — locator.click: Timeout 3000ms exceeded. (12 clicks)
- Collapse Org — locator.click: Timeout 3000ms exceeded. (11 clicks)
- E E2E Test Company — locator.click: Timeout 3000ms exceeded. (10 clicks)
- BO Board — locator.click: Timeout 3000ms exceeded. (10 clicks)

## Route detail

| route | HTTP | landed | stuck | blank | error page | buttons | links | inputs | console errs | api >=400 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `/` | 200 | http://127.0.0.1:3197/E2E/dashboard | no | no | no | 9 | 13 | 1 | 1 | 1 |
| `/dashboard` | 200 | http://127.0.0.1:3197/dashboard | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/dashboard/live` | 200 | http://127.0.0.1:3197/dashboard/live | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/mycelium` | 200 | http://127.0.0.1:3197/mycelium | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/timeline` | 200 | http://127.0.0.1:3197/timeline | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/companies` | 200 | http://127.0.0.1:3197/E2E/companies | no | no | no | 8 | 13 | 0 | 1 | 1 |
| `/org` | 200 | http://127.0.0.1:3197/org | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/agents/all` | 200 | http://127.0.0.1:3197/E2E/agents/all | no | no | no | 13 | 13 | 0 | 1 | 1 |
| `/agents/new` | 200 | http://127.0.0.1:3197/E2E/agents/new | no | no | no | 8 | 14 | 1 | 1 | 1 |
| `/projects` | 200 | http://127.0.0.1:3197/E2E/projects | no | no | no | 8 | 13 | 0 | 1 | 1 |
| `/workspaces` | 200 | http://127.0.0.1:3197/E2E/dashboard | no | no | no | 5 | 17 | 0 | 1 | 1 |
| `/issues` | 200 | http://127.0.0.1:3197/E2E/issues | no | no | no | 14 | 14 | 1 | 1 | 1 |
| `/search` | 200 | http://127.0.0.1:3197/search | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/routines` | 200 | http://127.0.0.1:3197/E2E/routines | no | no | no | 10 | 14 | 0 | 1 | 1 |
| `/cases` | 200 | http://127.0.0.1:3197/E2E/dashboard | no | no | no | 5 | 13 | 0 | 1 | 1 |
| `/status` | 200 | http://127.0.0.1:3197/E2E/dashboard | no | no | no | 5 | 13 | 0 | 1 | 1 |
| `/review-queue` | 200 | http://127.0.0.1:3197/E2E/dashboard | no | no | no | 5 | 13 | 0 | 1 | 1 |
| `/learnings` | 200 | http://127.0.0.1:3197/E2E/dashboard | no | no | no | 5 | 17 | 0 | 1 | 1 |
| `/pipelines` | 200 | http://127.0.0.1:3197/E2E/dashboard | no | no | no | 5 | 17 | 0 | 1 | 1 |
| `/goals` | 200 | http://127.0.0.1:3197/goals | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/artifacts` | 200 | http://127.0.0.1:3197/E2E/artifacts | no | no | no | 12 | 13 | 1 | 1 | 1 |
| `/approvals/pending` | 200 | http://127.0.0.1:3197/approvals/pending | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/approvals/all` | 200 | http://127.0.0.1:3197/approvals/all | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/activity` | 200 | http://127.0.0.1:3197/E2E/activity | no | no | no | 14 | 13 | 2 | 1 | 1 |
| `/activity/runs` | 200 | http://127.0.0.1:3197/activity/runs | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/activity/costs` | 200 | http://127.0.0.1:3197/activity/costs | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/activity/budgets` | 200 | http://127.0.0.1:3197/activity/budgets | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/activity/timeline` | 200 | http://127.0.0.1:3197/activity/timeline | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/decisions` | 200 | http://127.0.0.1:3197/E2E/decisions | no | no | no | 16 | 13 | 0 | 1 | 1 |
| `/apps` | 200 | http://127.0.0.1:3197/apps | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/apps/byo` | 200 | http://127.0.0.1:3197/apps/byo | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/apps/connect` | 200 | http://127.0.0.1:3197/apps/connect | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/apps/review` | 200 | http://127.0.0.1:3197/apps/review | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/apps/gateways` | 200 | http://127.0.0.1:3197/apps/gateways | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/apps/advanced` | 200 | http://127.0.0.1:3197/apps/advanced | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/skills/studio` | 200 | http://127.0.0.1:3197/E2E/skills/studio | no | no | no | 13 | 17 | 0 | 1 | 1 |
| `/company/settings` | 200 | http://127.0.0.1:3197/company/settings | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/company/settings/members` | 200 | http://127.0.0.1:3197/company/settings/members | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/company/settings/instance/profile` | 200 | http://127.0.0.1:3197/company/settings/instance/profile | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/company/settings/instance/environments` | 200 | http://127.0.0.1:3197/company/settings/instance/environments | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/company/settings/instance/experimental` | 200 | http://127.0.0.1:3197/company/settings/instance/experimental | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/company/settings/instance/plugins` | 200 | http://127.0.0.1:3197/company/settings/instance/plugins | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/company/settings/instance/adapters` | 200 | http://127.0.0.1:3197/company/settings/instance/adapters | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/company/settings/secrets` | 200 | http://127.0.0.1:3197/company/settings/secrets | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/company/export` | 200 | http://127.0.0.1:3197/company/export | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/board-chat` | 200 | http://127.0.0.1:3197/board-chat | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/company/settings/instance/access` | 200 | http://127.0.0.1:3197/company/settings/instance/access | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/onboarding` | 200 | http://127.0.0.1:3197/onboarding | no | no | no | 5 | 0 | 1 | 0 | 0 |
| `/status-cards` | 200 | http://127.0.0.1:3197/E2E/dashboard | no | no | no | 5 | 13 | 0 | 1 | 1 |
| `/tasks` | 200 | http://127.0.0.1:3197/E2E/issues | no | no | no | 5 | 13 | 0 | 1 | 1 |
| `/audit` | 200 | http://127.0.0.1:3197/E2E/activity?mode=agents | no | no | no | 5 | 13 | 0 | 1 | 1 |
| `/runs` | 200 | http://127.0.0.1:3197/E2E/activity/runs | no | no | no | 5 | 13 | 0 | 1 | 1 |
| `/costs` | 200 | http://127.0.0.1:3197/E2E/activity/costs | no | no | no | 5 | 13 | 0 | 1 | 1 |
| `/budgets` | 200 | http://127.0.0.1:3197/E2E/activity/budgets | no | no | no | 5 | 13 | 0 | 1 | 1 |
| `/apps/browse` | 200 | http://127.0.0.1:3197/apps/browse | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/apps/connections` | 200 | http://127.0.0.1:3197/apps/connections | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/apps/vercel-connect` | 200 | http://127.0.0.1:3197/apps/vercel-connect | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/apps/attention` | 200 | http://127.0.0.1:3197/apps/attention | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/apps/chat/connect` | 200 | http://127.0.0.1:3197/apps/chat/connect | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/apps/advanced/gateways` | 200 | http://127.0.0.1:3197/apps/advanced/gateways | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/apps/advanced/profiles/new` | 200 | http://127.0.0.1:3197/apps/advanced/profiles/new | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/apps/advanced/audit` | 200 | http://127.0.0.1:3197/apps/advanced/audit | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/apps/advanced/run-your-own` | 200 | http://127.0.0.1:3197/apps/advanced/run-your-own | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/company/settings/environments` | 200 | http://127.0.0.1:3197/company/settings/environments | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/company/settings/cloud-upstream` | 200 | http://127.0.0.1:3197/company/settings/cloud-upstream | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/company/settings/access` | 200 | http://127.0.0.1:3197/company/settings/access | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/company/settings/invites` | 200 | http://127.0.0.1:3197/company/settings/invites | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/company/import` | 200 | http://127.0.0.1:3197/company/import | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/company/settings/tools` | 200 | http://127.0.0.1:3197/company/settings/tools | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/tools` | 200 | http://127.0.0.1:3197/tools | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/settings` | 200 | http://127.0.0.1:3197/E2E/company/settings | no | no | no | 1 | 14 | 0 | 0 | 0 |
| `/company/settings/instance` | 200 | http://127.0.0.1:3197/company/settings/instance | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/company/settings/instance/general` | 200 | http://127.0.0.1:3197/company/settings/instance/general | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/company/settings/instance/heartbeats` | 200 | http://127.0.0.1:3197/company/settings/instance/heartbeats | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/skills/studio/new` | 200 | http://127.0.0.1:3197/E2E/skills/studio/new | no | no | no | 23 | 18 | 6 | 1 | 1 |
| `/skills` | 200 | http://127.0.0.1:3197/E2E/skills | no | no | no | 9 | 16 | 1 | 1 | 1 |
| `/issues/all` | 200 | http://127.0.0.1:3197/E2E/issues | no | no | no | 5 | 13 | 0 | 1 | 1 |
| `/issues/active` | 200 | http://127.0.0.1:3197/E2E/issues | no | no | no | 5 | 13 | 0 | 1 | 1 |
| `/issues/backlog` | 200 | http://127.0.0.1:3197/E2E/issues | no | no | no | 5 | 13 | 0 | 1 | 1 |
| `/issues/done` | 200 | http://127.0.0.1:3197/E2E/issues | no | no | no | 5 | 13 | 0 | 1 | 1 |
| `/issues/recent` | 200 | http://127.0.0.1:3197/E2E/issues | no | no | no | 5 | 13 | 0 | 1 | 1 |
| `/agents` | 200 | http://127.0.0.1:3197/E2E/agents/all | no | no | no | 5 | 13 | 0 | 1 | 1 |
| `/inbox/mine` | 200 | http://127.0.0.1:3197/inbox/mine | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/inbox/requests` | 200 | http://127.0.0.1:3197/inbox/requests | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/design-guide` | 200 | http://127.0.0.1:3197/design-guide | no | no | yes | 5 | 15 | 0 | 1 | 1 |
| `/instance/settings/adapters` | 200 | http://127.0.0.1:3197/E2E/company/settings/instance/adapters | no | no | no | 18 | 16 | 0 | 0 | 0 |

## Method

- Each route is opened directly, given up to 15 s to stop reading "Loading…", then screenshotted full page.
- Buttons are only counted if visible and enabled (not disabled, not aria-disabled="true"), capped at 40 per route by document order. Each click is followed by up to 3 s of settling, then the route is reopened to reset.
- A click is "error" if the click itself fails, a page error fires, or a failing API response appears that had not already failed during page load. Chrome's generic "Failed to load resource" console line carries no URL, so it is recorded per route but not blamed on a click unless the matching API response is new.
- "os-dialog" = the click opened a native file picker or started a download; nothing was uploaded or taken.
