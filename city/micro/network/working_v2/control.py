"""The control for the load test, and its gate.  SOFTWARE TEST only, not traffic results.

The SAME trips (same car numbers, same departure times) are put on the frozen benchmark map, starting and
ending where they did there, with quickest empty-road routes, as the new map's routes are made.  The new
map may not teleport more cars than this, plus a margin.

    python3 loadtest.py ... --share 0.3 --out OUT
    python3 control.py --test OUT --bench-net net.xml.gz --bench-trips trips_100.rou.xml --out CONTROL

With `--on NET --old-to-new old_to_new.json` the same frozen start and end roads are used on the NEW map
instead.  That shows how much of a difference comes from the map and how much from the trip ends.
"""
import argparse
import json
import os
import re
import subprocess
import sys

from common import SUMO_HOME
import loadtest

MARGIN = 1.25      # the new map may teleport this many times the control (PROVISIONAL, ASSUMED: about twice
                   # the largest difference between two random draws on one map, 11 %)


def wanted_cars(sample):
    """The car numbers in a load test's route file."""
    with open(sample, encoding="utf-8") as f:
        return set(re.findall(r'<vehicle id="([^"]+)"', f.read()))


def frozen_trips(bench_trips, cars, found=None):
    """[(car, departure, first road, last road)] from the frozen routes.  `found` (old_to_new) writes the
    roads in the new map's names: an old road `a` cut in n pieces is a, a~1 ... a~(n-1)."""
    with open(bench_trips, encoding="utf-8") as f:
        text = f.read()
    out = []
    for m in re.finditer(r'<vehicle id="([^"]+)"[^>]*depart="([^"]+)".*?edges="([^"]+)"', text, re.S):
        if m[1] not in cars:
            continue
        roads = m[3].split()
        first, last = roads[0], roads[-1]
        if found is not None:
            n = len(found.get(last, ()))
            last = f"{last}~{n - 1}" if n > 1 else last
        out.append((m[1], m[2], first, last))
    return out


def write_and_route(trips, net, out_dir):
    """Write the trips and let duarouter find the quickest empty-road routes."""
    path, routes = os.path.join(out_dir, "trips.xml"), os.path.join(out_dir, "routes.rou.xml")
    with open(path, "w", encoding="utf-8") as f:
        f.write("<routes>\n" + "".join(f'<trip id="{c}" depart="{d}" from="{a}" to="{b}"/>\n'
                                       for c, d, a, b in trips) + "</routes>\n")
    subprocess.run([SUMO_HOME + "/bin/duarouter", "-n", net, "-r", path, "-o", routes, "--no-step-log",
                    "--ignore-errors", "--alternatives-output", os.path.join(out_dir, "alt.xml")],
                   check=True, capture_output=True, env=dict(os.environ, SUMO_HOME=SUMO_HOME))
    with open(routes, encoding="utf-8") as f:
        return routes, f.read().count("<vehicle ")


def judge(test, control, margin=MARGIN):
    """PASS or FAIL from two numbers of teleports."""
    return {"new map teleports": test, "frozen map teleports": control, "limit": int(control * margin),
            "result": "PASS" if test <= control * margin else "FAIL"}


def main(argv=None):
    ap = argparse.ArgumentParser()
    for name in ("--test", "--bench-trips", "--out"):
        ap.add_argument(name, required=True)
    ap.add_argument("--bench-net", help="the frozen map (not needed with --on)")
    ap.add_argument("--on", help="use this map for the frozen start and end roads")
    ap.add_argument("--old-to-new", help="old_to_new.json of the map given with --on")
    args = ap.parse_args(argv)
    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.test, "loadtest.json"), encoding="utf-8") as f:
        test = json.load(f)
    found = None
    if args.on:
        with open(args.old_to_new, encoding="utf-8") as f:
            found = json.load(f)
    net = args.on or args.bench_net
    cars = wanted_cars(os.path.join(args.test, "sample.rou.xml"))
    routes, routed = write_and_route(frozen_trips(args.bench_trips, cars, found), net, args.out)
    seed = test.get("seed", loadtest.SEED)        # older results do not say: it was 42
    log, stats = loadtest.run(net, routes, args.out, seed=seed)
    jumps, _ = loadtest.read_log(log)
    with open(stats, encoding="utf-8") as f:
        running = int(re.search(r'<vehicles [^>]*running="(\d+)"', f.read())[1])
    out = {"map": os.path.abspath(net), "seed": seed, "trips wanted": len(cars), "trips routed": routed,
           "teleports": len(jumps), "still running": running}
    if not args.on:
        out["gate"] = judge(test["teleports"], len(jumps))
    with open(os.path.join(args.out, "control.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1))
    return 1 if out.get("gate", {}).get("result") == "FAIL" else 0


if __name__ == "__main__":
    sys.exit(main())
