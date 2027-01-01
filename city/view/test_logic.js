// Run the built scripts with Node. The stand-ins below record drawing calls,
// but only the separate browser test can verify pixels, sizes and touch.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const { pathToFileURL, fileURLToPath } = require("node:url");

async function open(url, width, unzip = DecompressionStream) {
  const height = width === 390 ? 844 : 800;
  const read = u => fs.readFileSync(fileURLToPath(u), "utf8");
  const html = read(url);
  const strokes = [], marks = [], files = [];
  const noop = () => {};
  const pen = new Proxy({
    arc(x, y) { this.centre = [x, y]; },
    rect(x, y, w, h) { this.centre = [x + w / 2, y + h / 2]; },
    stroke() {
      strokes.push(this.strokeStyle);
      if (["#ff72cb", "#ffdf46"].includes(this.strokeStyle)) {
        marks.push({ colour: this.strokeStyle, centre: this.centre });
      }
    },
    measureText(text) { return { width: text.length * 8 }; }
  }, { get: (target, key) => target[key] ?? noop });

  function element(tagName) {
    const classes = new Set();
    return {
      tagName, style: {}, children: [], textContent: "", clientWidth: width, clientHeight: height,
      classList: {
        add: name => classes.add(name), remove: name => classes.delete(name),
        toggle: (name, on) => on ? classes.add(name) : classes.delete(name),
        contains: name => classes.has(name)
      },
      setAttribute(k, v) { this[k] = String(v); },
      addEventListener(k, fn) { this["on" + k] = fn; },
      append(...args) { this.children.push(...args); },
      appendChild(child) { this.append(child); return child; },
      insertRow() { return this.appendChild(element("tr")); },
      focus: noop, scrollIntoView: noop, setPointerCapture: noop,
      getContext: () => pen,
      getBoundingClientRect() { return { width, height: this.clientHeight, left: 0, top: 0 }; }
    };
  }
  const nodes = {};
  for (const [, tag, id, attrs] of html.matchAll(/<(\w+) [^>]*?\bid="([^"]+)"([^>]*)>/g)) {
    nodes[id] = element(tag);
    if (id === "map" && url.pathname.endsWith("viewer.html")) nodes[id].clientHeight = 450;
    nodes[id].hidden = attrs.includes("hidden");
    if (id === "warning") nodes[id].textContent = html.match(/<p id="warning">([^<]+)/)[1];
  }
  const get = id => nodes[id];
  if (nodes.catalogue) nodes.catalogue.getBoundingClientRect = () => ({ top: 490, right: 358 });
  if (nodes.player) {
    const dialog = nodes.player;
    dialog.showModal = () => { assert(!dialog.open); dialog.open = true; };
    dialog.close = () => { assert(dialog.open); dialog.open = false; dialog.onclose(); };
    dialog.querySelector = tag => {
      const frame = dialog.children.find(child => child.tagName === tag);
      frame.remove = () => dialog.children.splice(dialog.children.indexOf(frame), 1);
      return frame;
    };
  }
  const document = { createElement: element, getElementById: get, addEventListener: noop, createTextNode: String };
  let now = 0;
  // Browser Location accepts a relative address; Node's URL.href setter does not.
  const pageLocation = {
    get href() { return url.href; },
    set href(value) { url.href = new URL(value, url).href; },
    get search() { return url.search; }
  };
  const context = vm.createContext({
    document, location: pageLocation, innerWidth: width, innerHeight: height, addEventListener: noop,
    performance: { now: () => now }, atob, TextDecoder, URLSearchParams, Blob, Response, DecompressionStream: unzip,
    Path2D: class { moveTo() {} lineTo() {} closePath() {} }, ResizeObserver: class { observe() {} },
    matchMedia: () => ({ addEventListener: noop }), getComputedStyle: () => ({ getPropertyValue: () => "" }),
    requestAnimationFrame(fn) { context.frame = fn; }
  });
  context.window = context;
  function load(src) {
    const file = new URL(src, url);
    assert.equal(file.protocol, "file:");
    files.push(src);
    vm.runInContext(read(file), context);
  }
  document.head = { append(script) {
    if (fs.existsSync(new URL(script.src, url))) { load(script.src); script.onload(); }
    else script.onerror();
  } };
  for (const [, attrs, body] of html.matchAll(/<script([^>]*)>([\s\S]*?)<\/script>/g)) {
    if (attrs.includes('id="data"')) nodes.data.textContent = body;
    else if (attrs.includes("src=")) load(attrs.match(/src="([^"]+)"/)[1]);
    else await vm.runInContext(body, context);
  }
  return { nodes, context, strokes, marks, files, tick: () => context.frame(now += 100) };
}

async function test(width) {
  const root = pathToFileURL(process.argv[2] + "/");
  const city = await open(new URL("pilots/index.html", root), width);
  const n = city.nodes;
  city.tick();
  assert(n.project.children.length > 1);
  n.play.onclick();
  assert.equal(n.play.textContent, "Play");
  n.aboutBtn.onclick();
  assert(n.aboutBack.classList.contains("show"));
  n.aboutClose.onclick();
  assert(!n.aboutBack.classList.contains("show"));
  const hidden = n.details.hidden;
  n.more.onclick();
  assert.equal(n.details.hidden, !hidden);
  n.more.onclick();
  n.project.value = "1";
  n.project.onchange();
  n.vChange.onclick();
  n.zin.onclick();
  city.tick();
  const camera = JSON.stringify(city.context.__city.view());
  const road = city.context.__city.busiest();
  const tap = { type: "pointerup", pointerId: 1, pointerType: width === 390 ? "touch" : "mouse",
                clientX: road.x, clientY: road.y };
  n.map.onpointerdown(tap);
  n.map.onpointerup(tap);
  assert.match(n.infoBody.children[1].textContent, /Cars per hour/);
  assert(n.info.classList.contains("show"));
  n.infoX.onclick();
  assert(!n.info.classList.contains("show"));
  n.speed.onchange({target: {value: "300"}});
  n.play.onclick();
  city.tick();
  const clock = n.clockText.textContent;
  n.vehicleMode.onclick();
  for (let i = 0; i < 5; i++) city.tick();
  assert.equal(n.clockText.textContent, clock);
  assert.deepEqual(city.files, ["manifest.js"]);
  assert(n.panel.hidden && !n.catalogue.hidden);
  assert.equal(n.records.children.length, 11);
  assert.equal(n.pins.children.filter(p => p.className === "pin").length, 7);
  assert.match(n.records.children[0].children[1].children[0].textContent, /Pilot 3206136.*100% of cars.*seed 42/);
  const beforeZoom = n.pins.children[0].style.left;
  n.zin.onclick();
  city.tick();
  assert.notEqual(n.pins.children[0].style.left, beforeZoom);
  n.zhome.onclick();
  city.tick();
  assert.equal(n.pins.children[0].style.left, beforeZoom);
  for (const pin of n.pins.children.filter(p => p.className === "pin")) {
    const x = parseFloat(pin.style.left), y = parseFloat(pin.style.top);
    assert(x > 22 && x < width - 22 && y > 70 && y < (width === 390 ? 490 : 800));
  }
  n.pins.children[0].onclick();
  const player = async () => open(new URL(n.player.children.at(-1).src, new URL("pilots/", root)), width);
  const back = () => {
    assert(n.player.open);
    n.return.onclick();
    assert(!n.player.open && !n.player.children.some(el => el.tagName === "iframe"));
  };
  const ikh = await player();
  assert.deepEqual(ikh.files, ["manifest.js", "recording-1.js"]);
  assert(!ikh.nodes.jJam.hidden);
  assert.match(ikh.nodes.jamKey.textContent, /No lock events/);
  assert.equal(ikh.nodes.warning.textContent, "UNVALIDATED DIAGNOSTIC SIMULATION - not real traffic. Jams may be artificial.");
  ikh.nodes.jJam.onclick();
  ikh.tick();
  const v = ikh.context.__viewer;
  assert.equal(v.view.t, 241);
  assert(!v.view.playing);
  const first = v.drawnCars().filter(c => c.longStop);
  const marked = first.length;
  assert.equal(marked, 33);
  assert(first.every(c => c.inView && c.sy > 64));
  assert(marked > 1 && ikh.strokes.includes("#ffdf46") && ikh.strokes.includes("#ff72cb"));
  for (const colour of ["#ff72cb", "#ffdf46"]) {
    const centres = ikh.marks.filter(m => m.colour === colour).map(m => m.centre);
    assert.deepEqual(centres, Array.from(first, c => [c.sx, c.sy]));
  }
  back();
  n.records.children[1].onclick();
  const post = await player();
  assert.match(post.nodes.title.textContent, /Central Post/);
  assert(post.nodes.jJam.hidden);
  assert.deepEqual(post.files, ["manifest.js", "recording-2.js"]);
  assert.equal(post.nodes.warning.textContent, ikh.nodes.warning.textContent);
  assert.match(post.nodes.waiting.textContent, /461 cars/);
  back();
  // The corridor brings its own lock events: the first circle has three cars.
  n.records.children[2].onclick();
  const corridor = await player();
  assert.match(corridor.nodes.title.textContent, /half of the cars/);
  assert.equal(corridor.nodes.warning.textContent, ikh.nodes.warning.textContent);
  corridor.nodes.jJam.onclick();
  corridor.tick();
  assert.equal(corridor.context.__viewer.view.t, 477);
  assert.match(corridor.nodes.jumpNote.textContent, /First circle: three cars/);
  assert.equal(corridor.marks.filter(m => m.colour === "#ff72cb").length, 3);
  back();
  n.questionTab.onclick();
  assert.equal(n.questions.children.length, 11);
  assert(!n.questionPins.hidden && n.pins.hidden);
  n.compareTab.onclick();
  n.watch.onclick();
  const compare = await player();
  assert.deepEqual(compare.files, ["manifest.js", "recording-4.js", "recording-5.js", "recording-6.js"]);
  const panels = compare.context.__comparison;
  assert(panels, compare.nodes.loading.textContent);
  assert.equal(panels.length, 3);
  const check = compare.context.comparisonProblem, m = panels[0].meta;
  const pair = diff => check([m, { ...m, rule: "Another", ...diff }]);
  assert.equal(pair({}), "");
  assert.match(pair({seed: 43}), /seed/);
  assert.match(pair({schedule_sha256: undefined}), /Missing proof/);
  assert.match(pair({schedule_sha256: "b".repeat(64)}), /Different trips/);
  assert.match(pair({t0: 900}), /Different clocks/);
  assert.match(pair({place: "Elsewhere"}), /Different places/);
  assert.match(pair({step_s: 2}), /Different clocks/);
  assert.match(pair({rule: m.rule}), /different assumed rules/);
  assert.match(check([m]), /two or three/);
  for (const step of [0, 231, 479, 85]) {
    compare.nodes.compareTime.value = step;
    compare.nodes.compareTime.oninput();
    for (const p of panels) {
      const cars = p.trace.vehicles.filter(c => c.start <= step && step < c.start + c.v.length);
      const stops = cars.map(c => {
        const k = step - c.start;
        let j = k;
        while (j >= 0 && c.v[j] < 5) j--;
        return j < 0 ? k + c.initial_stand_s : k - j - 1;
      });
      assert.equal(p.view.t, step);
      assert.equal(p.numbers.textContent, cars.length + " cars inside · " + p.meta.waiting_outside[step] +
        " waiting outside · longest stop " + Math.max(0, ...stops) + " s");
    }
  }
  const firstMap = panels[0];
  const common = firstMap.drawnCars().find(c => c.inView && firstMap.carNear(c.sx, c.sy) === c.id &&
    panels.every(p => p.trace.vehicles.some(v => v.id === c.id && v.start <= 85 && 85 < v.start + v.n)));
  assert(common);
  const pointOnMap = { clientX: common.sx, clientY: common.sy, pointerId: 1 };
  firstMap.canvas.onpointerdown(pointOnMap);
  firstMap.canvas.onpointerup(pointOnMap);
  for (const p of panels) {
    assert.equal(p.view.selected, common.id);
    const c = p.drawnCars().find(v => v.id === common.id);
    assert.equal(c.sx, width / 2);
    assert.equal(c.sy, p.canvas.clientHeight / 2);
  }
  delete firstMap.meta.waiting_outside;
  compare.nodes.compareHome.onclick();
  assert.match(firstMap.numbers.textContent, /unknown waiting outside/);
  back();
  const gap = await open(new URL("gap/viewer.html?compare=recording-1.js&compare=recording-2.js", root), width);
  const split = gap.context.__comparison;
  assert(split, gap.nodes.loading.textContent);
  const seek = step => {
    gap.nodes.compareTime.value = step;
    gap.nodes.compareTime.oninput();
  };
  seek(130);
  const tapCar = (id, releaseStep) => {
    const c = split[0].drawnCars().find(car => car.id === id);
    const event = { clientX: c.sx, clientY: c.sy, pointerId: 1 };
    split[0].canvas.onpointerdown(event);
    if (releaseStep !== undefined) seek(releaseStep);
    split[0].canvas.onpointerup(event);
  };
  tapCar("gap#2");
  assert(split.every(p => p.view.selected === "gap" && p.status.textContent.includes("following")));
  seek(122);
  assert.match(split[0].status.textContent, /absent now/);
  assert.match(split[1].status.textContent, /following/);
  seek(118);
  assert(split.every(p => p.status.textContent.includes("following")));
  gap.nodes.compareHome.onclick();
  // The car disappears between pressing and lifting the finger.
  tapCar("gap", 122);
  assert.match(split[0].status.textContent, /Car gap · absent now/);
  assert.match(split[1].status.textContent, /Car gap · following/);
  gap.nodes.compareHome.onclick();
  tapCar("split#A");
  assert(split.every(p => p.view.selected === "split#A"));
  n.cityMode.onclick();
  city.tick();
  assert.equal(n.vChange["aria-pressed"], "true");
  assert.equal(JSON.stringify(city.context.__city.view()), camera);
  assert(!n.panel.hidden && n.catalogue.hidden);
  assert.equal(n.project.value, "1");
  for (let i = 0; i < 3; i++) city.tick();
  assert.notEqual(n.clockText.textContent, clock);
  n.vCars.onclick();
  assert.equal(n.vCars["aria-pressed"], "true");

  const learned = city.context.recordings.filter(r => r.learned);
  assert.equal(learned.length, 5);
  for (const row of learned) {
    const clip = await open(new URL("pilots/viewer.html?recording=" + row.file, root), width);
    const v = clip.context.__viewer;
    assert(v, clip.nodes.loading.textContent);
    assert.equal(v.view.t, 0);
    assert.equal(v.view.playing, false);
    assert.equal(clip.nodes.warning.textContent, "UNVALIDATED DIAGNOSTIC SIMULATION - not real traffic");
    assert.equal(clip.nodes.recordingSummary.textContent, row.context);
    assert(clip.nodes.title.textContent.includes(row.place));
    if (row.learned.mood === "jam") {
      clip.nodes.jJam.onclick();
      clip.tick();
      assert.match(clip.nodes.jumpNote.textContent, /stood still for 5 minutes and is lifted/);
      assert(clip.strokes.includes("#ff72cb"));
      const event = v.trace.meta.jams[0];
      assert.equal(v.view.t, event.second);
      assert(v.drawnCars().some(c => c.id === event.vehicle || c.id.startsWith(event.vehicle + "#")));
    }
    const other = learned.find(r => r.learned.slug === row.learned.slug && r.learned.mood !== row.learned.mood);
    if (other) {
      assert(!clip.nodes.nextRecording.hidden);
      assert.match(clip.nodes.pairReason.textContent, /would not be a fair comparison/);
      clip.nodes.nextRecording.onclick();
      assert(clip.context.location.href.endsWith(other.file));
      const next = await open(new URL(clip.context.location.href), width);
      assert.equal(next.context.__viewer.view.t, 0);
      assert.equal(next.context.__viewer.trace.meta.learned.mood, other.learned.mood);
      assert.match(clip.context.comparisonProblem([v.trace.meta,next.context.__viewer.trace.meta]), /Different trips, departures or seed/);
    } else assert(clip.nodes.nextRecording.hidden);
  }
  console.log(width + " px Node: all five learned clips, exact lift markers and sequential pairs passed");

  const examples = await open(new URL("examples/index.html", root), width);
  examples.nodes.vehicleMode.onclick();
  examples.tick();
  const records = examples.nodes.records.children;
  examples.nodes.compareTab.onclick();
  examples.nodes.watch.onclick();
  assert.match(examples.nodes.problem.textContent, /two or three/);
  for (const label of examples.nodes.choices.children.slice(0, 2)) label.children[0].checked = true;
  examples.nodes.watch.onclick();
  assert.match(examples.nodes.problem.textContent, /Missing proof/);
  assert(!examples.nodes.player.open);
  examples.nodes.listTab.onclick();
  assert.match(records[0].children[1].children[0].textContent, /Unknown run version.*25% of cars.*seed 0/);
  assert.match(records[3].children[1].children[0].textContent, /^0 · .*0\.001% of cars/);
  assert.equal(examples.nodes.pins.children.length, 0);
  const homeScale = examples.context.__city.view().scale;
  examples.nodes.zin.onclick();
  assert(examples.context.__city.view().scale > homeScale);
  examples.nodes.zhome.onclick();
  assert.equal(examples.context.__city.view().scale, homeScale);

  const example = i => open(new URL("examples/viewer.html?recording=recording-" + i + ".js", root), width);
  const auto = await example(1);
  auto.nodes.jJam.onclick();
  assert.equal(auto.nodes.warning.textContent, ikh.nodes.warning.textContent);
  const a = auto.context.__viewer;
  assert.equal(a.view.t, 244);
  for (const [step, expected] of [[243, ""], [244, "long"], [246, ""]]) {
    a.setStep(step);
    assert.equal(a.drawnCars().filter(c => c.longStop).map(c => c.id).join(), expected);
  }
  const events = await example(2);
  events.nodes.jJam.onclick();
  events.tick();
  assert.equal(events.context.__viewer.view.t, 5);
  assert.equal(events.context.__viewer.view.selected, "long");
  assert.match(events.nodes.jumpNote.textContent, /ASSUMED <first>/);
  assert(events.strokes.includes("#ff72cb") && !events.strokes.includes("#ffdf46"));
  events.marks.length = 0;
  events.context.__viewer.setStep(246);
  assert(!events.marks.some(m => m.colour === "#ff72cb"));
  assert.match((await example(3)).nodes.loading.textContent, /Missing recording-3.js/);
  const point = await example(4);
  point.nodes.jJam.onclick();
  point.tick();
  const u = point.context.__viewer;
  assert.equal(u.view.t, 2);
  assert.equal(u.view.selected, null);
  assert.deepEqual(point.marks, [{ colour: "#ff72cb", centre: [width / 2, 450 / 2 + 32] }]);
  point.marks.length = 0;
  u.setStep(3);
  assert.equal(point.marks.length, 0);
  const old = await open(new URL("standalone.html", root), width);
  assert(old.context.__viewer && !old.nodes.jJam.hidden);
  assert.equal(old.nodes.warning.textContent, "Simulation output, not yet checked against video");
  assert.equal(point.nodes.warning.textContent, old.nodes.warning.textContent);
  const fallback = await open(new URL("standalone.html", root), width, null);
  fallback.nodes.jJam.onclick();
  assert.equal(fallback.context.__viewer.view.t, 244);
  console.log(width + " px Node logic passed, first jump at step 241 with " + marked + " marked cars");
}

test(390).then(() => test(1280)).catch(e => { console.error(e); process.exitCode = 1; });
