// turn the page into a picture: node shot.cjs IN.html OUT.png
const { chromium } = require('playwright');
(async () => { const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1040, height: 800 }, deviceScaleFactor: 2 });
  await p.goto('file://' + require('path').resolve(process.argv[2])); await p.screenshot({ path: process.argv[3], fullPage: true }); await b.close(); })();
