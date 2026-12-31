"""Run the corridor. NOT VERIFIED.

    python3 run.py --bench DIR --out DIR [--seeds 42 43 44] [--cycle base|short|long]
                   [--times loaded|empty] [--checks] [--table-only] [--ubtrace FILE [--ubtrace-from S] [--ubtrace-seconds S]]
                   [--without join loops shift spot ring split ends paths limits] [--two-left-lanes] [--merge M1|M2|M3] [--all-red 2]
                   [--ordinary-ends] [--share 0.25] [--l2]

DIR for --bench holds the frozen city files (trips_100.rou.xml, static.pkl, net.xml.gz).
Teleport is off.
"""
import argparse
import collections
import json
import os
import random
import subprocess
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import pilot_sim          # noqa: E402
import pilot_run          # noqa: E402  (shared report of the automatic checks)
import build              # noqa: E402
import corridor as C      # noqa: E402
import demand             # noqa: E402
import bayanburd          # noqa: E402
import results            # noqa: E402
import overlaps           # noqa: E402  (shared checks)

sys.path.append(os.path.join(HERE, "..", "..", "network", "working_v2"))
import loops              # noqa: E402  (the general "leave and come back" rule, read only)

sumolib = pilot_sim.sumolib


def corridor_demand(bench, times):
    """The frozen scenario's trips, cut to this corridor. The cut uses the roads as extracted
    (before any repair), so every variant has exactly the same cars."""
    roads = {e.get("id") for e in ET.parse(os.path.join(HERE, "edges.edg.xml")).getroot().findall("edge")}
    linked = {(c.get("from"), c.get("to"))
              for c in ET.parse(os.path.join(HERE, "connections.con.xml")).getroot().findall("connection")}
    trips = demand.read_trips(os.path.join(bench, "trips_100.rou.xml"))
    return demand.cut(trips, demand.road_times(os.path.join(bench, "static.pkl"), times), roads,
                      lambda a, b: (a, b) in linked)


def clean_loops(cars, road_net):
    """Take the "leave and come back" detours out of every car's way (loops.py). The straight way has
    the same first and last road, so a car keeps where and when it enters and leaves.
    Returns (cars, {(road before, road after): [taken out, left in]})."""
    cache, found, out = {}, {}, []
    for car in cars:
        roads, taken, left = loops.remove(road_net, car["roads"], cache)
        for k, places in enumerate((taken, left)):
            for place in places:
                found.setdefault(place, [0, 0])[k] += 1
        out.append(dict(car, roads=roads))
    return out, found


def loops_text(road_net, found):
    """The same, one line per place."""
    counts = {p: taken + left for p, (taken, left) in found.items()}
    lines = ["loops in the corridor cars' ways, by place:", "  found  taken out  left  place (where the car gets back)"]
    for spot in loops.by_place(road_net, collections.Counter(counts)):
        taken = sum(found[a, b][0] for a, b, _ in spot["pairs"])
        lines.append("  %5d  %9d  %4d  %.5f,%.5f  %s" % (spot["count"], taken, spot["count"] - taken,
                                                        spot["lat"], spot["lon"], spot["street"]))
    lines.append("  %5d  %9d  %4d  all places" % (sum(counts.values()), sum(t for t, _ in found.values()),
                                                  sum(left for _, left in found.values())))
    return "\n".join(lines)


def move_ends(cars):
    """A trip that starts on a ring or connector piece starts on the first normal road of its way.
    A trip that ends on a ring piece drives on to the road that leaves the ring next. Same car, same
    second. Returns (cars, {("start" or "end", road before, road after): cars})."""
    pieces = set(bayanburd.RING) | set(C.CONNECTORS)
    out, moved = [], collections.Counter()
    for car in cars:
        roads = list(car["roads"])
        if roads[-1] in pieces:                           # the end first: a trip may lie on pieces only
            last, ring = roads[-1], bayanburd.RING
            while roads[-1] not in C.EXIT_AFTER:          # on round the ring to the next exit
                roads.append(ring[(ring.index(roads[-1]) + 1) % len(ring)])
            roads.append(C.EXIT_AFTER[roads[-1]])
            moved["end", last, roads[-1]] += 1
        if roads[0] in pieces:
            first = next(k for k, r in enumerate(roads) if r not in pieces)
            moved["start", roads[0], roads[first]] += 1
            roads = roads[first:]
        out.append(dict(car, roads=roads))
    return out, moved


def move_ends_ordinary(cars):
    """WHAT-IF (--ordinary-ends): trips that start or end on a ring or short piece start earlier or drive
    on further (corridor.py lists which). Same car, same second. Returns (cars, {("start" or "end", old road, new road): cars})."""
    out, moved = [], collections.Counter()
    for car in cars:
        roads = list(car["roads"])
        before, after = C.START_FROM.get(roads[0], []), C.END_ON.get(roads[-1], [])
        if before:
            moved["start", roads[0], before[0]] += 1
        if after:
            moved["end", roads[-1], after[-1]] += 1
        out.append(dict(car, roads=before + roads + after))
    return out, moved


def check_ends(net_path, cars):
    """No trip may start or end on a ring piece or a short piece (a new one would have to be listed)."""
    net = sumolib.net.readNet(net_path)
    bad = {r for c in cars for r in (c["roads"][0], c["roads"][-1])
           if r in build.bayanburd.RING or net.getEdge(r).getLength() < C.SHORT_M}
    assert not bad, "trips start or end on ring or short pieces: %s" % sorted(bad)


def repair_routes(cars, road_net, without=(), ordinary=False):
    """Fit the routes to the repaired map. Same cars, same entry second. First and last road stay,
    except for the trips of move_ends (or move_ends_ordinary). Returns (cars, loops found by place)."""
    gone = set(build.joined(without))
    if "shift" not in without:
        gone.add(C.SHIFT_SLIVER)
    found = {}
    if "loops" not in without:
        cars, found = clean_loops(cars, road_net)
    if "ends" not in without:
        cars = (move_ends_ordinary if ordinary else move_ends)(cars)[0]
    out = []
    for car in cars:
        roads = car["roads"]
        assert roads[0] not in gone and roads[-1] not in gone, car["id"]
        out.append(dict(car, roads=[r for r in roads if r not in gone]))
    return out, found


def take_share(cars, share):
    """A fixed random part of the cars: the 25 % are among the 50 %, and so on. SOFTWARE TEST only."""
    ids = sorted(c["id"] for c in cars)
    random.Random(C.SHARE_SEED).shuffle(ids)
    keep = set(ids[:round(share * len(ids))])
    return [c for c in cars if c["id"] in keep]


def check_routes(net_path, cars):
    """Every car's next road must be reachable in the built map."""
    net = sumolib.net.readNet(net_path)
    linked = {(a.getID(), b.getID()) for a in net.getEdges() for b in a.getOutgoing()}
    broken = {p for c in cars for p in zip(c["roads"], c["roads"][1:]) if p not in linked}
    assert not broken, "no way from one road to the next: %s" % sorted(broken)[:5]


def window_start(bench):
    """The warm-up rule (always worked out from the LOADED times, so every variant measures the
    same window)."""
    seconds = demand.road_times(os.path.join(bench, "static.pkl"), "loaded")
    cars = corridor_demand(bench, "loaded")
    inside = sorted(sum(seconds[r] for r in c["roads"]) for c in cars)
    return demand.fill_time(cars, C.FILL_SHARE, inside[len(inside) // 2])


def write_routes(cars, path, sim_end):
    with open(path, "w") as f:
        f.write("<routes>\n  <vType %s/>\n" % " ".join('%s="%s"' % kv for kv in C.CAR.items()))
        for c in sorted(cars, key=lambda c: (c["enter"], c["id"])):
            if c["enter"] < sim_end:
                f.write('  <vehicle id="%s" type="car" depart="%.1f" departLane="best" departSpeed="max">'
                        '<route edges="%s"/></vehicle>\n' % (c["id"], c["enter"], " ".join(c["roads"])))
        f.write("</routes>\n")


def simulate(net, lights, routes, out, seed, record_from, end):
    """One SUMO run. Teleport is OFF, so a stuck car stays visible. Overlaps only warn."""
    options = pilot_sim.runfiles.sumo_options(out, net, [routes], seed, end, teleport=-1)
    a = options.index("-a") + 1
    options[a] = os.path.abspath(lights) + "," + options[a]
    f = options.index("--fcd-output.attributes") + 1
    options[f] += ",signals"
    stats = os.path.join(out, "stats.xml")
    cmd = [pilot_sim.tool("sumo")] + options + [
        "--step-length", str(C.STEP), "--lanechange.duration", str(C.LANE_CHANGE_SECONDS),
        "--device.fcd.begin", str(record_from), "--statistic-output", stats,
        "--vehroute-output.exit-times", "true"]
    subprocess.run(cmd, check=True, capture_output=True)
    names = dict(fcd="fcd.xml.gz", trips="tripinfo.xml", vehroutes="vehroutes.xml",
                 tls="tls_states.xml", log="sumo.log", summary="summary.xml")
    return dict({k: os.path.join(out, v) for k, v in names.items()}, stats=stats, routes=routes)


def repair_facts(without, two_left, merge="M1", ordinary=False):
    """What was changed for THIS run, in words, for the recording."""
    out = [("All red between phases: %d s" % C.ALL_RED, "REPORTED" if C.ALL_RED == 0 else "ASSUMED",
            "JICA 2022 p. 117, about UB in general" if C.ALL_RED == 0 else "variant of this run")]
    if "limits" not in without:
        out.append(("Converter speed defaults replaced by 60 km/h before applying the roundabout rule",
                    "ASSUMED", "4.2s, build_inputs.speed_limit"))
    if "join" not in without:
        out.append(("Very short road pieces were taken out of the map (4 m, 0.3 m, 0.2 m)",
                    "ASSUMED", "our repair"))
    if "loops" not in without:
        out.append(("Trips that left a road and came straight back, no quicker on an empty road, stay on it",
                    "ASSUMED", "our repair"))
    if "paths" not in without:
        out.append(("Two turns are drawn as straight lines by hand, so that the lanes do not run into each "
                    "other", "ASSUMED", "version 4.2"))
    out.append(("Who goes first where the two roads join before the south roundabout entry is NOT known. "
                "This run assumes scenario %s: %s" % (merge, C.MERGES[merge]), "ASSUMED", "scenario"))
    if "spot" not in without:
        out.append(("At junction 1 a waiting left-turning car stands further back, out of the way",
                    "ASSUMED", "our repair"))
    if "ring" not in without:
        out.append(("The Bayanburd roundabout is drawn by hand: road lines and lane counts from "
                    "OpenStreetMap; lane use, right of way and speeds are our choice", "ASSUMED", "version 4"))
        out.append(("The slip south-west of the roundabout is drawn %g m further from the avenue, so that "
                    "the two do not cover each other" % build.bayanburd.SLIP_SHIFT, "ASSUMED", "version 4.1"))
    if "split" not in without:
        out.append(("At the split before junction 2 and the one west of the roundabout no lane leads into two "
                    "lanes of the same road; one joining slip is cut back", "ASSUMED", "our repair"))
    if "ends" not in without and ordinary:
        out.append(("WHAT-IF: no trip starts or ends on a roundabout piece or a piece under %d m: it starts or "
                    "ends on the nearest ordinary road that leads there" % C.SHORT_M, "ASSUMED", "version 4.2"))
    elif "ends" not in without:
        out.append(("Trips that started or ended on a short ring or slip piece start or end on the next "
                    "normal road", "ASSUMED", "our repair"))
    if "shift" not in without:
        metres = [abs(m) for _, m in C.SHIFTS.values()]
        out.append(("%d side roads are drawn %g to %g m further from the road they merge with (a 0.7 m "
                    "leftover taken out)" % (len(metres), min(metres), max(metres)), "ASSUMED", "our repair"))
    if two_left:
        out.append(("Variant: two left-turn lanes on each avenue approach at junction 1", "ASSUMED",
                    "variant of this run"))
    return out


def warnings(res):
    """Sentences the viewer must show when the run cannot be trusted."""
    out = []
    if res["stuck_places"]:
        out.append(("THIS RUN LOCKS UP: at %d places the front of a queue never moves again. Do not read "
                    "its queues or times as traffic." % res["stuck_places"],
                    "ASSUMED", "a fault of the map and routes under study, see README"))
    if res["window_entered"] < 0.9 * res["window_cars"]:
        out.append(("Queues reach past the edge of the map: only %d of the %d cars due in this window "
                    "could get in" % (res["window_entered"], res["window_cars"]), "ASSUMED", "this run"))
    if res["overlaps"]:
        out.append(("%d pairs of cars are drawn on top of each other: a known fault" % res["overlaps"],
                    "ASSUMED", "overlap check"))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Run the unverified corridor")
    ap.add_argument("--bench", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seeds", type=int, nargs="+", default=[42, 43, 44])
    ap.add_argument("--cycle", choices=sorted(C.CYCLES), default="base")
    ap.add_argument("--times", choices=sorted(demand.TIMES), default="loaded")
    ap.add_argument("--end", type=float, default=C.SIM_END, help="second the run stops")
    ap.add_argument("--checks", action="store_true", help="also run the shared automatic checks")
    ap.add_argument("--table-only", action="store_true", help="capacity table and demand, no run")
    ap.add_argument("--ubtrace", help="write the recording of the first seed to this file")
    ap.add_argument("--ubtrace-from", type=float, help="simulation second where the recording starts (default: the measured window)")
    ap.add_argument("--ubtrace-seconds", type=float, default=C.TRACE_SECONDS, help="length of the recording")
    ap.add_argument("--without", nargs="+", default=[], choices=C.REPAIRS, help="repairs to switch off")
    ap.add_argument("--two-left-lanes", action="store_true", help="variant of the left turn at junction 1")
    ap.add_argument("--merge", default="M1", choices=sorted(C.MERGES),
                    help="scenario for who goes first at the south merge (not known)")
    ap.add_argument("--ordinary-ends", action="store_true",
                    help="what-if: no trip starts or ends on a ring piece or a short piece")
    ap.add_argument("--all-red", type=int, help="variant: seconds of all red in each phase (base: 0)")
    ap.add_argument("--share", type=float, default=1.0, help="SOFTWARE TEST: run only this part of the cars")
    ap.add_argument("--l2", action="store_true",
                    help="MAP TEST: light plan L2, green shared by our own model's flows (not the base plan)")
    args = ap.parse_args(argv)

    if args.all_red is not None:
        C.ALL_RED = args.all_red
    net, lights = build.build(args.out, args.without, args.two_left_lanes, args.merge)
    print("merge scenario %s (ASSUMED): %s" % (args.merge, C.MERGES[args.merge]))
    start = window_start(args.bench)
    road_net = loops.RoadNet(os.path.join(args.bench, "net.xml.gz"))     # the map the trips were made on
    cars, found = repair_routes(corridor_demand(args.bench, args.times), road_net, args.without,
                                args.ordinary_ends)
    plan, lights_name = None, args.cycle
    if args.l2:                                # one plan for every load step: fitted to ALL the cars
        assert args.cycle == "base" and not args.two_left_lanes, "L2 changes the green split only"
        links = build.signal_links(net)
        plan = {light: build.greens(build.critical_flows(light, mine, cars), C.CYCLES["base"])
                for light, (_, mine) in links.items()}
        lights["L2"], lights_name = build.write_l2(net, args.out, cars), "L2"
        print("LIGHT PLAN L2 (map test, fitted to our own model demand), green seconds: %s" % plan)
    cars = take_share(cars, args.share)
    check_routes(net, cars)
    if args.ordinary_ends and not args.without:
        check_ends(net, cars)
    if args.share < 1:
        print("SOFTWARE TEST with %d %% of the cars: not traffic results" % round(100 * args.share))
    if "ends" not in args.without:
        plain = repair_routes(corridor_demand(args.bench, args.times), road_net, args.without + ["ends"])[0]
        rule = move_ends_ordinary if args.ordinary_ends else move_ends
        for (which, was, now), n in sorted(rule(plain)[1].items()):
            print("trip %s moved from %s to %s: %d cars" % (which, was, now, n))
    taken = sum(t for t, _ in found.values())
    print("repairs switched off: %s" % (args.without or "none"))
    if found:
        print(loops_text(road_net, found))
    counts = demand.window_counts(cars, start, C.DEMAND_END, args.end)
    rows = results.capacity(net, cars, args.cycle, plan)
    print("measured window: second %d to %d (warm-up rule)" % (start, C.DEMAND_END))
    print("corridor cars, %s travel times: %s" % (args.times, counts))
    print(results.capacity_text(rows))
    print(results.roundabout_text(results.roundabout(net, cars)))
    if args.table_only:
        return

    routes = os.path.join(args.out, "trips.rou.xml")
    write_routes(cars, routes, args.end)
    out = dict(share=args.share, light_plan="L2" if args.l2 else "base rule", cycle=args.cycle, times=args.times, without=args.without, two_left_lanes=args.two_left_lanes,
               merge=args.merge, ordinary_ends=args.ordinary_ends,
               all_red=C.ALL_RED, loops_taken_out=taken, demand=counts, capacity=rows, seeds={})
    runs = []
    for seed in args.seeds:
        folder = os.path.join(args.out, "seed%s" % seed)
        os.makedirs(folder, exist_ok=True)
        paths = simulate(net, lights[lights_name], routes, folder, seed, start, args.end)
        res = results.analyse(net, cars, paths, start, C.DEMAND_END, args.end)
        res["overlaps"] = overlaps.check_overlaps(folder)["data"].get("overlaps")
        stuck = pilot_run.run_checks.check_stuck(folder, net, [routes])      # the lock rule (see README)
        res["stuck_status"], res["stuck_report"] = stuck["status"], stuck["lines"]
        res["stuck_places"] = len(stuck["data"].get("groups", []))
        out["seeds"][seed] = res
        runs.append((folder, routes))
        with open(os.path.join(args.out, "results.json"), "w") as f:
            json.dump(out, f, indent=1)
        print(seed, json.dumps({k: v for k, v in res.items()
                                if k not in ("served", "entry_roads", "standing_each_minute", "stuck_report")}))
        print("\n".join(["stuck cars: %s" % res["stuck_status"]] + res["stuck_report"]))
        if args.ubtrace and seed == args.seeds[0]:
            import export
            export.export(net, routes, paths, cars, res, seed, args.times, args.cycle,
                          start if args.ubtrace_from is None else args.ubtrace_from, args.ubtrace,
                          repair_facts(args.without, args.two_left_lanes, args.merge, args.ordinary_ends)
                          + warnings(res), args.share, args.l2, args.ubtrace_seconds)
    if args.checks:
        report = pilot_run.checks_report(net, runs)
        with open(os.path.join(args.out, "checks.txt"), "w") as f:
            f.write(report)
        print(report)


if __name__ == "__main__":
    main()
