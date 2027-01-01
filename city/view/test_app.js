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
  assert.equal(await page.locator(".record").count(), 11);
  assert.equal(await page.locator(".pin").count(), 7);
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

  const shot = async name => {
    if (process.env.SHOTS) await page.screenshot({ path: process.env.SHOTS + "/" + name + width + ".png", scale: "css" });
  };
  await click("#vehicleMode");
  await press(page.locator(".record").nth(2));
  await viewer.locator("#jJam").waitFor();
  assert.match(await viewer.locator("#title").innerText(), /half of the cars/);
  await back();
  await press(page.locator(".record").nth(3));
  await viewer.locator("#clock", { hasText: "08:" }).waitFor();
  assert.match(await viewer.locator("#warning").innerText(), /cars still overlap/);
  await back();
  await click("#compareTab");
  assert(await page.locator("#watch").evaluate(b => b.getBoundingClientRect().bottom <= innerHeight));
  assert(await page.locator("#choices input").nth(2).evaluate(input => {
    const b = input.getBoundingClientRect();
    return document.elementFromPoint(b.left + b.width / 2, b.top + b.height / 2) === input;
  }));
  await shot("choose");
  await click("#watch");
  const panels = viewer.locator("#panels section");
  await panels.last().waitFor();
  assert.equal(await panels.count(), 3);
  assert.equal(await viewer.locator("#compareClock").innerText(), "08:41:00");
  assert.match(await viewer.locator("#warning").innerText(), /ASSUMED rules - cars still overlap at this junction/);
  assert.equal(await viewer.locator("#warning").textContent(),
    "UNVALIDATED DIAGNOSTIC SIMULATION - ASSUMED rules - cars still overlap at this junction");
  assert(await panels.first().evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  const boxes = await panels.evaluateAll(els => els.map(e => e.getBoundingClientRect().toJSON()));
  assert(boxes.every(b => b.width > 280 && b.height > 140 && b.right <= width));
  for (let i = 1; i < boxes.length; i++)
    assert(phone ? boxes[i].y >= boxes[i-1].bottom : boxes[i].x >= boxes[i-1].right);
  const state = () => panels.first().evaluate(() => window.__comparison.map(p =>
    ({ t: p.view.t, scale: p.cam.s, id: p.view.selected, status: p.status.textContent })));
  await shot("compare");
  await press(viewer.locator("#comparePlay"));
  await viewer.locator("#compareClock", { hasText: /08:41:0[1-9]/ }).waitFor();
  await press(viewer.locator("#comparePlay"));
  const playing = await state();
  assert(playing.every(p => p.t > 0 && p.t === playing[0].t));
  await viewer.locator("#compareTime").evaluate(el => {
    el.value = 120;
    el.dispatchEvent(new Event("input"));
  });
  assert((await state()).every(p => p.t === 120));
  assert.equal(await viewer.locator("#compareClock").innerText(), "08:43:00");
  await press(viewer.locator("#compareIn"));
  const zoom = await state();
  assert(zoom.every(p => p.scale === zoom[0].scale && p.scale > playing[0].scale));
  await press(viewer.locator("#compareHome"));
  const canvas = panels.first().locator("canvas");
  const car = await canvas.evaluate(el => {
    const maps = window.__comparison, box = el.getBoundingClientRect();
    return maps[0].drawnCars().find(c => c.sx > 8 && c.sy > 8 && c.sx < box.width - 8 && c.sy < box.height - 8 &&
      maps[0].carNear(c.sx, c.sy) === c.id && maps.slice(1).some(p =>
        !p.trace.vehicles.some(v => v.id === c.id && v.start <= 120 && 120 < v.start + v.n)));
  });
  assert(car);
  const position = { x: car.sx, y: car.sy };
  if (phone) await canvas.tap({ position });
  else await canvas.click({ position });
  const follow = await state();
  assert(follow.every(p => p.id === car.id && p.status.includes(car.id)));
  assert(follow.some(p => p.status.includes("absent now")));
  assert(follow[0].status.includes("following"));
  await shot("follow");
  await back();
  await press(page.locator("#choices input").nth(2));
  await click("#watch");
  await panels.first().waitFor();
  assert.equal(await panels.count(), 2);
  await viewer.locator("#compareRate").selectOption("5");
  await press(viewer.locator("#comparePlay"));
  await viewer.locator("#compareClock", { hasText: /08:41:0[1-9]/ }).waitFor();
  await press(viewer.locator("#comparePlay"));
  const pair = await state();
  assert(pair[0].t > 0 && pair[0].t === pair[1].t);
  await shot("pair");
  await back();
  await click("#questionTab");
  assert.equal(await page.locator(".questionPin").count(), 14);
  await page.waitForFunction(() => [...document.querySelectorAll(".questionPin")].every(p => {
    const b = p.getBoundingClientRect();
    return document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2) === p;
  }));
  await shot("pins");
  await press(page.locator(".questionPin").first());
  const questions = page.locator("#questions details");
  assert.match(await questions.first().innerText(), /1,120 - 1,140/);
  assert.match(await questions.first().innerText(), /SENSITIVE/);
  await press(page.locator(".questionPin").nth(3));
  assert.match(await questions.nth(3).innerText(), /CANNOT TELL/);
  await shot("study");
  await press(page.locator(".questionPin").nth(1));
  assert.match(await questions.nth(1).innerText(), /Left turn ban/);
  assert.match(await questions.nth(1).innerText(), /No comparison/);
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), width);
  await click("#cityMode");
  assert.deepEqual(await page.evaluate(() => window.__city.view()), camera);

  await page.goto(url("mismatch"));
  await click("#vehicleMode");
  await click("#compareTab");
  await click("#watch");
  await viewer.getByText(/Cannot compare. Different trips, departures or seed/).waitFor();
  assert(!await viewer.locator("#comparison").isVisible());
  await back();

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
  console.log(width + " px · two- and three-panel playback stayed in sync, different schedules refused, " +
              "old recordings opened, only local files requested");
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
