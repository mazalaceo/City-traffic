// Exercise every new clip and both sequential pairs while offline.
const assert = require('node:assert/strict');
const { pathToFileURL } = require('node:url');
const { chromium } = require('playwright');
const fs = require('node:fs');
const path = require('node:path');
const app = process.argv[2];
const shots = process.argv[3];
const rows = JSON.parse(fs.readFileSync(path.join(app,'manifest.js'),'utf8').replace(/^window.recordings = /,'').replace(/;\s*$/,''));
(async () => {
  const browser = await chromium.launch({headless:true,args:['--no-sandbox']});
  try {
    for (const width of [1280,390]) {
      const page = await browser.newPage({viewport:{width,height:width === 390 ? 844 : 800},
        isMobile:width === 390,hasTouch:width === 390,deviceScaleFactor:width === 390 ? 2 : 1,offline:true});
      const errors = [], requests = [];
      page.on('pageerror',e => errors.push(e.message));
      page.on('request',r => requests.push(r.url()));
      for (const row of rows.filter(r => r.learned)) {
        await page.goto(pathToFileURL(path.join(app,'viewer.html')).href+'?recording='+row.file);
        await page.waitForFunction(() => window.__viewer);
        assert.equal(await page.textContent('#warning'),'UNVALIDATED DIAGNOSTIC SIMULATION - not real traffic');
        assert((await page.textContent('#recordingSummary')).includes('in '+row.learned.jammed+' of 15 simulated mornings'));
        assert.match(await page.textContent('#recordingSummary'),/^Software test, not real traffic.*30%.*map is not accepted yet/);
        assert((await page.textContent('#title')).includes(row.place));
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth),width);
        assert.equal(await page.locator('#time').getAttribute('max'),'719');
        assert.equal(await page.textContent('#clock'),await page.evaluate(() => window.__viewer.trace.meta.clock_start));
        assert.equal(await page.evaluate(() => window.__viewer.view.t),0);
        if (row.learned.mood === 'jam') {
          await page.locator('#jJam').click();
          assert.match(await page.textContent('#jumpNote'),/stood still for 5 minutes and is lifted/);
          const pink = await page.locator('#map').evaluate(map => {
            window.__viewer.redraw();
            const p = map.getContext('2d').getImageData(0,0,map.width,map.height).data;
            let count = 0;
            for (let i=0;i<p.length;i+=4) if (p[i]===255 && p[i+1]===114 && p[i+2]===203) count++;
            return count;
          });
          assert(pink > 0,'the logged car has a visible pink marker');
          assert(await page.locator('#warning').evaluate(p => p.getBoundingClientRect().top >= 0));
        }
        if (shots) {
          await page.screenshot({path:path.join(shots,row.learned.slug+'-'+row.learned.mood+'-'+width+'.png'),scale:'css'});
        }
        if (row.learned.slug !== 'chingeltei') {
          assert.match(await page.textContent('#pairReason'),/would not be a fair comparison/);
          await page.locator('#nextRecording').click();
          await page.waitForFunction(() => window.__viewer);
          const other = rows.find(r => r.learned?.slug === row.learned.slug && r.learned.mood !== row.learned.mood);
          assert(page.url().endsWith(other.file));
          assert((await page.textContent('#title')).includes(other.rule));
        }
      }
      const pair = rows.filter(r => r.learned?.slug === 'sambuu');
      await page.goto(pathToFileURL(path.join(app,'viewer.html')).href+'?'+pair.map(r => 'compare='+r.file).join('&'));
      await page.locator('#loading').filter({hasText:'Cannot compare. Different trips, departures or seed.'}).waitFor();
      assert.deepEqual(errors,[]);
      assert(requests.every(r => r.startsWith('file:')));
      await page.close();
      console.log(width+' px: five learned clips, sequential pairs and strict comparison refusal passed offline');
    }
  } finally { await browser.close(); }
})().catch(e => {console.error(e);process.exit(1);});
