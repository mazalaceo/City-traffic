"""Shared by every pilot junction: 07:45 warm-up, measure 08:00-09:00, record, check."""
import argparse
import json
import os

import pilot_build
import pilot_export
import pilot_results
import pilot_sim
import run_checks                     # shared checks in ../checks

CLOCK_START = "07:45"       # simulation second 0
T_FROM, T_TO = 900, 4500    # 08:00 to 09:00
PLAN = "06-10"              # the day plan in force in that window
TRACE_SECONDS = 900         # the recording covers 08:00-08:15


def run_seed(J, seed, out, net, light, flows, bus_share=0.0, end=T_TO, t_from=T_FROM, lane_change=None,
             driver=None):
    """One simulation. Returns (cars, output paths, signal links, results)."""
    folder = os.path.join(out, "seed%s" % seed)
    os.makedirs(folder, exist_ok=True)
    routes = os.path.join(folder, "trips.rou.xml")
    cars = pilot_sim.write_routes(J, routes, flows, seed, end, bus_share, driver)
    paths = pilot_sim.run(J, net, light, routes, folder, seed, t_from, end, lane_change)
    paths["routes"] = routes
    node, links = pilot_build.signal_links(J, net)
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


def set_all_red(J, seconds):
    """Variant switch: another all red for this junction, and the fact list says so."""
    J.ALL_RED = seconds
    fact = ("All red between phases: %d s (variant of this run)" % seconds, "ASSUMED", "our choice")
    J.FACTS = [fact if f[0].startswith("All red") else f for f in J.FACTS]


def checks_report(net, runs):
    """The shared automatic checks. runs = [(run folder, route file), ...]. Returns plain text."""
    results = [run_checks.check_signals(run_checks.Net(net))]
    checked_net = run_checks.Net(net)
    for folder, routes in runs:
        for r in (run_checks.check_accounting(folder, [routes]), run_checks.check_overlaps(folder),
                  run_checks.check_gridlock(folder, checked_net, [routes]),
                  run_checks.check_stuck(folder, checked_net, [routes])):
            r["check"] += " [%s]" % os.path.basename(folder)
            results.append(r)
    # blocked turns needs all seeds together; each seed has its own arrivals
    results.append(run_checks.check_service(checked_net, [f for f, _ in runs], [[r] for _, r in runs]))
    lines = []
    for r in results:
        lines.append("%-12s %s" % (r["status"], r["check"]))
        lines += ["    " + x for x in r["lines"]]
    lines.append("OVERALL: " + run_checks.overall(results))
    return "\n".join(lines) + "\n"


def main(J, folder, title, scenario, description=None):
    ap = argparse.ArgumentParser(description=description, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", help="results folder (default build/, or build/<driver set>)")
    ap.add_argument("--seeds", type=int, nargs="+", default=[42, 43, 44])
    ap.add_argument("--bus-share", type=float, default=0.0)
    ap.add_argument("--ubtrace", help="write the viewer file for the first seed (from 08:00)")
    ap.add_argument("--trace-minutes", type=float, default=TRACE_SECONDS / 60)
    ap.add_argument("--smooth-lane-changes", action="store_true")
    ap.add_argument("--all-red", type=int, help="variant: seconds of all red inside each phase (base: 0)")
    ap.add_argument("--driver-set", choices=sorted(pilot_sim.DRIVER_SETS), default="default",
                    help="textbook = ASSUMED sensitivity case, off by default")
    args = ap.parse_args()
    driver = pilot_sim.DRIVER_SETS[args.driver_set]
    if not args.out:        # keep the sensitivity results apart from the main ones
        args.out = os.path.join(folder, "build")
        if driver:
            args.out = os.path.join(args.out, args.driver_set)
        if args.all_red is not None:
            args.out = os.path.join(args.out, "allred%d" % args.all_red)
    if args.all_red is not None:
        set_all_red(J, args.all_red)
        scenario += ", variant with %d s all red" % args.all_red
    if driver:
        print("SENSITIVITY CASE (ASSUMED): driver set %s %s" % (args.driver_set, driver))

    net, _ = pilot_build.build(J, folder, args.out, PLAN)   # the net holds the light program that runs
    flows = pilot_sim.load_flows(folder)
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
        cars, paths, links, res = run_seed(J, seed, args.out, net, None, flows, args.bus_share,
                                           lane_change=lane_change, driver=driver)
        all_results[seed] = res
        runs.append((os.path.dirname(paths["routes"]), paths["routes"]))
        print("seed", seed, json.dumps(res["totals"]))
        if args.ubtrace and k == 0:
            meta = dict(title=title, place=J.NAME, lat=J.LAT, lon=J.LON, seed=seed, clock_start="08:00",
                        scenario=scenario + (", ASSUMED %s drivers" % args.driver_set if driver else ""))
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
