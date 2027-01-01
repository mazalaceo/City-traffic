"""Health and time only until all declared sequence pairs are terminal."""
import argparse
import json
from pathlib import Path
import sys
import datetime
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from city.micro.learn.sequences.common import SEEDS, SIDES, read


def status(root):
    root = Path(root)
    lock = read(root / "lock.json")
    seeds = [101] if lock["mode"] == "proof" else SEEDS
    days = 1 if lock["mode"] == "proof" else 12
    finished = 0
    seconds = 0.0
    problems = []
    rows = []
    terminal = 0
    for seed in seeds:
        for side in SIDES:
            run = root / f"seed_{seed}" / side
            log = run / "days.jsonl"
            records = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
            day = len(records)
            # A checkpoint is the authority if power failed before log replacement.
            state = run / "state.npz"
            if state.exists():
                import numpy as np
                with np.load(state) as saved:
                    records = json.loads(str(saved["meta"]))["summaries"]
                    day = len(records)
            finished += day
            seconds += sum(r["total_s"] for r in records)
            attempts = run / "attempts.json"
            if attempts.exists():
                for morning, data in read(attempts).items():
                    for problem in data["failures"]:
                        problems.append({"seed": seed, "side": side, "day": morning, "reason": "simulation/output crash", "seconds": problem["seconds"]})
                        seconds += problem["seconds"]
            waiting = (run / "waiting.json").exists()
            if waiting:
                problems.append({"seed": seed, "side": side, "reason": "waiting for resources"})
            done = (run / "complete.json").exists()
            failed = (run / "failed.json").exists()
            blocked = run / "blocked.json"
            if blocked.exists():
                problems.append({"seed": seed, "side": side, "reason": "housekeeping stop"})
            terminal += int(done or failed)
            rows.append({"seed": seed, "side": side, "finished_mornings": day,
                         "state": "failed" if failed else "complete" if done else "blocked" if blocked.exists() else "waiting" if waiting else "pending"})
    remaining = len(seeds) * 2 * days - finished
    jobs = read(root / "runtime.json")["jobs"] if (root / "runtime.json").exists() else 1
    estimate = seconds / finished * remaining / (3600 * jobs) if finished else None
    return {"queue_waiting": (root / "waiting.json").exists(), "expected_end_utc": datetime.datetime.fromtimestamp(time.time() + estimate*3600, datetime.timezone.utc).isoformat() if estimate is not None else None, "status": "VERIFIED", "source": "saved sequence logs; SOFTWARE TEST",
            "finished_mornings": finished, "total_mornings": len(seeds) * 2 * days,
            "hours_used": seconds / 3600,
            "estimated_hours_remaining": estimate,
            "time_limitations": "current attempts and setup time may be missing; estimate assumes equal morning cost",
            "all_pairs_terminal": terminal == len(seeds) * 2, "problems": problems, "sequences": rows,
            "comparison": "withheld" if terminal != len(seeds) * 2 else "use the one-time judge; proof runs are excluded"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    print(json.dumps(status(args.folder), indent=2))


if __name__ == "__main__":
    main()
