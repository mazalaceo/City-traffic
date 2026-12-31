"""Step 3 of PLAN.md: places 2 and 6 with a quarter of the cars, drawing `closed`.  SOFTWARE TEST.

python3 step3.py STEP3_FOLDER MEDIAN_FOLDER
STEP3_FOLDER/PLACE/closed has net.xml and cars.xml (made by drawings.py).  MEDIAN_FOLDER holds the finished
`same` and `joined` runs of ../junction_repair/median.py, which are read, not run again.
"""
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "junction_repair"))
from cuts import require                        # noqa: F401  (also finds the shared tools)
from judge import checks, details, recurring
import median


def rows_of(folder, here, place, case):
    """One line per seed, with the columns of median.py plus the cars that finished."""
    net = checks.Net(folder / "net.xml")
    data, _ = details(folder, median.SEEDS)
    arms = {k["from_lane"] for k in net.links if k["junction"] in here}
    for r in data:
        r["events"] = {k: v for k, v in r["pairs"].items() if any(x.split(">")[0] in arms for x in k.split())}
    again = recurring(data)
    out = []
    for r in data:
        first, where = median.begins(r, net)
        out.append(dict(place=place, case=case, seed=r["seed"], locked_junctions=len(r["locks"]),
                        first_stuck_s=first, begins_at_crossing=bool(where & here), begins_at=" ".join(sorted(where)),
                        cars=r["counts"]["scheduled"], finished=r["counts"]["finished"],
                        not_started=r["counts"]["waiting_outside"], mean_trip_s=round(r["mean"], 1),
                        cars_through_place=r["through"],
                        repeated_overlaps_at_crossing=sum(v for k, v in r["events"].items() if k in again)))
    return out


def span(values):
    low, high = min(values), max(values)
    return f"{low:,.0f}" if round(low) == round(high) else f"{low:,.0f}-{high:,.0f}"


if __name__ == "__main__":
    new, old = Path(sys.argv[1]), Path(sys.argv[2])
    with ProcessPoolExecutor(2) as pool:                      # two simulations at a time
        list(pool.map(median.job, [(new / str(p) / "closed", s) for p in median.PAIRS for s in median.SEEDS]))
    rows = []
    for p, pair in median.PAIRS.items():
        rows += rows_of(old / str(p) / "same", set(pair), p, "same")
        rows += rows_of(old / str(p) / "joined", {median.NEW}, p, "joined")
        rows += rows_of(new / str(p) / "closed", set(pair), p, "closed")
    with open(HERE / "step3.csv", "w", newline="") as f:
        w = csv.DictWriter(f, rows[0])
        w.writeheader()
        w.writerows(rows)
    print("| place | drawing | seeds with a lock | first lock at the crossing | cars finished | mean trip, s | not started |")
    print("|---|---|---|---|---|---|---|")
    for p in median.PAIRS:
        for case in ("same", "joined", "closed"):
            part = [r for r in rows if r["place"] == p and r["case"] == case]
            print(f"| {p} | {case} | {sum(r['locked_junctions'] > 0 for r in part)} of {len(part)} "
                  f"| {sum(r['begins_at_crossing'] for r in part)} "
                  f"| {span([r['finished'] for r in part])} of {part[0]['cars']:,} "
                  f"| {span([r['mean_trip_s'] for r in part])} | {span([r['not_started'] for r in part])} |")
    for r in rows:
        if r["repeated_overlaps_at_crossing"]:
            print("repeated overlaps:", r["place"], r["case"], r["seed"], r["repeated_overlaps_at_crossing"])
