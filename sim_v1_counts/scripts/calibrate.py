"""
Step 3: CALIBRATION - tune a few knobs until the model's speeds look like the
2012 measured speeds, and check that it carries the counted traffic.

What is compared
----------------
Observed (2012 travel-time survey, morning runs, data records TS00151, TS00152,
TS00156): a survey car drove the ~1.2 km stretch of Peace Avenue between
Sapporo and Narni Street. Its travel time (in hours) is turned into km/h with
the printed segment length.
Simulated: the average travel time of all CARS that drive through the matching
model stretch (junction J3 stop line -> J5 stop line, 1.24 km) and enter it
between 09:00 and 10:00 (the survey's morning runs were made 09:00-11:00).

Which knobs (all physically meaningful, see config.CALIB_GRID)
--------------------------------------------------------------
  main_green_share  share of green time Peace Avenue gets (the rest goes to side streets)
  cycle_s           length of one full traffic-light cycle (around the published 120 s)
  tau_s             drivers' desired time gap to the car in front (SUMO default 1.0 s)
Every combination in the grid is run with the same 2 fixed random seeds. No
other number is changed. Every try is written to calibration_log.csv.

How the "best" combination is chosen (simple and transparent)
------------------------------------------------------------
  speed error = root-mean-square of the percentage errors of the two directions
  1. keep only combinations whose flow at the virtual TC-7 detector (08-09) is
     within GEH 5 of the count in BOTH directions (the model carries the traffic)
  2. among those, pick the smallest speed error
  If no combination passes step 1, we pick the smallest speed error anyway and
  say so loudly in calibrated.json and the README.

Writes: calibration_log.csv, calibrated.json, output/calibration/<run>/metrics.json
"""
import csv
import itertools
import json
import math
import os
import shutil
import sys
import time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
import config as C        # noqa: E402
import data_inputs as D   # noqa: E402
import simlib             # noqa: E402

OUT = os.path.join(ROOT, "output", "calibration")
COUNTS = D.hourly_counts()
TARGET = D.calibration_targets()
MH = C.MEASURED_HOUR["value"]
_a, _b = C.CAL_SEGMENT_JUNCTIONS["value"]
SEG_M = simlib.X[f"J{_b}"] - simlib.X[f"J{_a}"]     # model segment length, metres


def one_run(args):
    """Run and analyse one (knobs, seed) combination. Runs in a worker process."""
    g, cyc, tau, seed = args
    name = f"g{g:.2f}_c{cyc}_tau{tau:.1f}_seed{seed}"
    d = os.path.join(OUT, name)
    t0 = time.time()
    simlib.run_sim(d, "open", seed, simlib.signal_plan(cyc, g), tau)
    m = simlib.parse_run(d, seed, COUNTS, keep_files=False)
    # calibration runs: keep only the small files (metrics, settings, log)
    for f in ("tripinfo.xml.gz",):
        p = os.path.join(d, f)
        if os.path.exists(p):
            os.remove(p)
    m["runtime_s"] = round(time.time() - t0)
    return (g, cyc, tau, seed), m


def main():
    grid = C.CALIB_GRID["value"]
    seeds = C.CALIB_SEEDS["value"]
    combos = list(itertools.product(grid["main_green_share"], grid["cycle_s"], grid["tau_s"]))
    jobs = [(g, c, t, s) for (g, c, t) in combos for s in seeds]
    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    print(f"Calibration: {len(combos)} combinations x {len(seeds)} seeds = {len(jobs)} runs", flush=True)
    results = {}
    with Pool(min(4, os.cpu_count() or 1)) as pool:
        for k, (key, m) in enumerate(pool.imap_unordered(one_run, jobs), 1):
            results[key] = m
            print(f"  [{k}/{len(jobs)}] g={key[0]} cycle={key[1]} tau={key[2]} seed={key[3]}: "
                  f"speed WE={_f(m['seg_speed_kmh_WE'])} EW={_f(m['seg_speed_kmh_EW'])} km/h, "
                  f"GEH WE={m['geh_WE_mh']:.1f} EW={m['geh_EW_mh']:.1f} ({m['runtime_s']} s)", flush=True)

    rows = []
    for (g, c, t) in combos:
        ms = [results[(g, c, t, s)] for s in seeds]
        row = {"main_green_share": g, "cycle_s": c, "tau_s": t, "seeds": " ".join(map(str, seeds))}
        rel = []
        for d in ("WE", "EW"):
            obs = TARGET[d]["speed_kmh"]
            # average travel time over seeds, then speed (keeps 'length / mean time' definition)
            times = [m[f"seg_time_s_{d}"] for m in ms if m[f"seg_time_s_{d}"]]
            sim = SEG_M / (sum(times) / len(times)) * 3.6 if times else 0.0
            row[f"observed_speed_kmh_{d}"] = round(obs, 2)
            row[f"sim_speed_kmh_{d}"] = round(sim, 2)
            row[f"sim_speed_kmh_{d}_per_seed"] = " ".join(_f(m[f"seg_speed_kmh_{d}"]) for m in ms)
            row[f"error_pct_{d}"] = round((sim - obs) / obs * 100, 1)
            rel.append((sim - obs) / obs)
            flow = sum(m[f"tc7_{d}_{MH:02d}"] for m in ms) / len(ms)
            row[f"tc7_count_{d}"] = COUNTS[d][MH]
            row[f"tc7_sim_{d}"] = round(flow)
            row[f"GEH_{d}"] = round(simlib.geh(flow, COUNTS[d][MH]), 2)
        row["speed_rmse_pct"] = round(math.sqrt(sum(r * r for r in rel) / len(rel)) * 100, 1)
        row["geh_ok"] = row["GEH_WE"] < C.GEH_LIMIT["value"] and row["GEH_EW"] < C.GEH_LIMIT["value"]
        row["not_inserted_by_end"] = sum(m["not_inserted"]["all"] for m in ms) / len(ms)
        row["teleports"] = sum(m["teleports"] for m in ms) / len(ms)
        row["avg_insert_wait_s"] = round(sum(m["sumo_stat_departDelay_s"] for m in ms) / len(ms), 1)
        rows.append(row)

    ok = [r for r in rows if r["geh_ok"]]
    pool_ = ok if ok else rows
    best = min(pool_, key=lambda r: r["speed_rmse_pct"])
    for r in rows:
        r["chosen"] = r is best
    rows.sort(key=lambda r: (not r["geh_ok"], r["speed_rmse_pct"]))
    with open(os.path.join(ROOT, "calibration_log.csv"), "w", newline="") as fh:
        fh.write("# Every combination tried (2 seeds each), best first. Speeds: cars through the "
                 "1.24 km model segment J3-J5 entering 09:00-10:00; observed = 2012 morning survey runs.\n")
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    out = {"main_green_share": best["main_green_share"], "cycle_s": best["cycle_s"],
           "tau_s": best["tau_s"], "speed_rmse_pct": best["speed_rmse_pct"],
           "geh_ok": best["geh_ok"], "n_combinations": len(rows),
           "n_combinations_geh_ok": len(ok),
           "selection_note": ("chosen among combinations with GEH < 5 in both directions"
                              if ok else "WARNING: no combination reached GEH < 5 in both "
                              "directions; chosen by speed error only"),
           "best_row": best,
           "targets": TARGET}
    with open(os.path.join(ROOT, "calibrated.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print("Chosen:", json.dumps({k: v for k, v in out.items() if k not in ("best_row", "targets")}))
    print("Best row:", best)


def _f(x):
    return "NA" if x is None else f"{x:.1f}"


if __name__ == "__main__":
    main()
