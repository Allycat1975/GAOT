// Deep probe: captures every failed request (any URL), console/page errors, and a screenshot.
const { chromium } = require('@playwright/test');

(async () => {
  const base = process.env.BASE || 'http://127.0.0.1:3100';
  const route = process.argv[2] || '/login';
  const shot = process.argv[3] || '/home/hermes/shots/probe.png';
  const browser = await chromium.launch();
  const page = await (await browser.newContext({ viewport: { width: 1440, height: 1000 } })).newPage();
  const net = [], errs = [], failed = [];
  page.on('response', (r) => { if (r.status() >= 400) net.push(`${r.status()} ${r.request().method()} ${r.url().replace(base, '')}`); });
  page.on('requestfailed', (r) => failed.push(`${r.url().replace(base, '')} :: ${(r.failure() || {}).errorText}`));
  page.on('console', (m) => { if (m.type() === 'error') errs.push(m.text().slice(0, 300)); });
  page.on('pageerror', (e) => errs.push('pageerror: ' + String(e).slice(0, 300)));
  await page.goto(base + route, { waitUntil: 'networkidle', timeout: 45000 }).catch((e) => errs.push('goto: ' + e.message));
  await page.waitForTimeout(5000);
  const state = await page.evaluate(() => ({
    text: document.body.innerText.replace(/\s+/g, ' ').slice(0, 500),
    html: document.body.innerHTML.slice(0, 400),
    scripts: [...document.scripts].map((s) => s.src).filter(Boolean),
    rootChildren: (document.getElementById('root') || {}).childElementCount,
    ls: Object.keys(localStorage).slice(0, 10),
    cookies: document.cookie.split('; ').filter(Boolean).length,
  }));
  await page.screenshot({ path: shot, fullPage: true });
  console.log(JSON.stringify({ route, ...state, net: [...new Set(net)].slice(0, 20), failed, errs: [...new Set(errs)].slice(0, 10), shot }, null, 1));
  await browser.close();
})();
