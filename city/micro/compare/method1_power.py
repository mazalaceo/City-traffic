"""Synthetic power check using recorded spread; never a map judgement."""
import argparse
import csv
import math
from functools import lru_cache
from pathlib import Path

import numpy as np

from inference import compare, compare_delay, interval, quotient
from method1 import analyze
from study import answer_from_gate, gates
from tool import clean
from city.micro.learn.sequences.common import atomic, digest, read


@lru_cache(maxsize=4)
def draw_weights(n, repeats, draws, seed):
    """Cache exactly the production sampler's indices, reused across trials."""
    rng = np.random.default_rng(seed)
    chosen = rng.integers(n, size=(draws, n))
    weights = np.zeros((draws, n, repeats))
    for position in range(n):
        for i in range(n):
            indices = np.flatnonzero(chosen[:, position] == i)
            if len(indices):
                picks = rng.integers(repeats, size=(len(indices), repeats))
                for j in range(repeats):
                    weights[indices, i, j] += (picks == j).sum(axis=1)
    return weights.reshape(draws, -1)


def resample(groups, draws=4000, seed=1):
    data = np.asarray(groups, dtype=float)
    if draws < 100 or data.ndim != 3 or data.shape[-1] != 2:
        raise ValueError('invalid paired study groups')
    if np.any(~np.isfinite(data)) or np.any(data < 0):
        raise ValueError('invalid study values')
    totals = draw_weights(len(data), data.shape[1], draws, seed) @ data.reshape(-1, 2)
    return quotient(totals[:, 0], totals[:, 1])


def populations(path, name):
    rows = [r for r in csv.DictReader(path.open()) if r["run"] == name]
    keys = [(d, r) for d in range(16, 21) for r in (0, 1000, 2000)]
    table = {(int(r["morning"]), int(r["repeat"])): r for r in rows}
    return np.array([[float(table[k][field]) for field in
        ("delay_low_s", "delay_high_s", "lifts", "not_finished", "cars")] for k in keys]).reshape(5, 3, 5)


def trial(data, rng, ratio, draws):
    # ASSUMED: shared sequence effect; independent arm responses. Preserve the
    # order of adjacent measured mornings, using the observed five-day spread.
    starts = rng.integers(5, size=20)
    day = (starts[:, None] + np.arange(3)) % 5
    a, b = (rng.integers(3, size=(20, 3)) for _ in range(2))
    new, old = data[day, a].copy(), data[day, b].copy()
    new[:, :, :4] *= ratio
    estimates = {}
    for metric in ("delay", "lifts", "not_finished"):
        if metric == "delay":
            met = np.stack((new[:, :, 1], old[:, :, 0]), axis=2)
            broken = np.stack((new[:, :, 0], old[:, :, 1]), axis=2)
            # Same bootstrap seed makes indices identical for the two bounds.
            lo, hi = interval(resample(list(met), draws, seed=1))
            answer_met = answer_from_gate(lo, hi, gates(list(met)), 1.25)
            lo, hi = interval(resample(list(broken), draws, seed=1))
            answer_broken = answer_from_gate(lo, hi, gates(list(broken)), 1.25)
            estimates[metric] = ("MET" if answer_met == "MET" else
                                 "BROKEN" if answer_broken == "BROKEN" else "CANNOT TELL")
        else:
            column = 2 if metric == "lifts" else 3
            groups = list(np.stack((new[:, :, column] / new[:, :, 4],
                                    old[:, :, column] / old[:, :, 4]), axis=2))
            lo, hi = interval(resample(groups, draws, seed=1))
            estimates[metric] = answer_from_gate(lo, hi, gates(groups), 1.25)
    return ("FAILED" if "BROKEN" in estimates.values() else
            "ACCEPTED" if estimates["delay"] == "MET" else "INCONCLUSIVE")


def study(target, tries=300, draws=4000):
    source = Path(__file__).with_name("noise_runs.csv")
    counts = []
    target = Path(target)
    if target.exists():
        saved = read(target)
        if (saved['source_sha256'] != digest(source) or saved['tries'] != tries
                or saved['bootstrap_draws'] != draws or saved['seed'] != 91031):
            raise ValueError('power study settings or source changed')
        counts = saved['results']
    allowance = 0.05 + 3 * math.sqrt(0.05 * 0.95 / tries)
    for name in ("N_s42", "N_s7"):
        data = populations(source, name)
        for ratio in (0.8, 1.0, 1.10, 1.25, 1.40):
            if any(r['population'] == name and r['true_ratio'] == ratio for r in counts):
                continue
            rng = np.random.default_rng(91031)
            tally = dict.fromkeys(("ACCEPTED", "FAILED", "INCONCLUSIVE"), 0)
            for _ in range(tries):
                tally[trial(data, rng, ratio, draws)] += 1
            row = {"population": name, "true_ratio": ratio, "tries": tries, **tally,
                   "accepted_share": tally["ACCEPTED"] / tries,
                   "failed_share": tally["FAILED"] / tries, "boundary_acceptance_pass": tally["ACCEPTED"] / tries <= allowance if ratio == 1.25 else None}
            counts.append(row)
            print(f"{name} true={ratio}: {tally}", flush=True)

            atomic(target, {"status": "VERIFIED", "source": "synthetic experiments from noise_runs.csv; SOFTWARE TEST",
                "source_sha256": digest(source), "tries": tries, "bootstrap_draws": draws,
                "seed": 91031, "equal_map_failure_bound": allowance,
                "model_status": "ASSUMED", "model": "20 shared sequence starts; three consecutive cyclic empirical mornings; independent seed responses on both maps; same spread on both maps; scale candidate delay and event counts",
                "limitations": "five serial mornings from each planning sequence cannot establish future sequence variation or demand error; cyclic wrap is assumed; fractional event counts are synthetic",
                "worst_sampling_standard_error": math.sqrt(0.25 / tries), "results": counts})
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    study(args.output)


if __name__ == "__main__":
    main()
