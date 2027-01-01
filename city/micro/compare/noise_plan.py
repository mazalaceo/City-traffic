"""How many mornings would a map comparison need, for each measure? Planning with the real spread of finished runs. SOFTWARE TEST.
ASSUMED: future mornings vary like the five learned mornings of N_s42 and N_s7, both maps equally noisy, mornings independent (in truth mornings of one learning run
follow each other). The limits here are examples, not proposals. Use: python3 noise_plan.py noise_runs.csv noise_plan.csv"""
import csv
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from inference import interval, resample
from study import answer_from_gate, gates

DESIGNS = [(7, 1), (10, 1), (10, 3), (20, 1)]
CASES = [(1.0, 1.05), (1.0, 1.1), (1.0, 1.25), (1.25, 1.1), (1.25, 1.0), (0.8, 1.0)]       # (true ratio, example limit)
MEASURES = {"lifts": ("lifts", "lifts"), "not_finished": ("not_finished", "not_finished"), "delay": ("delay_low_s", "delay_high_s")}


def table(rows, run, name):
    pick = {(int(r["morning"]), int(r["repeat"])): float(r[name]) for r in rows if r["run"] == run}
    return np.array([[pick[d, k] for k in (0, 1000, 2000)] for d in range(16, 21)])


def job(a):
    path, run, measure, mornings, repeats, tries, draws = a
    rows = list(csv.DictReader(open(path)))
    low, high = (table(rows, run, n) for n in MEASURES[measure])
    rng = np.random.default_rng(8041)
    counts = {c: dict.fromkeys(("MET", "BROKEN", "CANNOT TELL"), 0) for c in CASES}
    for _ in range(tries):
        day = rng.integers(5, size=mornings)
        new, old = (rng.integers(3, size=(mornings, repeats)) for _ in range(2))
        seed = int(rng.integers(2 ** 30))
        for true in {c[0] for c in CASES}:
            # MET must hold with the new map's upper and the old map's lower bound; BROKEN the other way round
            parts = {}
            for word, (a_, b_) in {"MET": (high, low), "BROKEN": (low, high)}.items():
                groups = [np.column_stack((a_[d, new[i]] * true, b_[d, old[i]])) for i, d in enumerate(day)]
                parts[word] = (*interval(resample(groups, draws, seed)), gates(groups))
            for c in CASES:
                if c[0] == true:
                    got = [w for w, p in parts.items() if answer_from_gate(*p, c[1]) == w]
                    counts[c][got[0] if got else "CANNOT TELL"] += 1
    return [dict(run=run, measure=measure, mornings=mornings, repeats=repeats, true_ratio=c[0], example_limit=c[1],
                 **{w: round(n / tries, 3) for w, n in v.items()}) for c, v in counts.items()]


if __name__ == "__main__":
    jobs = [(sys.argv[1], run, m, d, k, 200, 400) for run in ("N_s42", "N_s7") for m in MEASURES for d, k in DESIGNS]
    with ProcessPoolExecutor(4) as pool:
        rows = [r for part in pool.map(job, jobs) for r in part]
    with open(sys.argv[2], "w", newline="") as f:
        w = csv.DictWriter(f, rows[0]); w.writeheader(); w.writerows(rows)
    for r in rows:
        print(r["run"], f"{r['measure']:12} {r['mornings']}x{r['repeats']}  true {r['true_ratio']} limit {r['example_limit']}: MET {r['MET']:.0%} BROKEN {r['BROKEN']:.0%} CANNOT TELL {r['CANNOT TELL']:.0%}")
