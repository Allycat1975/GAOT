// Read-only surface probe: visits routes, records status, headings, control counts, console/HTTP errors.
const { chromium } = require('@playwright/test');

(async () => {
  const base = process.env.BASE || 'http://127.0.0.1:3100';
  const routes = process.argv.slice(2);
  const out = [];
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
  const page = await ctx.newPage();
  const errors = [];
  page.on('console', (m) => { if (m.type() === 'error') errors.push('console: ' + m.text().slice(0, 200)); });
  page.on('pageerror', (e) => errors.push('pageerror: ' + String(e).slice(0, 200)));
  page.on('response', (r) => {
    if (r.status() >= 400 && r.url().includes('/api/')) errors.push(`http ${r.status()} ${r.request().method()} ${r.url().replace(base, '')}`);
  });
  for (const route of routes) {
    errors.length = 0;
    let status = null;
    try {
      const resp = await page.goto(base + route, { waitUntil: 'domcontentloaded', timeout: 30000 });
      status = resp ? resp.status() : null;
      await page.waitForTimeout(3000);
    } catch (e) {
      out.push({ route, fatal: String(e).slice(0, 200) });
      continue;
    }
    const info = await page.evaluate(() => ({
      title: document.title,
      heading: (document.querySelector('h1') || {}).innerText || '',
      text: document.body.innerText.replace(/\s+/g, ' ').slice(0, 240),
      buttons: document.querySelectorAll('button').length,
      links: document.querySelectorAll('a').length,
      inputs: document.querySelectorAll('input,textarea,select').length,
      dialogs: document.querySelectorAll('[role=dialog]').length,
    }));
    out.push({ route, status, landed: page.url().replace(base, ''), ...info, errors: [...new Set(errors)].slice(0, 6) });
  }
  await browser.close();
  for (const r of out) console.log(JSON.stringify(r));
})();
