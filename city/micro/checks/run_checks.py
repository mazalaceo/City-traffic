"""Run all checks on a simulation and print one plain report.

    python3 run_checks.py --net N --routes R --run-dir D
    if each seed has its own arrivals: --routes R42 --run-dir s42 --routes R43 --run-dir s43 ...
    add --simulate to have SUMO run first and write the files into D

Give --run-dir three times (one per seed) for the blocked-turn rule, and --control-dir for the unchanged version.
Exit code: 0 = pass, 1 = fail, 2 = inconclusive (could not decide, which is NOT a pass).
"""
import argparse
import gc
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import runfiles                                   # noqa: E402
from accounting import check_accounting           # noqa: E402
from choke import check_choke                     # noqa: E402
from gridlock import check_gridlock               # noqa: E402
from netfile import Net                           # noqa: E402
from overlaps import check_overlaps               # noqa: E402
from runfiles import Missing, result              # noqa: E402
from service import check_service                 # noqa: E402
from stuck import check_stuck                    # noqa: E402
from signals import describe, find_conflicts, summary_lines  # noqa: E402

CODE = {"PASS": 0, "FAIL": 1, "INCONCLUSIVE": 2}
SEEDS = (42, 43, 44)        # ASSUMED, the same three as earlier runs


def check_signals(net):
    found = find_conflicts(net)
    errors = [f for f in found if f["severity"] == "error"]
    lines = summary_lines(found, 0) + ["  " + describe(f) for f in errors[:8]]
    return result("traffic lights", "FAIL" if errors else "PASS", lines or ["no faults found"], dict(found=found))


def run_all(net, route_files, run_dirs, control_dirs=(), control_net=None, control_routes=None, junctions=None):
    """All checks.  Returns a list of results.  route_files: shared by all runs, or one list per run."""
    # the checks keep millions of positions; Python's memory cleaner would keep searching them for nothing
    gc.disable()
    try:
        return _run_all(net, route_files, run_dirs, control_dirs, control_net, control_routes, junctions)
    finally:
        gc.enable()


def _run_all(net, route_files, run_dirs, control_dirs, control_net, control_routes, junctions):
    net = net if isinstance(net, Net) else Net(net)
    results = [check_signals(net)]
    for d, routes in zip(run_dirs, runfiles.per_run(route_files, len(run_dirs))):
        for r in (check_accounting(d, routes), check_overlaps(d, routes, net), check_gridlock(d, net, routes),
                  check_stuck(d, net, routes), check_choke(d, net, routes)):
            r["check"] += f" [{d}]"
            results.append(r)
    results.append(check_service(net, run_dirs, route_files, control_dirs, control_net, control_routes, junctions))
    return results


def overall(results):
    states = {r.get("status") for r in results}
    if "FAIL" in states:
        return "FAIL"
    return "PASS" if states == {"PASS"} else "INCONCLUSIVE"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Automatic checks for a SUMO network and run")
    ap.add_argument("--net", required=True)
    ap.add_argument("--routes", required=True, nargs="+", action="append",
                    help="once for all runs, or once per --run-dir in the same order")
    ap.add_argument("--run-dir", required=True, action="append", help="one per seed")
    ap.add_argument("--control-dir", action="append", default=[], help="runs of the unchanged version")
    ap.add_argument("--control-net")
    ap.add_argument("--control-routes", nargs="+", action="append")
    ap.add_argument("--junction", action="append", help="junction id for the blocked-turn rule")
    ap.add_argument("--simulate", action="store_true", help="run SUMO into each --run-dir first")
    ap.add_argument("--end", type=float, default=3600)
    ap.add_argument("--teleport", type=float, default=-1)
    args = ap.parse_args(argv)
    start = time.time()
    try:
        if args.simulate:
            if len(args.run_dir) > len(SEEDS):
                raise Missing(f"--simulate has only {len(SEEDS)} seeds, give at most that many run folders")
            if len(set(map(os.path.realpath, args.run_dir))) != len(args.run_dir):
                raise Missing("give a different output folder for each seed")
            for d, seed, routes in zip(args.run_dir, SEEDS, runfiles.per_run(args.routes, len(args.run_dir))):
                print(f"simulating seed {seed} into {d}", flush=True)
                runfiles.simulate(d, args.net, routes, seed, args.end, args.teleport)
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
