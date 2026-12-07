# GAOT UI sweep — repair-u1

Commit `1795a2d0b` on branch `genesis/mycelium-surface`. Instance: http://127.0.0.1:3197 (throwaway PAPERCLIP_HOME).
Prefix: `/E2E`. Routes swept: 86. Buttons found: 547.

## Numbers

| measure | count |
| --- | --- |
| routes swept | 86 |
| routes rendered | 86 |
| routes stuck on "Loading…" | 0 |
| routes blank (no text, no controls) | 0 |
| routes showing an error page | 0 |
| routes returning HTTP >= 400 | 0 |
| routes with console/page errors | 4 |
| routes with API responses >= 400 | 4 |
| buttons found | 547 |
| buttons clicked | 524 |
| buttons that errored | 56 |
| buttons excluded as OS dialog/download | 1 |
| buttons with no visible effect | 2 |
| buttons missing on re-visit | 23 |

## Routes that failed to render

_none_

## Routes stuck on "Loading…"

_none_

## Routes that rendered an error page instead of the screen

_none_

## Blank routes

_none_

## Routes with console or page errors

- `/approvals/pending` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/approvals/all` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/apps/byo` — Failed to load resource: the server responded with a status of 404 (Not Found)
- `/design-guide` — Failed to load resource: the server responded with a status of 404 (Not Found) || Failed to load resource: the server responded with a status of 500 (Internal Server Error)

## API calls with status >= 400, by route

- `/approvals/pending` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/approvals/all` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals
- `/apps/byo` — 404 GET http://127.0.0.1:3197/api/tool-connections/byo
- `/design-guide` — 404 GET http://127.0.0.1:3197/api/attachments/aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa/content; 500 GET http://127.0.0.1:3197/api/connection-intents/interaction-connection-intent-default/setup-options; 500 GET http://127.0.0.1:3197/api/connection-intents/interaction-connection-intent-retry/setup-options

## Buttons that errored

| route | button | error |
| --- | --- | --- |
| `/` | E E2E Test Company | locator.click: Timeout 3000ms exceeded. |
| `/` | New Task | locator.click: Timeout 3000ms exceeded. |
| `/` | Collapse Work | locator.click: Timeout 3000ms exceeded. |
| `/` | Collapse Org | locator.click: Timeout 3000ms exceeded. |
| `/` | BO Board | locator.click: Timeout 3000ms exceeded. |
| `/dashboard` | E E2E Test Company | locator.click: Timeout 3000ms exceeded. |
| `/dashboard` | New Task | locator.click: Timeout 3000ms exceeded. |
| `/dashboard` | Collapse Work | locator.click: Timeout 3000ms exceeded. |
| `/dashboard` | Collapse Org | locator.click: Timeout 3000ms exceeded. |
| `/dashboard` | BO Board | locator.click: Timeout 3000ms exceeded. |
| `/mycelium` | E E2E Test Company | 404 GET http://127.0.0.1:3197/api/mycelium/companies/11111111-1111-4111-8111-111111111111/runs |
| `/agents/new` | E E2E Test Company | locator.click: Timeout 3000ms exceeded. |
| `/agents/new` | New Task | locator.click: Timeout 3000ms exceeded. |
| `/agents/new` | Collapse Work | locator.click: Timeout 3000ms exceeded. |
| `/agents/new` | Collapse Org | locator.click: Timeout 3000ms exceeded. |
| `/agents/new` | BO Board | locator.click: Timeout 3000ms exceeded. |
| `/status` | E E2E Test Company | locator.click: Timeout 3000ms exceeded. |
| `/status` | New Task | locator.click: Timeout 3000ms exceeded. |
| `/status` | Collapse Work | locator.click: Timeout 3000ms exceeded. |
| `/status` | Collapse Org | locator.click: Timeout 3000ms exceeded. |
| `/status` | BO Board | locator.click: Timeout 3000ms exceeded. |
| `/review-queue` | New Task | locator.click: Timeout 3000ms exceeded. |
| `/review-queue` | Collapse Work | locator.click: Timeout 3000ms exceeded. |
| `/review-queue` | BO Board | locator.click: Timeout 3000ms exceeded. |
| `/learnings` | New Task | locator.click: Timeout 3000ms exceeded. |
| `/learnings` | Collapse Work | locator.click: Timeout 3000ms exceeded. |
| `/learnings` | Collapse Org | locator.click: Timeout 3000ms exceeded. |
| `/learnings` | BO Board | locator.click: Timeout 3000ms exceeded. |
| `/pipelines` | New Task | locator.click: Timeout 3000ms exceeded. |
| `/pipelines` | Collapse Work | locator.click: Timeout 3000ms exceeded. |
| `/pipelines` | Collapse Org | locator.click: Timeout 3000ms exceeded. |
| `/pipelines` | BO Board | locator.click: Timeout 3000ms exceeded. |
| `/company/settings` | button | 409 PATCH http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111 |
| `/company/settings` | Sign out | 404 POST http://127.0.0.1:3197/api/auth/sign-out |
| `/company/settings` | Archive organization | 409 POST http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/archive |
| `/board-chat` | New Task | locator.click: Timeout 3000ms exceeded. |
| `/board-chat` | Collapse Work | locator.click: Timeout 3000ms exceeded. |
| `/board-chat` | Collapse Agents | locator.click: Timeout 3000ms exceeded. |
| `/board-chat` | AGENTS | locator.click: Timeout 3000ms exceeded. |
| `/board-chat` | Collapse Company | locator.click: Timeout 3000ms exceeded. |
| `/board-chat` | BO Board | locator.click: Timeout 3000ms exceeded. |
| `/onboarding` | E E2E Test Company | locator.click: Timeout 3000ms exceeded. |
| `/onboarding` | New Task | locator.click: Timeout 3000ms exceeded. |
| `/onboarding` | Collapse Work | locator.click: Timeout 3000ms exceeded. |
| `/onboarding` | Collapse Agents | locator.click: Timeout 3000ms exceeded. |
| `/onboarding` | AGENTS | locator.click: Timeout 3000ms exceeded. |
| `/onboarding` | Collapse Company | locator.click: Timeout 3000ms exceeded. |
| `/onboarding` | BO Board | locator.click: Timeout 3000ms exceeded. |
| `/status-cards` | E E2E Test Company | locator.click: Timeout 3000ms exceeded. |
| `/status-cards` | New Task | locator.click: Timeout 3000ms exceeded. |
| `/status-cards` | Collapse Agents | locator.click: Timeout 3000ms exceeded. |
| `/status-cards` | AGENTS | locator.click: Timeout 3000ms exceeded. |
| `/status-cards` | Collapse Company | locator.click: Timeout 3000ms exceeded. |
| `/status-cards` | BO Board | locator.click: Timeout 3000ms exceeded. |
| `/apps/vercel-connect` | Collapse Work | 404 GET http://127.0.0.1:3197/api/tool-connections/vercel-connect |
| `/apps/advanced/profiles/new` | BO Board | locator.click: Timeout 3000ms exceeded. |

### Top five erroring buttons by name

- BO Board — locator.click: Timeout 3000ms exceeded. (11 clicks)
- New Task — locator.click: Timeout 3000ms exceeded. (10 clicks)
- Collapse Work — locator.click: Timeout 3000ms exceeded. (10 clicks)
- E E2E Test Company — locator.click: Timeout 3000ms exceeded. (7 clicks)
- Collapse Org — locator.click: Timeout 3000ms exceeded. (6 clicks)

## Route detail

| route | HTTP | landed | stuck | blank | error page | buttons | links | inputs | console errs | api >=400 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `/` | 200 | /E2E/dashboard | no | no | no | 5 | 17 | 0 | 0 | 0 |
| `/dashboard` | 200 | /E2E/dashboard | no | no | no | 5 | 17 | 0 | 0 | 0 |
| `/dashboard/live` | 200 | /E2E/dashboard/live | no | no | no | 5 | 19 | 0 | 0 | 0 |
| `/mycelium` | 200 | /E2E/mycelium | no | no | no | 5 | 17 | 0 | 0 | 0 |
| `/timeline` | 200 | /E2E/activity/timeline | no | no | no | 5 | 17 | 0 | 0 | 0 |
| `/companies` | 200 | /E2E/companies | no | no | no | 8 | 17 | 0 | 0 | 0 |
| `/org` | 200 | /E2E/agents/all | no | no | no | 5 | 17 | 0 | 0 | 0 |
| `/agents/all` | 200 | /E2E/agents/all | no | no | no | 5 | 17 | 0 | 0 | 0 |
| `/agents/new` | 200 | /E2E/agents/new | no | no | no | 8 | 18 | 1 | 0 | 0 |
| `/projects` | 200 | /E2E/projects | no | no | no | 5 | 17 | 0 | 0 | 0 |
| `/workspaces` | 200 | /E2E/workspaces | no | no | no | 5 | 17 | 0 | 0 | 0 |
| `/issues` | 200 | /E2E/issues | no | no | no | 13 | 17 | 1 | 0 | 0 |
| `/search` | 200 | /E2E/search | no | no | no | 16 | 17 | 1 | 0 | 0 |
| `/routines` | 200 | /E2E/routines | no | no | no | 5 | 17 | 0 | 0 | 0 |
| `/cases` | 200 | /E2E/cases | no | no | no | 5 | 17 | 0 | 0 | 0 |
| `/status` | 200 | /E2E/dashboard | no | no | no | 5 | 17 | 0 | 0 | 0 |
| `/review-queue` | 200 | /E2E/dashboard | no | no | no | 5 | 17 | 0 | 0 | 0 |
| `/learnings` | 200 | /E2E/dashboard | no | no | no | 5 | 17 | 0 | 0 | 0 |
| `/pipelines` | 200 | /E2E/dashboard | no | no | no | 5 | 17 | 0 | 0 | 0 |
| `/goals` | 200 | /E2E/goals | no | no | no | 5 | 17 | 0 | 0 | 0 |
| `/artifacts` | 200 | /E2E/artifacts | no | no | no | 12 | 17 | 1 | 0 | 0 |
| `/approvals/pending` | 200 | /E2E/approvals/pending | no | no | no | 5 | 17 | 0 | 1 | 1 |
| `/approvals/all` | 200 | /E2E/approvals/all | no | no | no | 5 | 17 | 0 | 1 | 1 |
| `/activity` | 200 | /E2E/activity | no | no | no | 5 | 17 | 0 | 0 | 0 |
| `/activity/runs` | 200 | /E2E/activity/runs | no | no | no | 12 | 18 | 0 | 0 | 0 |
| `/activity/costs` | 200 | /E2E/activity/costs | no | no | no | 5 | 18 | 0 | 0 | 0 |
| `/activity/budgets` | 200 | /E2E/activity/budgets | no | no | no | 10 | 18 | 0 | 0 | 0 |
| `/activity/timeline` | 200 | /E2E/activity/timeline | no | no | no | 13 | 18 | 0 | 0 | 0 |
| `/decisions` | 200 | /E2E/decisions | no | no | no | 16 | 17 | 0 | 0 | 0 |
| `/apps` | 200 | /E2E/apps | no | no | no | 5 | 20 | 1 | 0 | 0 |
| `/apps/byo` | 200 | /E2E/apps/byo | no | no | no | 6 | 21 | 1 | 1 | 1 |
| `/apps/connect` | 200 | /E2E/apps | no | no | no | 5 | 20 | 0 | 0 | 0 |
| `/apps/review` | 200 | /E2E/apps/review | no | no | no | 5 | 21 | 0 | 0 | 0 |
| `/apps/gateways` | 200 | /E2E/apps/gateways | no | no | no | 5 | 21 | 0 | 0 | 0 |
| `/apps/advanced` | 200 | /E2E/apps/advanced | no | no | no | 7 | 26 | 1 | 0 | 0 |
| `/skills/studio` | 200 | /E2E/skills/studio | no | no | no | 7 | 21 | 0 | 0 | 0 |
| `/company/settings` | 200 | /E2E/company/settings | no | no | no | 33 | 16 | 3 | 0 | 0 |
| `/company/settings/members` | 200 | /E2E/company/settings/members | no | no | no | 1 | 16 | 0 | 0 | 0 |
| `/company/settings/instance/profile` | 200 | /E2E/company/settings/instance/profile | no | no | no | 3 | 15 | 3 | 0 | 0 |
| `/company/settings/instance/environments` | 200 | /E2E/company/settings/instance/environments | no | no | no | 1 | 15 | 0 | 0 | 0 |
| `/company/settings/instance/experimental` | 200 | /E2E/company/settings/instance/experimental | no | no | no | 24 | 15 | 0 | 0 | 0 |
| `/company/settings/instance/plugins` | 200 | /E2E/company/settings/instance/plugins | no | no | no | 17 | 16 | 0 | 0 | 0 |
| `/company/settings/instance/adapters` | 200 | /E2E/company/settings/instance/adapters | no | no | no | 1 | 16 | 0 | 0 | 0 |
| `/company/settings/secrets` | 200 | /E2E/company/settings/secrets | no | no | no | 9 | 14 | 1 | 0 | 0 |
| `/company/export` | 200 | /E2E/company/export | no | no | no | 1 | 14 | 0 | 0 | 0 |
| `/board-chat` | 200 | /E2E/dashboard | no | no | no | 5 | 17 | 0 | 0 | 0 |
| `/company/settings/instance/access` | 200 | /E2E/company/settings/instance/access | no | no | no | 1 | 16 | 0 | 0 | 0 |
| `/onboarding` | 200 | /E2E/onboarding | no | no | no | 10 | 17 | 1 | 0 | 0 |
| `/status-cards` | 200 | /E2E/status | no | no | no | 5 | 17 | 0 | 0 | 0 |
| `/tasks` | 200 | /E2E/issues | no | no | no | 5 | 17 | 0 | 0 | 0 |
| `/audit` | 200 | /E2E/activity?mode=agents | no | no | no | 5 | 17 | 0 | 0 | 0 |
| `/runs` | 200 | /E2E/activity/runs | no | no | no | 5 | 17 | 0 | 0 | 0 |
| `/costs` | 200 | /E2E/activity/costs | no | no | no | 5 | 17 | 0 | 0 | 0 |
| `/budgets` | 200 | /E2E/activity/budgets | no | no | no | 5 | 17 | 0 | 0 | 0 |
| `/apps/browse` | 200 | /E2E/apps | no | no | no | 5 | 20 | 0 | 0 | 0 |
| `/apps/connections` | 200 | /E2E/apps | no | no | no | 5 | 20 | 0 | 0 | 0 |
| `/apps/vercel-connect` | 200 | /E2E/apps | no | no | no | 5 | 20 | 0 | 0 | 0 |
| `/apps/attention` | 200 | /E2E/apps | no | no | no | 5 | 20 | 0 | 0 | 0 |
| `/apps/chat/connect` | 200 | /E2E/apps/chat/connect | no | no | no | 5 | 21 | 0 | 0 | 0 |
| `/apps/advanced/gateways` | 200 | /E2E/apps/advanced/gateways | no | no | no | 5 | 21 | 0 | 0 | 0 |
| `/apps/advanced/profiles/new` | 200 | /E2E/apps/advanced/profiles/new | no | no | no | 5 | 23 | 0 | 0 | 0 |
| `/apps/advanced/audit` | 200 | /E2E/apps | no | no | no | 5 | 20 | 0 | 0 | 0 |
| `/apps/advanced/run-your-own` | 200 | /E2E/apps | no | no | no | 5 | 20 | 0 | 0 | 0 |
| `/company/settings/environments` | 200 | /E2E/company/settings/instance/environments | no | no | no | 1 | 14 | 0 | 0 | 0 |
| `/company/settings/cloud-upstream` | 200 | /E2E/company/export | no | no | no | 1 | 14 | 0 | 0 | 0 |
| `/company/settings/access` | 200 | /E2E/company/settings/access | no | no | no | 1 | 15 | 0 | 0 | 0 |
| `/company/settings/invites` | 200 | /E2E/company/settings/members?tab=invites | no | no | no | 1 | 14 | 0 | 0 | 0 |
| `/company/import` | 200 | /E2E/company/import | no | no | no | 8 | 16 | 4 | 0 | 0 |
| `/company/settings/tools` | 200 | /E2E/apps/advanced/profiles | no | no | no | 1 | 14 | 0 | 0 | 0 |
| `/tools` | 200 | /E2E/apps/advanced/profiles | no | no | no | 5 | 20 | 0 | 0 | 0 |
| `/settings` | 200 | /E2E/settings | no | no | no | 5 | 17 | 0 | 0 | 0 |
| `/company/settings/instance` | 200 | /E2E/company/settings | no | no | no | 1 | 14 | 0 | 0 | 0 |
| `/company/settings/instance/general` | 200 | /E2E/company/settings | no | no | no | 1 | 14 | 0 | 0 | 0 |
| `/company/settings/instance/heartbeats` | 200 | /E2E/company/settings | no | no | no | 1 | 14 | 0 | 0 | 0 |
| `/skills/studio/new` | 200 | /E2E/skills/studio/new | no | no | no | 5 | 22 | 0 | 0 | 0 |
| `/skills` | 200 | /E2E/skills | no | no | no | 9 | 20 | 1 | 0 | 0 |
| `/issues/all` | 200 | /E2E/issues | no | no | no | 5 | 17 | 0 | 0 | 0 |
| `/issues/active` | 200 | /E2E/issues | no | no | no | 5 | 17 | 0 | 0 | 0 |
| `/issues/backlog` | 200 | /E2E/issues | no | no | no | 5 | 17 | 0 | 0 | 0 |
| `/issues/done` | 200 | /E2E/issues | no | no | no | 5 | 17 | 0 | 0 | 0 |
| `/issues/recent` | 200 | /E2E/issues | no | no | no | 5 | 17 | 0 | 0 | 0 |
| `/agents` | 200 | /E2E/agents/all | no | no | no | 5 | 17 | 0 | 0 | 0 |
| `/inbox/mine` | 200 | /E2E/inbox/mine | no | no | no | 14 | 17 | 1 | 0 | 0 |
| `/inbox/requests` | 200 | /E2E/inbox/requests | no | no | no | 5 | 19 | 0 | 0 | 0 |
| `/design-guide` | 200 | /E2E/design-guide | no | no | no | 129 | 50 | 13 | 2 | 3 |
| `/instance/settings/adapters` | 200 | /E2E/instance/settings/adapters | no | no | no | 22 | 19 | 0 | 0 | 0 |

## Method

- Each route is opened directly, given up to 15 s to stop reading "Loading…", then screenshotted full page.
- Buttons are only counted if visible and enabled (not disabled, not aria-disabled="true"), capped at 40 per route by document order. Each click is followed by up to 3 s of settling, then the route is reopened to reset.
- A click is "error" if the click itself fails, a page error fires, or a failing API response appears that had not already failed during page load. Chrome's generic "Failed to load resource" console line carries no URL, so it is recorded per route but not blamed on a click unless the matching API response is new.
- "os-dialog" = the click opened a native file picker or started a download; nothing was uploaded or taken.
