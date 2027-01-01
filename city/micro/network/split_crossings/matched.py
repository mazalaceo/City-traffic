"""Step 4, second attempt (PLAN.md): learned mornings on the patched maps against the untouched map.  SOFTWARE TEST.

python3 matched.py NET RUN PATCHED OUT       PATCHED = folder of patch.py, OUT = folder of chance.py (holds its runs)
"""
import csv
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import drawings
import learned_test
import median
import patch

CASES = ("joined", "closed")
DAYS, EXTRA = range(16, 21), (0, 1000, 2000)
LIMITS = {"lifts_at_crossings": 0.2, "lifts_elsewhere": 1.25, "not_finished": 1.0}


def verdict(pairs, limit, draws=10000):
    """`pairs`: [(drawing, untouched)] of the matched runs.  The 90 % range of sum(drawing) / sum(untouched)."""
    pick, ratios = random.Random(1), []
    for _ in range(draws):
        some = pick.choices(pairs, k=len(pairs))
        below = sum(b for _, b in some)
        ratios.append(sum(a for a, _ in some) / below if below else float("inf"))
    ratios.sort()
    low, high = ratios[int(0.05 * draws)], ratios[int(0.95 * draws) - 1]
    word = "MET" if high <= limit else "BROKEN" if low > limit else "CANNOT TELL"
    return sum(a for a, _ in pairs) / max(sum(b for _, b in pairs), 1), low, high, word


if __name__ == "__main__":
    net, run, patched, out = map(Path, sys.argv[1:5])
    city = patch.Map(net)
    pairs, _ = patch.patchable(city, learned_test.usable())
    jobs, kept = [], {}
    for day in DAYS:
        source = run / f"day_{day:03}"
        seed, end, lift = learned_test.settings(run, day)
        cars = {}
        for case in CASES:
            cars[case] = out / run.name / f"{case}_cars_{day}.xml"
            if not cars[case].exists():
                drawings.new_cars(source / "routes.rou.xml", patched / f"{case}.net.xml.gz", pairs, case, cars[case])
        for k in EXTRA:
            kept["untouched", day, k] = source if k == 0 else out / run.name / f"chance{k}_{day}"
            for case in CASES:
                folder = out / run.name / f"patched_{case}{k}_{day}"
                kept[case, day, k] = folder
                jobs.append((patched / f"{case}.net.xml.gz", cars[case], folder, str(int(seed) + k), end, lift))
    with ProcessPoolExecutor(2) as pool:                       # two simulations at a time
        list(pool.map(learned_test.morning, jobs))
    here = {r[k] for r in pairs for k in ("junction_a", "junction_b")}
    ends = {"untouched": {r: b for r, (_, b) in city.roads.items()}}
    for case in CASES:
        ends[case] = {r: b for r, (_, b) in patch.Map(patched / f"{case}.net.xml.gz").roads.items()}
    joined = {j for j in ends["joined"].values() if j.startswith(median.NEW)}
    rows = []
    for (case, day, k), folder in sorted(kept.items()):
        rows.append(dict(run=run.name, map=case, morning=day, extra_seed=k, **learned_test.count(folder, ends[case], here | joined)))
    with open(out / f"matched_{run.name}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, rows[0])
        w.writeheader()
        w.writerows(rows)
    value = {(r["map"], r["morning"], r["extra_seed"]): r for r in rows}
    print("untouched", {n: sum(r[n] for r in rows if r["map"] == "untouched") for n in LIMITS}, "in", len(DAYS) * len(EXTRA), "runs")
    for case in CASES:
        for name, limit in LIMITS.items():
            matched = [(value[case, d, k][name], value["untouched", d, k][name]) for d in DAYS for k in EXTRA]
            ratio, low, high, word = verdict(matched, limit)
            print(f"{case:7} {name:19} sum {sum(a for a, _ in matched):6}  {ratio:.2f} times (90 %: {low:.2f} to {high:.2f}), limit {limit}: {word}")
        trips = [(value[case, d, k]["mean_trip_min"], value["untouched", d, k]["mean_trip_min"]) for d in DAYS for k in EXTRA]
        print(f"{case:7} mean trip, for information: {sum(a for a, _ in trips) / 15:.2f} against {sum(b for _, b in trips) / 15:.2f} minutes")
