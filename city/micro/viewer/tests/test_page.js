// Browser test: the page must draw what the recording says.
// Run: node test_page.js PAGE.html TRACE.json SCRATCH_FOLDER
const { chromium } = require("playwright");
const fs = require("fs");
const path = require("path");
const { execFileSync } = require("child_process");

const [, , pageFile, traceFile, scratch] = process.argv;
const T = JSON.parse(fs.readFileSync(traceFile, "utf-8"));
const url = "file://" + path.resolve(pageFile);
let failures = 0;
function check(ok, what, detail = "") {
  if (!ok) failures++;
  console.log((ok ? "ok   " : "FAIL ") + what + (detail ? "  [" + detail + "]" : ""));
}

// what the recording itself says, worked out here independently of the page
const last = T.meta.n_steps - 1;
const carsAt = step => T.vehicles.filter(v => step >= v.start && step < v.start + v.x.length);
function stateAt(i, step) {
  let state = "?";
  for (const [s, text] of T.phases) if (s <= step) state = text[i];
  return state;
}
const laneNumber = new Map(T.lanes.map((l, i) => [l.id, i]));

async function open(browser, options = {}, init, file = url) {
  const context = await browser.newContext(options);
  const page = await context.newPage();
  const errors = [];
  page.on("console", m => {    // (the browser's note about reading pixels is caused by this test, not by the page)
    if (["error", "warning"].includes(m.type()) && !m.text().includes("willReadFrequently")) errors.push(m.text());
  });
  page.on("pageerror", e => errors.push(e.message));
  page.on("request", r => { if (!/^(file|data|blob):/.test(r.url())) errors.push("network request " + r.url()); });
  if (init) await page.addInitScript(init);
  await page.goto(file);
  await page.waitForFunction(() => window.__viewer, null, { timeout: 20000 });
  return { page, errors, context };
}

// how many numbers differ between the recording and what the page unpacked
const compareData = page => page.evaluate(trace => {
  let bad = 0, total = 0;
  const data = window.__viewer.trace;
  trace.vehicles.forEach((v, n) => {
    for (const c of ["x", "y", "a", "v", "l", "s"]) {
      if (data.vehicles[n][c].length !== v[c].length) bad++;
      v[c].forEach((value, i) => { total++; if (data.vehicles[n][c][i] !== value) bad++; });
    }
    for (const c of ["id", "length", "width", "from", "to", "start"]) if (data.vehicles[n][c] !== v[c]) bad++;
  });
  for (const key of ["meta", "junctions", "crossings", "links", "phases"])
    if (JSON.stringify(data[key]) !== JSON.stringify(trace[key])) bad++;
  return { bad, total, cars: data.vehicles.length };
}, T);

// the colour of the canvas at a screen point
// pixel number 336 covers 336 up to 337, so round DOWN: rounding up reads the neighbour, on the edge of a stripe
const pixel = (page, x, y) => page.evaluate(([x, y]) => {
  const canvas = document.getElementById("map"), dpr = window.__viewer.size().dpr;
  return Array.from(canvas.getContext("2d").getImageData(Math.floor(x * dpr), Math.floor(y * dpr), 1, 1).data.slice(0, 3));
}, [x, y]);
const rgb = hex => [1, 3, 5].map(k => parseInt(hex.slice(k, k + 2), 16));
const near = (a, b, tol) => a.every((v, i) => Math.abs(v - b[i]) <= tol);

(async () => {
  const browser = await chromium.launch();
  const { page, errors, context } = await open(browser, { viewport: { width: 1280, height: 800 } });

  const data = await compareData(page);
  check(data.bad === 0 && data.cars === T.vehicles.length, "page holds the recording exactly", `${data.total} numbers`);

  // --- cars are drawn where the recording puts them
  const steps = [...Array(8).keys()].map(i => Math.round(last * (i + 1) / 9));
  let compared = 0, wrongPlace = 0, pixels = 0, wrongPixel = 0, missing = 0;
  for (const step of steps) {
    const there = carsAt(step);
    if (!there.length) continue;
    const car = there[step % there.length], k = step - car.start;
    const x = car.x[k] / 10, y = car.y[k] / 10, a = car.a[k];
    const info = await page.evaluate(([step, x, y]) => {
      const V = window.__viewer;
      V.setStep(step); V.setCamera(x, y, 12);
      return { drawn: V.drawnCars(), size: V.size() };
    }, [step, x, y]);
    const drawn = info.drawn.find(c => c.id === car.id);
    if (!drawn) { missing++; continue; }
    compared++;
    const { W, H } = info.size;
    // the camera is centred on the front bumper, so it must be in the middle of the canvas
    if (Math.abs(drawn.x - x) > 1e-9 || Math.abs(drawn.y - y) > 1e-9 || Math.abs(drawn.a - a) > 1e-9 ||
        Math.abs(drawn.fx - W / 2) > 0.01 || Math.abs(drawn.fy - H / 2) > 0.01) wrongPlace++;
    // a point of the body 60 % of the way back, using the compass angle from the recording
    const back = car.length * 0.6, r = a * Math.PI / 180;
    const colour = await pixel(page, W / 2 - Math.sin(r) * back * 12, H / 2 + Math.cos(r) * back * 12);
    pixels++;
    if (!near(colour, rgb(drawn.fill), 6)) wrongPixel++;
  }
  check(compared >= 5 && !wrongPlace && !missing, "drawn car position and angle match the recording",
        `${compared} cars, ${wrongPlace} wrong, ${missing} missing`);
  check(pixels >= 5 && !wrongPixel, "the car's body really is painted behind its front bumper",
        `${pixels} pixels, ${wrongPixel} wrong`);

  // --- between two steps: straight line, angle the short way round
  const turning = T.vehicles.flatMap(v => v.a.slice(1).map((a, k) => ({ v, k, turn: ((a - v.a[k]) % 360 + 540) % 360 - 180 })))
    .filter(c => Math.abs(c.turn) > 3).slice(0, 5);
  let badBetween = 0;
  for (const { v, k, turn } of turning) {
    const d = await page.evaluate(([t, x, y, id]) => {
      window.__viewer.setStep(t); window.__viewer.setCamera(x, y, 8);
      return window.__viewer.drawnCars().find(c => c.id === id);
    }, [v.start + k + 0.5, v.x[k] / 10, v.y[k] / 10, v.id]);
    const off = d ? Math.abs(((d.a - (v.a[k] + turn / 2)) % 360 + 540) % 360 - 180) : 999;
    if (off > 1e-6 || Math.abs(d.x - (v.x[k] + v.x[k + 1]) / 20) > 1e-9) badBetween++;
  }
  check(turning.length && !badBetween, "half-way between steps is half-way", `${turning.length} turning cars`);

  // --- traffic lights
  let lights = 0, painted = 0, badLight = 0, badColour = 0, badPlace = 0, seen = new Set();
  const wrong = [];                                      // what was painted instead, to explain a failure
  const changes = T.phases.slice(0, 8).map(p => p[0]).concat(steps);
  for (const step of changes) {
    const shown = await page.evaluate(step => {
      const V = window.__viewer;
      V.setStep(step);
      document.getElementById("zhome").click(); V.redraw();
      V.setCamera(V.cam.x, V.cam.y, 9);
      return { lights: V.drawnLights(), cars: V.drawnCars(), cam: { ...V.cam }, size: V.size() };
    }, step);
    if (shown.lights.length !== T.links.length) badLight++;
    for (const l of shown.lights) {
      const link = T.links.find(k => k.i === l.i), state = stateAt(l.i, step);
      lights++;
      seen.add(state);
      if (l.state !== state) badLight++;
      const lane = T.lanes[laneNumber.get(link.from)];
      if (Math.hypot(l.x - link.x, l.y - link.y) > lane.width / 2 + 0.7) badPlace++;
      const sx = (l.x - shown.cam.x) * shown.cam.s + shown.size.W / 2;
      const sy = shown.size.H / 2 - (l.y - shown.cam.y) * shown.cam.s;
      if (sx < 3 || sy < 3 || sx > shown.size.W - 80 || sy > shown.size.H - 3) continue;
      const covered = shown.cars.some(c => {             // inside (or nearly inside) a car's rectangle?
        const v = T.vehicles.find(v => v.id === c.id), r = c.a * Math.PI / 180;
        const dx = l.x - c.x, dy = l.y - c.y;
        const behind = -(dx * Math.sin(r) + dy * Math.cos(r)), side = dx * Math.cos(r) - dy * Math.sin(r);
        return behind > -1 && behind < v.length + 1 && Math.abs(side) < v.width / 2 + 1;
      });
      if (covered) continue;
      painted++;
      const want = { G: "#23e06a", g: "#23e06a", y: "#ffc21a", r: "#ff3b30" }[state];
      const got = await pixel(page, sx, sy);
      if (want && !near(got, rgb(want), 30)) { badColour++; wrong.push(`step ${step} light ${l.i} ${state} middle ${sx.toFixed(2)},${sy.toFixed(2)}: ${got}`); }
      // 30 % along the bar: solid for G, a dark stripe for g
      if (state === "G" || state === "g") {
        const off = l.wide * 0.2 * shown.cam.s;
        const c = await pixel(page, sx + l.nx * off, sy - l.ny * off);
        if (near(c, rgb("#23e06a"), 30) !== (state === "G")) {
          badColour++;
          wrong.push(`step ${step} light ${l.i} ${state} side ${(sx + l.nx * off).toFixed(2)},${(sy - l.ny * off).toFixed(2)}: ${c}`);
        }
      }
    }
  }
  check(lights > 0 && !badLight, "light states match the recording", `${lights} checks, states seen ${[...seen].join("")}`);
  check(painted > 50 && !badColour && !badPlace, "lights are painted in that colour at their stop line",
        `${painted} pixels, ${badColour} wrong colour, ${badPlace} wrong place${wrong.map(w => "; " + w).join("")}`);

  // --- tap a car to follow it
  const target = await page.evaluate(step => {
    const V = window.__viewer;
    V.setStep(step); document.getElementById("zhome").click(); V.redraw();
    const { W, H } = V.size();
    const c = V.drawnCars().find(c => c.sx > 50 && c.sy > 120 && c.sx < W - 120 && c.sy < H - 80);
    const box = document.getElementById("map").getBoundingClientRect();
    return c && { id: c.id, x: box.left + c.sx, y: box.top + c.sy };
  }, steps[3]);
  await page.mouse.click(target.x, target.y);
  await page.waitForTimeout(100);
  check(await page.evaluate(() => window.__viewer.view.selected) === target.id && await page.isVisible("#car"),
        "clicking a car selects it", target.id);
  await page.click("#play");
  await page.waitForTimeout(700);
  const follow = await page.evaluate(() => {
    const V = window.__viewer, c = V.drawnCars().find(c => c.id === V.view.selected), { W, H } = V.size();
    return { t: V.view.t, d: c && Math.hypot(c.sx - W / 2, c.sy - H / 2) };
  });
  check(follow.t > steps[3] && (follow.d === undefined || follow.d < 2), "the camera follows while playing",
        `car ${follow.d?.toFixed(2)} px from the middle`);
  await page.click("#play");

  // --- keyboard
  await page.evaluate(() => { document.activeElement.blur(); window.__viewer.setStep(100); });
  await page.keyboard.press("ArrowRight"); await page.keyboard.press("ArrowRight"); await page.keyboard.press("ArrowLeft");
  const stepped = await page.evaluate(() => window.__viewer.view.t);
  await page.keyboard.press(" ");
  const playing = await page.evaluate(() => window.__viewer.view.playing);
  await page.keyboard.press(" "); await page.keyboard.press("Escape");
  await page.keyboard.press("n");
  const picked = await page.evaluate(() => window.__viewer.view.selected);
  check(stepped === 101 && playing && !!picked, "keyboard: step, play, pick a car");

  // --- the "show me" buttons must be true
  const moments = await page.evaluate(() => {
    const m = window.__viewer.moments;
    return { queue: m.worst.step === undefined ? null : { step: m.worst.step, count: m.worst.count },
             change: m.change && { id: m.change.car.id, step: m.change.step },
             give: m.give && { id: m.give.car.id, step: m.give.step, i: m.give.car.link[m.give.step - m.give.car.start].i },
             red: m.red && { id: m.red.car.id, step: m.red.step, green: m.red.green, i: m.red.link.i } };
  });
  const car = id => T.vehicles.find(v => v.id === id);
  if (moments.change) {
    const v = car(moments.change.id), k = moments.change.step - v.start;
    const a = T.lanes[v.l[k - 1]], b = T.lanes[v.l[k]];
    check(a.edge === b.edge && a.id !== b.id, "lane change button: the car really changes lane");
  }
  if (moments.give) {
    const v = car(moments.give.id), k = moments.give.step - v.start;
    const fromEdge = T.lanes[laneNumber.get(T.links.find(l => l.i === moments.give.i).from)].edge;
    // some other car is moving inside the junction and did not come from this car's road
    const others = carsAt(moments.give.step).filter(o => {
      let j = moments.give.step - o.start;
      if (o.id === v.id || !T.lanes[o.l[j]].internal || o.v[j] < 20) return false;
      while (j >= 0 && T.lanes[o.l[j]].internal) j--;
      return j >= 0 && T.lanes[o.l[j]].edge !== fromEdge;
    });
    check(v.v[k] < 5 && stateAt(moments.give.i, moments.give.step) === "g" && others.length > 0,
          "give-way button: standing on its own g while another road's car drives through", `${others.length} moving`);
  }
  if (moments.red) {
    const r = moments.red;
    check("Gg".includes(stateAt(r.i, r.green)) && !"Gg".includes(stateAt(r.i, r.green - 1)) && r.step >= r.green,
          "after-red button: the light really turns green, the car crosses after");
  }
  for (const id of ["jQueue", "jLane", "jGive", "jRed"]) {
    const exists = !!moments[{ jQueue: "queue", jLane: "change", jGive: "give", jRed: "red" }[id]];
    check(await page.isVisible("#" + id) === exists, `${id} is ${exists ? "shown" : "hidden"}`);
    if (exists) await page.click("#" + id);
  }
  check(!errors.length, "desktop: no console errors or network requests", errors.join(" | "));
  await context.close();

  // --- a phone: 390 px wide, touch
  const phone = await open(browser, { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true,
                                       deviceScaleFactor: 2, colorScheme: "light" });
  const p = phone.page;
  const wide = await p.evaluate(() => document.documentElement.scrollWidth);
  check(wide <= 390, "phone: nothing sticks out sideways", wide + " px");
  check(await p.isVisible("#warning") && await p.isVisible("#play") && await p.isVisible("#map"), "phone: map and buttons visible");
  const tap = await p.evaluate(step => {
    const V = window.__viewer;
    V.setStep(step);
    const { W, H } = V.size();
    const c = V.drawnCars().find(c => c.sx > 40 && c.sy > 100 && c.sx < W - 80 && c.sy < H - 80);
    const box = document.getElementById("map").getBoundingClientRect();
    return c && { id: c.id, x: box.left + c.sx, y: box.top + c.sy };
  }, steps[3]);
  await p.touchscreen.tap(tap.x, tap.y);
  await p.waitForTimeout(100);
  check(await p.evaluate(() => window.__viewer.view.selected) === tap.id && await p.isVisible("#chip"),
        "phone: tapping a car shows its details on the map");
  const touch = await phone.context.newCDPSession(p);
  const before = await p.evaluate(() => { window.__viewer.view.follow = false; return window.__viewer.cam.s; });
  const fingers = d => [{ x: 195 - d, y: 300, id: 1 }, { x: 195 + d, y: 300, id: 2 }];
  await touch.send("Input.dispatchTouchEvent", { type: "touchStart", touchPoints: fingers(30) });
  for (const d of [45, 60]) await touch.send("Input.dispatchTouchEvent", { type: "touchMove", touchPoints: fingers(d) });
  await touch.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] });
  const after = await p.evaluate(() => window.__viewer.cam.s);
  check(after > before * 1.6, "phone: two fingers zoom", `${before.toFixed(1)} to ${after.toFixed(1)} px per metre`);
  check(!phone.errors.length, "phone: no console errors", phone.errors.join(" | "));
  await phone.context.close();

  // --- an old browser without the built-in unzip
  const old = await open(browser, {}, () => { delete window.DecompressionStream; });
  const again = await compareData(old.page);
  check(again.bad === 0 && !old.errors.length, "without DecompressionStream the page still reads everything");
  await old.context.close();

  // --- a teleport: the car is in two pieces and must not slide between them (made by cutting one test car)
  const cut = JSON.parse(JSON.stringify(T));
  const v = cut.vehicles.find(c => c.x.length > 40);
  const second = { ...v, id: v.id + "#2", after_teleport: true, start: v.start + 30 };
  for (const c of ["x", "y", "a", "v", "l", "s"]) { second[c] = v[c].slice(30); v[c] = v[c].slice(0, 20); }
  cut.vehicles.push(second);
  const cutJson = path.join(scratch, "teleport.json"), cutHtml = path.join(scratch, "teleport.html");
  fs.writeFileSync(cutJson, JSON.stringify(cut));
  execFileSync("python3", [path.join(__dirname, "..", "make_page.py"), cutJson, cutHtml]);
  const tp = await open(browser, {}, null, "file://" + cutHtml);
  const counts = await tp.page.evaluate(([times, id]) => times.map(t => {
    const V = window.__viewer;
    V.setStep(t); V.setCamera(V.cam.x, V.cam.y, 0.5);
    return V.drawnCars().filter(c => c.id === id || c.id === id + "#2").length;
  }), [[v.start + 19, v.start + 19.5, v.start + 25, v.start + 30], v.id]);
  check(counts.join() === "1,0,0,1" && !tp.errors.length, "teleport: no car is drawn in the gap", counts.join());
  await tp.context.close();

  // --- a recording with no cars and no lights must still open
  const bare = { ...T, vehicles: [], links: [], phases: [] };
  const bareJson = path.join(scratch, "bare.json"), bareHtml = path.join(scratch, "bare.html");
  fs.writeFileSync(bareJson, JSON.stringify(bare));
  execFileSync("python3", [path.join(__dirname, "..", "make_page.py"), bareJson, bareHtml]);
  const empty = await open(browser, {}, null, "file://" + bareHtml);
  check(!empty.errors.length && !(await empty.page.isVisible("#jQueue")) && !(await empty.page.isVisible("#jRed")),
        "an empty recording opens, with no show-me buttons", empty.errors.join(" | "));
  await empty.context.close();

  await browser.close();
  console.log(failures ? failures + " check(s) FAILED" : "all checks passed");
  process.exit(failures ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
