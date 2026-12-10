// V8.2 WP01/WP03 real-browser audit: screenshots of the four areas plus page metrics (scroll height, buttons,
// headings, exceptions, small tap targets, images without alt text). Node Playwright with the preinstalled Chromium.
// Usage: node scripts/v8_2_screens.js <base_url> <out_dir> <label>
const { chromium, devices } = require('playwright');
const [base, out, label] = process.argv.slice(2);
const sleep = ms => new Promise(r => setTimeout(r, ms));
async function idle(page) {
  await page.waitForSelector("[data-testid='stApp']", { timeout: 90000 });
  // wait until the main area holds rendered content (the running indicator is absent before the first script run)
  await page.waitForFunction(() => { const m = document.querySelector("[data-testid='stMain']");
    return m && m.innerText.trim().length > 40; }, null, { timeout: 180000 });
  await sleep(1500);
  await page.waitForFunction(() => !document.querySelector("[data-testid='stStatusWidget']"), null, { timeout: 180000 });
  await sleep(1200);
}
const PAGES = ['overview', 'landing', 'site', 'evidence'];
(async () => {
  const b = await chromium.launch();
  const rows = [];
  for (const [dev, opts] of [['desktop', { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 }],
                             ['mobile', { ...devices['iPhone 13'], deviceScaleFactor: 1 }]]) {
    const ctx = await b.newContext(opts); const page = await ctx.newPage();
    const errs = []; page.on('pageerror', e => errs.push(String(e)));
    for (const p of PAGES) {
      const t = Date.now(); await page.goto(`${base}/?page=${p}`); await idle(page);
      const m = await page.evaluate(() => {
        const vis = el => { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
        const btns = [...document.querySelectorAll('button')].filter(vis);
        const small = btns.filter(e => { const r = e.getBoundingClientRect(); return r.height < 24 || r.width < 24; }).length;
        const main = document.querySelector("[data-testid='stMain']") || document.body;
        return { scroll_px: main.scrollHeight, buttons: btns.length, small_targets: small,
                 headings: document.querySelectorAll('h1,h2,h3').length,
                 exceptions: document.querySelectorAll("[data-testid='stException']").length,
                 img_no_alt: [...document.querySelectorAll('img')].filter(i => !i.alt).length };
      });
      await page.screenshot({ path: `${out}/${label}_${dev}_${p}.png` });
      rows.push({ label, dev, page: p, secs: ((Date.now() - t) / 1000).toFixed(1), ...m, page_errors: errs.length });
    }
    await ctx.close();
  }
  await b.close();
  console.log(JSON.stringify(rows));
})().catch(e => { console.error('FAILED', e.message); process.exit(1); });
