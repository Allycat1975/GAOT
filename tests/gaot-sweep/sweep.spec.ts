import { execSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { test, type Page } from "@playwright/test";

/**
 * Lane A: render + control sweep of the GAOT console.
 *
 * One test opens every static route in App.tsx against a throwaway
 * local_trusted instance, records what rendered, then clicks every visible
 * enabled button one at a time (resetting the route between clicks) and
 * writes reports/gaot-sweep/<stamp>/report.{json,md}.
 */

const BASE = process.env.GAOT_SWEEP_BASE_URL ?? "http://127.0.0.1:3197";
const MAX_BUTTONS = 40;
const SETTLE_MS = 15_000;

// The order's list, plus every parameterless route found in ui/src/App.tsx.
const ROUTES = [
  "/", "/dashboard", "/dashboard/live", "/mycelium", "/timeline", "/companies", "/org",
  "/agents/all", "/agents/new", "/projects", "/workspaces", "/issues", "/search", "/routines",
  "/cases", "/status", "/review-queue", "/learnings", "/pipelines", "/goals", "/artifacts",
  "/approvals/pending", "/approvals/all", "/activity", "/activity/runs", "/activity/costs",
  "/activity/budgets", "/activity/timeline", "/decisions", "/apps", "/apps/byo",
  "/apps/connect", "/apps/review", "/apps/gateways", "/apps/advanced",
  "/skills/studio", "/company/settings", "/company/settings/members",
  "/company/settings/instance/profile", "/company/settings/instance/environments",
  "/company/settings/instance/experimental", "/company/settings/instance/plugins",
  "/company/settings/instance/adapters", "/company/settings/secrets", "/company/export",
  "/board-chat", "/company/settings/instance/access",
  // --- also in App.tsx, missing from the order's list ---
  "/onboarding", "/status-cards", "/tasks", "/audit", "/runs", "/costs", "/budgets",
  "/apps/browse", "/apps/connections", "/apps/vercel-connect", "/apps/attention",
  "/apps/chat/connect", "/apps/advanced/gateways", "/apps/advanced/profiles/new",
  "/apps/advanced/audit", "/apps/advanced/run-your-own", "/company/settings/environments",
  "/company/settings/cloud-upstream", "/company/settings/access", "/company/settings/invites",
  "/company/import", "/company/settings/tools", "/tools", "/settings",
  "/company/settings/instance", "/company/settings/instance/general",
  "/company/settings/instance/heartbeats", "/skills/studio/new", "/skills",
  "/issues/all", "/issues/active", "/issues/backlog", "/issues/done", "/issues/recent",
  "/agents", "/inbox/mine", "/inbox/requests", "/design-guide", "/instance/settings/adapters",
];

const ROUTE_FILTER = (process.env.GAOT_SWEEP_ROUTES ?? "")
  .split(",")
  .map((route) => route.trim())
  .filter(Boolean);
const ROUTES_TO_SWEEP = ROUTE_FILTER.length
  ? ROUTES.filter((route) => ROUTE_FILTER.includes(route))
  : ROUTES;

// Empty = the paths exactly as App.tsx exposes them unprefixed. On a fresh
// instance most of them do NOT redirect to the company, they match
// :companyPrefix and render "Organization not found", so a prefixed pass
// (e.g. GAOT_SWEEP_PREFIX=/E2E) is the one that reaches the real screens.
const PREFIX = (process.env.GAOT_SWEEP_PREFIX ?? "").replace(/\/+$/, "");
const targetFor = (route: string) => (PREFIX ? (route === "/" ? PREFIX : PREFIX + route) : route);

type ApiError = { method: string; url: string; status: number };
type ButtonResult = {
  name: string;
  occurrence: number;
  result: "ok" | "error" | "no-effect" | "os-dialog" | "not-present";
  detail: string;
};
type RouteResult = {
  path: string;
  slug: string;
  httpStatus: number;
  landedUrl: string;
  title: string;
  heading: string;
  stuckLoading: boolean;
  blank: boolean;
  errorPage: boolean;
  settleMs: number;
  counts: { buttons: number; roleButtons: number; links: number; inputs: number; dialogs: number };
  consoleErrors: string[];
  pageErrors: string[];
  apiErrors: ApiError[];
  screenshot: string;
  buttons: ButtonResult[];
  renderDone: boolean;
  buttonsDone: boolean;
  routeError?: string;
};

type PageState = { text: string; controls: number; h1: string; heading: string; title: string };

const slugFor = (route: string) =>
  (route === "/" ? "root" : route.replace(/[^a-zA-Z0-9]+/g, "-").replace(/^-|-$/g, "")).toLowerCase();

const firstLine = (value: string) =>
  value
    .replace(/\u001b\[[0-9;]*m/g, "")
    .split("Call log:")[0]
    .replace(/\s+/g, " ")
    .trim()
    .slice(0, 240);

async function readState(page: Page): Promise<PageState> {
  return page.evaluate(() => {
    const body = document.body;
    const text = (body?.innerText ?? "").replace(/\s+/g, " ").trim();
    const h1 = (document.querySelector("h1") as HTMLElement | null)?.innerText?.trim() ?? "";
    const headingEl =
      (document.querySelector("h1") as HTMLElement | null) ??
      (document.querySelector("h2") as HTMLElement | null) ??
      (document.querySelector("h3") as HTMLElement | null);
    return {
      text,
      controls: document.querySelectorAll(
        'h1,button,a[href],input,textarea,select,[role="dialog"]',
      ).length,
      h1,
      heading: (headingEl?.innerText ?? "").replace(/\s+/g, " ").trim().slice(0, 160),
      title: document.title,
    };
  });
}

/** Poll until the page looks like real content (or 15 s pass). */
async function settle(page: Page, maxMs: number) {
  const started = Date.now();
  let state = await readState(page);
  for (;;) {
    const loadingOnly = /^(Loading[.…]*)?$/i.test(state.text);
    if (!loadingOnly && (state.controls > 0 || state.text.length > 40)) break;
    if (Date.now() - started >= maxMs) break;
    await page.waitForTimeout(200);
    state = await readState(page);
  }
  const loadingOnly = /^(Loading[.…]*)?$/i.test(state.text);
  const blank = state.text === "" && state.controls === 0;
  return { ...state, blank, stuckLoading: !blank && loadingOnly, settleMs: Date.now() - started };
}

type Candidate = { index: number; name: string; occurrence: number };

async function enumerateButtons(page: Page): Promise<Candidate[]> {
  return page.evaluate((cap) => {
    const nameOf = (el: HTMLElement) => {
      const labelled = el.getAttribute("aria-label") || el.getAttribute("title") || "";
      const text = (el.innerText || "").replace(/\s+/g, " ").trim();
      const value = (el as HTMLInputElement).value || "";
      return (text || labelled || value || el.tagName.toLowerCase()).slice(0, 80);
    };
    const seen = new Map<string, number>();
    const out: Candidate[] = [];
    Array.from(document.querySelectorAll('button,[role="button"]')).forEach((el, index) => {
      const rect = el.getBoundingClientRect();
      const style = getComputedStyle(el);
      const visible =
        rect.width > 1 &&
        rect.height > 1 &&
        style.visibility !== "hidden" &&
        style.display !== "none" &&
        Number(style.opacity) > 0;
      const disabled =
        (el as HTMLButtonElement).disabled === true || el.getAttribute("aria-disabled") === "true";
      if (!visible || disabled) return;
      const name = nameOf(el as HTMLElement);
      const occurrence = seen.get(name) ?? 0;
      seen.set(name, occurrence + 1);
      out.push({ index, name, occurrence });
    });
    return out.slice(0, cap);
  }, MAX_BUTTONS);
}

async function openRoute(page: Page, route: string, maxMs: number) {
  const response = await page.goto(BASE + targetFor(route), {
    waitUntil: "domcontentloaded",
    timeout: 60_000,
  });
  const state = await settle(page, maxMs);
  return { status: response?.status() ?? 0, state };
}

function writeOutputs(
  routes: RouteResult[],
  meta: { stamp: string; commit: string; branch: string; prefix: string },
) {
  const outDir = path.resolve(process.cwd(), "reports/gaot-sweep", meta.stamp);
  fs.mkdirSync(path.join(outDir, "shots"), { recursive: true });

  const totals = {
    routes: routes.length,
    rendered: routes.filter(
      (r) => !r.routeError && r.httpStatus < 400 && !r.stuckLoading && !r.blank,
    ).length,
    stuckLoading: routes.filter((r) => r.stuckLoading).length,
    blank: routes.filter((r) => r.blank).length,
    errorPages: routes.filter((r) => r.errorPage).length,
    failed: routes.filter((r) => r.routeError || r.httpStatus >= 400).length,
    consoleErrorRoutes: routes.filter((r) => r.consoleErrors.length > 0).length,
    pageErrorRoutes: routes.filter((r) => r.pageErrors.length > 0).length,
    apiErrorRoutes: routes.filter((r) => r.apiErrors.length > 0).length,
    buttonsFound: routes.reduce((n, r) => n + r.buttons.length, 0),
    buttonsClicked: routes.reduce(
      (n, r) => n + r.buttons.filter((b) => b.result !== "not-present").length,
      0,
    ),
    buttonsErrored: routes.reduce((n, r) => n + r.buttons.filter((b) => b.result === "error").length, 0),
    buttonsOsDialog: routes.reduce(
      (n, r) => n + r.buttons.filter((b) => b.result === "os-dialog").length,
      0,
    ),
    buttonsNoEffect: routes.reduce(
      (n, r) => n + r.buttons.filter((b) => b.result === "no-effect").length,
      0,
    ),
    buttonsNotPresent: routes.reduce(
      (n, r) => n + r.buttons.filter((b) => b.result === "not-present").length,
      0,
    ),
  };

  fs.writeFileSync(
    path.join(outDir, "report.json"),
    JSON.stringify({ ...meta, baseUrl: BASE, totals, routes }, null, 2),
  );

  const list = (rows: string[]) => (rows.length ? rows.map((row) => `- ${row}`).join("\n") : "_none_");

  const failed = routes.filter((r) => r.routeError || r.httpStatus >= 400);
  const stuck = routes.filter((r) => r.stuckLoading);
  const blank = routes.filter((r) => r.blank);
  const errorPages = routes.filter((r) => r.errorPage);
  const consoleErr = routes.filter((r) => r.consoleErrors.length > 0 || r.pageErrors.length > 0);
  const apiErr = routes.filter((r) => r.apiErrors.length > 0);

  const errorCounts = new Map<string, { count: number; detail: string }>();
  for (const route of routes) {
    for (const button of route.buttons) {
      if (button.result === "error") {
        const entry = errorCounts.get(button.name) ?? { count: 0, detail: button.detail };
        errorCounts.set(button.name, { count: entry.count + 1, detail: entry.detail });
      }
    }
  }
  const topErrors = [...errorCounts.entries()]
    .sort((a, b) => b[1].count - a[1].count)
    .slice(0, 5);

  const errorRows = routes.flatMap((route) =>
    route.buttons
      .filter((button) => button.result === "error")
      .map((button) => `| \`${route.path}\` | ${button.name.replace(/\|/g, "\\|")} | ${button.detail.replace(/\|/g, "\\|")} |`),
  );

  const md = `# GAOT UI sweep — ${meta.stamp}

Commit \`${meta.commit}\` on branch \`${meta.branch}\`. Instance: ${BASE} (throwaway PAPERCLIP_HOME).
Prefix: ${meta.prefix ? `\`${meta.prefix}\`` : "_none — paths opened unprefixed_"}. Routes swept: ${totals.routes}. Buttons found: ${totals.buttonsFound}.

## Numbers

| measure | count |
| --- | --- |
| routes swept | ${totals.routes} |
| routes rendered | ${totals.rendered} |
| routes stuck on "Loading…" | ${totals.stuckLoading} |
| routes blank (no text, no controls) | ${totals.blank} |
| routes showing an error page | ${totals.errorPages} |
| routes returning HTTP >= 400 | ${routes.filter((r) => r.httpStatus >= 400).length} |
| routes with console/page errors | ${consoleErr.length} |
| routes with API responses >= 400 | ${apiErr.length} |
| buttons found | ${totals.buttonsFound} |
| buttons clicked | ${totals.buttonsClicked} |
| buttons that errored | ${totals.buttonsErrored} |
| buttons excluded as OS dialog/download | ${totals.buttonsOsDialog} |
| buttons with no visible effect | ${totals.buttonsNoEffect} |
| buttons missing on re-visit | ${totals.buttonsNotPresent} |

## Routes that failed to render

${list(failed.map((r) => `\`${r.path}\` — HTTP ${r.httpStatus}${r.routeError ? `, ${r.routeError}` : ""}`))}

## Routes stuck on "Loading…"

${list(stuck.map((r) => `\`${r.path}\` landed on ${r.landedUrl} after ${r.settleMs} ms`))}

## Routes that rendered an error page instead of the screen

${list(
  errorPages.map(
    (r) => `\`${r.path}\` — ${r.heading || "(no heading)"} (landed ${r.landedUrl.replace(BASE, "")})`,
  ),
)}

## Blank routes

${list(blank.map((r) => `\`${r.path}\` landed on ${r.landedUrl}`))}

## Routes with console or page errors

${list(
  consoleErr.map(
    (r) =>
      `\`${r.path}\` — ${[...r.consoleErrors, ...r.pageErrors.map((e) => `pageerror: ${e}`)].slice(0, 3).join(" || ")}`,
  ),
)}

## API calls with status >= 400, by route

${list(
  apiErr.map(
    (r) =>
      `\`${r.path}\` — ${r.apiErrors
        .map((e) => `${e.status} ${/^[A-Z]+$/.test(e.method) ? e.method : "?"} ${e.url}`)
        .join("; ")}`,
  ),
)}

## Buttons that errored

| route | button | error |
| --- | --- | --- |
${errorRows.length ? errorRows.join("\n") : "| _none_ | | |"}

### Top five erroring buttons by name

${list(topErrors.map(([name, entry]) => `${name} — ${entry.detail} (${entry.count} click${entry.count === 1 ? "" : "s"})`))}

## Route detail

| route | HTTP | landed | stuck | blank | error page | buttons | links | inputs | console errs | api >=400 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
${routes
  .map(
    (r) =>
      `| \`${r.path}\` | ${r.httpStatus} | ${r.landedUrl.replace(BASE, "")} | ${r.stuckLoading ? "yes" : "no"} | ${r.blank ? "yes" : "no"} | ${r.errorPage ? "yes" : "no"} | ${r.counts.buttons} | ${r.counts.links} | ${r.counts.inputs} | ${r.consoleErrors.length + r.pageErrors.length} | ${r.apiErrors.length} |`,
  )
  .join("\n")}

## Method

- Each route is opened directly, given up to 15 s to stop reading "Loading…", then screenshotted full page.
- Buttons are only counted if visible and enabled (not disabled, not aria-disabled="true"), capped at 40 per route by document order. Each click is followed by up to 3 s of settling, then the route is reopened to reset.
- A click is "error" if the click itself fails, a page error fires, or a failing API response appears that had not already failed during page load. Chrome's generic "Failed to load resource" console line carries no URL, so it is recorded per route but not blamed on a click unless the matching API response is new.
- "os-dialog" = the click opened a native file picker or started a download; nothing was uploaded or taken.
`;

  fs.writeFileSync(path.join(outDir, "report.md"), md);
  fs.writeFileSync(path.resolve(process.cwd(), "reports/gaot-sweep/LATEST"), `${meta.stamp}\n`);
  return outDir;
}

test("GAOT UI sweep", async ({ page }) => {
  test.setTimeout(0);
  const stamp =
    process.env.GAOT_SWEEP_STAMP ??
    new Date().toISOString().slice(0, 19).replace("T", "_").replace(/:/g, "-");
  const commit = execSync("git rev-parse --short HEAD").toString().trim();
  const branch = execSync("git branch --show-current").toString().trim();
  const meta = { stamp, commit, branch, prefix: PREFIX };
  const outDir = path.resolve(process.cwd(), "reports/gaot-sweep", stamp);
  fs.mkdirSync(path.join(outDir, "shots"), { recursive: true });

  let consoleBuf: string[] = [];
  let pageErrBuf: string[] = [];
  let apiBuf: ApiError[] = [];
  let requestCount = 0;
  let dialogCount = 0;
  let fileChooserCount = 0;
  let downloadCount = 0;

  const attach = (p: Page) => {
    p.on("console", (message) => {
      if (message.type() === "error") consoleBuf.push(firstLine(message.text()));
    });
    p.on("pageerror", (error) => pageErrBuf.push(firstLine(error.message)));
    p.on("request", () => {
      requestCount += 1;
    });
    p.on("response", (response) => {
      const url = response.url();
      if (!url.startsWith(BASE) || !url.includes("/api/")) return;
      if (response.status() >= 400) {
        apiBuf.push({ method: response.request().method(), url, status: response.status() });
      }
    });
    p.on("dialog", (dialog) => {
      dialogCount += 1;
      dialog.accept().catch(() => undefined);
    });
    p.on("filechooser", (chooser) => {
      fileChooserCount += 1;
      chooser.setFiles([]).catch(() => undefined);
    });
    p.on("download", (download) => {
      downloadCount += 1;
      download.cancel().catch(() => undefined);
    });
  };

  let active = page;
  attach(active);
  page.context().on("page", (popup) => {
    if (popup !== active) popup.close().catch(() => undefined);
  });

  // Progress is written after every route and every click, so a killed run
  // resumes by reusing the same GAOT_SWEEP_STAMP instead of starting over.
  const results: RouteResult[] = [];
  const priorFile = path.join(outDir, "report.json");
  if (fs.existsSync(priorFile)) {
    const prior = JSON.parse(fs.readFileSync(priorFile, "utf8")) as { routes?: RouteResult[] };
    if (prior.routes) results.push(...prior.routes);
    console.log(`RESUME ${prior.routes?.length ?? 0} routes from ${priorFile}`);
  }
  const byPath = new Map(results.map((route) => [route.path, route]));
  const save = () => {
    try {
      writeOutputs(results, meta);
    } catch (error) {
      console.log(`SAVE-FAILED ${firstLine((error as Error).message)}`);
    }
  };

  try {
    for (const route of ROUTES_TO_SWEEP) {
      let result = byPath.get(route);
      if (!result) {
        result = {
          path: route,
          slug: slugFor(route),
          httpStatus: 0,
          landedUrl: "",
          title: "",
          heading: "",
          stuckLoading: false,
          blank: false,
          errorPage: false,
          settleMs: 0,
          counts: { buttons: 0, roleButtons: 0, links: 0, inputs: 0, dialogs: 0 },
          consoleErrors: [],
          pageErrors: [],
          apiErrors: [],
          screenshot: path.join(outDir, "shots", `${slugFor(route)}.png`),
          buttons: [],
          renderDone: false,
          buttonsDone: false,
        };
        results.push(result);
        byPath.set(route, result);
      }
      if (result.renderDone) {
        console.log(`SKIP-RENDER ${route}`);
        continue;
      }
      if (active.isClosed()) {
        active = await active.context().newPage();
        attach(active);
      }

      consoleBuf = [];
      pageErrBuf = [];
      apiBuf = [];
      requestCount = 0;

      try {
        const { status, state } = await openRoute(active, route, SETTLE_MS);
        result.httpStatus = status;
        result.landedUrl = active.url();
        result.title = state.title;
        result.heading = state.heading;
        result.stuckLoading = state.stuckLoading;
        result.blank = state.blank;
        result.errorPage = /not found|no organization matches/i.test(
          `${state.heading} ${state.text.slice(0, 400)}`,
        );
        result.settleMs = state.settleMs;
        result.counts = await active.evaluate(() => ({
          buttons: document.querySelectorAll("button").length,
          roleButtons: document.querySelectorAll('[role="button"]').length,
          links: document.querySelectorAll("a[href]").length,
          inputs: document.querySelectorAll("input,textarea,select").length,
          dialogs: document.querySelectorAll('[role="dialog"]').length,
        }));
        result.consoleErrors = [...new Set(consoleBuf)];
        result.pageErrors = [...new Set(pageErrBuf)];
        result.apiErrors = apiBuf.slice();
        await active
          .screenshot({ path: result.screenshot, fullPage: true, timeout: 20_000 })
          .catch(() => undefined);
        result.renderDone = true;
      } catch (error) {
        result.routeError = firstLine((error as Error).message);
      }

      console.log(
        `ROUTE ${route} ${result.httpStatus} stuck=${result.stuckLoading} blank=${result.blank} ` +
          `errorPage=${result.errorPage} buttons=${result.counts.buttons} console=${result.consoleErrors.length} api4xx=${result.apiErrors.length}` +
          (result.routeError ? ` error=${result.routeError}` : ""),
      );
      save();
    }

    // Button pass runs after the whole render pass: a destructive button on one
    // route must not remove the company before the other routes have rendered.
    for (const result of results) {
      if (!result.renderDone || result.buttonsDone) continue;
      const route = result.path;
      if (active.isClosed()) {
        active = await active.context().newPage();
        attach(active);
      }
      consoleBuf = [];
      pageErrBuf = [];
      apiBuf = [];
      requestCount = 0;
      await openRoute(active, route, 2_500).catch(() => undefined);

      const buttons = await enumerateButtons(active).catch((error) => {
        // A closed page enumerates to nothing; keep the route resumable instead
        // of recording "no buttons" for it.
        console.log(`BUTTONS-ENUM-FAILED ${route} ${firstLine((error as Error).message)}`);
        return null;
      });
      if (!buttons) continue;
      console.log(`BUTTONS ${route} ${buttons.length}`);
      result.buttons = [];
      // A failing call that already happened on load belongs to the page, not to
      // whichever button was clicked next (the sidebar re-fetches on re-render).
      const seenApi = new Set(result.apiErrors.map((e) => `${e.method} ${e.url}`));

      try {
        for (const button of buttons) {
          const beforeConsole = consoleBuf.length;
          const beforePageErr = pageErrBuf.length;
          const beforeApi = apiBuf.length;
          const beforeRequests = requestCount;
          const beforeDialogs = dialogCount;
          const beforeFileChoosers = fileChooserCount;
          const beforeDownloads = downloadCount;
          const urlBefore = active.url();
          const textBefore = await active
            .evaluate(() => document.body?.innerText ?? "")
            .catch(() => "");
          let clickError: string | null = null;

          try {
            if (active.isClosed()) throw new Error("page closed before click");
            const fresh = await enumerateButtons(active);
            const target = fresh.find(
              (candidate) => candidate.name === button.name && candidate.occurrence === button.occurrence,
            );
            if (!target) throw new Error("button not found on re-visit");
            const locator = active.locator('button,[role="button"]').nth(target.index);
            await locator.scrollIntoViewIfNeeded({ timeout: 2_000 }).catch(() => undefined);
            await locator.click({ timeout: 3_000 });
          } catch (error) {
            clickError = firstLine((error as Error).message);
          }

          await active.waitForTimeout(400);
          await active.waitForLoadState("networkidle", { timeout: 2_500 }).catch(() => undefined);

          const newConsole = consoleBuf
            .slice(beforeConsole)
            .filter(Boolean)
            // Chrome's generic line carries no URL; attribute only via the API
            // response itself, or every page-load 404 would blame the next click.
            .filter((line) => !/^Failed to load resource: the server responded with a status of \d+/.test(line));
          const newPageErr = pageErrBuf.slice(beforePageErr).filter(Boolean);
          const newApi = apiBuf
            .slice(beforeApi)
            .filter((entry) => !seenApi.has(`${entry.method} ${entry.url}`));
          for (const entry of apiBuf.slice(beforeApi)) seenApi.add(`${entry.method} ${entry.url}`);
          const osDialog =
            fileChooserCount > beforeFileChoosers || downloadCount > beforeDownloads;
          const textAfter = await active
            .evaluate(() => document.body?.innerText ?? "")
            .catch(() => "");
          const urlChanged = active.url() !== urlBefore;
          const textChanged = textAfter !== textBefore;

          let outcome: ButtonResult;
          if (osDialog) {
            outcome = {
              name: button.name,
              occurrence: button.occurrence,
              result: "os-dialog",
              detail: fileChooserCount > beforeFileChoosers ? "native file picker" : "download started",
            };
          } else if (clickError === "button not found on re-visit") {
            outcome = { name: button.name, occurrence: button.occurrence, result: "not-present", detail: "" };
          } else if (clickError) {
            outcome = { name: button.name, occurrence: button.occurrence, result: "error", detail: clickError };
          } else if (newApi.length) {
            const first = newApi[0];
            outcome = {
              name: button.name,
              occurrence: button.occurrence,
              result: "error",
              detail: `${first.status} ${first.method} ${first.url}`,
            };
          } else if (newConsole.length || newPageErr.length) {
            const first = newPageErr[0] ? `pageerror: ${newPageErr[0]}` : newConsole[0];
            outcome = { name: button.name, occurrence: button.occurrence, result: "error", detail: first };
          } else if (
            urlChanged ||
            textChanged ||
            requestCount > beforeRequests ||
            dialogCount > beforeDialogs
          ) {
            outcome = {
              name: button.name,
              occurrence: button.occurrence,
              result: "ok",
              detail: dialogCount > beforeDialogs ? "native dialog accepted" : "",
            };
          } else {
            outcome = { name: button.name, occurrence: button.occurrence, result: "no-effect", detail: "" };
          }

          result.buttons.push(outcome);
          console.log(
            `CLICK ${route} [${outcome.occurrence}] ${outcome.name} -> ${outcome.result}${
              outcome.detail ? ` :: ${outcome.detail}` : ""
            }`,
          );
          save();

          if (active.isClosed()) {
            active = await active.context().newPage();
            attach(active);
          }
          await openRoute(active, route, 2_500).catch(() => undefined);
        }
        result.buttonsDone = true;
      } catch (error) {
        console.log(`BUTTON-PASS-STOPPED ${route} ${firstLine((error as Error).message)}`);
      }
      save();
    }
  } finally {
    const dir = writeOutputs(results, meta);
    console.log(`REPORT ${path.join(dir, "report.json")}`);
    console.log(`REPORT ${path.join(dir, "report.md")}`);
  }
});
