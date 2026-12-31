"""Command line for the repeated-day learning.

  python city/micro/learn/run.py CONFIG.json --out FOLDER [--days N] [--warm-start OLDFOLDER]
  python city/micro/learn/run.py --report FOLDER [FOLDER ...]      compare runs (for example other seeds)

Running the same command again continues from the last finished day.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from learning import Learner, load_config          # noqa: E402

PLACE_SETTINGS = ("days", "keep_raw_days")         # settings that may change when a run is continued


def report(folders):
    """Last day of each run, and the spread between them (run other seeds to see how much is chance)."""
    rows = []
    for f in folders:
        days = [json.loads(line) for line in (Path(f) / "days.jsonl").read_text().splitlines()]
        rows.append(days[-1])
        print(f"{f}: days {days[-1]['day']}, converged {days[-1]['converged']}, mean trip "
              f"{days[-1]['mean_trip_min']} min, gap {days[-1]['gap']}, unfinished "
              f"{days[-1]['unfinished_on_road'] + days[-1]['never_entered']}, teleports {days[-1]['teleports']}")
    if len(rows) > 1:
        for key in ("mean_trip_min", "gap", "teleports"):
            values = [r[key] for r in rows]
            print(f"spread of {key}: lowest {min(values)}, highest {max(values)}")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("config", nargs="?")
    p.add_argument("--out")
    p.add_argument("--days", type=int)
    p.add_argument("--warm-start", help="start with the drivers' memory of another run (for a changed map)")
    p.add_argument("--report", nargs="+", metavar="FOLDER")
    a = p.parse_args(argv)
    if a.report:
        report(a.report)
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
    saved.write_text(json.dumps(cfg, indent=1) + "\n")
    learner = Learner(cfg, out, warm_start=a.warm_start)
    learner.run(days=a.days)
    last = learner.summaries[-1]
    print("converged" if last["converged"] else
          f"NOT converged after {last['day']} days (share that could still save: {last['can_save_share']})")


if __name__ == "__main__":
    main()
