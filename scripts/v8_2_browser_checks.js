// V8.2 WP19: interactive browser checks of the new views. Usage: node scripts/v8_2_browser_checks.js <base_url> <out_dir>
const { chromium } = require('playwright');
const ready = (p) => p.waitForFunction(() => (document.querySelector('[data-testid="stMain"]')?.innerText || '').length > 40
  && !document.querySelector('[data-testid="stStatusWidget"]'), null, { timeout: 120000 });
const exc = (p) => p.locator('[data-testid="stException"]').count();
(async () => {
  const [base, out] = process.argv.slice(2); const b = await chromium.launch(); const res = {};
  const page = await b.newPage({ viewport: { width: 1440, height: 900 } }); const errs = []; page.on('pageerror', e => errs.push(String(e)));
  // 1. Multi-site mode: paste CSV, import, see comparison table
  await page.goto(`${base}/?page=landing`); await ready(page);
  await page.getByText('Several sites (compare)').click(); await page.waitForTimeout(2500); await ready(page);
  const ta = page.locator('textarea').first();
  await ta.fill('site_id,lat,lon\nA,29.43598,-89.83912\nB,51.5,-0.12\n'); await ta.press('Control+Enter'); await page.waitForTimeout(1000);
  const imp = page.getByRole('button', { name: /import/i }).first(); await imp.click(); await page.waitForTimeout(4000); await ready(page);
  const txt = await page.locator('[data-testid="stMain"]').innerText();
  res.multisite = { exceptions: await exc(page), has_table: (await page.locator('[data-testid="stDataFrame"]').count()) > 0,
                    mentions_unavailable_or_abstain: /Unavailable|abstain/i.test(txt) };
  await page.screenshot({ path: `${out}/desktop_multisite.png` });
  // 2. Evidence page: Model performance tab
  await page.goto(`${base}/?page=evidence`); await ready(page);
  await page.getByRole('tab', { name: 'Model performance' }).click(); await page.waitForTimeout(3000); await ready(page);
  const panel = page.locator('[role="tabpanel"]:visible').last();
  res.model_performance = { exceptions: await exc(page), mentions_source: /source|Source/.test(await panel.innerText()) };
  await panel.screenshot({ path: `${out}/desktop_model_performance.png` });
  // 3. Advisor: run and find the assessment ZIP button
  await page.goto(`${base}/?page=site`); await ready(page);
  const run = page.getByRole('button', { name: /run|assess/i }).first(); await run.click(); await page.waitForTimeout(6000); await ready(page);
  res.advisor = { exceptions: await exc(page), zip_button: (await page.getByText('Assessment record (ZIP)').count()) > 0,
                  checklist: (await page.getByText(/Research monitoring checklist/).count()) > 0 };
  res.page_errors = errs.length; console.log(JSON.stringify(res)); await b.close();
})();
