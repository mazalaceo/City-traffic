// Run by pytest against copies in a temporary folder.
const assert = require("node:assert/strict");
const { pathToFileURL } = require("node:url");
const { chromium } = require("playwright");

const warning = "UNVALIDATED DIAGNOSTIC SIMULATION - not real traffic. Jams may be artificial.";
const url = folder => pathToFileURL(process.argv[2] + "/" + folder + "/index.html").href;

async function exercise(browser, width) {
  const phone = width === 390;
  const page = await browser.newPage({ viewport: { width, height: phone ? 844 : 800 },
    isMobile: phone, hasTouch: phone, deviceScaleFactor: phone ? 2 : 1, offline: true });
  page.setDefaultTimeout(5000);
  const errors = [], requests = [];
  page.on("pageerror", e => errors.push(e.message));
  page.on("request", r => requests.push(r.url()));
  const press = target => phone ? target.tap() : target.click();
  const click = selector => press(page.locator(selector));
  const viewer = page.frameLocator("#player iframe");
  const back = async () => {
    await click("#return");
    await page.waitForSelector("iframe", { state: "detached" });
  };

  await page.goto(url("pilots"));
  assert.equal(await page.textContent("#cityMode"), "Whole city (model)");
  assert.equal(await page.textContent("#vehicleMode"), "Vehicle simulation (diagnostic)");
  await click("#play");
  assert.equal(await page.textContent("#play"), "Play");
  await page.selectOption("#speed", "120");
  await click("#aboutBtn");
  assert(await page.isVisible("#about"));
  await click("#aboutClose");
  await click("#more");
  await click("#more");
  // Tap a visible road using the city's existing coordinate helper.
  const road = await page.evaluate(() => {
    const n = JSON.parse(document.querySelector("#data").textContent).roads.n;
    for (let i = 0; i < n; i++) {
      const p = window.__city.locate(i);
      if (p.x > 50 && p.x < innerWidth - 80 && p.y > 160 && p.y < innerHeight - 250 &&
          document.elementFromPoint(p.x, p.y)?.id === "map") return p;
    }
  });
  assert(road);
  if (phone) await page.touchscreen.tap(road.x, road.y);
  else await page.mouse.click(road.x, road.y);
  assert(await page.isVisible("#info"));
  assert.match(await page.innerText("#infoBody"), /Cars per hour/);
  await click("#infoX");
  await page.selectOption("#project", { index: 1 });
  await click("#vChange");
  await click("#zin");
  const camera = await page.evaluate(() => window.__city.view());
  await click("#vehicleMode");
  assert.equal(await page.locator(".record").count(), 3);
  assert.equal(await page.locator(".pin").count(), 3);
  assert.match(await page.locator(".record").first().innerText(), /Ikh Mongol.*[\s\S]*SUMO 1.29.0.*100% of cars.*seed 42/);
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), width);
  assert(!requests.some(r => r.includes("recording-")));
  await page.waitForFunction(() => [...document.querySelectorAll(".pin")].every(p => {
    const b = p.getBoundingClientRect();
    return document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2) === p;
  }));
  await press(page.locator(".pin").first());
  await viewer.locator("#jJam").waitFor();
  assert.equal(await viewer.locator("#warning").innerText(), warning);
  assert(!requests.some(r => r.endsWith("recording-2.js")));
  await press(viewer.locator("#jJam"));
  await viewer.locator("#clock", { hasText: "08:02:00" }).waitFor();
  const lock = await viewer.locator("#map").evaluate(map => {
    const v = window.__viewer;
    const pixels = map.getContext("2d").getImageData(0, 0, map.width, map.height).data;
    let yellow = 0, pink = 0;
    for (let i = 0; i < pixels.length; i += 4) {
      if (pixels[i] !== 255) continue;
      if (pixels[i + 1] === 223 && pixels[i + 2] === 70) yellow++;
      if (pixels[i + 1] === 114 && pixels[i + 2] === 203) pink++;
    }
    return { step: v.view.t, playing: v.view.playing, cars: v.drawnCars().filter(c => c.longStop).length,
             yellow, pink, width: document.documentElement.scrollWidth };
  });
  assert.equal(lock.step, 241);
  assert(!lock.playing && lock.yellow && lock.pink && lock.cars > 1);
  assert(lock.width <= width);
  await viewer.locator("#facts").scrollIntoViewIfNeeded();
  assert(await viewer.locator("#warning").evaluate(p => {
    const b = p.getBoundingClientRect();
    return b.top >= 0 && b.bottom <= innerHeight && !p.querySelector("button");
  }));
  await back();
  await press(page.locator(".record").nth(1));
  await viewer.locator("#clock", { hasText: "08:" }).waitFor();
  assert.equal(await viewer.locator("#warning").innerText(), warning);
  assert.match(await viewer.locator("#title").innerText(), /Central Post/);
  assert(!await viewer.locator("#jJam").isVisible());
  await back();
  await click("#cityMode");
  assert.deepEqual(await page.evaluate(() => window.__city.view()), camera);
  assert.equal(await page.inputValue("#project"), "1");
  assert.equal(await page.getAttribute("#vChange", "aria-pressed"), "true");
  assert.equal(await page.inputValue("#speed"), "120");
  await click("#vCars");
  await click("#play");
  assert.equal(await page.textContent("#play"), "Pause");

  if (phone) {
    await page.goto(url("examples"));
    await click("#vehicleMode");
    assert.match(await page.locator(".record").first().innerText(), /25% of cars.*seed 0/);
    await press(page.locator(".record").first());
    await press(viewer.locator("#jJam"));
    assert.equal(await viewer.locator("#warning").innerText(), warning);
    const stops = await viewer.locator("#map").evaluate(() => {
      const v = window.__viewer;
      const at = step => {
        v.setStep(step);
        return v.drawnCars().filter(c => c.longStop).map(c => c.id);
      };
      return [v.view.t, at(243), at(244), at(246)];
    });
    assert.deepEqual(stops, [244, [], ["long"], []]);
    await back();
    await press(page.locator(".record").nth(1));
    await press(viewer.locator("#jJam"));
    assert.equal(await viewer.locator("#map").evaluate(() => window.__viewer.view.t), 5);
    assert.match(await viewer.locator("#jumpNote").innerText(), /ASSUMED <first>/);
    await back();
    await press(page.locator(".record").last());
    await press(viewer.locator("#jJam"));
    assert.equal(await viewer.locator("#warning").innerText(), "Simulation output, not yet checked against video");
    assert.equal(await viewer.locator("#map").evaluate(() => window.__viewer.view.t), 2);
    await back();
    await press(page.locator(".record").nth(2));
    await viewer.getByText(/Missing recording-3.js/).waitFor();
    await back();
    await click("#cityMode");
    assert(await page.isVisible("#project"));

    await page.goto(pathToFileURL(process.argv[2] + "/standalone.html").href);
    await page.waitForFunction(() => window.__viewer);
    assert.equal(await page.innerText("#warning"), "Simulation output, not yet checked against video");
    assert(await page.isVisible("#jJam"));
  }
  assert.deepEqual(requests.filter(r => !r.startsWith("file:")), []);
  assert.deepEqual(errors, []);
  console.log(width + " px offline SOFTWARE TEST passed", lock);
  await page.close();
}

(async () => {
  const browser = await chromium.launch();
  try {
    await exercise(browser, 1280);
    await exercise(browser, 390);
  } finally {
    await browser.close();
  }
})().catch(e => { console.error(e); process.exitCode = 1; });
