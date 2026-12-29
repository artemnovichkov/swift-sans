// Renders docs/preview.html with Chromium: node scripts/preview.js
const { chromium } = require("playwright");
const path = require("path");
(async () => {
  const root = path.join(__dirname, "..", "docs");
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1200, height: 400 }, deviceScaleFactor: 2 });
  for (const theme of ["light", "dark"]) {
    await page.goto("about:blank");
    await page.goto(`file://${root}/preview.html#${theme}`);
    await page.evaluate(() => document.fonts.ready);
    await page.screenshot({ path: `${root}/preview-${theme}.png`, fullPage: true });
  }
  await browser.close();
})();
