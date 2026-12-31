"""Run the corridor. FIRST VERSION, NOT VERIFIED.

    python3 run.py --bench DIR --out DIR [--seeds 42 43 44] [--cycle base|short|long]
                   [--times loaded|empty] [--checks] [--table-only] [--ubtrace FILE]

DIR for --bench holds the frozen city files (trips_100.rou.xml, static.pkl). Teleport is off.
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import pilot_sim          # noqa: E402
import pilot_run          # noqa: E402  (shared report of the automatic checks)
import build              # noqa: E402
import corridor as C      # noqa: E402
import demand             # noqa: E402
import results            # noqa: E402
import overlaps           # noqa: E402  (shared checks)

sumolib = pilot_sim.sumolib


def corridor_demand(net_path, bench, times):
    """The frozen scenario's trips, cut to this corridor."""
    net = sumolib.net.readNet(net_path)
    linked = {(a.getID(), b.getID()) for a in net.getEdges() for b in a.getOutgoing()}
    trips = demand.read_trips(os.path.join(bench, "trips_100.rou.xml"))
    return demand.cut(trips, demand.road_times(os.path.join(bench, "static.pkl"), times),
                      {e.getID() for e in net.getEdges()}, lambda a, b: (a, b) in linked)


def window_start(net_path, bench):
    """The warm-up rule (always worked out from the LOADED times, so every variant measures the
    same window)."""
    seconds = demand.road_times(os.path.join(bench, "static.pkl"), "loaded")
    cars = corridor_demand(net_path, bench, "loaded")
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


def warnings(res):
    """Sentences the viewer must show when the run cannot be trusted."""
    out = []
    if res["window_entered"] < 0.9 * res["window_cars"]:
        out.append(("THIS RUN LOCKS UP: only %d of the %d cars due in this window could even get in. "
                    "Do not read its queues or times as traffic." % (res["window_entered"], res["window_cars"]),
                    "ASSUMED", "a fault of the map and routes under study, see README"))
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
    args = ap.parse_args(argv)

    net, lights = build.build(args.out)
    start = window_start(net, args.bench)
    cars = corridor_demand(net, args.bench, args.times)
    counts = demand.window_counts(cars, start, C.DEMAND_END, args.end)
    rows = results.capacity(net, cars, args.cycle)
    print("measured window: second %d to %d (warm-up rule)" % (start, C.DEMAND_END))
    print("corridor cars, %s travel times: %s" % (args.times, counts))
    print(results.capacity_text(rows))
    if args.table_only:
        return

    routes = os.path.join(args.out, "trips.rou.xml")
    write_routes(cars, routes, args.end)
    out = dict(cycle=args.cycle, times=args.times, demand=counts, capacity=rows, seeds={})
    runs = []
    for seed in args.seeds:
        folder = os.path.join(args.out, "seed%s" % seed)
        os.makedirs(folder, exist_ok=True)
        paths = simulate(net, lights[args.cycle], routes, folder, seed, start, args.end)
        res = results.analyse(net, cars, paths, start, C.DEMAND_END, args.end)
        res["overlaps"] = overlaps.check_overlaps(folder)["data"].get("overlaps")
        out["seeds"][seed] = res
        runs.append((folder, routes))
        with open(os.path.join(args.out, "results.json"), "w") as f:
            json.dump(out, f, indent=1)
        print(seed, json.dumps({k: v for k, v in res.items()
                                if k not in ("served", "entry_roads", "standing_each_minute")}))
        if args.ubtrace and seed == args.seeds[0]:
            import export
            export.export(net, routes, paths, cars, res, seed, args.times, args.cycle, start, args.ubtrace,
                          warnings(res))
    if args.checks:
        report = pilot_run.checks_report(net, runs)
        with open(os.path.join(args.out, "checks.txt"), "w") as f:
            f.write(report)
        print(report)


if __name__ == "__main__":
    main()
