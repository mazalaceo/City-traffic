"""Run the Central Post junction: 07:45 warm-up, then measure 08:00-09:00.

    python3 run.py                       # seeds 42 43 44, results in build/
    python3 run.py --out DIR --ubtrace FILE      # also write the viewer recording (first seed)
    python3 run.py --smooth-lane-changes         # lane changes slide over 3 s (cars then overlap)
    python3 run.py --bus-share 0.05      # ASSUMED: 5% of Peace Avenue through cars are buses
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import build                              # noqa: E402
import junction as J                      # noqa: E402
import pilot_export                       # noqa: E402
import pilot_results                      # noqa: E402
import pilot_sim                          # noqa: E402
import run_checks                         # noqa: E402  (shared checks in ../../checks)

CLOCK_START = "07:45"       # simulation second 0
T_FROM, T_TO = 900, 4500    # 08:00 to 09:00
PLAN = "06-10"              # the day plan in force in that window
TRACE_SECONDS = 900         # the recording covers 08:00-08:15


def run_seed(seed, out, net, light, flows, bus_share=0.0, end=T_TO, t_from=T_FROM, lane_change=None):
    """One simulation. Returns (cars, output paths, signal links, results)."""
    folder = os.path.join(out, "seed%s" % seed)
    os.makedirs(folder, exist_ok=True)
    routes = os.path.join(folder, "trips.rou.xml")
    cars = pilot_sim.write_routes(J, routes, flows, seed, end, bus_share)
    paths = pilot_sim.run(J, net, light, routes, folder, seed, t_from, end, lane_change)
    paths["routes"] = routes
    node, links = build.signal_links(net)
    n = pilot_sim.sumolib.net.readNet(net)
    stop_xy = {}
    for arm, edge in J.STOP_EDGE.items():
        ends = [l.getShape()[-1] for l in n.getEdge(edge).getLanes()]
        stop_xy[arm] = (sum(p[0] for p in ends) / len(ends), sum(p[1] for p in ends) / len(ends))
    sizes = {v["id"]: (float(v["length"]), float(v["width"])) for v in (J.CAR, J.BUS)}
    kind = {c[0]: c[3] for c in cars}
    shapes = {l.getID(): [p[:2] for p in l.getShape()] for e in n.getEdges() for l in e.getLanes()}
    res = pilot_results.analyse(J, cars, paths, links, lambda vid: sizes[kind[vid]], stop_xy,
                                shapes, t_from, end)
    return cars, paths, links, res


def checks_report(net, runs):
    """The shared automatic checks. runs = [(run folder, route file), ...]. Returns plain text."""
    results = [run_checks.check_signals(run_checks.Net(net))]
    checked_net = run_checks.Net(net)
    for folder, routes in runs:
        for r in (run_checks.check_accounting(folder, [routes]), run_checks.check_overlaps(folder),
                  run_checks.check_gridlock(folder, checked_net, [routes])):
            r["check"] += " [%s]" % os.path.basename(folder)
            results.append(r)
    # blocked turns needs all seeds together; the route file only tells it which turns are wanted
    results.append(run_checks.check_service(checked_net, [f for f, _ in runs], [runs[0][1]]))
    lines = []
    for r in results:
        lines.append("%-12s %s" % (r["status"], r["check"]))
        lines += ["    " + x for x in r["lines"]]
    lines.append("OVERALL: " + run_checks.overall(results))
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(HERE, "build"))
    ap.add_argument("--seeds", type=int, nargs="+", default=[42, 43, 44])
    ap.add_argument("--bus-share", type=float, default=0.0)
    ap.add_argument("--ubtrace", help="write the viewer file for the first seed (from 08:00)")
    ap.add_argument("--trace-minutes", type=float, default=TRACE_SECONDS / 60)
    ap.add_argument("--smooth-lane-changes", action="store_true")
    args = ap.parse_args()

    net, _ = build.build(args.out, PLAN)        # the net holds the light program that runs
    flows = pilot_sim.load_flows(HERE)
    print("cars per hour (MODEL ESTIMATE):", sum(flows.values()), flows)
    lane_change = J.SMOOTH_SECONDS if args.smooth_lane_changes else J.LANE_CHANGE_SECONDS
    print("\nwanted against what the light plan can pass (08:00-09:00, hand method):")
    for c in pilot_results.capacity(J, flows, PLAN):
        print("  %-4s lanes %d  green %3d/%d s  wanted %4d/h  capacity %s" % (
            c["move"], c["lanes"], c["green_s"], c["cycle_s"], c["wanted_per_h"],
            " ".join("%s s: %d" % kv for kv in c["capacity_per_h"].items())))
    print()
    all_results, runs = {}, []
    for k, seed in enumerate(args.seeds):
        cars, paths, links, res = run_seed(seed, args.out, net, None, flows, args.bus_share,
                                           lane_change=lane_change)
        all_results[seed] = res
        runs.append((os.path.dirname(paths["routes"]), paths["routes"]))
        print("seed", seed, json.dumps(res["totals"]))
        if args.ubtrace and k == 0:
            meta = dict(title="Төв шуудангийн уулзвар, 08:00-08:15", place=J.NAME, lat=J.LAT,
                        lon=J.LON, seed=seed, clock_start="08:00",
                        scenario="MODEL ESTIMATE flows, 2022 signal plan, not validated")
            pilot_export.export(J, net, paths["routes"], paths, links, cars, res["totals"], meta,
                                args.ubtrace, T_FROM, args.trace_minutes * 60)
            print("wrote", args.ubtrace, round(os.path.getsize(args.ubtrace) / 1e6, 2), "MB")
    with open(os.path.join(args.out, "results.json"), "w") as f:
        json.dump(all_results, f, indent=1)
    print("wrote", os.path.join(args.out, "results.json"))
    report = checks_report(net, runs)
    with open(os.path.join(args.out, "checks_report.txt"), "w", encoding="utf-8") as f:
        f.write(report)
    print(report)


if __name__ == "__main__":
    main()
