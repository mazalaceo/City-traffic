"""Command line for the repeated-day learning.

  python city/micro/learn/run.py CONFIG.json --out FOLDER [--days N] [--warm-start OLDFOLDER]
  python city/micro/learn/run.py --report [ARM=]FOLDER ...      compare runs (for example other seeds)

Running the same command again continues from the last finished day.
"""
import argparse
from collections import Counter
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from learning import Learner, describe, load_config          # noqa: E402

PLACE_SETTINGS = ("days", "keep_raw_days")         # settings that may change when a run is continued


def met_rule(days, cfg, details=None):
    """Check the final flag against the actual consecutive days, including the strict cutoff."""
    if not {"stop_days", "min_days", "stop_share"} <= cfg.keys():
        return None
    n = cfg["stop_days"]
    if not isinstance(n, int) or n < 1 or any(d.get("day") != i for i, d in enumerate(days, 1)):
        return None
    shares = [d["can_save_share"] for d in days]
    if details is not None:
        if [r.get("day") for r in details] != [d["day"] for d in days]:
            return None
        for i, r in enumerate(details):
            count, size = r.get("can_save_count"), r.get("sample_size")
            if type(count) is not int or type(size) is not int or size <= 0 or not 0 <= count <= size:
                return None
            if "scheduled" in days[i] and "gap_sample" in cfg:
                if size != min(days[i]["scheduled"], cfg["gap_sample"]):
                    return None
            if round(count / size, 4) != shares[i]:
                return None
            shares[i] = count / size
    return (len(days) >= max(n, cfg["min_days"]) and days[-1].get("converged") is True
            and all(x < cfg["stop_share"] for x in shares[-n:]))


def spread(values):
    lo, hi = min(values), max(values)
    return str(lo) if lo == hi else f"{lo}..{hi}"


def report_details(folder, days):
    """Recover missing counts from the checkpoint. Never combine different mornings."""
    path = folder / "details.jsonl"
    details = [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else None
    state = folder / "state.npz"
    if not state.exists():
        return ("unversioned" if details is not None else "legacy"), details
    with np.load(state) as archive:
        meta = json.loads(str(archive["meta"]))
    saved = meta.get("diagnostics")
    if meta["summaries"] != days or (details is not None and details != saved):
        raise ValueError(f"{folder} logs disagree with checkpoint. Resume the run to restore its logs.")
    if "rules_version" in meta and not saved:
        raise ValueError(f"{folder} checkpoint lacks daily counts")
    return meta.get("rules_version", "legacy"), saved


def report(folders):
    """One row per arm. Without a label, group by settings other than seed and run limits."""
    groups = {}
    labels = {}
    notes = []
    for spec in folders:
        folder, label = Path(spec), ""
        if not folder.is_dir() and "=" in str(spec):
            label, _, name = str(spec).partition("=")
            folder = Path(name)
        log = folder / "days.jsonl"
        if not log.exists() or not log.stat().st_size:
            raise ValueError(f"{folder} has no finished mornings")
        days = [json.loads(line) for line in log.read_text().splitlines()]
        settings = folder / "config.json"
        cfg = json.loads(settings.read_text()) if settings.exists() else {}
        arm = {k: v for k, v in cfg.items() if k != "seed" and k not in PLACE_SETTINGS}
        version, details = report_details(folder, days)
        key = (version, json.dumps(arm, sort_keys=True) if cfg else str(folder))
        if label:
            if labels.setdefault(label, key) != key:
                raise ValueError(f"{label} has different settings or measurement rules across seeds")
            key = ("named", label)
        if key not in groups:
            groups[key] = (label, folder, [])
        ok = met_rule(days, cfg, details)
        groups[key][2].append((cfg.get("seed"), days[-1], ok))
        last = details[-1] if details and details[-1].get("day") == days[-1]["day"] else None
        notes.append(f"{folder} | rules {version} | {describe(last)}")

    print("SOFTWARE TEST | last completed morning per run | ranges are min..max across runs")
    table = [["Arm", "Seeds", "Days", "Trip min", "Gap", "Can save", "On road", "Outside", "Teleports", "Rule met"]]
    names = Counter(label or folder.name for label, folder, _ in groups.values())
    for label, folder, runs in groups.values():
        if not label:
            label = folder.name if names[folder.name] == 1 and folder.name else str(folder)
        seeds = ",".join(str(seed) if seed is not None else "?" for seed, _, _ in runs)
        fields = ("day", "mean_trip_min", "gap", "can_save_share", "unfinished_on_road", "never_entered", "teleports")
        ranges = [spread([row[k] for _, row, _ in runs]) for k in fields]
        if any(row["unfinished_on_road"] or row["never_entered"] for _, row, _ in runs):
            ranges[1] += "*"
        count = sum(ok is True for _, _, ok in runs)
        status = "unknown" if any(ok is None for _, _, ok in runs) else f"{count}/{len(runs)}"
        if count == len(runs):
            status += " converged"
        table.append([label, seeds, *ranges, status])
    widths = [max(map(len, column)) for column in zip(*table)]
    for row in table:
        print("  ".join(cell.ljust(width) for cell, width in zip(row, widths)).rstrip())
    print("* marks a range containing a lower bound. Gap and can save are shares.")
    for note in notes:
        print(note)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("config", nargs="?")
    p.add_argument("--out")
    p.add_argument("--days", type=int)
    p.add_argument("--warm-start", help="start with the drivers' memory of another run (for a changed map)")
    p.add_argument("--report", nargs="+", metavar="[ARM=]FOLDER")
    a = p.parse_args(argv)
    if a.report:
        try:
            report(a.report)
        except ValueError as err:
            p.error(str(err))
        return
    if not a.config or not a.out:
        p.error("need a config file and --out")
    cfg = load_config(a.config)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    saved = out / "config.json"
    if saved.exists():                              # continuing: the settings must be the same
        old = json.loads(saved.read_text())
        changed = [k for k in cfg if k not in PLACE_SETTINGS and old.get(k) != cfg[k]]
        if changed:
            sys.exit(f"{out} was run with other settings for {changed}; use a new --out folder")
    tmp = out / "config.tmp.json"
    tmp.write_text(json.dumps(cfg, indent=1) + "\n")
    tmp.replace(saved)
    learner = Learner(cfg, out, warm_start=a.warm_start)
    print("SOFTWARE TEST")
    before = learner.day
    learner.run(days=a.days)
    if learner.day == before and learner.diagnostics:
        print(describe(learner.diagnostics[-1]))
    last = learner.summaries[-1]
    print("converged" if met_rule(learner.summaries, cfg, learner.diagnostics) else
          f"Stop rule not met on day {last['day']} (share that could still save: {last['can_save_share']})")


if __name__ == "__main__":
    main()
