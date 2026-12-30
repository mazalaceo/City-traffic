#!/usr/bin/env python3
"""
BUILD THE VIEWER PAGE: city/view/index.html

    python3 city/scripts/export_view.py              # picks the middle setting itself (takes a while)
    python3 city/scripts/export_view.py --setting 7  # skip the picking, use setting number 7 (0-19)

What it does, in plain words:
  1. Picks ONE of the 20 calibrated settings: the one whose average car trip today is the middle one
     (the median) of the 20. The picture shows that one version of the model.
  2. Solves the rush hour accurately for "today" and for the four example projects ("soon" state:
     the same trips, people just choose new routes).
  3. For each of these it draws ~8000 sample trips. A trip is a real pair of neighbourhoods
     (chosen in proportion to how many trips the model has between them) driving along a real route.
     The model's answer is a MIX of many rounds of route choice, so each sample trip first picks a
     round (in proportion to that round's share of the final traffic) and then takes the fastest
     route under that round's road times. So the cars honestly split over several routes.
  4. CHECKS that the sample trips reproduce the model's traffic on every road piece.
  5. Writes one self-contained file: the page template (view/template.html) with all data inside.
"""
import base64
import json
import pathlib
import re
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
CITY_DIR = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(CITY_DIR))
from model import KX, KY, CENTRE, City, _tree, load, make_od, solve  # noqa: E402
from test_road import apply, hours  # noqa: E402

N_SAMPLES = 8000          # sample trips per picture (one dot stands for total trips / this)
SEED = 20260101           # fixed, so rebuilding gives the same page
HOUR = 3600               # seconds in the rush hour that loops on the page

# the scenarios, in the order of the menu: (file stem, short plain name shown on the page)
SCENARIOS = [
    ("example_new_bridge", "New railway bridge"),
    ("example_peace_avenue_bus_lane", "Bus lane on Peace Avenue"),
    ("example_fewer_car_trips", "10 % fewer car trips"),
    ("example_better_signals", "Better signals in the centre"),
]


# ------------------------------------------------------------------ small helpers
def b64(a, dtype):
    """Pack a numpy array as base64 text (the page unpacks it into a typed array)."""
    return base64.b64encode(np.ascontiguousarray(a, dtype=dtype).tobytes()).decode("ascii")


def to_metres(lat, lon):
    """Latitude/longitude -> metres east (x) and north (y) of Sukhbaatar Square."""
    return (lon - CENTRE[1]) * KX * 1000, (lat - CENTRE[0]) * KY * 1000


def shapes_to_arrays(shapes):
    """Road shapes -> one flat Int32 list of x,y in metres, plus the number of points of each road."""
    pts, counts = [], []
    for sh in shapes:
        counts.append(len(sh))
        for lat, lon in sh:
            x, y = to_metres(lat, lon)
            pts += [x, y]
    return b64(np.round(pts), "<i4"), b64(counts, "<u2")


def solve_median_setting(city, settings):
    """Run every setting with a quick, moderate solve and return the index of the middle one."""
    n = len(city.length)
    mins = []
    for i, p in enumerate(settings):
        city.prepare(p)
        free = load(np.zeros((len(city.zone),) * 2), city.ptr, city.to, city.extra, city.t0, n)[1]
        od = make_od(city, p, free)
        _, _, s, _ = solve(city, od, p, iters=60, target=0.002)          # moderate accuracy is enough to pick
        mins.append(hours(od, s) / od.sum() * 60)
        print(f"  setting {i:2d}: average car trip {mins[-1]:.2f} min")
    mins = np.array(mins)
    k = int(np.argmin(np.abs(mins - np.median(mins))))                   # closest to the median (ties: first)
    print(f"median of the 20 = {np.median(mins):.2f} min -> using setting {k} ({mins[k]:.2f} min)")
    return k


def read_range(stem):
    """Read the 20-setting range from city/results/<stem>.txt. Returns None if the file is missing."""
    path = CITY_DIR / "results" / f"{stem}.txt"
    if not path.exists():
        return None
    text = path.read_text(encoding="utf-8")
    today = re.search(r"today:\s*average car trip (\d+) min \(range (\d+)-(\d+)\)", text)
    soon = re.search(r"soon\s*:\s*average trip time ([+-][\d.]+)\s+\(range ([+-][\d.]+) to ([+-][\d.]+)\) %.*?better in (\d+) of (\d+)", text)
    if not today or not soon:
        return None
    f = lambda x: float(x)
    return {"today": [f(today[1]), f(today[2]), f(today[3])],
            "soonPct": [f(soon[1]), f(soon[2]), f(soon[3])], "better": int(soon[4]), "of": int(soon[5])}


# ------------------------------------------------------------------ sample trips
def sample_trips(city, od, rec, t_final, name):
    """Draw N_SAMPLES trips: [link numbers of the route], departure second. Also runs the CHECK."""
    n, nz = len(city.length), len(city.zone)
    rng = np.random.default_rng(SEED)
    weights = np.clip(rec["weights"], 0, None)
    weights = weights / weights.sum()
    flat = np.where(od > 0, od, 0).ravel()
    pair = rng.choice(len(flat), size=N_SAMPLES, p=flat / flat.sum())      # which two neighbourhoods
    rnd = rng.choice(len(weights), size=N_SAMPLES, p=weights)              # which round of route choice
    depart = rng.integers(0, HOUR, size=N_SAMPLES)                         # leaves at a random second
    origin, dest = pair // nz, pair % nz

    routes = [None] * N_SAMPLES
    groups = {}
    for i in range(N_SAMPLES):
        groups.setdefault((int(rnd[i]), int(origin[i])), []).append(i)
    for (r, z), members in groups.items():           # one route search per (round, origin) is enough
        _, prev, _ = _tree(n + z, city.ptr, city.to, city.extra, rec["times"][r], n)
        for i in members:
            path, u = [], prev[n + nz + dest[i]]
            while u != n + z:
                assert u >= 0, "no route found for a sampled trip"
                path.append(int(u))
                u = prev[u]
            routes[i] = path[::-1]

    # ---- the CHECK: do the sample trips reproduce the model's traffic? ----
    scale = od.sum() / N_SAMPLES                                   # real cars one sample trip stands for
    counts = np.bincount(np.concatenate(routes), minlength=n) * scale
    return routes, depart, scale, counts, rec


def check(city, name, counts, v, routes, scale):
    """Compare sampled link counts (scaled up) with the model's flow v. Prints the numbers."""
    n = len(city.length)
    c, f = counts[:n], v[:n]
    corr_all = np.corrcoef(c, f)[0, 1]
    busy = f >= 200
    corr_busy = np.corrcoef(c[busy], f[busy])[0, 1]
    km = city.length[:n] / 1000
    vkm_model, vkm_sample = float((f * km).sum()), float((c * km).sum())
    # random error to expect from sampling: trip lengths vary, so the total of N trips wobbles by sd/sqrt(N)
    trip_km = np.array([km[r].sum() for r in routes])
    se_pct = trip_km.std() / trip_km.mean() / np.sqrt(len(routes)) * 100
    err_pct = (vkm_sample / vkm_model - 1) * 100
    print(f"  CHECK {name}: link counts vs model flow: correlation {corr_all:.3f} (all {n} pieces), "
          f"{corr_busy:.3f} (the {int(busy.sum())} pieces with >= 200 cars/h); "
          f"vehicle-km: sample {vkm_sample:,.0f} vs model {vkm_model:,.0f} -> {err_pct:+.2f} % "
          f"(expected sampling error about +-{se_pct:.2f} %)")
    return {"corrAll": round(float(corr_all), 4), "corrBusy": round(float(corr_busy), 4),
            "vkmErrPct": round(float(err_pct), 3), "vkmSePct": round(float(se_pct), 3)}


def pack_trips(routes, depart, t_final):
    """Routes -> three arrays: how many road pieces each, departure second, all piece numbers in a row."""
    lens = np.array([len(r) for r in routes])
    dur = np.array([t_final[r].sum() for r in routes])
    print(f"    route length: mean {lens.mean():.0f} pieces, max {lens.max()}; "
          f"drive time on the map: mean {dur.mean() / 60:.1f} min, longest {dur.max() / 60:.0f} min, "
          f"{int((dur >= HOUR).sum())} trips of 60 min or more")
    flat = np.concatenate(routes)
    assert flat.max() < 65535
    return {"n": len(routes), "len": b64(lens, "<u2"), "dep": b64(depart, "<u2"), "links": b64(flat, "<u2")}


# ------------------------------------------------------------------ main
def main():
    args = sys.argv[1:]
    setting_index = int(args[args.index("--setting") + 1]) if "--setting" in args else None
    settings = json.load(open(CITY_DIR / "data" / "settings.json"))

    before = City()
    n0 = len(before.length)
    if setting_index is None:
        setting_index = solve_median_setting(before, settings)
    p = settings[setting_index]
    print(f"Using setting {setting_index} of {len(settings)}")

    # ---- today ----
    before.prepare(p)
    free = load(np.zeros((len(before.zone),) * 2), before.ptr, before.to, before.extra, before.t0, n0)[1]
    od = make_od(before, p, free)
    rec0 = {}
    v0, t0f, s0, g0 = solve(before, od, p, iters=250, target=0.0005, record=rec0)
    print(f"today: gap {g0 * 100:.3f} %, {len(rec0['times'])} rounds, {int((rec0['weights'] > 1e-9).sum())} with a share")
    err = np.abs(sum(w * y for w, y in zip(rec0["weights"], rec0["loads"])) - v0).max()
    print(f"  weights check: largest difference between the weighted mix of rounds and the model flow = {err:.2e} cars/h")
    avg0 = hours(od, s0) / od.sum() * 60
    print(f"  average car trip today: {avg0:.1f} min, {od.sum():,.0f} trips")

    results = []        # one entry per picture (today first)

    def add_result(label, key, city, v, t, t0, od_used, rec, blurb, touched, zoom, added, avg):
        routes, depart, scale, counts, _ = sample_trips(city, od_used, rec, t, key)
        chk = check(city, label, counts, v, routes, scale)
        results.append({
            "id": key, "label": label, "blurb": blurb,
            "flow": b64(v, "<f4"), "time": b64(t, "<f4"), "t0": b64(t0, "<f4"),
            "avgMin": round(float(avg), 2), "totalTrips": round(float(od_used.sum())),
            "carsPerDot": round(float(scale), 2), "touched": [int(i) for i in touched], "zoom": zoom,
            "added": added, "trips": pack_trips(routes, depart, t), "check": chk,
            "range": read_range(key) if key != "today" else None,
        })

    add_result("Today", "today", before, v0, t0f, before.t0, od, rec0,
               "Typical weekday, 08:00-09:00, as the model sees it today.", [], None, None, avg0)

    # ---- the four projects ("soon": same trips, new routes) ----
    for stem, label in SCENARIOS:
        job = json.load(open(CITY_DIR / "scenarios" / f"{stem}.json", encoding="utf-8"))
        print(label)
        after = City()
        touched, cap_factor, trip_factor = apply(after, job["changes"])
        after.prepare(p)
        after.cap = after.cap * cap_factor
        od1 = od * trip_factor
        rec = {}
        v1, t1, s1, g1 = solve(after, od1, p, iters=250, target=0.0005, record=rec)
        hours(od1, s1)
        avg1 = hours(od1, s1) / od1.sum() * 60
        print(f"  gap {g1 * 100:.3f} %, average car trip {avg1:.1f} min (today {avg0:.1f})")
        err = np.abs(sum(w * y for w, y in zip(rec["weights"], rec["loads"])) - v1).max()
        print(f"  weights check: largest difference = {err:.2e} cars/h")
        new_ids = list(range(n0, len(after.length)))
        touched = sorted(set(touched) | set(new_ids))
        zoom = None
        if touched and len(touched) < 200:               # a single road: the button can zoom to it
            xy = np.array([to_metres(*q) for i in touched for q in after.shape[i]])
            zoom = [float(xy[:, 0].min()), float(xy[:, 1].min()), float(xy[:, 0].max()), float(xy[:, 1].max())]
        elif touched:                                    # an area of many pieces (signals): zoom to their box
            xy = np.array([to_metres(*q) for i in touched for q in after.shape[i]])
            zoom = [float(np.percentile(xy[:, 0], 1)), float(np.percentile(xy[:, 1], 1)),
                    float(np.percentile(xy[:, 0], 99)), float(np.percentile(xy[:, 1], 99))]
        added = None
        if new_ids:                                      # new roads: their shapes and numbers
            pts, cnt = shapes_to_arrays([after.shape[i] for i in new_ids])
            added = {"pts": pts, "cnt": cnt, "lanes": [int(after.lanes[i]) for i in new_ids],
                     "limit": [int(after.speed[i]) for i in new_ids], "length": [float(after.length[i]) for i in new_ids]}
        blurb = re.sub(r"^EXAMPLE:\s*", "", job["name"]).strip()
        blurb = blurb[0].upper() + blurb[1:] + ("" if blurb.endswith(".") else ".")
        add_result(label, stem, after, v1, t1, after.t0, od1, rec, blurb, touched, zoom, added, avg1)

    # ---- the roads that every picture shares ----
    names = sorted({x for x in before.name if x})
    name_id = np.array([names.index(x) + 1 if x else 0 for x in before.name])
    pts, cnt = shapes_to_arrays(before.shape)
    roads = {"n": n0, "pts": pts, "cnt": cnt, "lanes": b64(before.lanes, "<u1"), "limit": b64(before.speed, "<u1"),
             "length": b64(before.length, "<f4"), "name": b64(name_id, "<u2"), "names": names}
    exam = (CITY_DIR / "results" / "exam.txt").read_text(encoding="utf-8").strip()
    data = {"meta": {"kx": KX, "ky": KY, "lat0": CENTRE[0], "lon0": CENTRE[1], "setting": setting_index,
                     "settings": len(settings), "samples": N_SAMPLES, "hour": HOUR, "exam": exam},
            "roads": roads, "scenarios": results}

    # ---- write the page: template + data ----
    template = (CITY_DIR / "view" / "template.html").read_text(encoding="utf-8")
    assert "<!--DATA-->" in template
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = template.replace("<!--DATA-->", '<script id="data" type="application/json">' + blob + "</script>")
    out = CITY_DIR / "view" / "index.html"
    out.write_text(html, encoding="utf-8")
    print(f"wrote {out} ({out.stat().st_size / 1e6:.2f} MB)")
    missing = [lab for (stem, lab), r in zip(SCENARIOS, results[1:]) if r["range"] is None]
    if missing:
        print("range over 20 settings not calculated yet for:", ", ".join(missing))


if __name__ == "__main__":
    main()
