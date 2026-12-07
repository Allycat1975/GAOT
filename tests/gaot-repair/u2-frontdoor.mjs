// Unit 2 check: a signed-out visitor to any protected route lands on /auth with the sign-in form.
// The experimental-settings probe is stalled so the shell never "loads": the redirect must come
// from the session answer, not from that probe. Run against an authenticated instance:
//   PAPERCLIP_DEPLOYMENT_MODE=authenticated PAPERCLIP_HOME=<throwaway> ... pnpm paperclipai onboard --yes --run
//   node tests/gaot-repair/u2-frontdoor.mjs
// Exits 1 when the redirect does not happen within 15s; screenshots the signed-in form on success.
import fs from "node:fs";
import { chromium } from "@playwright/test";

const BASE = process.env.U2_BASE_URL ?? "http://127.0.0.1:3199";
const ROUTES = (process.env.U2_ROUTES ?? "/,/dashboard,/agents/all").split(",");
const TIMEOUT = 15_000;

const browser = await chromium.launch({ args: ["--disable-dev-shm-usage"] });
let failed = false;
try {
  const page = await browser.newPage();
  await page.route("**/api/instance/settings/experimental", () => {
    // Never answered: the shell probe is pending for the life of the page.
  });
  for (const route of ROUTES) {
    await page.goto(`${BASE}${route}`);
    try {
      await page.waitForURL(/\/auth(\?|$)/, { timeout: TIMEOUT });
      await page.locator("input[type=email]").waitFor({ state: "visible", timeout: 5_000 });
      console.log(`PASS ${route} -> ${page.url()}`);
    } catch {
      console.log(`FAIL ${route} -> ${page.url()} (no /auth after ${TIMEOUT}ms)`);
      failed = true;
    }
  }
  if (!failed) {
    fs.mkdirSync("/home/hermes/shots", { recursive: true });
    await page.goto(`${BASE}/`);
    await page.waitForURL(/\/auth(\?|$)/, { timeout: TIMEOUT });
    await page.locator("input[type=email]").waitFor({ state: "visible" });
    await page.screenshot({ path: "/home/hermes/shots/u2-frontdoor.png", fullPage: true });
    console.log("screenshot /home/hermes/shots/u2-frontdoor.png");
  }
} finally {
  await browser.close();
}
process.exit(failed ? 1 : 0);
