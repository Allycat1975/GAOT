import assert from "node:assert/strict";
import fs from "node:fs";
import { chromium } from "@playwright/test";

const accounts = JSON.parse(fs.readFileSync("/home/hermes/backup/stage0-20261224/test-accounts.json", "utf8"));
const CONSOLE = "http://127.0.0.1:3100";
const OPERATOR = "http://127.0.0.1:3214";
const RUN = "HTTP-20261224-200804-82719c";
const browser = await chromium.launch({ headless: true, args: ["--disable-dev-shm-usage"] });
const context = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
const signIn = await context.request.post(`${CONSOLE}/api/auth/sign-in/email`, {
  data: { email: accounts.email, password: accounts.password },
});
assert.ok(signIn.ok(), `console sign-in failed: ${signIn.status()}`);

const page = await context.newPage();
const errors = [];
page.on("pageerror", (error) => errors.push(String(error)));
await page.goto(`${OPERATOR}/`, { waitUntil: "domcontentloaded" });
await page.waitForSelector("h1");
assert.match(await page.textContent("h1"), /GAOT operator/);
const body = await page.textContent("body");
for (const expected of ["GAOT Test Guardian", "Canonical actor: mapped", "Runs", RUN, "ACCEPTED", "VERIFIER_REPORT", "Critic reviews"]) {
  assert.ok(body.includes(expected), `operator home missing: ${expected}`);
}
await page.screenshot({ path: "/home/hermes/gaot-reports/operator-home.png", fullPage: true });

await page.click(`a[href="/?run=${RUN}"]`);
await page.waitForLoadState("domcontentloaded");
const runBody = await page.textContent("body");
for (const expected of ["Verification", "trust tier", "local-only", "13/13 PASS", "Oracle panel", "block", "Escalation queue", "Guardian verdict"]) {
  assert.ok(runBody.includes(expected), `run detail missing: ${expected}`);
}
await page.screenshot({ path: "/home/hermes/gaot-reports/operator-run-detail.png", fullPage: true });

await page.fill('textarea[name="rationale"]', "Browser evidence: duplicate acceptance must be blocked before reaching Mycelium.");
await page.click('button:has-text("Send guardian verdict")');
await page.waitForLoadState("domcontentloaded");
const blockedBody = await page.textContent("body");
assert.ok(blockedBody.includes("Guardian verdict blocked"), "blocked precondition result was not shown");
assert.ok(blockedBody.includes("ACCEPT requires AWAITING_REVIEW work; work unit is ACCEPTED"), "blocked reason missing");
await page.screenshot({ path: "/home/hermes/gaot-reports/operator-blocked.png", fullPage: true });
assert.deepEqual(errors, [], `page errors: ${errors.join(" | ")}`);
await browser.close();
console.log(JSON.stringify({ ok: true, screenshots: ["operator-home.png", "operator-run-detail.png", "operator-blocked.png"] }));
