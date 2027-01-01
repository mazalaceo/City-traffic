// The page that shows the simulated cars. Everything drawn comes from the recording (a "ubtrace" file).
"use strict";
(async function () {

const STANDING = 0.5;          // m/s: slower than this counts as standing (our definition)
const $ = id => document.getElementById(id);

// ------------------------------------------------------------ unpack the recording

async function loadTrace(file) {
  // A local script also works when the browser blocks file reads with fetch().
  const data = $("data");
  if (file || !data.textContent.trim()) {
    data.textContent = "";
    if (!/^recording-[a-z0-9-]+\.js$/.test(file)) throw Error("Choose a recording from the city map.");
    await new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = file;
      script.onload = resolve;
      script.onerror = () => reject(Error("Missing " + file + ". Copy the whole folder and try again."));
      document.head.append(script);
    });
  }
  const text = atob(data.textContent.trim());
  const packed = new Uint8Array(text.length);
  for (let i = 0; i < text.length; i++) packed[i] = text.charCodeAt(i);
  let buffer;
  if (window.DecompressionStream) {
    const stream = new Blob([packed]).stream().pipeThrough(new DecompressionStream("gzip"));
    buffer = await new Response(stream).arrayBuffer();
  } else {
    buffer = gunzip(packed).buffer;          // older browsers
  }
  const size = new DataView(buffer).getUint32(0, true);
  const trace = JSON.parse(new TextDecoder().decode(new Uint8Array(buffer, 4, size)));
  let at = Math.ceil((4 + size) / 8) * 8;
  const total = trace.vehicles.reduce((sum, c) => sum + c.n, 0);
  for (const column of trace.columns) {
    const Kind = column.scale ? Int32Array : Float64Array;
    const numbers = new Kind(buffer, at, total);
    at += Math.ceil(total * Kind.BYTES_PER_ELEMENT / 8) * 8;
    let k = 0;
    for (const car of trace.vehicles) {
      const out = new Float64Array(car.n);
      let last = 0;
      for (let j = 0; j < car.n; j++, k++) {
        if (column.scale) { last += numbers[k]; out[j] = last / column.scale; }  // stored as changes
        else out[j] = numbers[k];
      }
      car[column.name] = out;
    }
  }
  return trace;
}

let T;
try {
  const params = new URLSearchParams(location.search);
  if (params.has("compare")) {
    const files = params.getAll("compare");
    if (files.length < 2 || files.length > 3 || new Set(files).size !== files.length)
      throw Error("Choose two or three different recordings.");
    // Each script writes to the same data element. Read one at a time.
    const traces = [];
    for (const file of files) traces.push(await loadTrace(file));
    return compareRecordings(traces, createViewer);
  }
  T = await loadTrace(params.get("recording"));
} catch (e) {
  $("loading").textContent = e.message.startsWith("Cannot compare") ? e.message :
    "Sorry, this page could not read its recording. " + e.message;
  for (const id of ["controls", "zoom", "side", "clockbox"]) $(id).hidden = true;
  return;
}

createViewer(T);

function createViewer(T, panel) {
const meta = T.meta, STEP = meta.step_s, LAST = meta.n_steps - 1, cars = T.vehicles;

if (!panel) $("title").textContent = document.title = meta.title || meta.place || "Traffic recording";
if (!panel && meta.diagnostic) {
  $("warning").textContent = meta.warning || "UNVALIDATED DIAGNOSTIC SIMULATION - not real traffic. Jams may be artificial.";
}

if (!panel && meta.learned) {
  $("recordingContext").hidden = false;
  $("recordingSummary").textContent = meta.context;
  $("recordingGuide").textContent = meta.description;
  const files = Array.isArray(window.recordings) ? window.recordings : [];
  const other = files.find(r => r.learned?.slug === meta.learned.slug && r.learned.mood !== meta.learned.mood);
  if (other) {
    $("nextRecording").hidden = false;
    $("nextRecording").textContent = other.learned.mood === "calm" ? "Now watch a calmer morning" : "Now watch a morning with a jam";
    $("nextRecording").onclick = () => { location.href = "viewer.html?recording=" + encodeURIComponent(other.file); };
    $("pairReason").hidden = false;
    $("pairReason").textContent = "The two mornings do not run side by side: the cars make different trips or chance was different, so it would not be a fair comparison. Watch them one after the other.";
  }
}

// ------------------------------------------------------------ roads

// length of a line and distance helpers
function lengths(shape) {
  const at = [0];
  for (let i = 1; i < shape.length; i++)
    at.push(at[i - 1] + Math.hypot(shape[i][0] - shape[i - 1][0], shape[i][1] - shape[i - 1][1]));
  return at;
}
const lanes = T.lanes.map(l => ({ ...l, at: lengths(l.shape) }));
for (const l of lanes) l.len = l.at[l.at.length - 1];
const laneById = new Map(lanes.map(l => [l.id, l]));

// how far along a lane a point is (metres from the lane's start)
function along(lane, x, y) {
  let best = Infinity, pos = 0;
  for (let i = 1; i < lane.shape.length; i++) {
    const [ax, ay] = lane.shape[i - 1], [bx, by] = lane.shape[i];
    const dx = bx - ax, dy = by - ay, len2 = dx * dx + dy * dy || 1e-9;
    const f = Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / len2));
    const d = Math.hypot(x - ax - f * dx, y - ay - f * dy);
    if (d < best) { best = d; pos = lane.at[i - 1] + f * Math.sqrt(len2); }
  }
  return pos;
}

// point and direction a given distance before the end of a lane
function beforeEnd(lane, back) {
  const want = Math.max(0, lane.len - back);
  for (let i = 1; i < lane.shape.length; i++) {
    if (lane.at[i] >= want || i === lane.shape.length - 1) {
      const [ax, ay] = lane.shape[i - 1], [bx, by] = lane.shape[i];
      const len = lane.at[i] - lane.at[i - 1] || 1, f = (want - lane.at[i - 1]) / len;
      return [ax + (bx - ax) * f, ay + (by - ay) * f, (bx - ax) / len, (by - ay) / len];
    }
  }
}

// direction (unit arrow) of a lane at its end, measured over the last 4 metres
function endDirection(lane) {
  const [x, y] = beforeEnd(lane, 4), [ex, ey] = lane.shape[lane.shape.length - 1];
  const d = Math.hypot(ex - x, ey - y) || 1;
  return [(ex - x) / d, (ey - y) / d];
}

// ------------------------------------------------------------ approaches and signal links

const links = T.links.filter(k => laneById.has(k.from) && laneById.has(k.to));
const TURN = { t: "U-turn", l: "left", L: "slight left", s: "straight", R: "slight right", r: "right" };
const ORDER = { t: 0, l: 1, L: 2, s: 3, R: 4, r: 5 };   // left-most first
const COMPASS = ["north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west"];

// an "approach" is a road that ends at a stop line
const approaches = [];
const approachOfEdge = new Map();
for (const link of links) {
  const lane = laneById.get(link.from);
  if (!approachOfEdge.has(lane.edge)) {
    const [dx, dy] = endDirection(lane);
    // cars driving in direction (dx,dy) come FROM the opposite side
    const from = (Math.atan2(-dx, -dy) * 180 / Math.PI + 360) % 360;
    approachOfEdge.set(lane.edge, approaches.length);
    approaches.push({ edge: lane.edge, side: COMPASS[Math.round(from / 45) % 8], links: [] });
  }
  approaches[approachOfEdge.get(lane.edge)].links.push(link);
}
for (const a of approaches) {
  const twins = approaches.filter(b => b.side === a.side).length;
  a.name = "From " + a.side + (twins > 1 ? " (" + a.edge + ")" : "");
}

// ------------------------------------------------------------ look through every car once

// For each car and step: which approach it is heading for (queues) and which signal link applies.
for (const car of cars) {
  const n = car.x.length;
  car.end = car.start + n - 1;
  car.lane = Array.from(car.l, i => lanes[i]);
  car.appr = new Int16Array(n).fill(-1);
  car.link = new Array(n).fill(null);
  car.crossings = [];                                   // moments this car drove past a stop line
  let next = -1;
  for (let k = n - 1; k >= 0; k--) {
    const lane = car.lane[k];
    if (!lane.internal && approachOfEdge.has(lane.edge)) next = approachOfEdge.get(lane.edge);
    car.appr[k] = next;           // (short join pieces on the way to a stop line count too)
  }
  for (let j = 1; j < n; j++) {
    const before = car.lane[j - 1], now = car.lane[j];
    if (before.internal || now.edge === before.edge || !approachOfEdge.has(before.edge)) continue;
    // it left an approach: find the next ordinary road it reaches
    let k = j;
    while (k < n && car.lane[k].internal) k++;
    const to = k < n ? car.lane[k].edge : null;
    const a = approaches[approachOfEdge.get(before.edge)];
    const fits = a.links.filter(l => to && laneById.get(l.to).edge === to);
    const link = fits.find(l => l.from === before.id) || fits[0] || null;
    car.crossings.push({ j, step: car.start + j, approach: approachOfEdge.get(before.edge), link });
    for (let m = j; m < k; m++) { car.link[m] = link; car.appr[m] = -1; }   // inside the junction: not queueing
    for (let m = j - 1; m >= 0 && car.lane[m].edge === before.edge; m--) car.link[m] = link;
  }
  // cars still waiting when the recording stops: use the lane, if it allows only one link
  for (let j = 0; j < n; j++) {
    const lane = car.lane[j];
    if (car.link[j] || lane.internal || !approachOfEdge.has(lane.edge)) continue;
    const own = links.filter(l => l.from === lane.id);
    if (own.length === 1) car.link[j] = own[0];
  }
  const first = car.crossings.find(c => c.link);
  car.turn = first ? first.link.dir : null;
}

// Standing time observed so far; later segments retain earlier recorded stops.
const byId = new Map(cars.map(c => [c.id, c]));
for (const car of cars) {
  // Only a flagged continuation has a synthetic suffix. IDs can contain '#'.
  const base = (car.after_teleport || car.recording_gap) ? car.id.replace(/#\d+$/, "") : car.id;
  car.base = base;
  let total = 0;
  const part = (car.after_teleport || car.recording_gap) && Number(car.id.slice(base.length + 1));
  if (part) {
    const earlier = byId.get(part > 2 ? base + "#" + (part - 1) : base);
    if (earlier && earlier.waited) total = earlier.waited[earlier.waited.length - 1];
  }
  car.waited = new Uint32Array(car.x.length);
  for (let j = 0; j < car.x.length; j++) {
    if (car.v[j] / 10 < STANDING) total++;
    car.waited[j] = total;
  }
}

// A continuous stop starts with its first standing sample. Never bridge a gap.
const longest = new Float64Array(meta.n_steps);
function findJams() {
  const events = (meta.jams || []).map(e => {
    // Resolve half-step ties forward even if division rounds down (0.15 / 0.1).
    const index = e.second / STEP;
    return { ...e, step: Math.round(index + index * Number.EPSILON) };
  });
  let first = Infinity;
  for (const car of cars) {
    car.longStop = new Uint8Array(car.v.length);
    let start = -(car.initial_stand_s || 0) / STEP;
    for (let j = 0; j < car.v.length; j++) {
      if (car.v[j] / 10 >= STANDING) start = j + 1;
      const step = car.start + j;
      longest[step] = Math.max(longest[step], (j - start) * STEP);
      if ((j - start) * STEP > 120) {
        car.longStop[j] = 1;
        first = Math.min(first, car.start + j);
      }
    }
  }
  if (!events.length) {
    if (!Number.isFinite(first)) return [];
    return carsAt(first).filter(c => c.car.longStop[c.k]).map(c => ({
      step: first, x: c.x, y: c.y, car: c.car, reason: "First continuous stop over two minutes. Lock unknown."
    }));
  }
  // Match a supplied point to a standing front bumper within one metre.
  for (const e of events) {
    let best = 1;
    for (const c of carsAt(e.step)) {
      const distance = Math.hypot(c.x - e.x, c.y - e.y);
      if ((!e.vehicle || c.car.base === e.vehicle) && c.v < STANDING && distance <= best) { best = distance; e.car = c.car; }
    }
  }
  return events.sort((a, b) => a.second - b.second);
}

// how many different cars have driven past a stop line by each step
const throughAt = new Uint32Array(meta.n_steps);
{
  const firstCross = new Map();
  for (const car of cars)
    for (const c of car.crossings)
      if (!firstCross.has(car.base) || c.step < firstCross.get(car.base)) firstCross.set(car.base, c.step);
  for (const step of firstCross.values()) throughAt[step]++;
  for (let k = 1; k < meta.n_steps; k++) throughAt[k] += throughAt[k - 1];
}

// ------------------------------------------------------------ lights

const phases = T.phases;
function phaseIndex(step) {                 // the last change at or before this step (-1 = none yet)
  let lo = -1, hi = phases.length - 1;
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1;
    if (phases[mid][0] <= step) lo = mid; else hi = mid - 1;
  }
  return lo;
}
function stateAt(i, step) {
  const p = phaseIndex(step);
  return p < 0 || i >= phases[p][1].length ? "?" : phases[p][1][i];
}
// the next step at which any of these links changes, or null if the recording never shows it
function nextChange(ids, step) {
  for (let p = phaseIndex(step) + 1; p < phases.length; p++)
    if (ids.some(i => phases[p][1][i] !== stateAt(i, step))) return phases[p][0];
  return null;
}

// rows of the light strip: links of one approach that always show the same colour
const rows = [];
for (const a of approaches) {
  const groups = new Map();
  for (const link of a.links) {
    const sign = phases.map(p => p[1][link.i]).join("");
    if (!groups.has(sign)) groups.set(sign, []);
    groups.get(sign).push(link);
  }
  for (const group of groups.values()) {
    const turns = [...new Set(group.map(l => l.dir))].sort((p, q) => ORDER[p] - ORDER[q]);
    rows.push({ i: group[0].i, name: a.name + ": " + turns.map(d => TURN[d] || d).join(", ") });
  }
}
const allLinkIds = links.map(l => l.i);

// ------------------------------------------------------------ cars at one moment

// where a car is at time t (in steps, may be between two steps); null if it is not on the road
function carAt(car, t) {
  if (t < car.start || (panel ? t >= car.end + 1 : t > car.end)) return null;
  const k = Math.floor(t) - car.start, f = t - Math.floor(t), m = Math.min(k + 1, car.x.length - 1);
  const mix = (arr) => arr[k] + (arr[m] - arr[k]) * f;
  const turn = ((car.a[m] - car.a[k]) % 360 + 540) % 360 - 180;   // turn the short way round
  return { car, k, x: mix(car.x) / 10, y: mix(car.y) / 10, a: (car.a[k] + turn * f + 360) % 360,
           v: mix(car.v) / 10, s: car.s[k] };
}
function carsAt(t) {
  const out = [];
  for (const car of cars) {
    const c = carAt(car, t);
    if (c) out.push(c);
  }
  return out;
}
// the middle of the car (the recording gives the middle of the front bumper)
function centre(c) {
  const r = c.a * Math.PI / 180, half = c.car.length / 2;
  return [c.x - Math.sin(r) * half, c.y - Math.cos(r) * half];
}

// distance from the back of a car (at its k-th step) to the stop line of approach a
function toStopLine(car, k, a) {
  const lane = car.lane[k];
  let dist = lane.len - along(lane, car.x[k] / 10, car.y[k] / 10) + car.length;
  if (approachOfEdge.get(lane.edge) !== a) {      // follow the roads it drove later
    let edge = lane.edge;
    for (let j = k + 1; j < car.x.length; j++) {
      const other = car.lane[j];
      if (other.edge === edge) continue;
      edge = other.edge;
      dist += other.len;
      if (approachOfEdge.get(edge) === a) break;
    }
  }
  return dist;
}
// how far back each approach goes in this recording (the furthest any car was seen)
const roadBehind = approaches.map(() => 0);
for (const car of cars)
  if (car.appr[0] >= 0) roadBehind[car.appr[0]] = Math.max(roadBehind[car.appr[0]], toStopLine(car, 0, car.appr[0]));

// queues per approach at a whole step
function queuesAt(step) {
  const q = approaches.map(() => ({ count: 0, reach: 0 }));
  for (const car of cars) {
    const k = step - car.start;
    if (k < 0 || k >= car.x.length || car.appr[k] < 0 || car.v[k] / 10 >= STANDING) continue;
    const a = car.appr[k];
    q[a].count++;
    q[a].reach = Math.max(q[a].reach, toStopLine(car, k, a));
  }
  q.forEach((one, a) => { one.full = one.count > 0 && one.reach > roadBehind[a] - 10; });
  return q;
}

// ------------------------------------------------------------ the camera and the canvas

const canvas = panel || $("map"), ctx = canvas.getContext("2d");
let W = 300, H = 300, dpr = 1;
const cam = { x: 0, y: 0, s: 3 };       // centre of the view (metres) and pixels per metre
const view = { t: 0, playing: false, speed: 1, colour: "speed", selected: null, follow: false, dirty: true };

const toScreen = (x, y) => [(x - cam.x) * cam.s + W / 2, H / 2 - (y - cam.y) * cam.s];
const toWorld = (sx, sy) => [(sx - W / 2) / cam.s + cam.x, cam.y - (sy - H / 2) / cam.s];
const clampScale = s => Math.max(0.15, Math.min(60, s));

function fit(points, margin, top = 0) {          // show all these points, with some room around them
  if (!points.length) return;
  const xs = points.map(p => p[0]), ys = points.map(p => p[1]);
  const x0 = Math.min(...xs) - margin, x1 = Math.max(...xs) + margin;
  const y0 = Math.min(...ys) - margin, y1 = Math.max(...ys) + margin;
  cam.x = (x0 + x1) / 2; cam.y = (y0 + y1) / 2;
  cam.s = clampScale(Math.min(W / (x1 - x0), (H - top) / (y1 - y0)));
  cam.y += top / (2 * cam.s);
  view.dirty = true;
}
const allPoints = lanes.flatMap(l => l.shape);
const home = () => {
  view.follow = false;
  if (meta.learned && meta.view_bounds) fit(meta.view_bounds, 5);
  else if (links.length) fit(links.map(l => [l.x, l.y]), W < 600 ? 18 : 30); else fit(allPoints, 5);
};
function zoomAt(factor, sx, sy) {                 // zoom while the point under (sx,sy) stays put
  const [x, y] = toWorld(sx, sy);
  cam.s = clampScale(cam.s * factor);
  if (!view.follow) { cam.x = x - (sx - W / 2) / cam.s; cam.y = y + (sy - H / 2) / cam.s; }
  view.dirty = true;
}
function resize() {
  const box = canvas.getBoundingClientRect();
  dpr = window.devicePixelRatio || 1;
  W = Math.max(50, box.width); H = Math.max(50, box.height);
  canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr);
  view.dirty = true;
}

// colours that follow the light/dark setting
let style = {};
function readStyle() {
  const css = getComputedStyle(document.documentElement);
  for (const k of ["ground", "road", "paint", "centre", "path", "text", "soft", "edge"])
    style[k] = css.getPropertyValue("--" + k).trim();
  view.dirty = true;
}

// ------------------------------------------------------------ drawing the roads

function line(shape) {
  const p = new Path2D();
  shape.forEach(([x, y], i) => i ? p.lineTo(x, y) : p.moveTo(x, y));
  return p;
}
// a copy of a line shifted sideways (positive = to the left of the driving direction)
function shifted(shape, by) {
  const normal = i => {
    const [ax, ay] = shape[i], [bx, by2] = shape[i + 1], d = Math.hypot(bx - ax, by2 - ay) || 1;
    return [-(by2 - ay) / d, (bx - ax) / d];
  };
  return shape.map(([x, y], i) => {
    const a = normal(Math.max(0, i - 1)), b = normal(Math.min(shape.length - 2, i));
    let nx = a[0] + b[0], ny = a[1] + b[1];
    const d = Math.hypot(nx, ny) || 1;
    return [x + nx / d * by, y + ny / d * by];
  });
}

const lanePaths = lanes.map(l => ({ path: line(l.shape), width: l.width }));
const junctionPaths = T.junctions.filter(j => j.shape.length > 2).map(j => { const p = line(j.shape); p.closePath(); return p; });
const crossingPaths = T.crossings.map(c => ({ path: line(c.shape), width: c.width }));

// lane lines: dashed between lanes of a road, solid at both edges (drawn by this page, not surveyed)
const dashed = [], kerbs = [], centres = [], stopLines = [], arrows = [];
{
  const edges = new Map();
  for (const l of lanes) if (!l.internal) {
    if (!edges.has(l.edge)) edges.set(l.edge, []);
    edges.get(l.edge).push(l);
  }
  for (const group of edges.values()) {
    group.sort((a, b) => a.index - b.index);        // index 0 is the right-most lane
    kerbs.push(line(shifted(group[0].shape, -group[0].width / 2)));
    const top = group[group.length - 1];
    centres.push(line(shifted(top.shape, top.width / 2)));
    for (const l of group.slice(0, -1)) dashed.push(line(shifted(l.shape, l.width / 2)));
  }
}
// signal bars: a lane with several links shares its width between them
const bars = [];
for (const lane of lanes) {
  const own = links.filter(l => l.from === lane.id).sort((a, b) => ORDER[a.dir] - ORDER[b.dir] || a.i - b.i);
  if (!own.length) continue;
  const [ux, uy] = endDirection(lane), nx = -uy, ny = ux, piece = lane.width / own.length;
  own.forEach((link, j) => bars.push({ i: link.i, x: link.x, y: link.y, ux, uy, nx, ny,
                                        side: lane.width / 2 - piece * (j + 0.5), wide: piece - 0.25 }));
  const [x, y] = [own[0].x, own[0].y];
  stopLines.push(line([[x + nx * lane.width / 2 - ux * 0.2, y + ny * lane.width / 2 - uy * 0.2],
                       [x - nx * lane.width / 2 - ux * 0.2, y - ny * lane.width / 2 - uy * 0.2]]));
  if (lane.len > 14) arrows.push({ at: beforeEnd(lane, 9), turns: [...new Set(own.map(l => l.dir))] });
}

function drawArrow({ at: [x, y, ux, uy], turns }) {
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(Math.atan2(uy, ux));                 // now +x is the driving direction, +y is left
  const heads = { s: [[-2.2, 0], [1.6, 0]], l: [[-2.2, 0], [0, 0], [0, 1.1]], r: [[-2.2, 0], [0, 0], [0, -1.1]],
                  L: [[-2.2, 0], [0, 0], [1.2, 0.9]], R: [[-2.2, 0], [0, 0], [1.2, -0.9]],
                  t: [[-2.2, 0], [0.4, 0], [0.4, 0.9], [-0.6, 0.9]] };
  ctx.strokeStyle = ctx.fillStyle = style.paint;
  ctx.lineWidth = 0.22;
  for (const d of turns) {
    const pts = heads[d];
    if (!pts) continue;
    ctx.beginPath();
    pts.forEach(([px, py], i) => i ? ctx.lineTo(px, py) : ctx.moveTo(px, py));
    ctx.stroke();
    const [ax, ay] = pts[pts.length - 2], [bx, by] = pts[pts.length - 1];
    const a = Math.atan2(by - ay, bx - ax);
    ctx.beginPath();
    ctx.moveTo(bx + Math.cos(a) * 0.8, by + Math.sin(a) * 0.8);
    ctx.lineTo(bx + Math.cos(a + 2.2) * 0.55, by + Math.sin(a + 2.2) * 0.55);
    ctx.lineTo(bx + Math.cos(a - 2.2) * 0.55, by + Math.sin(a - 2.2) * 0.55);
    ctx.fill();
  }
  ctx.restore();
}

function drawRoads() {
  const px = 1 / cam.s;                            // one screen pixel, in metres
  ctx.lineJoin = "round"; ctx.lineCap = "butt";
  ctx.fillStyle = ctx.strokeStyle = style.road;
  for (const p of junctionPaths) ctx.fill(p);
  for (const l of lanePaths) { ctx.lineWidth = l.width + 0.15; ctx.stroke(l.path); }
  ctx.strokeStyle = "rgba(255,255,255,0.55)";      // zebra crossings
  ctx.setLineDash([0.5, 0.6]);
  for (const c of crossingPaths) { ctx.lineWidth = c.width; ctx.stroke(c.path); }
  ctx.strokeStyle = style.paint;
  ctx.lineWidth = Math.max(0.12, px);
  ctx.setLineDash([3, 4]);
  for (const p of dashed) ctx.stroke(p);
  ctx.setLineDash([]);
  for (const p of kerbs) ctx.stroke(p);
  ctx.strokeStyle = style.centre;
  for (const p of centres) ctx.stroke(p);
  ctx.strokeStyle = style.paint;
  ctx.lineWidth = Math.max(0.35, px);
  for (const p of stopLines) ctx.stroke(p);
  if (cam.s > 1.6) for (const a of arrows) drawArrow(a);
}

// ------------------------------------------------------------ drawing lights and cars

const LAMP = { G: "#23e06a", g: "#23e06a", y: "#ffc21a", Y: "#ffc21a", r: "#ff3b30", s: "#ff3b30", u: "#ff8a1a" };
let drawnBars = [];

function drawLights(step) {
  const deep = Math.max(0.9, 5 / cam.s);           // thickness: never thinner than 5 pixels
  drawnBars = [];
  for (const b of bars) {
    const state = stateAt(b.i, step);
    const cx = b.x + b.nx * b.side + b.ux * deep / 2, cy = b.y + b.ny * b.side + b.uy * deep / 2;
    const piece = (from, to, colour) => {            // part of the bar, from 0 (left end) to 1
      const a = b.wide * (0.5 - from), z = b.wide * (0.5 - to), h = deep / 2;
      ctx.fillStyle = colour;
      ctx.beginPath();
      ctx.moveTo(cx + b.nx * a - b.ux * h, cy + b.ny * a - b.uy * h);
      ctx.lineTo(cx + b.nx * z - b.ux * h, cy + b.ny * z - b.uy * h);
      ctx.lineTo(cx + b.nx * z + b.ux * h, cy + b.ny * z + b.uy * h);
      ctx.lineTo(cx + b.nx * a + b.ux * h, cy + b.ny * a + b.uy * h);
      ctx.fill();
    };
    if (state === "g") {                             // striped: green, but give way
      piece(0, 1, "#0d3a1f");
      for (const f of [0, 0.4, 0.8]) piece(f, f + 0.2, LAMP.g);
    } else piece(0, 1, LAMP[state] || "#8b969a");
    const [sx, sy] = toScreen(cx, cy);
    drawnBars.push({ i: b.i, state, x: cx, y: cy, nx: b.nx, ny: b.ny, wide: b.wide, sx, sy });
  }
}

// blend between colour stops: [[value, "#rrggbb"], ...]
function blend(stops, v) {
  let i = 1;
  while (i < stops.length - 1 && v > stops[i][0]) i++;
  const [a, ca] = stops[i - 1], [b, cb] = stops[i];
  const f = Math.max(0, Math.min(1, (v - a) / (b - a)));
  const mix = k => Math.round(parseInt(ca.slice(k, k + 2), 16) * (1 - f) + parseInt(cb.slice(k, k + 2), 16) * f);
  return "#" + [1, 3, 5].map(k => mix(k).toString(16).padStart(2, "0")).join("");
}
const SPEEDS = [[0, "#a46be0"], [4, "#4e93e6"], [8, "#35c4ab"], [14, "#e4ee76"]];          // m/s
const WAITS = [[0, "#e8eef0"], [30, "#ffd166"], [60, "#ff8c42"], [120, "#d7263d"]];        // seconds
const MOVES = { l: "#53a9ff", L: "#53a9ff", s: "#e8eef0", r: "#ffb02e", R: "#ffb02e", t: "#e07be0" };
const UNKNOWN = "#8b969a";
function colourOf(c) {
  if (panel) return c.car.v[c.k] / 10 < STANDING ? "#c499ef" : "#8ddcec";
  if (view.colour === "speed") return blend(SPEEDS, c.v);
  if (view.colour === "wait") return blend(WAITS, c.car.waited[c.k] * STEP);
  return MOVES[c.car.turn] || UNKNOWN;
}

function block(x, y, w, h, colour) { ctx.fillStyle = colour; ctx.fillRect(x, y, w, h); }

let drawnCars = [];
function drawCars(list) {
  const px = 1 / cam.s, blink = !view.playing || Math.floor(performance.now() / 400) % 2 === 0;
  drawnCars = [];
  for (const c of list) {
    const [mx, my] = centre(c), [sx, sy] = toScreen(mx, my);
    const L = c.car.length, width = c.car.width;
    if (sx < -L * cam.s || sy < -L * cam.s || sx > W + L * cam.s || sy > H + L * cam.s) continue;
    const fill = colourOf(c);
    const [fx, fy] = toScreen(c.x, c.y);
    drawnCars.push({ id: c.car.id, x: c.x, y: c.y, a: c.a, fill, sx, sy, fx, fy, longStop: !!c.car.longStop[c.k],
                     inView: sx >= 0 && sy >= 0 && sx <= W && sy <= H });
    ctx.save();
    ctx.translate(c.x, c.y);
    ctx.rotate((90 - c.a) * Math.PI / 180);       // compass angle -> +x is forward, +y is the car's left
    ctx.beginPath();
    const r = Math.min(0.45, width / 4);
    if (ctx.roundRect) ctx.roundRect(-L, -width / 2, L, width, r); else ctx.rect(-L, -width / 2, L, width);
    ctx.fillStyle = fill; ctx.fill();
    ctx.lineWidth = px; ctx.strokeStyle = "#05090a"; ctx.stroke();
    block(-Math.min(1.5, L * 0.32), -width / 2 + 0.2, Math.min(0.6, L * 0.13), width - 0.4, "rgba(5,9,10,0.7)"); // windscreen
    const lamp = Math.max(0.45, 2.2 * px), near = L * cam.s >= 18;   // too small on screen: no lamps
    if (near && c.s & 8) {                                 // brake lights at the back
      for (const side of [-width / 2, width / 2 - lamp]) {
        block(-L - px, side - px, lamp + 2 * px, lamp + 2 * px, "#ffffff");
        block(-L, side, lamp, lamp, "#ff1f1f");
      }
    }
    if (near && blink) {                           // indicators: bit 1 = right, bit 2 = left
      for (const [bit, side] of [[1, -width / 2 - lamp * 0.3], [2, width / 2 - lamp * 0.7]]) {
        if (!(c.s & bit)) continue;
        for (const x of [-lamp, -L]) {
          block(x - px, side - px, lamp + 2 * px, lamp + 2 * px, "#05090a");
          block(x, side, lamp, lamp, "#ffae00");
        }
      }
    }
    if (view.selected === (panel ? c.car.base : c.car.id)) {
      ctx.strokeStyle = style.path; ctx.lineWidth = 2.5 * px;
      ctx.strokeRect(-L - 3 * px, -width / 2 - 3 * px, L + 6 * px, width + 6 * px);
    }
    ctx.restore();
  }
}

// Draw on top of the cars, in screen pixels so marks survive zooming out.
function drawJams(step) {
  ctx.save();
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  const radius = Math.max(2.5, Math.min(5, 1.5 * cam.s));
  const side = 1.7 * radius;
  const ring = (x, y, locked) => {
    ctx.beginPath();
    if (locked) ctx.rect(x - side, y - side, 2 * side, 2 * side);
    else ctx.arc(x, y, radius, 0, 2 * Math.PI);
    ctx.strokeStyle = "#142128"; ctx.lineWidth = radius; ctx.stroke();
    ctx.strokeStyle = locked ? "#ff72cb" : "#ffdf46"; ctx.lineWidth = radius / 2; ctx.stroke();
  };
  for (const c of drawnCars) if (c.longStop) ring(c.sx, c.sy, false);
  for (const e of jams) {
    if (step < e.step || step > e.end) continue;
    const c = drawnCars.find(c => c.id === e.car?.id);
    if (c) ring(c.sx, c.sy, true);
    else if (!e.car) ring(...toScreen(e.x, e.y), true);
  }
  ctx.restore();
}

function partsOf(id) {                            // a teleported car has several entries
  const base = panel ? id : byId.get(id)?.base;
  return cars.filter(c => c.base === base);
}
function drawPath(t) {
  if (!view.selected) return;
  const px = 1 / cam.s;
  ctx.strokeStyle = style.path;
  ctx.lineWidth = 2 * px;
  for (const car of partsOf(view.selected)) {
    const points = j0 => j1 => {
      const out = [];
      for (let j = j0; j <= j1; j++) out.push([car.x[j] / 10, car.y[j] / 10]);
      return out;
    };
    const k = Math.max(-1, Math.min(car.x.length - 1, Math.floor(t) - car.start));
    ctx.setLineDash([]);
    if (k > 0) ctx.stroke(line(points(0)(k)));
    ctx.setLineDash([6 * px, 6 * px]);
    if (k < car.x.length - 1) ctx.stroke(line(points(Math.max(0, k))(car.x.length - 1)));
  }
  ctx.setLineDash([]);
}

function draw() {
  const step = Math.floor(panel ? view.t : view.t + 1e-9);
  const list = carsAt(view.t);
  const selected = view.follow && list.find(c => (panel ? c.car.base : c.car.id) === view.selected);
  if (selected) [cam.x, cam.y] = centre(selected);
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.fillStyle = style.ground;
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  // from here on we draw in metres; y is flipped so that north is up
  ctx.setTransform(dpr * cam.s, 0, 0, -dpr * cam.s, dpr * (W / 2 - cam.x * cam.s), dpr * (H / 2 + cam.y * cam.s));
  drawRoads();
  drawLights(step);
  if (!panel || selected) drawPath(view.t);
  drawCars(list);
  if (!panel) drawJams(step);
  view.dirty = false;
  if (panel) return { inside: list.length, longest: longest[step], present: !!selected };
  showNumbers(step, list);
}

// ------------------------------------------------------------ text next to the map

const [ch, cm, cs] = meta.clock_start.split(":").map(Number);
const startSeconds = ch * 3600 + cm * 60 + (cs || 0);
function clockText(step) {
  const s = Math.floor(startSeconds + step * STEP);
  return [Math.floor(s / 3600) % 24, Math.floor(s / 60) % 60, s % 60].map(n => String(n).padStart(2, "0")).join(":");
}
const seconds = steps => Math.round(steps * STEP);

function table(el, rowsOfCells, head) {
  el.textContent = "";
  for (const [i, cells] of (head ? [head, ...rowsOfCells] : rowsOfCells).entries()) {
    const tr = el.insertRow();
    for (const cell of cells) {
      const td = document.createElement(head && i === 0 ? "th" : "td");
      td.textContent = cell;
      tr.appendChild(td);
    }
  }
}

let shownKey = "";
function showNumbers(step, list) {
  const inView = drawnCars.filter(c => c.inView).length;
  const key = [step, inView, view.selected, view.follow, W].join();
  if (key === shownKey) return;
  shownKey = key;
  $("clock").textContent = clockText(step);
  if (document.activeElement !== $("time")) $("time").value = step;
  $("time").setAttribute("aria-valuetext", clockText(step));
  const next = allLinkIds.length ? nextChange(allLinkIds, step) : null;
  $("lightsin").textContent = !allLinkIds.length ? "no traffic lights" :
    next === null ? "no later light change recorded" : "lights change in " + seconds(next - step) + " s";
  table($("now"), [
    ["Cars on the recorded roads", list.length],
    ["Cars in view", inView],
    ["Standing cars", list.filter(c => c.car.v[c.k] / 10 < STANDING).length],
    ["Cars past a stop line since the start", throughAt[step]],
  ]);
  const q = queuesAt(step);
  table($("queues"), approaches.map((a, i) => [a.name, q[i].count,
        q[i].count ? Math.round(q[i].reach) + " m" + (q[i].full ? " +" : "") : "-"]), ["Approach", "Standing", "Reaches"]);
  drawStrip(step);
  showCar(step);
}

function showCar(step) {
  const car = byId.get(view.selected);
  $("car").hidden = $("chip").hidden = !car;
  if (!car) return;
  const part = partsOf(car.id).find(c => step >= c.start && step <= c.end) || car;
  if (part.id !== car.id) { view.selected = part.id; view.dirty = true; }
  const k = step - part.start, here = k >= 0 && k < part.x.length;
  $("carName").textContent = "Car " + part.base + " (" + part.type + ")";
  const waited = here ? part.waited[k] : step > part.end ? part.waited[part.x.length - 1] : 0;
  const rowsOfCells = [
    ["Now", here ? (part.v[k] / 10 < STANDING ? "standing" : "moving") : "not on the road at this moment"],
    ["Speed", here ? (part.v[k] / 10 * 3.6).toFixed(0) + " km/h" : "-"],
    ["Standing time in clip so far", seconds(waited) + " s"],
    ["From", part.from ?? "not recorded"],
    ["To", part.to ?? "not recorded"],
    ["Turn at the stop line", part.turn ? TURN[part.turn] || part.turn : "not seen in the recording"],
  ];
  if (part.after_teleport) rowsOfCells.push(["Note", "the simulator lifted this car and put it back (teleport)"]);
  table($("carTable"), rowsOfCells);
  // a short version on top of the map, so a phone user need not scroll
  $("chipText").textContent = "Car " + part.base + ": " + rowsOfCells[1][1] + ", stood in clip " + seconds(waited) + " s, " +
    (part.from ?? "?") + " to " + (part.to ?? "?");
  $("follow").textContent = view.follow ? "Stop following" : "Follow";
}

const strip = $("strip"), sctx = strip.getContext("2d");
function drawStrip(step) {
  const rowH = 32, width = Math.max(100, strip.clientWidth), height = rows.length * rowH + 4;
  if (strip.width !== Math.round(width * dpr) || strip.height !== Math.round(height * dpr)) {
    strip.width = Math.round(width * dpr); strip.height = Math.round(height * dpr);   // (slow, so only if needed)
    strip.style.height = height + "px";
  }
  sctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  sctx.clearRect(0, 0, width, height);
  const past = 20 / STEP, future = 60 / STEP;                      // show 20 s back and 60 s ahead
  const barW = width - 46, X = s => (s - (step - past)) / (past + future) * barW;
  const words = [];
  rows.forEach((row, r) => {
    const y = r * rowH;
    sctx.fillStyle = style.text; sctx.font = "12px system-ui, sans-serif"; sctx.textBaseline = "top";
    sctx.fillText(row.name, 0, y + 2, width);
    let p = Math.max(0, phaseIndex(Math.max(0, step - past)));
    for (; p < phases.length && phases[p][0] < step + future; p++) {
      const from = Math.max(phases[p][0], step - past, 0);
      const to = Math.min(p + 1 < phases.length ? phases[p + 1][0] : meta.n_steps, step + future, meta.n_steps);
      if (to <= from) continue;
      const state = phases[p][1][row.i];
      sctx.fillStyle = LAMP[state] || "#8b969a";
      sctx.fillRect(X(from), y + 17, X(to) - X(from) + 0.5, 11);   // +0.5 hides hairline gaps
      if (state === "g") {                                        // stripes = give way
        sctx.fillStyle = "#0d3a1f";
        for (let x = Math.ceil(X(from) / 7) * 7; x < X(to) - 3; x += 7) sctx.fillRect(x, y + 17, 3, 11);
      }
    }
    const change = nextChange([row.i], step);
    const text = change === null ? "-" : seconds(change - step) + " s";
    sctx.fillStyle = style.text; sctx.textAlign = "right";
    sctx.fillText(text, width, y + 16);
    sctx.textAlign = "left";
    sctx.fillRect(X(step) - 1, y + 15, 2, 15);                    // "now"
    words.push(row.name + " " + stateAt(row.i, step) + (change === null ? "" : ", changes in " + text));
  });
  strip.setAttribute("aria-label", "Light timeline. " + words.join("; "));
}

function showLegend() {
  const items = view.colour === "speed"
    ? [[0, "standing"], [4, "14 km/h"], [8, "29 km/h"], [14, "50 km/h or more"]].map(([v, t]) => [blend(SPEEDS, v), t])
    : view.colour === "wait"
      ? [[0, "0 s standing"], [30, "30 s"], [60, "60 s"], [120, "120 s or more"]].map(([v, t]) => [blend(WAITS, v), t])
      : [[MOVES.l, "turns left"], [MOVES.s, "straight"], [MOVES.r, "turns right"], [MOVES.t, "U-turn"], [UNKNOWN, "not seen"]];
  items.push(["#ff1f1f", "brake light"], ["#ffae00", "indicator"]);
  $("legend").textContent = "";
  for (const [colour, text] of items) {
    const span = document.createElement("span"), box = document.createElement("i");
    span.className = "key"; box.style.background = colour;
    span.append(box, text);
    $("legend").append(span);
  }
}

function showWaiting() {
  const waiting = meta.result && meta.result.waiting_outside;
  $("waiting").hidden = !waiting;
  $("waiting").textContent = `The recording counts ${waiting} cars outside at the end of the full run. ` +
    "This total can include trips scheduled after the last simulation step.";
}

function showFacts() {
  const box = $("facts");
  const add = (tag, text, parent = box) => {
    const el = document.createElement(tag);
    el.textContent = text;
    parent.append(el);
    return el;
  };
  add("p", [meta.place, meta.scenario && "scenario: " + meta.scenario].filter(Boolean).join(" - "));
  const meaning = { VERIFIED: "checked against the source named", MAPPED: "from OpenStreetMap, not checked on the street",
                    REPORTED: "an official report says so for the city, not for this junction",
                    ASSUMED: "our own choice" };
  for (const status of Object.keys(meaning)) {
    add("h3", status + ": " + meaning[status]);
    const facts = meta.facts.filter(f => f.status === status);
    if (!facts.length) { add("p", "Nothing listed in this recording."); continue; }
    const ul = add("ul", "");
    for (const f of facts) {
      const li = add("li", f.text, ul);
      if (f.source) add("span", " (source: " + f.source + ")", li).className = "small";
    }
  }
  const r = meta.result || {};
  const names = { scheduled: "cars scheduled", entered: "cars that got onto the road", finished: "cars that finished their trip",
                  waiting_outside: "cars counted outside", teleports: "teleports (cars the simulator lifted away)",
                  overlaps: "overlaps (cars on top of each other)" };
  add("h3", "SOFTWARE TEST · totals reported for the full run");
  const ul = add("ul", "");
  for (const [k, name] of Object.entries(names)) if (r[k] !== undefined) add("li", name + ": " + r[k], ul);
  add("h3", "How this page draws it");
  const how = add("ul", "");
  for (const text of [
    "Lane lines, kerbs and turn arrows are painted by this page from the simulator's road data. They were not surveyed.",
    "Between two recorded moments (" + STEP + " s apart) car movement is filled in with straight steps.",
    "Pedestrians and pedestrian lights are not shown.",
    "Brake lights and indicators appear only when you are zoomed in enough to see them.",
    "The simulator is SUMO " + (meta.sumo_version && meta.sumo_version !== "unknown" ? meta.sumo_version : "(version not recorded)") + ", random seed " + (meta.seed ?? "unknown") + ".",
  ]) add("li", text, how);
}

// ------------------------------------------------------------ "show me" moments, found in the recording

function goTo(t, carId, note) {
  view.t = Math.max(0, Math.min(LAST, t));
  view.playing = false; $("play").textContent = "Play";
  view.selected = carId; view.follow = !!carId;
  if (carId) cam.s = clampScale(Math.max(cam.s, W < 600 ? 7 : 9));
  view.dirty = true; shownKey = "";
  $("jumpNote").textContent = note;
  $("mapwrap").scrollIntoView({ block: "nearest" });
  resize();                  // the note may have made the map smaller: measure it before aiming the camera
}

function findMoments() {
  const before = s => Math.round(s / STEP);
  // 1. most standing cars on one approach
  const counts = approaches.map(() => new Uint16Array(meta.n_steps));
  for (const car of cars)
    for (let k = 0; k < car.x.length; k++)
      if (car.appr[k] >= 0 && car.v[k] / 10 < STANDING) counts[car.appr[k]][car.start + k]++;
  let worst = { count: 1 };
  counts.forEach((arr, a) => arr.forEach((count, step) => {
    if (count > worst.count) worst = { count, step, a };
  }));
  const found = {};
  if (jams.length) {
    const first = jams.filter(e => e.step === jams[0].step);
    $("jamKey").hidden = false;
    $("jamKey").textContent = "Yellow ring · standing continuously for over 2 minutes (ASSUMED). " +
      (meta.learned && meta.jams?.length ? "Pink square · car that stood for 5 minutes, one second before it is lifted out." :
       meta.jams?.length ? "Pink square · lock event supplied in the recording." :
        "Pink square · first long stop. No lock events supplied. A long stop alone cannot prove gridlock.");
    found.jJam = () => {
      const why = [...new Set(first.map(e => e.reason))].join(" ");
      goTo(first[0].step, first.length === 1 && first[0].car ? first[0].car.id : null,
           clockText(first[0].step) + " (+" + Number((first[0].step * STEP).toFixed(3)) + " s) · " + why);
      fit(first.map(e => [e.x, e.y]), 18, 64);  // keep the first markers below the clock
    };
  }
  if (worst.step !== undefined) found.jQueue = () => {
    const q = queuesAt(worst.step)[worst.a];
    goTo(worst.step, null, `${clockText(worst.step)}: ${q.count} standing cars on the approach ` +
         `"${approaches[worst.a].name}", reaching ${Math.round(q.reach)} m back. This is the most in the recording.` +
         (q.full ? " The queue fills the recorded road, so it may go back further." : ""));
    const mine = cars.filter(c => worst.step >= c.start && worst.step <= c.end && c.appr[worst.step - c.start] === worst.a &&
                                  c.v[worst.step - c.start] / 10 < STANDING);
    fit(mine.map(c => [c.x[worst.step - c.start] / 10, c.y[worst.step - c.start] / 10]), 15);
  };
  // 2. a lane change on an ordinary road, while moving
  let change = null;
  for (const car of cars) {
    for (let j = 1; j < car.x.length; j++) {
      const a = car.lane[j - 1], b = car.lane[j];
      if (a.internal || b.internal || a.edge !== b.edge || a.id === b.id || car.v[j] / 10 < 1) continue;
      const step = car.start + j;
      // prefer one near a stop line, after the road has had time to fill
      const score = (approachOfEdge.has(a.edge) ? 2 : 0) + (step * STEP > 60 ? 1 : 0);
      if (!change || score > change.score || (score === change.score && step < change.step))
        change = { car, step, score };
    }
  }
  if (change) found.jLane = () => goTo(Math.max(change.car.start, change.step - before(3)), change.car.id,
    `This car changes lane at ${clockText(change.step)}. Press Play.`);
  // 3. standing although its light says "g", while cars from elsewhere drive through the junction
  let give = null;
  const inside = new Map();                      // step -> approaches of cars moving inside a junction
  for (const car of cars)
    for (const c of car.crossings)
      for (let k = c.j; k < car.x.length && car.lane[k].internal; k++)
        if (car.v[k] / 10 >= 2) {
          if (!inside.has(car.start + k)) inside.set(car.start + k, new Set());
          inside.get(car.start + k).add(c.approach);
        }
  for (const car of cars) {
    let run = 0;
    for (let k = 0; k < car.x.length; k++) {
      const link = car.link[k], lane = car.lane[k], step = car.start + k;
      const atFront = link && car.v[k] / 10 < STANDING && stateAt(link.i, step) === "g" &&
        (lane.internal || lane.len - along(lane, car.x[k] / 10, car.y[k] / 10) < 3);
      const others = atFront && inside.has(step) &&
        [...inside.get(step)].some(a => a !== approachOfEdge.get(laneById.get(link.from).edge));
      run = others ? run + 1 : 0;
      if (run >= before(2) && (!give || run > give.run)) give = { car, step: step - run + 1, run };
    }
  }
  if (give) found.jGive = () => goTo(Math.max(give.car.start, give.step - before(2)), give.car.id,
    `At ${clockText(give.step)} this car stands at a give-way green (g) while a car from another approach ` +
    `drives through the junction.`);
  // 4. first car over a stop line after its light turned from red to green
  let red = null;
  for (let p = 1; p < phases.length && !red; p++) {
    for (const link of links) {
      const was = phases[p - 1][1][link.i], now = phases[p][1][link.i];
      if (!"rsu".includes(was) || !"Gg".includes(now)) continue;
      const step = phases[p][0];
      let first = null;
      for (const car of cars)
        for (const c of car.crossings)
          if (c.link === link && c.step >= step && (!first || c.step < first.step)) first = { car, step: c.step, j: c.j };
      if (!first || first.step - step > before(10)) continue;
      const k = step - 1 - first.car.start;      // was it standing while the light was still red?
      if (k >= 0 && first.car.v[k] / 10 < STANDING) { red = { ...first, green: step, state: now, link }; break; }
    }
  }
  if (red) found.jRed = () => goTo(Math.max(red.car.start, red.green - before(3)), red.car.id,
    `The light turns green${red.state === "g" ? " (g: give way)" : ""} at ${clockText(red.green)}. ` +
    `This car is the first one over that stop line.`);
  for (const [id, go] of Object.entries(found)) {
    $(id).hidden = false;
    $(id).onclick = go;
  }
  $("jumps").hidden = !Object.keys(found).length;
  return { worst, change, give, red };
}

// ------------------------------------------------------------ controls

function setTime(t) {
  view.t = Math.max(0, Math.min(LAST, t));
  view.dirty = true;
}
function setPlaying(on) {
  if (on && view.t >= LAST) view.t = 0;
  view.playing = on;
  $("play").textContent = on ? "Pause" : "Play";
  view.dirty = true;
}
function select(id, follow = true) {
  view.selected = id; view.follow = !!id && follow;
  view.dirty = true; shownKey = "";
}
const jams = findJams();
for (const e of jams) {
  e.end = e.step;
  while (e.car && e.end < e.car.end && e.car.v[e.end + 1 - e.car.start] / 10 < STANDING) e.end++;
}

// Comparison shares the drawing and hit testing, with one controller for all maps.
if (panel) {
  readStyle();
  resize();
  const focus = T.junctions.find(j => j.id === meta.focus_junction);
  if (focus) fit(focus.shape, 18);
  else home();
  return { meta, canvas, cam, view, clockText, resize, draw, carNear,
           tripId: id => byId.get(id).base, drawnCars: () => drawnCars };
}

function stepBy(n) { setPlaying(false); setTime(Math.round(view.t) + n); }

$("play").onclick = () => setPlaying(!view.playing);
$("back").onclick = () => stepBy(-1);
$("fwd").onclick = () => stepBy(1);
$("speed").onchange = e => { view.speed = Number(e.target.value); };
$("colour").onchange = e => { view.colour = e.target.value; view.dirty = true; showLegend(); };
$("time").max = LAST;
$("time").oninput = e => setTime(Number(e.target.value));
$("zin").onclick = () => zoomAt(1.4, W / 2, H / 2);
$("zout").onclick = () => zoomAt(1 / 1.4, W / 2, H / 2);
$("zhome").onclick = home;
$("zall").onclick = () => { view.follow = false; fit(allPoints, 5); };
$("follow").onclick = () => { view.follow = !view.follow; view.dirty = true; shownKey = ""; };
$("close").onclick = $("chipStop").onclick = () => { select(null); };

// tap a car (or close to it)
function carNear(sx, sy) {
  let best = null, bestD = Infinity;
  for (const c of drawnCars) {
    const half = byId.get(c.id).length / 2 * cam.s;
    // distance from the tap to the car's middle line
    const dx = (c.fx - c.sx) || 0, dy = (c.fy - c.sy) || 0;
    const len2 = dx * dx + dy * dy || 1;
    const f = Math.max(-1, Math.min(1, ((sx - c.sx) * dx + (sy - c.sy) * dy) / len2));
    const d = Math.hypot(sx - c.sx - f * dx, sy - c.sy - f * dy);
    if (d < bestD && d < Math.max(14, Math.min(half, 30))) { best = c; bestD = d; }
  }
  return best && best.id;
}

const fingers = new Map();
let moved = 0;
const spot = e => { const b = canvas.getBoundingClientRect(); return [e.clientX - b.left, e.clientY - b.top]; };
canvas.addEventListener("pointerdown", e => {
  canvas.setPointerCapture(e.pointerId);
  if (!fingers.size) moved = 0; else moved = 100;   // a second finger means it is not a tap
  fingers.set(e.pointerId, spot(e));
});
canvas.addEventListener("pointermove", e => {
  if (!fingers.has(e.pointerId)) return;
  const old = [...fingers.values()];
  const [px, py] = fingers.get(e.pointerId), [x, y] = spot(e);
  fingers.set(e.pointerId, [x, y]);
  moved += Math.abs(x - px) + Math.abs(y - py);
  if (fingers.size === 1 && moved > 8) {
    view.follow = false;
    cam.x -= (x - px) / cam.s; cam.y += (y - py) / cam.s;
  } else if (fingers.size === 2) {                  // pinch: zoom around the middle of the two fingers
    const now = [...fingers.values()];
    const gap = p => Math.hypot(p[0][0] - p[1][0], p[0][1] - p[1][1]) || 1;
    const mid = p => [(p[0][0] + p[1][0]) / 2, (p[0][1] + p[1][1]) / 2];
    const [ox, oy] = mid(old), [nx, ny] = mid(now);
    if (!view.follow) { cam.x -= (nx - ox) / cam.s; cam.y += (ny - oy) / cam.s; }
    zoomAt(gap(now) / gap(old), nx, ny);
  }
  view.dirty = true;
});
function lift(e) {
  if (!fingers.has(e.pointerId)) return;
  fingers.delete(e.pointerId);
  if (e.type === "pointerup" && !fingers.size && moved <= 8) {
    const id = carNear(...spot(e));
    if (id) select(id);
  }
}
canvas.addEventListener("pointerup", lift);
canvas.addEventListener("pointercancel", lift);
canvas.addEventListener("wheel", e => {
  e.preventDefault();
  zoomAt(Math.exp(-e.deltaY * 0.0015), ...spot(e));
}, { passive: false });

document.addEventListener("keydown", e => {
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  const on = document.activeElement, tag = on && on.tagName;
  const arrows = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] };
  if (on === canvas && arrows[e.key]) {
    view.follow = false;
    cam.x += arrows[e.key][0] * 40 / cam.s; cam.y += arrows[e.key][1] * 40 / cam.s;
    view.dirty = true;
  } else if (e.key === " " && !["BUTTON", "SELECT", "SUMMARY"].includes(tag)) setPlaying(!view.playing);
  else if ((e.key === "ArrowLeft" || e.key === "ArrowRight") && !["SELECT", "INPUT"].includes(tag))
    stepBy(e.key === "ArrowLeft" ? -1 : 1);
  else if (e.key === "+" || e.key === "=") zoomAt(1.4, W / 2, H / 2);
  else if (e.key === "-") zoomAt(1 / 1.4, W / 2, H / 2);
  else if (e.key === "n" || e.key === "N") {          // follow the next car in view
    const ids = drawnCars.filter(c => c.inView).map(c => c.id);
    if (ids.length) select(ids[(ids.indexOf(view.selected) + 1) % ids.length]);
  } else if (e.key === "Escape") select(null);
  else return;
  e.preventDefault();
});

// ------------------------------------------------------------ start

readStyle();
resize();
home();
showLegend();
showFacts();
showWaiting();
const moments = findMoments();
new ResizeObserver(() => { resize(); shownKey = ""; }).observe(canvas);
matchMedia("(prefers-color-scheme: light)").addEventListener("change", () => { readStyle(); shownKey = ""; });

// Older clips open where roads fill. Learned clips start at their declared window.
if (!meta.learned) {
  const on = new Int32Array(meta.n_steps + 1);
  for (const car of cars) { on[car.start]++; on[car.end + 1]--; }
  for (let k = 1; k < meta.n_steps; k++) on[k] += on[k - 1];
  const most = Math.max(...on.subarray(0, meta.n_steps));
  view.t = Math.max(0, on.findIndex(n => n >= most / 2));
}

let last = performance.now();
function frame(now) {
  const dt = Math.min(0.1, Math.max(0, (now - last) / 1000));
  last = now;
  if (view.playing) {
    view.t += dt * view.speed / STEP;
    if (view.t >= LAST) { view.t = LAST; setPlaying(false); }
    view.dirty = true;
  }
  if (view.dirty) draw();
  requestAnimationFrame(frame);
}
$("loading").hidden = true;
draw();
setPlaying(!meta.learned);
requestAnimationFrame(frame);

// a small window into the page for the automatic tests
window.__viewer = {
  trace: T, view, cam, moments, approaches, rows,
  setStep(t) { setPlaying(false); setTime(t); draw(); },
  setCamera(x, y, s) { view.follow = false; cam.x = x; cam.y = y; cam.s = s; shownKey = ""; draw(); },
  redraw() { shownKey = ""; draw(); },
  drawnCars: () => drawnCars,
  drawnLights: () => drawnBars,
  select(id) { select(id); draw(); },
  size: () => ({ W, H, dpr }),
  queuesAt,
};
}
})();
