"""Run all checks on a simulation and print one plain report.

    python3 run_checks.py --net N --routes R --run-dir D
    add --simulate to have SUMO run first and write the files into D

Give --run-dir three times (one per seed) for the blocked-turn rule, and --control-dir for the unchanged version.
Exit code: 0 = pass, 1 = fail, 2 = inconclusive (could not decide, which is NOT a pass).
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import runfiles                                   # noqa: E402
from accounting import check_accounting           # noqa: E402
from gridlock import check_gridlock               # noqa: E402
from netfile import Net                           # noqa: E402
from overlaps import check_overlaps               # noqa: E402
from runfiles import Missing, result              # noqa: E402
from service import check_service                 # noqa: E402
from signals import describe, find_conflicts, summary_lines  # noqa: E402

CODE = {"PASS": 0, "FAIL": 1, "INCONCLUSIVE": 2}
SEEDS = (42, 43, 44)        # ASSUMED, the same three as earlier runs


def check_signals(net):
    found = find_conflicts(net)
    errors = [f for f in found if f["severity"] == "error"]
    lines = summary_lines(found, 0) + ["  " + describe(f) for f in errors[:8]]
    return result("traffic lights", "FAIL" if errors else "PASS", lines or ["no faults found"], dict(found=found))


def run_all(net, route_files, run_dirs, control_dirs=(), control_net=None, control_routes=None, junctions=None):
    """All checks.  Returns a list of results."""
    net = net if isinstance(net, Net) else Net(net)
    results = [check_signals(net)]
    for d in run_dirs:
        for r in (check_accounting(d, route_files), check_overlaps(d), check_gridlock(d, net, route_files)):
            r["check"] += f" [{d}]"
            results.append(r)
    results.append(check_service(net, run_dirs, route_files, control_dirs, control_net, control_routes, junctions))
    return results


def overall(results):
    states = {r["status"] for r in results}
    return "FAIL" if "FAIL" in states else "INCONCLUSIVE" if "INCONCLUSIVE" in states else "PASS"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Automatic checks for a SUMO network and run")
    ap.add_argument("--net", required=True)
    ap.add_argument("--routes", required=True, nargs="+")
    ap.add_argument("--run-dir", required=True, action="append", help="one per seed")
    ap.add_argument("--control-dir", action="append", default=[], help="runs of the unchanged version")
    ap.add_argument("--control-net")
    ap.add_argument("--control-routes", nargs="+")
    ap.add_argument("--junction", action="append", help="junction id for the blocked-turn rule")
    ap.add_argument("--simulate", action="store_true", help="run SUMO into each --run-dir first")
    ap.add_argument("--end", type=float, default=3600)
    ap.add_argument("--teleport", type=float, default=-1)
    args = ap.parse_args(argv)
    start = time.time()
    try:
        if args.simulate:
            for d, seed in zip(args.run_dir, SEEDS):
                print(f"simulating seed {seed} into {d}", flush=True)
                runfiles.simulate(d, args.net, args.routes, seed, args.end, args.teleport)
        results = run_all(args.net, args.routes, args.run_dir, args.control_dir, args.control_net,
                          args.control_routes, set(args.junction) if args.junction else None)
    except (Missing, OSError) as why:
        print(f"INCONCLUSIVE: {why}")
        return CODE["INCONCLUSIVE"]
    for r in results:
        print(f"\n{r['status']:12s} {r['check']}")
        for line in r["lines"]:
            print("    " + line)
    print(f"\nOVERALL: {overall(results)}   ({time.time() - start:.1f} s)")
    return CODE[overall(results)]


if __name__ == "__main__":
    sys.exit(main())
