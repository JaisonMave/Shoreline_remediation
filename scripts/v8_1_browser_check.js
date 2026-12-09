// V8.1 W81-8 real-browser check (Node Playwright, preinstalled Chromium). Start the three apps on ports 8601-8603 first
// (see docs/V8_1_DASHBOARD_INTEGRATION.md), with HQ11_LABEL_DIR and TREATMENT_REVIEW_DIR pointing to throwaway directories.
// Usage: node scripts/v8_1_browser_check.js <output_dir>
const { chromium, devices } = require('playwright');
const OUT = process.argv[2];
const sleep = ms => new Promise(r => setTimeout(r, ms));
const errors = [];
async function idle(page) {
  await page.waitForSelector("[data-testid='stApp']", { timeout: 90000 });
  await sleep(2000);
  await page.waitForFunction(() => !document.querySelector("[data-testid='stStatusWidget']"), null, { timeout: 120000 });
  await sleep(1500);
}
async function run(browser, name, opts) {
  const ctx = await browser.newContext(opts);
  const page = await ctx.newPage();
  page.on('pageerror', e => errors.push(`${name}: ${e}`));
  await page.goto('http://localhost:8601/?page=evidence'); await idle(page);
  await page.getByRole('tab', { name: 'Research layers' }).click(); await idle(page);
  await page.getByText('Where each validated model applies').scrollIntoViewIfNeeded(); await sleep(5000);
  await page.screenshot({ path: `${OUT}/${name}_dashboard_research_layers_map.png` });
  await page.locator('[data-testid="stDeckGlJsonChart"]').first().scrollIntoViewIfNeeded(); await sleep(1500);
  await page.screenshot({ path: `${OUT}/${name}_dashboard_research_layers_map2.png` });
  await page.getByText('Landsat monitoring (descriptive)').scrollIntoViewIfNeeded(); await sleep(1000);
  await page.screenshot({ path: `${OUT}/${name}_dashboard_research_layers_monitoring.png` });
  console.log(name, 'dashboard exceptions', await page.locator("[data-testid='stException']").count(),
              'deck canvas', await page.locator('canvas').count());
  await page.goto('http://localhost:8602/'); await idle(page);
  await page.getByLabel('Reviewer id (letters, digits, - or _)').fill('browsercheck');
  await page.getByLabel('Name or role').fill('software check (not a reviewer)');
  await page.getByText('no', { exact: true }).click();
  // Software check only: the label store is a throwaway scratch directory; no label is saved.
  await page.getByText('I am a person entering my own judgement').click();
  await page.getByRole('button', { name: 'Start or resume labelling' }).click(); await idle(page);
  await page.screenshot({ path: `${OUT}/${name}_hq11_annotation.png` });
  await page.getByText('Primary label').first().scrollIntoViewIfNeeded(); await sleep(800);
  await page.screenshot({ path: `${OUT}/${name}_hq11_annotation_form.png` });
  console.log(name, 'hq11 None text', await page.getByText('None', { exact: true }).count());
  console.log(name, 'hq11 exceptions', await page.locator("[data-testid='stException']").count(),
              'images', await page.locator("[data-testid='stImage'] img, [data-testid='stImageContainer'] img").count());
  await page.goto('http://localhost:8603/'); await idle(page);
  await page.getByLabel('Reviewer id (letters, digits, - or _)').fill('browsercheck');
  await page.getByText('I will check each row').click();
  await page.getByRole('button', { name: 'Start or resume' }).click(); await idle(page);
  await page.screenshot({ path: `${OUT}/${name}_treatment_review.png` });
  console.log(name, 'treatment exceptions', await page.locator("[data-testid='stException']").count());
  await ctx.close();
}
(async () => {
  const browser = await chromium.launch();
  await run(browser, 'desktop', { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  await run(browser, 'mobile', { ...devices['iPhone 13'] });
  await browser.close();
  console.log('page errors', JSON.stringify(errors));
})().catch(e => { console.error('FAILED', e.message); process.exit(1); });
