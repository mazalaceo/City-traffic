"""
STEP 2 - tune the unknown settings, then sit an honest exam.

TUNING uses 25 rush-hour driving routes (15 of them also on empty roads), 10 junction counts and the average trip length.
THE EXAM uses 10 OTHER driving routes and 6 OTHER junctions that tuning never looks at.
A model that only memorised its tuning data would fail the exam.

We do not keep one "best" answer: many settings fit almost equally well, so we keep 20
different ones. Every road test is later run with all 20, which gives an honest range.

PASS MARKS (set before the first tuning run, never loosened):
  routes    median error <= 20 %  and at least 80 % inside the measured typical range
  junctions median error <= 25 %  and at least 4 of 6 within +-35 %

HISTORY: version 1 FAILED on routes (median error 40 %, 2 of 5 in range). Its 5 exam routes
moved to tuning. Version 2 narrowly FAILED on 10 new routes (median error 23 %, 8 of 10 in range);
those moved to tuning too. Version 3 also corrects 804 wrong default speed limits. Its 10 exam routes (data/exam3_routes.csv) were chosen before
tuning and measured only after the settings were frozen. The 6 exam junctions were already seen
in versions 1 and 2, so the junction result is weaker evidence than the route result.

Usage: python3 calibrate.py          tune and save data/settings.json; the exam stays closed
       python3 calibrate.py --exam   no tuning: sit the exam with the saved settings (once per version)
"""
import csv
import json
import pathlib
import sys

import numpy as np
from model import City, junction_inflow, load, make_od, route_time, rows, solve

ROOT = pathlib.Path(__file__).resolve().parent.parent
read = lambda name: list(csv.DictReader(open(ROOT / "private" / name)))
tune_routes = read("route_times.csv") + read("exam2_times.csv")
empty_routes = [r for r in tune_routes if r.get("free_min")]          # also measured at 03:00
E, R = len(empty_routes), len(empty_routes) + len(tune_routes)
juncs = rows("junction_counts.csv")
tune_j = [j for j in juncs if j["use"] == "tune"]
pts = lambda r: [float(r[k]) for k in ("olat", "olon", "dlat", "dlon")]
rms = lambda e: float(np.sqrt(np.mean(np.square(e))))
TRIP_KM = 6.0       # ASSUMED target. JICA's 2007 survey: 4.9 km per car trip; the city has grown since,
                    # and very short trips inside one neighbourhood are not in this model.
city = City()
n = len(city.length)
none = np.zeros((len(city.zone),) * 2)
base = dict(capacity=1, centre_cap=1)

# --- The unknowns: a sensible starting guess, and how unsure we are (0.3 = roughly +-30 %) ---
PRIOR = {"trips": (90000, .35), "capacity": (1.0, .3), "centre_cap": (.8, .25), "alpha": (1.0, .5), "tau_min": (10, .4),
         "rate_km": (15, .5), "speed_in": (.7, .25), "speed_out": (.8, .2), "signal_s": (25, .4), "park_min": (1.5, .5)}
NAMES = list(PRIOR)                 # park_min = minutes each measured route loses in a car park beside the road
mean = np.log([PRIOR[k][0] for k in NAMES] + [1.0] * 16)       # + 8 slices of the city: trips from home, trips to work
sd = np.array([PRIOR[k][1] for k in NAMES] + [.35] * 16)


def run(x, iters=35):
    e = np.exp(x)
    p = {k: float(v) for k, v in zip(NAMES, e)}
    p["home"], p["work"] = e[10:18].tolist(), e[18:26].tolist()
    return drive(p, iters)


def drive(p, iters):
    city.prepare(p)
    od = make_od(city, p, load(none, city.ptr, city.to, city.extra, city.t0, n)[1])
    v, t, skim, gap = solve(city, od, p, iters=iters)
    return p, od, v, t, gap


def inflows(v, js):
    return [junction_inflow(city, v, float(j["lat"]), float(j["lon"]), float(j["radius_km"])) for j in js]


def predict(x):
    """What the model says for every piece of tuning evidence (as logarithms, so errors are in %)."""
    p, od, v, t, gap = run(x)
    return np.log([route_time(city, city.t0, *pts(r)) + p["park_min"] for r in empty_routes]
                  + [route_time(city, t, *pts(r)) + p["park_min"] for r in tune_routes]
                  + [max(1, f) for f in inflows(v, tune_j)] + [v @ city.length / 1000 / od.sum()])


real = np.log([float(r["free_min"]) for r in empty_routes] + [float(r["am_min"]) for r in tune_routes]
              + [float(j["peak_vph"]) for j in tune_j] + [TRIP_KM])
noise = np.array([.2] * R + [.25] * 10 + [.25])               # how closely we ask it to match each kind

# --- C: report. The model's answer is the middle value of the 20 kept settings ---
def table(routes, js):
    T, F = [], []
    for p in json.load(open(ROOT / "data" / "settings.json")):
        p, od, v, t, gap = drive(p, iters=100)
        T.append([route_time(city, t, *pts(q)) + p["park_min"] for q in routes])
        F.append(inflows(v, js))
    out = []
    for r, m in zip(routes, np.median(T, 0)):
        r["err"], r["ok"] = m / float(r["am_min"]) - 1, float(r["am_lo"]) <= m <= float(r["am_hi"])
        out.append(f"  {r['name']:27} real {float(r['am_min']):3.0f} min ({float(r['am_lo']):.0f}-{float(r['am_hi']):.0f})  model {m:5.1f}  {r['err']:+.0%}{'' if r['ok'] else '  OUTSIDE'}")
    for j, m in zip(js, np.median(F, 0)):
        j["err"] = m / float(j["peak_vph"]) - 1
        out.append(f"  {j['name']:27} real {int(j['peak_vph']):5} veh/h  model {m:6.0f}  {j['err']:+.0%}")
    a, b = np.median([abs(r["err"]) for r in routes]), sum(r["ok"] for r in routes)
    c, d = np.median([abs(j["err"]) for j in js]), sum(abs(j["err"]) <= .35 for j in js)
    return out, (a, b, len(routes), c, d, len(js))


if "--exam" in sys.argv:
    out, (a, b, nr, c, d, nj) = table(read("exam3_times.csv"), [j for j in juncs if j["use"] == "test"])
    verdict = [f"EXAM routes:    median error {a:.0%} (pass <= 20%), in typical range {b}/{nr} (pass >= {int(np.ceil(.8 * nr))}) -> {'PASS' if a <= .2 and b >= .8 * nr else 'FAIL'}",
               f"EXAM junctions: median error {c:.0%} (pass <= 25%), within 35% {d}/{nj} (pass >= 4) -> {'PASS' if c <= .25 and d >= 4 else 'FAIL'}"]
    print("EXAM", *out, *verdict, sep="\n")
    (ROOT / "private" / "exam_details.txt").write_text("\n".join(out + verdict) + "\n")
    (ROOT / "results" / "exam.txt").write_text("\n".join(verdict) + "\n")
    sys.exit()

# --- A crowd of 120 models. Each round nudges all of them towards the evidence, using what the
#     crowd itself shows about "if I raise this setting, that road gets slower".
#     (The textbook name is "ensemble smoother with multiple data assimilation".) ---
rng, M, ROUNDS = np.random.default_rng(5), 120, 4
X = mean + sd * rng.standard_normal((M, len(mean)))
for stage in range(ROUNDS + 1):
    Y = np.array([predict(x) for x in X])
    e = Y - real
    print(f"round {stage}: typical error empty roads {rms(e[:, :E]):.0%}, rush hour {rms(e[:, E:R]):.0%}, junctions {rms(e[:, R:R + 10]):.0%}, trip {np.exp(Y[:, R + 10]).mean():.1f} km", flush=True)
    if stage == ROUNDS:
        break
    dX, dY = X - X.mean(0), Y - Y.mean(0)
    gain = (dX.T @ dY / (M - 1)) @ np.linalg.inv(dY.T @ dY / (M - 1) + ROUNDS * np.diag(noise ** 2))
    X = X + (real + np.sqrt(ROUNDS) * noise * rng.standard_normal(Y.shape) - Y) @ gain.T
top = [run(x, 1)[0] for x in X[:20]]                             # 20 members of the crowd = our uncertainty
json.dump(top, open(ROOT / "data" / "settings.json", "w"), indent=1)
for i, k in enumerate(NAMES):
    q = np.exp(np.percentile(X[:, i], [10, 50, 90]))
    print(f"  {k:11} first guess {PRIOR[k][0]:8g}   after tuning {q[1]:9.2f}  (80 % range {q[0]:.2f} - {q[2]:.2f})")

out, (a, b, nr, c, d, nj) = table(tune_routes, tune_j)
print("TUNING DATA (not proof of anything, the model has seen these)", *out, sep="\n")
print(f"  routes: median error {a:.0%}, {b}/{nr} in range; junctions: median error {c:.0%}, {d}/{nj} within 35%")
