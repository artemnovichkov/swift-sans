// Renders docs/*.html with Chromium: node scripts/preview.js
// CHANNEL=chrome uses the installed Chrome instead of Playwright's own build.
const { chromium } = require("playwright");
const path = require("path");
(async () => {
  const root = path.join(__dirname, "..", "docs");
  const browser = await chromium.launch({ channel: process.env.CHANNEL });
  const shoot = async (source, file, width, height, deviceScaleFactor) => {
    const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor });
    await page.goto(`file://${root}/${source}`);
    await page.evaluate(() => document.fonts.ready);
    await page.screenshot({ path: `${root}/${file}`, fullPage: true });
    await page.close();
  };
  await Promise.all([
    shoot("preview.html#light", "preview-light.png", 1200, 400, 2),
    shoot("preview.html#dark", "preview-dark.png", 1200, 400, 2),
    shoot("og.html", "og.png", 1280, 640, 1),
  ]);
  await browser.close();
})();
