"""Synthetic planning experiments, never verdicts on completed map experiments."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np

from inference import ALPHA, interval, resample
from measures import digest

COUNTS = Path(__file__).resolve().parents[1] / "network/split_crossings"
DESIGNS = {5: (5, 1), 10: (5, 2), 15: (5, 3), 30: (10, 3), 60: (20, 3)}


def sources(folder):
    result, hashes = {}, {}
    for path in sorted(folder.glob("chance_*.csv")):
        hashes[path.name] = digest(path)
        days = {}
        for row in csv.DictReader(path.open()):
            day = int(row["morning"])
            if day not in days:
                days[day] = [float(row["lifts_finished_morning"])]
            days[day].append(float(row["lifts"]))
        if not days or any(len(x) != 3 for x in days.values()):
            raise ValueError("expected three counts per chance morning")
        # An independent seed response on each arm, sharing the empirical morning.
        result[path.stem] = ("chance", np.array(list(days.values())))
    path = folder / "matched_N_s42.csv"
    hashes[path.name] = digest(path)
    records = list(csv.DictReader(path.open()))
    for metric in ("lifts", "not_finished"):
        for case in ("closed", "joined"):
            lookup = {(r["map"], r["morning"], r["extra_seed"]): r for r in records}
            days = sorted({r["morning"] for r in records})
            data = []
            for day in days:
                pairs = []
                for seed in ("0", "1000", "2000"):
                    rows = [lookup[side, day, seed] for side in (case, "untouched")]
                    values = [float(r["not_finished"]) if metric == "not_finished" else
                              float(r["lifts_at_crossings"]) + float(r["lifts_elsewhere"]) for r in rows]
                    pairs.append(values)
                data.append(pairs)
            data = np.array(data)
            # Remove observed map effects. Only variation is borrowed.
            data /= data.mean(axis=(0, 1))[None, None, :]
            result[f"matched_{case}_{metric}"] = ("matched", data)
    return result, hashes


def generate(kind, data, mornings, seeds, truth, rng):
    picked = rng.integers(len(data), size=mornings)
    groups = []
    for day in picked:
        if kind == "chance":
            a = data[day, rng.integers(3, size=seeds)]
            b = data[day, rng.integers(3, size=seeds)]
            group = np.column_stack((a, b))
        else:
            group = data[day, rng.integers(3, size=seeds)].copy()
            if rng.integers(2):
                group = group[:, ::-1].copy()
        group[:, 0] *= truth
        groups.append(group)
    return groups


def gates(groups):
    # Store sign-flipped arm totals once; every limit can reuse them.
    totals = np.array([np.sum(g, axis=0) for g in groups])
    n = len(groups)
    if n < 2 or np.any(totals[:, 1] == 0):
        return None
    if n <= 12:
        signs = 1 - 2 * ((np.arange(2 ** n)[:, None] >> np.arange(n)) & 1)
        plus = 0
    else:
        signs = 2 * np.random.default_rng(2).integers(2, size=(1999, n)) - 1
        plus = 1
    return signs @ totals, totals.sum(axis=0), plus


def answer_from_gate(low, high, gate, limit, alpha=ALPHA):
    if gate is None:
        return "CANNOT TELL"
    samples, observed, plus = gate
    test = samples[:, 0] - limit * samples[:, 1]
    obs = observed[0] - limit * observed[1]
    denominator = len(test) + plus
    p_met = (plus + np.count_nonzero(test <= obs + 1e-10)) / denominator
    p_broken = (plus + np.count_nonzero(test >= obs - 1e-10)) / denominator
    if high <= limit and p_met <= alpha:
        return "MET"
    if low > limit and p_broken <= alpha:
        return "BROKEN"
    return "CANNOT TELL"


def planning(target, repeats=300, draws=1000, owner_rules=None):
    target.mkdir(parents=True, exist_ok=True)
    populations, hashes = sources(COUNTS)
    rng = np.random.default_rng(8041)
    rows, coverage = [], []
    for name, (kind, data) in populations.items():
        for runs, (mornings, seeds) in DESIGNS.items():
            for truth in (0.5, 1.0, 1.25, 2.0):
                experiments = []
                for _ in range(repeats):
                    groups = generate(kind, data, mornings, seeds, truth, rng)
                    low, high = interval(resample(groups, draws, int(rng.integers(2**30))))
                    flat_low, flat_high = interval(resample(groups, draws, int(rng.integers(2**30)), False))
                    experiments.append((low, high, gates(groups), high-low, flat_high-flat_low))
                # These are derived evaluation coordinates, never proposed pass limits.
                endpoints = [x for e in experiments for x in e[:2] if np.isfinite(x)]
                limits = sorted(set(float(v) for v in np.quantile(endpoints, np.linspace(0, 1, 31))))
                metric = "not_finished" if name.endswith("not_finished") else "lifts"
                if owner_rules:
                    limits = sorted(set(limits + [owner_rules["limits"][metric]]))
                for limit in limits:
                    answers = [answer_from_gate(e[0], e[1], e[2], limit) for e in experiments]
                    rows.append({"source": name, "metric": metric, "true_ratio": truth, "runs": runs,
                                 "mornings": mornings, "seeds_per_morning": seeds, "limit_coordinate": limit,
                                 **{word: answers.count(word) / repeats for word in ("MET", "BROKEN",
                                     "CANNOT TELL")}})
                # Coverage diagnostics at the generating truth are not map decisions.
                null_answers = [answer_from_gate(e[0], e[1], e[2], truth) for e in experiments]
                nested_width = float(np.median([e[3] for e in experiments]))
                simple_width = float(np.median([e[4] for e in experiments]))
                coverage.append({"source": name, "true_ratio": truth, "runs": runs,
                                 "mornings": mornings, "seeds_per_morning": seeds,
                                 "BROKEN_at_truth": null_answers.count("BROKEN") / repeats,
                                 "MET_at_truth": null_answers.count("MET") / repeats,
                                 "median_nested_width": nested_width, "median_simple_width": simple_width,
                                 "width_ratio": nested_width / simple_width if simple_width else None})
        print(name, "planning experiments complete", flush=True)
    with (target / "answer_curves.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, rows[0])
        writer.writeheader()
        writer.writerows(rows)
    with (target / "diagnostics.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, coverage[0])
        writer.writeheader()
        writer.writerows(coverage)
    meta = {"status": "ASSUMED", "source": "empirical count variation and synthetic exchangeable map responses",
            "repeats": repeats, "bootstrap_draws": draws, "seed": 8041, "inputs_sha256": hashes,
            "owner_limits": owner_rules["limits"] if owner_rules else None,
            "worst_binomial_standard_error": float(np.sqrt(0.25/repeats)),
            "warning": "five observed mornings cannot establish population tails or required future run count"}
    (target / "study.json").write_text(json.dumps(meta, indent=2) + '\n')
    print(f"{len(rows)} probability-curve rows; {len(coverage)} diagnostics; {repeats} experiments per scenario")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--repeats", type=int, default=300)
    parser.add_argument("--draws", type=int, default=1000)
    parser.add_argument("--rules", type=Path)
    args = parser.parse_args()
    if args.repeats < 100 or args.draws < 100:
        parser.error("at least 100 repeats and bootstrap draws required")
    from tool import rules
    planning(args.output, args.repeats, args.draws, rules(args.rules) if args.rules else None)
