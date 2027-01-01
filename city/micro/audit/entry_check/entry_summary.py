"""Produce the audit tables from durable run records; no simulation."""

from collections import defaultdict
import copy
import csv
import gzip
import hashlib
import json
from pathlib import Path

from measure_runs import HERE, save


def compare_entries(before, after):
    """Exact five-minute equality, preserving zero windows and entrance identity."""
    if before["fingerprint"]["job"]["seed"] != after["fingerprint"]["job"]["seed"]:
        raise ValueError("Different seeds")
    if before["fingerprint"]["job"]["end"] != after["fingerprint"]["job"]["end"]:
        raise ValueError("Different run ends")
    old, new = before["entries_5min"], after["entries_5min"]
    if len(old) != len(new):
        raise ValueError("Different window coverage")
    overall = [b - a for a, b in zip(old, new)]
    differences = []
    for edge in sorted(before["by_entrance"].keys() | after["by_entrance"].keys()):
        a = before["by_entrance"].get(edge, {}).get("entries_5min", {})
        b = after["by_entrance"].get(edge, {}).get("entries_5min", {})
        # JSON object keys become strings when checkpoints are read.
        delta = [b.get(str(i), b.get(i, 0)) - a.get(str(i), a.get(i, 0)) for i in range(len(old))]
        if any(delta):
            differences.append(dict(entrance=edge, delta=delta))
    return dict(equal_overall=not any(overall), equal_by_entrance=not differences,
                same_entrance_ids=before["by_entrance"].keys() == after["by_entrance"].keys(),
                total_delta=after["entered"]-before["entered"], delta_5min=overall,
                windows_with_fewer=sum(d < 0 for d in overall),
                per_entrance=differences)


def span(values):
    if any(value is None for value in values):
        return "UNKNOWN"
    low, high = min(values), max(values)
    return f"{low:.2f}" if low == high else f"{low:.2f}–{high:.2f}"


def load_completed():
    records = {}
    for directory in (HERE / "evidence", HERE / ".work/checkpoints"):
        for path in sorted(directory.glob("*.json.gz")):
            if path.name in ("runs.json.gz", "exposure.json.gz", "published.json.gz", "entrances.json.gz", "verification.json.gz"):
                continue
            with gzip.open(path, "rt") as stream:
                record = json.load(stream)
            if "fingerprint" not in record:
                continue
            job = record["fingerprint"]["job"]
            key = job["name"], job["seed"]
            if key in records and records[key] != record:
                raise ValueError("Different duplicate checkpoint")
            records[key] = record
    if not records:
        raise ValueError("Need the full scratch checkpoints to rebuild the tables")
    return list(records.values())


def compact_run(record):
    """Keep every requested case measure and the worst entrance, within 500 kB."""
    compact = {k: v for k, v in record.items() if k != "by_entrance"}
    compact["fingerprint"] = copy.deepcopy(record["fingerprint"])
    edges = record["by_entrance"]
    worst_mean = max(edges, key=lambda edge: edges[edge]["mean_wait_s"], default=None)
    compact["highest_mean_entrance"] = worst_mean
    keep = {record["worst_entrance"], worst_mean, "1447107709#1"} & edges.keys()
    compact["by_entrance"] = {edge: edges[edge] for edge in sorted(keep)}
    compact["entrance_count"] = len(edges)
    compact["entrances_warned"] = sum(bool(edge["warning"]) for edge in edges.values())
    compact["all_entrance_details_sha256"] = hashlib.sha256(json.dumps(edges, sort_keys=True).encode()).hexdigest()
    return compact


def collect():
    records = load_completed()
    groups = defaultdict(list)
    for record in records:
        groups[record["fingerprint"]["job"]["name"]].append(record)
    rows, cases = [], []
    for name, runs in sorted(groups.items()):
        for run in runs:
            worst = run["worst_entrance"]
            road = run["by_entrance"].get(worst, {})
            worst_mean = max(run["by_entrance"], key=lambda edge: run["by_entrance"][edge]["mean_wait_s"], default=None)
            mean_road = run["by_entrance"].get(worst_mean, {})
            rows.append(dict(case=name, seed=run["fingerprint"]["job"]["seed"],
                             scheduled=run["scheduled"], entered=run["entered"], never_entered=run["never_entered"],
                             waiting_to_enter_mean_per_due_s=run["waiting_mean_per_due_s"],
                             delay_on_road_mean_per_entered_s=run["road_mean_per_entered_s"],
                             delay_on_road_mean_per_due_s=run["delay_on_road_s"]/run["scheduled"],
                             worst_entrance=worst, max_wait_s=road.get("max_wait_s"),
                             worst_entrance_mean_wait_s=road.get("mean_wait_s"),
                             worst_entrance_lane_lengths_m=json.dumps(road.get("lane_lengths_m")),
                             highest_mean_entrance=worst_mean, highest_entrance_mean_wait_s=mean_road.get("mean_wait_s"),
                             highest_mean_entrance_scheduled=mean_road.get("scheduled"),
                             collision_records=run["collisions"], teleport_warning_events=run["lifts"],
                             wall_s=run["wall_s"]))
        cases.append(f"| {name} | {','.join(str(r['fingerprint']['job']['seed']) for r in runs)} | "
                     f"{span([r['waiting_mean_per_due_s'] for r in runs])} | "
                     f"{span([r['road_mean_per_entered_s'] for r in runs])} | "
                     f"{span([r['never_entered'] for r in runs])} | "
                     f"{span([r['entered'] for r in runs])} |")
    if rows:
        with (HERE / "RUNS.csv").open("w", newline="") as stream:
            writer = csv.DictWriter(stream, list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    (HERE / "MEASUREMENTS.md").write_text(
        "# New local measurements\n\nVERIFIED SOFTWARE TESTS from `evidence/runs.json.gz`; no exam or street claim.\n"
        "Waiting to enter is accumulated outside seconds divided by all due visits.\n"
        "Delay on the road is timeLoss divided by entrants; never-entered cars have no road time.\n"
        "Unfinished/outside times are lower bounds. These two means have different denominators.\n"
        "RUNS.csv also gives road delay per due visit, to reproduce the lane-count note's 54.2 s.\n"
        "`RUNS.csv` gives every seed, the entrance with the largest individual wait, its\n"
        "lengths and mean wait, plus the entrance with the highest mean outside wait.\n"
        "The kept bundle retains both and the known 17 m entrance.\n"
        "All other entry details remain in restart scratch; every overall five-minute count\n"
        "and matched per-entrance difference is kept. Entrance instructions/lengths are\n"
        "also recorded separately for every starting road.\n\n"
        "| Case | Seeds | Waiting to enter, s/due car | Delay on the road, s/entrant | Never entered | Entered |\n"
        "|---|---|---:|---:|---:|---:|\n" + "\n".join(cases) + "\n")
    comparisons = []
    pools = defaultdict(dict)
    for name, runs in groups.items():
        parent, case = name.rsplit("/", 1)
        pools[parent][case] = {r["fingerprint"]["job"]["seed"]: r for r in runs}
    lines = []
    for parent, arms in sorted(pools.items()):
        reference = next((case for case in ("base", "before", "same", "frozen", "baseline", "permissive", "M1", "cuts0_side0") if case in arms), None)
        if reference is None:
            continue
        for case, runs in sorted(arms.items()):
            if case == reference:
                continue
            if runs.keys() != arms[reference].keys():
                raise ValueError("Incomplete matched seeds: " + parent)
            outcomes = []
            for seed, run in sorted(runs.items()):
                result = compare_entries(arms[reference][seed], run)
                comparisons.append(dict(group=parent, reference=reference, case=case, seed=seed, **result))
                outcomes.append(result)
            lines.append(f"| {parent}: {reference} → {case} | "
                         f"{sum(r['equal_overall'] for r in outcomes)}/{len(outcomes)} | "
                         f"{sum(r['same_entrance_ids'] for r in outcomes)}/{len(outcomes)} | "
                         f"{sum(r['equal_by_entrance'] for r in outcomes)}/{len(outcomes)} | "
                         f"{span([r['total_delta'] for r in outcomes])} | "
                         f"{span([r['windows_with_fewer'] for r in outcomes])} |")
    save(HERE / "evidence/exposure.json.gz", comparisons)
    (HERE / "EXPOSURE.md").write_text(
        "# Did the alternatives receive the same entering traffic?\n\n"
        "VERIFIED SOFTWARE TEST counts, under the ASSUMED exact equality rule in README.\n"
        "Each window is [0,300), [300,600), etc.; the final partial window is kept.\n"
        "A smaller total is less inserted traffic; fewer in a window changes its timing.\n"
        "Different entrance edge IDs are deliberately not silently combined after a redraw.\n"
        "If starting-road IDs differ, physical per-entrance equality is UNKNOWN without a\n"
        "position mapping; the raw-ID flag stays unequal, not a pass. Overall counts\n"
        "remain directly comparable. An ID change alone does not prove less traffic.\n"
        "Even equal boundary insertion is insufficient to prove equal target-crossing arrivals.\n"
        "This is an exposure diagnostic, not a new acceptance test or a repair.\n\n"
        "| Matched cases | Seeds equal in every overall window | Seeds with same starting IDs | Seeds equal by raw ID/window | Candidate minus control entrants | Windows with fewer entrants |\n"
        "|---|---:|---:|---:|---:|---:|\n" + "\n".join(lines) + "\n")
    # Share source fingerprints once, retaining every command and entrance measurement.
    source_groups, lookup = [], {}
    kept = []
    for full_record in records:
        record = compact_run(full_record)
        job = record["fingerprint"]["job"]
        sources = job.pop("source_code_sha256", {})
        key = json.dumps(sources, sort_keys=True)
        if key not in lookup:
            lookup[key] = len(source_groups)
            source_groups.append(sources)
        job["source_group"] = lookup[key]
        kept.append(record)
    save(HERE / "evidence/runs.json.gz", dict(source_groups=source_groups, runs=kept))
    print("VERIFIED summary:", len(records), "runs;", len(groups), "cases;", len(comparisons), "matched seed comparisons")


if __name__ == "__main__":
    collect()
