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
import xml.etree.ElementTree as ET

from common import SUMO_HOME
import loadtest

MARGIN = 1.25      # the new map may teleport this many times the control (PROVISIONAL, ASSUMED: about twice
                   # the largest difference between two random draws on one map, 11 %)


def wanted_cars(sample):
    """The car numbers in a load test's route file."""
    return set(loadtest.vehicles(ET.parse(sample).getroot()))


RAMP = re.compile(r"-Added(On|Off)RampEdge$")


def new_name(road, found, end):
    """An old road's first piece (`end` False) or last piece on the new map.  A piece the converter cut off the
    old road for a guessed ramp, if the new map lacks it: the exit ramp's is at the road's end, the entry ramp's
    at its start."""
    ramp = RAMP.search(road)
    if ramp and road not in found:
        road, end = RAMP.sub("", road), ramp.group(1) == "Off"
    n = len(found.get(road, ()))
    return f"{road}~{n - 1}" if end and n > 1 else road


def frozen_trips(bench_trips, cars, found=None):
    """[(car, departure, first road, last road)] from the frozen routes.  `found` (old_to_new) writes the
    roads in the new map's names: an old road `a` cut in n pieces is a, a~1 ... a~(n-1)."""
    root = ET.parse(bench_trips).getroot()
    named = {r.get("id"): r for r in root.findall("route")}
    out = []
    for name, car in loadtest.vehicles(root).items():
        if name not in cars:
            continue
        route = named.get(car.get("route")) if "route" in car.attrib else car.find("route")
        if route is None or not route.get("edges", "").split():
            raise ValueError(f"missing frozen route for {name}")
        roads = route.get("edges").split()
        first, last = roads[0], roads[-1]
        if found is not None:
            first = new_name(first, found, end=False)
            last = new_name(last, found, end=True)
        out.append((name, car.attrib["depart"], first, last))
    return out


def write_and_route(trips, net, out_dir):
    """Write the trips and let duarouter find the quickest empty-road routes."""
    path, routes = os.path.join(out_dir, "trips.xml"), os.path.join(out_dir, "routes.rou.xml")
    root = ET.Element("routes")
    for c, d, a, b in trips:
        ET.SubElement(root, "trip", {"id": c, "depart": d, "from": a, "to": b})
    ET.ElementTree(root).write(path, encoding="utf-8")
    subprocess.run([SUMO_HOME + "/bin/duarouter", "-n", net, "-r", path, "-o", routes, "--no-step-log",
                    "--precision", "3", "--ignore-errors", "--alternatives-output", os.path.join(out_dir, "alt.xml")],
                   check=True, capture_output=True, env=dict(os.environ, SUMO_HOME=SUMO_HOME))
    ends = {c: (a, b) for c, _, a, b in trips}            # duarouter cuts a trip short if it lacks a road
    short = []
    for car in ET.parse(routes).getroot().findall("vehicle"):
        roads = car.find("route").get("edges").split()
        if (roads[0], roads[-1]) != ends[car.get("id")]:
            short.append(car.get("id"))
    if short:
        raise ValueError(f"{len(short)} routes do not begin and end where the trip does, e.g. {short[:3]}")
    return routes, len(wanted_cars(routes))


def judge(test, control, margin=MARGIN):
    """PASS or FAIL from two counts of distinct lifted cars."""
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
    if not args.on and not args.bench_net:
        ap.error("--bench-net is required without --on")
    if args.on and not args.old_to_new:
        ap.error("--on needs --old-to-new")
    os.makedirs(args.out, exist_ok=True)
    out = {"map": os.path.abspath(args.on or args.bench_net)}
    try:
        compare(args, out)
    except KeyError as error:
        out["gate"] = {"result": "INCONCLUSIVE", "reason": f"missing field {error}"}
    except (ValueError, TypeError, OSError, ET.ParseError, subprocess.CalledProcessError) as error:
        out["gate"] = {"result": "INCONCLUSIVE", "reason": str(error)}
    with open(os.path.join(args.out, "control.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1))
    return int("gate" in out and out["gate"]["result"] != "PASS")


def compare(args, out):
    if os.path.samefile(args.out, args.test):
        raise ValueError("use a separate control folder to preserve test evidence")
    with open(os.path.join(args.test, "loadtest.json"), encoding="utf-8") as f:
        test = json.load(f)
    found = None
    if args.on:
        with open(args.old_to_new, encoding="utf-8") as f:
            found = json.load(f)
    net = args.on or args.bench_net
    seed, end, teleport = test["seed"], test["simulated seconds"], test["teleport after s"]
    if not all(type(v) is int for v in (seed, end, teleport)):
        raise ValueError("missing or invalid seed, end or teleport time")
    sample = os.path.join(args.test, "sample.rou.xml")
    if "sample sha256" in test and loadtest.sample_digest(sample) != test["sample sha256"]:
        raise ValueError("sample file differs from the one run by SUMO")
    times = loadtest.departures(sample)
    out.update({"seed": seed, "trips wanted": len(times), "simulated seconds": end, "teleport after s": teleport})
    if not times or len(times) != test["trips drawn"]:
        raise ValueError("empty sample or wrong number of trips")
    if max(times.values()) > end - 1:
        raise ValueError("comparison ends before all selected trips are due")
    events, _ = loadtest.read_log(os.path.join(args.test, "sumo.log"))
    counts, record = loadtest.evidence(os.path.join(args.test, "stats.xml"), events, times, seed, end, teleport)
    if (test["teleports"] != len(events) or test["cars teleported"] != loadtest.car_count(events)
            or test.get("vehicles", counts) != counts or test.get("recorded", record) != record):
        raise ValueError("load report differs from SUMO output")
    trips = frozen_trips(args.bench_trips, times, found)
    if {c: float(d) for c, d, _, _ in trips} != times:
        raise ValueError("frozen trip IDs or departures differ")
    routes, routed = write_and_route(trips, net, args.out)
    out["trips routed"] = routed
    if routed != len(times) or loadtest.departures(routes) != times:
        raise ValueError("routed trip IDs or departures differ")
    log, stats = loadtest.run(net, routes, args.out, seed=seed, end=end, teleport=teleport, record=record)
    jumps, _ = loadtest.read_log(log)
    vehicles, mode = loadtest.evidence(stats, jumps, times, seed, end, teleport)
    if mode != record:
        raise ValueError("collision settings differ")
    cars = loadtest.car_count(jumps)
    out.update({"recorded": record, "teleports": len(jumps), "cars teleported": cars,
                "still running": vehicles["running"]})
    if not args.on:
        out["gate"] = judge(test["cars teleported"], cars)
        out["gate"].update({"new map events": len(events), "frozen map events": len(jumps)})


if __name__ == "__main__":
    sys.exit(main())
