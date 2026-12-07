# GAOT UI sweep — nightly-2026-12-07

Commit `9cc44916a` on branch `genesis/mycelium-surface`. Instance: http://127.0.0.1:3197 (throwaway PAPERCLIP_HOME).
Prefix: `/E2E`. Routes swept: 86. Buttons found: 605.

## Numbers

| measure | count |
| --- | --- |
| routes swept | 86 |
| routes rendered | 86 |
| routes stuck on "Loading…" | 0 |
| routes blank (no text, no controls) | 0 |
| routes showing an error page | 6 |
| routes returning HTTP >= 400 | 0 |
| routes with console/page errors | 6 |
| routes with API responses >= 400 | 6 |
| buttons found | 605 |
| buttons clicked | 565 |
| buttons that errored | 74 |
| buttons excluded as OS dialog/download | 1 |
| buttons with no visible effect | 6 |
| buttons missing on re-visit | 40 |

## Routes that failed to render

_none_

## Routes stuck on "Loading…"

_none_

## Routes that rendered an error page instead of the screen

- `/activity/runs` — NOT FOUND (landed /E2E/activity/runs)
- `/activity/costs` — NOT FOUND (landed /E2E/activity/costs)
- `/activity/budgets` — NOT FOUND (landed /E2E/activity/budgets)
- `/activity/timeline` — NOT FOUND (landed /E2E/activity/timeline)
- `/runs` — NOT FOUND (landed /E2E/runs)
- `/budgets` — NOT FOUND (landed /E2E/budgets)

## Blank routes

_none_

## Routes with console or page errors

- `/timeline` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/approvals/pending` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/approvals/all` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/apps/byo` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/apps/vercel-connect` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/design-guide` — Failed to load resource: the server responded with a status of 404 (Not Found) || Failed to load resource: the server responded with a status of 500 (Internal Server Error)

## API calls with status >= 400, by route

- `/timeline` — 404 GET http://127.0.0.1:3197/api/mycelium/companies/11111111-1111-4111-8111-111111111111/evidence; 404 GET http://127.0.0.1:3197/api/mycelium/companies/11111111-1111-4111-8111-111111111111/costs; 404 GET http://127.0.0.1:3197/api/mycelium/companies/11111111-1111-4111-8111-111111111111/work-units; 404 GET http://127.0.0.1:3197/api/mycelium/companies/11111111-1111-4111-8111-111111111111/goals
- `/approvals/pending` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/approvals/all` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/apps/byo` — 404 GET http://127.0.0.1:3197/api/tool-connections/byo
- `/apps/vercel-connect` — 404 GET http://127.0.0.1:3197/api/tool-connections/vercel-connect
- `/design-guide` — 404 GET http://127.0.0.1:3197/api/attachments/aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa/content; 500 GET http://127.0.0.1:3197/api/connection-intents/interaction-connection-intent-default/setup-options; 500 GET http://127.0.0.1:3197/api/connection-intents/interaction-connection-intent-retry/setup-options

## Buttons that errored

| route | button | error |
| --- | --- | --- |
| `/` | E E2E Test Company | locator.click: Timeout 3000ms exceeded. |
| `/` | New Task | locator.click: Timeout 3000ms exceeded. |
| `/` | Collapse Work | locator.click: Timeout 3000ms exceeded. |
| `/` | Collapse Agents | locator.click: Timeout 3000ms exceeded. |
| `/` | AGENTS | locator.click: Timeout 3000ms exceeded. |
| `/` | Collapse Company | locator.click: Timeout 3000ms exceeded. |
| `/` | BO Board | locator.click: Timeout 3000ms exceeded. |
| `/dashboard` | E E2E Test Company | locator.click: Timeout 3000ms exceeded. |
| `/dashboard` | New Task | locator.click: Timeout 3000ms exceeded. |
| `/dashboard` | Collapse Work | locator.click: Timeout 3000ms exceeded. |
| `/dashboard` | Collapse Agents | locator.click: Timeout 3000ms exceeded. |
| `/dashboard` | AGENTS | locator.click: Timeout 3000ms exceeded. |
| `/dashboard` | Collapse Company | locator.click: Timeout 3000ms exceeded. |
| `/dashboard` | BO Board | locator.click: Timeout 3000ms exceeded. |
| `/mycelium` | E E2E Test Company | 404 GET http://127.0.0.1:3197/api/mycelium/companies/11111111-1111-4111-8111-111111111111/activity |
| `/agents/new` | E E2E Test Company | locator.click: Timeout 3000ms exceeded. |
| `/agents/new` | New Task | locator.click: Timeout 3000ms exceeded. |
| `/agents/new` | Collapse Work | locator.click: Timeout 3000ms exceeded. |
| `/agents/new` | Collapse Agents | locator.click: Timeout 3000ms exceeded. |
| `/agents/new` | AGENTS | locator.click: Timeout 3000ms exceeded. |
| `/agents/new` | Collapse Company | locator.click: Timeout 3000ms exceeded. |
| `/agents/new` | BO Board | locator.click: Timeout 3000ms exceeded. |
| `/workspaces` | E E2E Test Company | locator.click: Timeout 3000ms exceeded. |
| `/workspaces` | New Task | locator.click: Timeout 3000ms exceeded. |
| `/workspaces` | Collapse Work | locator.click: Timeout 3000ms exceeded. |
| `/workspaces` | Collapse Agents | locator.click: Timeout 3000ms exceeded. |
| `/workspaces` | AGENTS | locator.click: Timeout 3000ms exceeded. |
| `/workspaces` | Collapse Company | locator.click: Timeout 3000ms exceeded. |
| `/workspaces` | BO Board | locator.click: Timeout 3000ms exceeded. |
| `/cases` | New Task | locator.click: Timeout 3000ms exceeded. |
| `/cases` | Collapse Work | locator.click: Timeout 3000ms exceeded. |
| `/cases` | Collapse Agents | locator.click: Timeout 3000ms exceeded. |
| `/cases` | AGENTS | locator.click: Timeout 3000ms exceeded. |
| `/cases` | Collapse Company | locator.click: Timeout 3000ms exceeded. |
| `/cases` | BO Board | locator.click: Timeout 3000ms exceeded. |
| `/status` | New Task | locator.click: Timeout 3000ms exceeded. |
| `/status` | Collapse Work | locator.click: Timeout 3000ms exceeded. |
| `/status` | Collapse Agents | locator.click: Timeout 3000ms exceeded. |
| `/status` | AGENTS | locator.click: Timeout 3000ms exceeded. |
| `/status` | Collapse Company | locator.click: Timeout 3000ms exceeded. |
| `/status` | BO Board | locator.click: Timeout 3000ms exceeded. |
| `/review-queue` | New Task | locator.click: Timeout 3000ms exceeded. |
| `/review-queue` | Collapse Work | locator.click: Timeout 3000ms exceeded. |
| `/review-queue` | Collapse Agents | locator.click: Timeout 3000ms exceeded. |
| `/review-queue` | AGENTS | locator.click: Timeout 3000ms exceeded. |
| `/review-queue` | Collapse Company | locator.click: Timeout 3000ms exceeded. |
| `/review-queue` | BO Board | locator.click: Timeout 3000ms exceeded. |
| `/learnings` | New Task | locator.click: Timeout 3000ms exceeded. |
| `/learnings` | Collapse Work | locator.click: Timeout 3000ms exceeded. |
| `/learnings` | Collapse Agents | locator.click: Timeout 3000ms exceeded. |
| `/learnings` | AGENTS | locator.click: Timeout 3000ms exceeded. |
| `/learnings` | Collapse Company | locator.click: Timeout 3000ms exceeded. |
| `/learnings` | BO Board | locator.click: Timeout 3000ms exceeded. |
| `/pipelines` | New Task | locator.click: Timeout 3000ms exceeded. |
| `/pipelines` | Collapse Work | locator.click: Timeout 3000ms exceeded. |
| `/pipelines` | Collapse Agents | locator.click: Timeout 3000ms exceeded. |
| `/pipelines` | AGENTS | locator.click: Timeout 3000ms exceeded. |
| `/pipelines` | Collapse Company | locator.click: Timeout 3000ms exceeded. |
| `/pipelines` | BO Board | locator.click: Timeout 3000ms exceeded. |
| `/board-chat` | New Task | locator.click: Timeout 3000ms exceeded. |
| `/board-chat` | Collapse Work | locator.click: Timeout 3000ms exceeded. |
| `/board-chat` | Collapse Org | locator.click: Timeout 3000ms exceeded. |
| `/board-chat` | BO Board | locator.click: Timeout 3000ms exceeded. |
| `/onboarding` | E E2E Test Company | locator.click: Timeout 3000ms exceeded. |
| `/onboarding` | New Task | locator.click: Timeout 3000ms exceeded. |
| `/onboarding` | Collapse Work | locator.click: Timeout 3000ms exceeded. |
| `/onboarding` | Collapse Org | locator.click: Timeout 3000ms exceeded. |
| `/onboarding` | BO Board | locator.click: Timeout 3000ms exceeded. |
| `/status-cards` | New Task | locator.click: Timeout 3000ms exceeded. |
| `/status-cards` | Collapse Work | locator.click: Timeout 3000ms exceeded. |
| `/status-cards` | Collapse Org | locator.click: Timeout 3000ms exceeded. |
| `/status-cards` | BO Board | locator.click: Timeout 3000ms exceeded. |
| `/apps/advanced/profiles/new` | BO Board | locator.click: Timeout 3000ms exceeded. |
| `/inbox/mine` | New Task | 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals |

### Top five erroring buttons by name

- New Task — locator.click: Timeout 3000ms exceeded. (13 clicks)
- BO Board — locator.click: Timeout 3000ms exceeded. (13 clicks)
- Collapse Work — locator.click: Timeout 3000ms exceeded. (12 clicks)
- Collapse Agents — locator.click: Timeout 3000ms exceeded. (9 clicks)
- AGENTS — locator.click: Timeout 3000ms exceeded. (9 clicks)

## Route detail

| route | HTTP | landed | stuck | blank | error page | buttons | links | inputs | console errs | api >=400 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `/` | 200 | /E2E/dashboard | no | no | no | 8 | 17 | 0 | 0 | 0 |
| `/dashboard` | 200 | /E2E/dashboard | no | no | no | 8 | 17 | 0 | 0 | 0 |
| `/dashboard/live` | 200 | /E2E/dashboard/live | no | no | no | 8 | 19 | 0 | 0 | 0 |
| `/mycelium` | 200 | /E2E/mycelium | no | no | no | 8 | 17 | 0 | 0 | 0 |
| `/timeline` | 200 | /E2E/timeline | no | no | no | 11 | 17 | 0 | 1 | 4 |
| `/companies` | 200 | /E2E/companies | no | no | no | 11 | 17 | 0 | 0 | 0 |
| `/org` | 200 | /E2E/org | no | no | no | 8 | 17 | 0 | 0 | 0 |
| `/agents/all` | 200 | /E2E/agents/all | no | no | no | 8 | 17 | 0 | 0 | 0 |
| `/agents/new` | 200 | /E2E/agents/new | no | no | no | 11 | 18 | 1 | 0 | 0 |
| `/projects` | 200 | /E2E/projects | no | no | no | 8 | 17 | 0 | 0 | 0 |
| `/workspaces` | 200 | /E2E/dashboard | no | no | no | 8 | 17 | 0 | 0 | 0 |
| `/issues` | 200 | /E2E/issues | no | no | no | 18 | 18 | 1 | 0 | 0 |
| `/search` | 200 | /E2E/search | no | no | no | 19 | 17 | 1 | 0 | 0 |
| `/routines` | 200 | /E2E/routines | no | no | no | 8 | 17 | 0 | 0 | 0 |
| `/cases` | 200 | /E2E/dashboard | no | no | no | 8 | 17 | 0 | 0 | 0 |
| `/status` | 200 | /E2E/dashboard | no | no | no | 8 | 17 | 0 | 0 | 0 |
| `/review-queue` | 200 | /E2E/dashboard | no | no | no | 8 | 17 | 0 | 0 | 0 |
| `/learnings` | 200 | /E2E/dashboard | no | no | no | 8 | 17 | 0 | 0 | 0 |
| `/pipelines` | 200 | /E2E/dashboard | no | no | no | 8 | 17 | 0 | 0 | 0 |
| `/goals` | 200 | /E2E/goals | no | no | no | 8 | 17 | 0 | 0 | 0 |
| `/artifacts` | 200 | /E2E/artifacts | no | no | no | 15 | 17 | 1 | 0 | 0 |
| `/approvals/pending` | 200 | /E2E/approvals/pending | no | no | no | 8 | 17 | 0 | 1 | 1 |
| `/approvals/all` | 200 | /E2E/approvals/all | no | no | no | 8 | 17 | 0 | 1 | 1 |
| `/activity` | 200 | /E2E/activity | no | no | no | 8 | 17 | 0 | 0 | 0 |
| `/activity/runs` | 200 | /E2E/activity/runs | no | no | yes | 8 | 19 | 0 | 0 | 0 |
| `/activity/costs` | 200 | /E2E/activity/costs | no | no | yes | 8 | 19 | 0 | 0 | 0 |
| `/activity/budgets` | 200 | /E2E/activity/budgets | no | no | yes | 8 | 19 | 0 | 0 | 0 |
| `/activity/timeline` | 200 | /E2E/activity/timeline | no | no | yes | 8 | 19 | 0 | 0 | 0 |
| `/decisions` | 200 | /E2E/decisions | no | no | no | 8 | 17 | 0 | 0 | 0 |
| `/apps` | 200 | /E2E/apps | no | no | no | 8 | 23 | 1 | 0 | 0 |
| `/apps/byo` | 200 | /E2E/apps/byo | no | no | no | 9 | 22 | 1 | 1 | 1 |
| `/apps/connect` | 200 | /E2E/apps | no | no | no | 8 | 23 | 0 | 0 | 0 |
| `/apps/review` | 200 | /E2E/apps/review | no | no | no | 8 | 24 | 0 | 0 | 0 |
| `/apps/gateways` | 200 | /E2E/apps/gateways | no | no | no | 8 | 24 | 0 | 0 | 0 |
| `/apps/advanced` | 200 | /E2E/apps/advanced | no | no | no | 8 | 23 | 0 | 0 | 0 |
| `/skills/studio` | 200 | /E2E/skills/studio | no | no | no | 10 | 18 | 0 | 0 | 0 |
| `/company/settings` | 200 | /E2E/company/settings | no | no | no | 40 | 33 | 3 | 0 | 0 |
| `/company/settings/members` | 200 | /E2E/company/settings/members | no | no | no | 8 | 33 | 0 | 0 | 0 |
| `/company/settings/instance/profile` | 200 | /E2E/company/settings/instance/profile | no | no | no | 10 | 32 | 3 | 0 | 0 |
| `/company/settings/instance/environments` | 200 | /E2E/company/settings/instance/environments | no | no | no | 8 | 32 | 0 | 0 | 0 |
| `/company/settings/instance/experimental` | 200 | /E2E/company/settings/instance/experimental | no | no | no | 31 | 32 | 0 | 0 | 0 |
| `/company/settings/instance/plugins` | 200 | /E2E/company/settings/instance/plugins | no | no | no | 8 | 33 | 0 | 0 | 0 |
| `/company/settings/instance/adapters` | 200 | /E2E/company/settings/instance/adapters | no | no | no | 25 | 33 | 0 | 0 | 0 |
| `/company/settings/secrets` | 200 | /E2E/company/settings/secrets | no | no | no | 8 | 31 | 0 | 0 | 0 |
| `/company/export` | 200 | /E2E/company/export | no | no | no | 8 | 31 | 0 | 0 | 0 |
| `/board-chat` | 200 | /E2E/dashboard | no | no | no | 8 | 17 | 0 | 0 | 0 |
| `/company/settings/instance/access` | 200 | /E2E/company/settings/instance/access | no | no | no | 8 | 33 | 0 | 0 | 0 |
| `/onboarding` | 200 | /E2E/onboarding | no | no | no | 12 | 17 | 1 | 0 | 0 |
| `/status-cards` | 200 | /E2E/status | no | no | no | 8 | 17 | 0 | 0 | 0 |
| `/tasks` | 200 | /E2E/issues | no | no | no | 8 | 17 | 0 | 0 | 0 |
| `/audit` | 200 | /E2E/activity?mode=agents | no | no | no | 8 | 17 | 0 | 0 | 0 |
| `/runs` | 200 | /E2E/runs | no | no | yes | 8 | 19 | 0 | 0 | 0 |
| `/costs` | 200 | /E2E/costs | no | no | no | 8 | 17 | 0 | 0 | 0 |
| `/budgets` | 200 | /E2E/budgets | no | no | yes | 8 | 19 | 0 | 0 | 0 |
| `/apps/browse` | 200 | /E2E/apps | no | no | no | 8 | 23 | 0 | 0 | 0 |
| `/apps/connections` | 200 | /E2E/apps | no | no | no | 8 | 23 | 0 | 0 | 0 |
| `/apps/vercel-connect` | 200 | /E2E/apps | no | no | no | 8 | 21 | 0 | 1 | 1 |
| `/apps/attention` | 200 | /E2E/apps | no | no | no | 8 | 23 | 0 | 0 | 0 |
| `/apps/chat/connect` | 200 | /E2E/apps | no | no | no | 8 | 23 | 0 | 0 | 0 |
| `/apps/advanced/gateways` | 200 | /E2E/apps/advanced/gateways | no | no | no | 8 | 24 | 0 | 0 | 0 |
| `/apps/advanced/profiles/new` | 200 | /E2E/apps/advanced/profiles/new | no | no | no | 8 | 26 | 0 | 0 | 0 |
| `/apps/advanced/audit` | 200 | /E2E/apps | no | no | no | 8 | 23 | 0 | 0 | 0 |
| `/apps/advanced/run-your-own` | 200 | /E2E/apps | no | no | no | 8 | 23 | 0 | 0 | 0 |
| `/company/settings/environments` | 200 | /E2E/company/settings/instance/environments | no | no | no | 8 | 31 | 0 | 0 | 0 |
| `/company/settings/cloud-upstream` | 200 | /E2E/company/export | no | no | no | 8 | 31 | 0 | 0 | 0 |
| `/company/settings/access` | 200 | /E2E/company/settings/access | no | no | no | 8 | 34 | 0 | 0 | 0 |
| `/company/settings/invites` | 200 | /E2E/company/settings/members?tab=invites | no | no | no | 8 | 31 | 0 | 0 | 0 |
| `/company/import` | 200 | /E2E/company/import | no | no | no | 8 | 33 | 0 | 0 | 0 |
| `/company/settings/tools` | 200 | /E2E/apps/advanced/profiles | no | no | no | 8 | 31 | 0 | 0 | 0 |
| `/tools` | 200 | /E2E/apps/advanced/profiles | no | no | no | 8 | 23 | 0 | 0 | 0 |
| `/settings` | 200 | /E2E/company/settings/instance/general | no | no | no | 8 | 17 | 0 | 0 | 0 |
| `/company/settings/instance` | 200 | /E2E/company/settings | no | no | no | 8 | 31 | 0 | 0 | 0 |
| `/company/settings/instance/general` | 200 | /E2E/company/settings | no | no | no | 8 | 31 | 0 | 0 | 0 |
| `/company/settings/instance/heartbeats` | 200 | /E2E/company/settings | no | no | no | 8 | 31 | 0 | 0 | 0 |
| `/skills/studio/new` | 200 | /E2E/skills/studio/new | no | no | no | 26 | 19 | 6 | 0 | 0 |
| `/skills` | 200 | /E2E/skills | no | no | no | 8 | 17 | 0 | 0 | 0 |
| `/issues/all` | 200 | /E2E/issues | no | no | no | 8 | 17 | 0 | 0 | 0 |
| `/issues/active` | 200 | /E2E/issues | no | no | no | 8 | 17 | 0 | 0 | 0 |
| `/issues/backlog` | 200 | /E2E/issues | no | no | no | 8 | 17 | 0 | 0 | 0 |
| `/issues/done` | 200 | /E2E/issues | no | no | no | 8 | 17 | 0 | 0 | 0 |
| `/issues/recent` | 200 | /E2E/issues | no | no | no | 8 | 17 | 0 | 0 | 0 |
| `/agents` | 200 | /E2E/agents/all | no | no | no | 8 | 17 | 0 | 0 | 0 |
| `/inbox/mine` | 200 | /E2E/inbox/mine | no | no | no | 8 | 17 | 0 | 0 | 0 |
| `/inbox/requests` | 200 | /E2E/inbox/requests | no | no | no | 8 | 19 | 0 | 0 | 0 |
| `/design-guide` | 200 | /E2E/design-guide | no | no | no | 132 | 50 | 13 | 2 | 3 |
| `/instance/settings/adapters` | 200 | /E2E/instance/settings/adapters | no | no | no | 8 | 19 | 0 | 0 | 0 |

## Method

- Each route is opened directly, given up to 15 s to stop reading "Loading…", then screenshotted full page.
- Buttons are only counted if visible and enabled (not disabled, not aria-disabled="true"), capped at 40 per route by document order. Each click is followed by up to 3 s of settling, then the route is reopened to reset.
- A click is "error" if the click itself fails, a page error fires, or a failing API response appears that had not already failed during page load. Chrome's generic "Failed to load resource" console line carries no URL, so it is recorded per route but not blamed on a click unless the matching API response is new.
- "os-dialog" = the click opened a native file picker or started a download; nothing was uploaded or taken.
