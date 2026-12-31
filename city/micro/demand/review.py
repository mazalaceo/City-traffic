"""Print the figures used in the review from the result tables."""
import csv
import gzip
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean


def rows(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt") as file:
        yield from csv.DictReader(file)


def report(folder):
    info = json.loads((folder / "inputs.json").read_text())
    for key in ("joined", "connector_compatible", "multiple_connectors", "zone_pairs",
                "passenger_streets_with_bridge_field", "crossing_exclusions",
                "points_near_junctions_removed"):
        print(key, info[key])
    checks = list(rows(folder / "checks.csv"))
    print(len(checks), "draws")
    for key in ("repeated_trips", "screened_ends", "routes", "turns", "scipy_comparisons"):
        print(key, sum(int(r[key]) for r in checks))

    used = list(rows(folder / "all_used.csv.gz"))
    failed = [r for r in used if r["robust"] == "FAIL"]
    print("used, passed, failed, failed below 100", len(used), len(used)-len(failed),
          len(failed), sum(float(r["mean"]) < 100 for r in failed))
    if failed:
        print("first failure", failed[0])

    groups = defaultdict(list)
    for r in rows(folder / "movement.csv"):
        if r["rule"] == "reference" or r["against"] == "reference":
            groups[r["rule"], r["side"]].append(r)
    print("Means across seeds. Street change, square change, median m, p95 m")
    for key, group in groups.items():
        fields = ("street_redistributed", "square_redistributed", "median_m", "p95_m")
        print(*key, *(round(mean(float(r[k]) for r in group), 2) for k in fields))


def compare(before, after):
    """Compare two complete sets of raw draws in v24 trip order."""
    import numpy as np
    from weights import RULES, SEEDS

    for folder in (before, after):
        changes = []
        for rule in list(RULES)[1:]:
            side = 0 if rule == "places" else 1
            for seed in SEEDS:
                with np.load(folder / f"reference-{seed}.npz") as ref, np.load(folder / f"{rule}-{seed}.npz") as draw:
                    delta = draw["points"][:, side] - ref["points"][:, side]
                    metres = np.linalg.norm(delta, axis=1)
                    for i in np.flatnonzero(metres):
                        changes.append((rule, seed, round(float(metres[i]), 1)))
        print(folder.name, "fixed-side changes in metres", changes)

    changed = np.zeros(2, dtype=int)
    for rule in RULES:
        for seed in SEEDS:
            name = f"{rule}-{seed}.npz"
            with np.load(before / name) as a, np.load(after / name) as b:
                changed += np.count_nonzero(np.any(a["points"] != b["points"], axis=2), axis=0)
    print("before to after, changed starts and ends", *changed)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--compare", type=Path, nargs=2, metavar=("BEFORE", "AFTER"))
    args = parser.parse_args()
    report(Path(__file__).parent / "results")
    if args.compare:
        compare(*args.compare)
