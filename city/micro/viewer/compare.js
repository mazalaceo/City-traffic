"use strict";

// Always check the opened files, even if the catalogue says they match.
function comparisonProblem(items) {
  if (items.length < 2 || items.length > 3) return "Choose two or three recordings.";
  const first = items[0];
  for (const m of items) {
    if (typeof m.schedule_sha256 !== "string" || !/^[0-9a-f]{64}$/.test(m.schedule_sha256) ||
        !Number.isSafeInteger(m.seed) || m.seed < 0)
      return "Missing proof of the same trips, departures and seed. Open these recordings separately.";
    if (m.seed !== first.seed || m.schedule_sha256 !== first.schedule_sha256)
      return "Different trips, departures or seed. Choose recordings with the same schedule and seed.";
    if (!Number.isFinite(m.t0) || !Number.isFinite(m.step_s) || m.step_s <= 0 ||
        !Number.isSafeInteger(m.n_steps) || m.n_steps <= 0 || typeof m.clock_start !== "string" ||
        ["t0", "step_s", "n_steps", "clock_start"].some(k => m[k] !== first[k]))
      return "Different clocks or recording windows. Choose the same time and sample interval.";
    if (!m.place && !(Number.isFinite(m.lat) && Number.isFinite(m.lon)))
      return "Missing location. Choose recordings of a known junction.";
    if (["lat", "lon", "place"].some(k => m[k] !== first[k]))
      return "Different places. Choose recordings of the same junction.";
    if (typeof m.rule !== "string" || !m.rule.trim()) return "The assumed rule is missing.";
  }
  if (new Set(items.map(m => m.rule.trim())).size !== items.length)
    return "Choose different assumed rules.";
  return "";
}

function compareRecordings(traces, createViewer) {
  const get = id => document.getElementById(id);
  const meta = traces.map(t => t.meta);
  const problem = comparisonProblem(meta);
  if (problem) throw Error("Cannot compare. " + problem);

  const first = meta[0], last = first.n_steps - 1;
  get("single").hidden = true;
  get("comparison").hidden = false;
  get("title").textContent = "Compare · " + (first.place || "Vehicle recordings") + " · seed " + first.seed;
  const warning = "UNVALIDATED DIAGNOSTIC SIMULATION - ASSUMED rules";
  const notes = [...new Set(meta.map(m => m.warning).filter(Boolean))];
  if (!notes.some(note => note.includes(warning))) notes.unshift(warning);
  get("warning").textContent = notes.join(" · ");

  const panels = traces.map(trace => {
    const box = document.createElement("section");
    const label = document.createElement("h2"), numbers = document.createElement("div");
    const status = document.createElement("div"), canvas = document.createElement("canvas");
    label.textContent = trace.meta.rule;
    canvas.setAttribute("aria-label", trace.meta.rule + " · tap a car to follow");
    box.append(label, status, numbers, canvas);
    get("panels").append(box);
    return { box, trace, canvas, numbers, status };
  });
  for (const p of panels) {
    Object.assign(p, createViewer(p.trace, p.canvas));
    p.home = { ...p.cam };
  }

  const time = get("compareTime"), play = get("comparePlay");
  time.max = last;
  let t = 0, selected = null, playing = false, scale = panels[0].cam.s;
  let previous = performance.now();
  function draw() {
    const step = Math.floor(t);
    const clock = panels[0].clockText(step);
    get("compareClock").textContent = clock;
    time.value = step;
    time.setAttribute("aria-valuetext", clock);
    for (const p of panels) {
      Object.assign(p.view, { t, selected, follow: selected !== null, playing });
      p.cam.s = scale;
      const now = p.draw();
      const outside = p.meta.waiting_outside?.[step];
      p.numbers.textContent = now.inside + " cars inside · " + (outside ?? "unknown") +
        " waiting outside · longest stop " + Number(now.longest.toFixed(3)) + " s";
      p.status.textContent = selected === null ? "" : "Car " + selected +
        (now.present ? " · following" : " · absent now");
    }
  }
  function pause() {
    playing = false;
    play.textContent = "Play";
  }
  function reset() {
    selected = null;
    for (const p of panels) Object.assign(p.cam, p.home);
    scale = panels[0].home.s;
    draw();
  }
  function zoom(factor) {
    scale = Math.min(60, Math.max(0.15, scale * factor));
    draw();
  }
  get("compareHome").onclick = reset;
  get("compareIn").onclick = () => zoom(1.5);
  get("compareOut").onclick = () => zoom(1 / 1.5);
  time.oninput = () => { pause(); t = Number(time.value); draw(); };
  play.onclick = () => {
    if (playing) pause();
    else {
      if (t >= last) t = 0;
      previous = performance.now();
      playing = true;
      play.textContent = "Pause";
    }
    draw();
  };

  for (const p of panels) {
    const canvas = p.canvas;
    let down = null;
    canvas.onpointerdown = e => {
      canvas.setPointerCapture(e.pointerId);
      // A moving car may have left the tap point by the time the finger lifts.
      const box = canvas.getBoundingClientRect();
      const id = p.carNear(e.clientX - box.left, e.clientY - box.top);
      down = { x: e.clientX, y: e.clientY, moved: false, id };
    };
    canvas.onpointermove = e => {
      if (!down) return;
      const dx = e.clientX - down.x, dy = e.clientY - down.y;
      if (!down.moved && Math.hypot(dx, dy) < 6) return;
      down = { x: e.clientX, y: e.clientY, moved: true };
      selected = null;
      for (const other of panels) {
        other.cam.x -= dx / scale;
        other.cam.y += dy / scale;
      }
      draw();
    };
    canvas.onpointercancel = () => { down = null; };
    canvas.onpointerup = e => {
      if (down && !down.moved && down.id !== null) {
        selected = p.tripId(down.id);
        draw();
      }
      down = null;
    };
  }
  const observer = new ResizeObserver(() => {
    for (const p of panels) p.resize();
    draw();
  });
  for (const p of panels) observer.observe(p.canvas);

  function frame(now) {
    if (playing) {
      const dt = Math.max(0, Math.min(0.2, (now - previous) / 1000));
      t = Math.min(last, t + dt * Number(get("compareRate").value) / first.step_s);
      if (t >= last) pause();
      draw();
    }
    previous = now;
    requestAnimationFrame(frame);
  }
  window.__comparison = panels;
  draw();
  requestAnimationFrame(frame);
}
