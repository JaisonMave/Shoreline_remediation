// V8.2 WP17: browser page-load timings without a fixed settle wait (cold = first load after server start, warm = repeat),
// and N concurrent sessions. Usage: node scripts/v8_2_perf.js <base_url> [n_concurrent]
const { chromium } = require('playwright');
const PAGES = ['overview', 'landing', 'site', 'evidence'];
async function load(browser, base, p) {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } }); const page = await ctx.newPage();
  const t = Date.now(); await page.goto(`${base}/?page=${p}`);
  await page.waitForFunction(() => (document.querySelector('[data-testid="stMain"]')?.innerText || '').length > 40, null, { timeout: 120000 });
  await page.waitForFunction(() => !document.querySelector('[data-testid="stStatusWidget"]'), null, { timeout: 120000 });
  const s = (Date.now() - t) / 1000; await ctx.close(); return s;
}
(async () => {
  const base = process.argv[2], n = parseInt(process.argv[3] || '4');
  const b = await chromium.launch(); const out = { cold: {}, warm: {} };
  for (const p of PAGES) out.cold[p] = await load(b, base, p);
  for (const p of PAGES) out.warm[p] = await load(b, base, p);
  const t = Date.now(); const each = await Promise.all(Array.from({ length: n }, (_, i) => load(b, base, PAGES[i % PAGES.length])));
  out.concurrent = { n, wall_s: (Date.now() - t) / 1000, per_session_s: each };
  console.log(JSON.stringify(out)); await b.close();
})();
