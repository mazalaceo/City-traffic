"""
STEP 2 - tune the unknown settings, then sit an honest exam.

TUNING uses 10 driving routes and 10 junction counts.
THE EXAM uses 5 other routes and 6 other junctions that the tuning never looks at.
A model that only memorised its tuning data would fail the exam.

We do not keep one "best" answer: many settings fit almost equally well, so we keep the 20
best. Every road test is later run with all 20, which gives an honest range.

PASS MARKS, fixed before the first tuning run:
  routes    median error <= 20 %  and at least 4 of 5 inside the measured typical range
  junctions median error <= 25 %  and at least 4 of 6 within +-35 %
"""
import csv
import json
import pathlib

import numpy as np
from scipy.stats import qmc
from model import City, junction_inflow, load, make_od, route_time, rows, solve

ROOT = pathlib.Path(__file__).resolve().parent.parent
TEST_ROUTES = {"Peace Ave E->centre", "NW ger->3rd district", "Zaisan->centre", "N->S across river", "Peace Ave centre->W"}
routes = list(csv.DictReader(open(ROOT / "private" / "route_times.csv")))
for r in routes:
    r["use"] = "test" if r["name"] in TEST_ROUTES else "tune"
    r["pts"] = [float(r[k]) for k in ("olat", "olon", "dlat", "dlon")]
juncs = rows("junction_counts.csv")
city = City()
n = len(city.length)
none = np.zeros((len(city.zone),) * 2)

# --- A: empty roads (03:00). Two unknowns: real driving speed vs the limit, seconds lost per signal ---
best = None
for speed in np.arange(0.35, 1.01, 0.05):
    for sig in range(0, 61, 5):
        p = dict(speed=speed, signal_s=sig, capacity=1)
        city.prepare(p)
        e = [np.log(route_time(city, city.t0, *r["pts"]) / float(r["free_min"])) for r in routes if r["use"] == "tune"]
        s = float(np.sqrt(np.mean(np.square(e))))
        if best is None or s < best[0]:
            best = (s, float(speed), sig)
print(f"empty roads: drivers reach {best[1]:.0%} of the limit, lose {best[2]} s per signal (typical error {best[0]:.0%})", flush=True)

# --- B: rush hour. Four unknowns, 500 evenly spread combinations ---
LOW, HIGH = [50000, 0.5, 0.2, 5], [160000, 1.4, 2.0, 25]          # trips, capacity, alpha, tau_min
trials = qmc.scale(qmc.LatinHypercube(4, seed=7).random(500), LOW, HIGH)
log = []
for k, (trips, capacity, alpha, tau) in enumerate(trials):
    p = dict(speed=best[1], signal_s=best[2], trips=float(trips), capacity=float(capacity), alpha=float(alpha), tau_min=float(tau))
    city.prepare(p)
    od = make_od(city, p, load(none, city.ptr, city.to, city.extra, city.t0, n)[1])
    v, t, skim, gap = solve(city, od, p, iters=30)
    mt = [route_time(city, t, *r["pts"]) for r in routes]
    mf = [junction_inflow(city, v, float(j["lat"]), float(j["lon"]), float(j["radius_km"])) for j in juncs]
    et = np.array([np.log(m / float(r["am_min"])) for m, r in zip(mt, routes)])
    ef = np.array([np.log(max(m, 1) / float(j["peak_vph"])) for m, j in zip(mf, juncs)])
    tune = lambda e, items: float(np.sqrt(np.mean([x * x for x, i in zip(e, items) if i["use"] == "tune"])))
    log.append(dict(p=p, score=tune(et, routes) + tune(ef, juncs), route_rms=tune(et, routes), flow_rms=tune(ef, juncs), t=mt, f=mf,
                    gap=gap, km=float((v @ city.length) / 1000 / od.sum())))
log.sort(key=lambda x: x["score"])
top = log[:20]
json.dump([x["p"] for x in top], open(ROOT / "data" / "settings.json", "w"), indent=1)
print("best 5:"); [print({k: round(v, 2) for k, v in x["p"].items()}, "routes %.2f flows %.2f km/trip %.1f gap %.3f" % (x["route_rms"], x["flow_rms"], x["km"], x["gap"])) for x in top[:5]]

# --- C: the exam, using the middle value of the 20 kept models ---
MT, MF = np.median([x["t"] for x in top], 0), np.median([x["f"] for x in top], 0)
out = ["Rush-hour driving time, minutes (model = middle of 20 kept settings)"]
for r, m in zip(routes, MT):
    r["err"] = m / float(r["am_min"]) - 1
    r["ok"] = float(r["am_lo"]) <= m <= float(r["am_hi"])
    out.append(f"  {r['use']:4} {r['name']:27} real {float(r['am_min']):3.0f} (typical {float(r['am_lo']):.0f}-{float(r['am_hi']):.0f})  model {m:5.1f}  {r['err']:+.0%}{'' if r['ok'] else '  outside range'}")
out.append("Vehicles per hour entering junction")
for j, m in zip(juncs, MF):
    j["err"] = m / float(j["peak_vph"]) - 1
    out.append(f"  {j['use']:4} {j['name']:27} real {int(j['peak_vph']):5}  model {m:6.0f}  {j['err']:+.0%}")
tr, tj = [r for r in routes if r["use"] == "test"], [j for j in juncs if j["use"] == "test"]
a, b = np.median([abs(r["err"]) for r in tr]), sum(r["ok"] for r in tr)
c, d = np.median([abs(j["err"]) for j in tj]), sum(abs(j["err"]) <= .35 for j in tj)
out += [f"EXAM routes:    median error {a:.0%} (pass <= 20%), inside typical range {b}/5 (pass >= 4) -> {'PASS' if a <= .2 and b >= 4 else 'FAIL'}",
        f"EXAM junctions: median error {c:.0%} (pass <= 25%), within 35% {d}/6 (pass >= 4) -> {'PASS' if c <= .25 and d >= 4 else 'FAIL'}"]
print("\n".join(out))
(ROOT / "private" / "exam_details.txt").write_text("\n".join(out) + "\n")
(ROOT / "results" / "exam.txt").write_text("\n".join(out[-2:]) + "\n")
