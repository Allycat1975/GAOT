# GAOT UI sweep — 2026-12-06_13-03-44

Commit `1795a2d0b` on branch `genesis/mycelium-surface`. Instance: http://127.0.0.1:3197 (throwaway PAPERCLIP_HOME, port 3197).
Prefix: `/E2E`. Routes swept: 2. Buttons found: 0.

## Numbers

| measure | count |
| --- | --- |
| routes swept | 2 |
| routes rendered | 1 |
| routes stuck on "Loading…" | 0 |
| routes blank (no text, no controls) | 0 |
| routes showing an error page | 0 |
| routes returning HTTP >= 400 | 0 |
| routes with console/page errors | 1 |
| routes with API responses >= 400 | 1 |
| buttons found | 0 |
| buttons clicked | 0 |
| buttons that errored | 0 |
| buttons excluded as OS dialog/download | 0 |
| buttons with no visible effect | 0 |
| buttons missing on re-visit | 0 |

## Routes that failed to render

- `/dashboard` — HTTP 0, page.waitForTimeout: Target page, context or browser has been closed

## Routes stuck on "Loading…"

_none_

## Routes that rendered an error page instead of the screen

_none_

## Blank routes

_none_

## Routes with console or page errors

- `/` — Failed to load resource: the server responded with a status of 404 (Not Found)

## API calls with status >= 400, by route

- `/` — 404 GET http://127.0.0.1:3197/api/companies/11111111-1111-4111-8111-111111111111/approvals

## Buttons that errored

| route | button | error |
| --- | --- | --- |
| _none_ | | |

### Top five erroring buttons by name

_none_

## Route detail

| route | HTTP | landed | stuck | blank | error page | buttons | links | inputs | console errs | api >=400 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `/` | 200 | /E2E/dashboard | no | no | no | 5 | 13 | 0 | 1 | 1 |
| `/dashboard` | 0 |  | no | no | no | 0 | 0 | 0 | 0 | 0 |

## Method

- Each route is opened directly, given up to 15 s to stop reading "Loading…", then screenshotted full page.
- Buttons are only counted if visible and enabled (not disabled, not aria-disabled="true"), capped at 40 per route by document order. Each click is followed by up to 3 s of settling, then the route is reopened to reset.
- A click is "error" if the click itself fails, a page error fires, or a failing API response appears that had not already failed during page load. Chrome's generic "Failed to load resource" console line carries no URL, so it is recorded per route but not blamed on a click unless the matching API response is new.
- "os-dialog" = the click opened a native file picker or started a download; nothing was uploaded or taken.
