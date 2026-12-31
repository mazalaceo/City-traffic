"""Summarize all rules and draws, keeping zeros on the same street and square axes."""
import argparse
import csv
import gzip
import io
import shutil
from pathlib import Path

import numpy as np

from weights import RULES, SEEDS

WATCH = ("1477527671", "cluster_13055593319_7983519700")


def save(path, header, rows):
    with path.open("w", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def squares(points):
    x, y = np.floor(points / 500).astype(int).T
    # Local v24 coordinates. Reserve a margin for points west or south of zero.
    if min(x.min(), y.min()) < -1 or y.max() >= 999:
        raise ValueError("outside grid")
    return (x + 1) * 1000 + y + 1


def histogram(ids, points, n):
    return np.bincount(ids, minlength=n), np.bincount(squares(points))


def difference(a, b):
    """Minimum number of ends to move to make the two histograms agree."""
    n = max(len(a), len(b))
    return np.abs(np.pad(a, (0, n-len(a))) - np.pad(b, (0, n-len(b)))).sum() // 2


def save_counts(path, names, labels, columns):
    used = np.unique(np.concatenate([np.flatnonzero(c) for c in columns]))
    matrix = np.array([np.pad(c, (0, max(0, used[-1]+1-len(c))))[used] for c in columns])
    if not np.all(matrix.sum(axis=1) == 87841):
        raise ValueError("lost ends")
    with gzip.GzipFile(str(path), "wb", mtime=0, compresslevel=5) as stream:
        with io.TextIOWrapper(stream, newline="") as file:
            writer = csv.writer(file, lineterminator="\n")
            writer.writerow([*names[0], *labels])
            for key, row in zip(used, matrix.T.tolist()):
                writer.writerow([*names[1](key), *row])


def geography(out, base, draws):
    streets = base["street"]
    scenarios = [("supplied", "-", base["supplied"], base["original"])]
    scenarios.extend((r, s, d["ids"], d["points"]) for (r, s), d in draws.items())
    labels, columns, rows = [], [[], []], []
    previous = {}
    for rule, seed, edges, xy in scenarios:
        for k, side in enumerate(("start", "end")):
            points = xy[:, k]
            hist = histogram(edges[:, k], points, len(streets))
            labels.append(f"{rule}_{seed}_{side}")
            for table, counts in zip(columns, hist):
                table.append(counts)
            if rule in ("reference", "supplied"):
                previous[seed, k] = (hist, points)
            if rule == "supplied":
                continue
            for match in (["-"] if rule == "reference" else ["-", seed]):
                compare = "supplied" if match == "-" else "reference"
                old, before = previous[match, k]
                metres = np.linalg.norm(points - before, axis=1)
                rows.append([rule, seed, side, compare, np.count_nonzero(metres),
                             *(np.count_nonzero(h) for h in hist),
                             *(h.max() for h in hist), *(difference(h, b) for h, b in zip(hist, old)),
                             *np.round([metres.mean(), *np.percentile(metres, [50, 95])], 1)])
    save(out / "movement.csv", ["rule","seed","side","against","moved_points","streets","squares","street_peak",
         "square_peak","street_redistributed","square_redistributed","mean_m","median_m","p95_m"], rows)
    save_counts(out / "streets.csv.gz", (["street"], lambda i: [streets[i]]), labels, columns[0])
    save_counts(out / "squares.csv.gz", (["x_m","y_m"], lambda i: [(i//1000-1)*500, (i%1000-1)*500]),
                labels, columns[1])


def robust(values):
    return bool(10 * np.ptp(values) <= values.mean())


def junctions(out, base, draws):
    names = base["junction"]
    counts = np.array([v["counts"] for v in draws.values()])
    ranking = np.argsort(-counts.sum(axis=0), kind="stable")
    rank = np.argsort(ranking) + 1
    selected = list(ranking[:20])
    for name in WATCH:
        i = list(names).index(name)
        if i not in selected:
            selected.append(i)
    # Also give the range outside the top 20, using the same ranking.
    used = ranking[counts.sum(axis=0)[ranking] > 0]
    values = counts[:, used].reshape(len(RULES), len(SEEDS), len(used))
    means = values.mean(axis=1)
    span = np.ptp(counts[:, used], axis=0)
    mean = counts[:, used].mean(axis=0)
    status = np.where(10 * span <= mean, "PASS", "FAIL")
    with gzip.GzipFile(str(out / "all_used.csv.gz"), "wb", mtime=0) as stream:
        with io.TextIOWrapper(stream, newline="") as file:
            writer = csv.writer(file, lineterminator="\n")
            writer.writerow(["rank","junction","mean","min","max","min_rule_mean","max_rule_mean",
                             "max_within_rule_span","span_pct","robust",*RULES])
            writer.writerows(zip(rank[used], names[used], mean, counts[:, used].min(axis=0),
                                 counts[:, used].max(axis=0), means.min(axis=0), means.max(axis=0),
                                 np.ptp(values, axis=1).max(axis=0), np.round(100*span/mean, 2),
                                 status, *means))
    print(len(used), "used,", np.sum(status == "FAIL"), "fail")
    overall, by_rule = [], []
    lat, lon = base["lat"], base["lon"]
    for i in selected:
        values = counts[:, i].reshape(len(RULES), len(SEEDS))
        means = values.mean(axis=1)
        status = "PASS" if robust(values) else "FAIL"
        row = [rank[i], names[i], round(lat[i], 6), round(lon[i], 6), round(values.mean(), 2),
               values.min(), values.max(), means.min(), means.max(),
               np.ptp(values, axis=1).max(), round(100*np.ptp(values)/values.mean(), 2), status]
        overall.append(row)
        print(*row)
        for rule, group in zip(RULES, values):
            by_rule.append([rank[i], names[i], rule, *group, group.min(), group.max(), group.mean()])
    save(out / "junctions.csv", ["rank","junction","lat","lon","mean","min","max","min_rule_mean",
         "max_rule_mean","max_within_rule_span","span_pct","robust"], overall)
    save(out / "draws.csv", ["rank","junction","rule",*SEEDS,"min","max","mean"], by_rule)


def summarize(folder, out):
    out.mkdir(exist_ok=True)
    for file in ("inputs.json", "checks.csv"):
        shutil.copyfile(folder / file, out / file)
    base = np.load(folder / "base.npz")
    draws = {(r, s): np.load(folder / f"{r}-{s}.npz") for r in RULES for s in SEEDS}
    junctions(out, base, draws)
    geography(out, base, draws)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    summarize(args.folder, args.out)
