"""4.2s SOFTWARE TEST. Use the pilot drawing with the variants checks and measurements."""
import argparse
import csv
import statistics
import json
import sys
from pathlib import Path

import run
import corridor as C

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "variants"))
import engine
import examples
import journeys
import summary
from shared import checks, read, require, runfiles, write

CASES = ("base", "old", "M2", "M3", "red2", "straightFirst", "split2")
# ASSUMED. The light plan of junction 2 is UNKNOWN. Here its side roads get green one after the other.
SPLIT2 = [("avenue", [("j2_east_in", None), ("j2_west_in", None)]),
          ("side road from the north-west", [("j2_north_in", None)]),
          ("side road from the south-east", [("j2_south_in", None)])]
LOADS = (50, 25)


def schedule(bench, out):
    city = bench / "net.xml.gz"
    seconds = {e.get("id"): float(e[0].get("length")) / float(e[0].get("speed"))
               for e in read(city).findall("edge") if e.get("from")}
    roads = {e.get("id") for e in read(HERE / "edges.edg.xml").findall("edge")}
    links = {(c.get("from"), c.get("to")) for c in read(HERE / "connections.con.xml").findall("connection")}
    trips = run.demand.cut(examples.benchmark_trips(bench), seconds, roads, lambda a, b: (a, b) in links)
    cars, _ = run.repair_routes(trips, run.loops.RoadNet(str(city)))
    for pct in LOADS:
        d = out / str(pct)
        d.mkdir(parents=True)
        sample = run.take_share(cars, pct / 100)
        for car in sample:
            car["enter"] = round(car["enter"])
        end = max(C.SIM_END, max(c["enter"] for c in sample) + 1)
        run.write_routes(sample, d / "scheduled.xml", end)
        require(len(read(d / "scheduled.xml").findall("vehicle")) == len(sample), "lost car")
        (d / "end.txt").write_text(str(end))
        (d / "sample.json").write_text(json.dumps(sample))
        print(pct, len(sample), end, flush=True)


def network(d, case):
    """Put only the active program in the net so checks see exactly what runs."""
    old, phases = C.ALL_RED, C.PHASES
    try:
        C.ALL_RED = 2 if case == "red2" else 0
        if case == "split2":
            C.PHASES = dict(phases, J2=SPLIT2)
        net, plans = run.build.build(str(d), ["limits"] if case == "old" else (),
                                     merge=case if case in C.MERGES else "M1")
    finally:
        C.ALL_RED, C.PHASES = old, phases
    root = read(net)
    for program in read(plans["base"]):
        light = program.get("id")
        if case == "straightFirst" and light == "J1":
            program[:4] = program[2:4] + program[:2]
        before = root.find(f"tlLogic[@id='{light}']")
        root[list(root).index(before)] = program
    write(root, d / "net.xml")
    require(checks.check_signals(checks.Net(str(d / "net.xml")))["status"] == "PASS", "unsafe plan")


def files(d):
    return str(d / "net.xml"), [str(d / "cars.xml")], [str(d / str(s)) for s in checks.SEEDS]


def simulate(d, end):
    net, routes, dirs = files(d)
    for seed, folder in zip(checks.SEEDS, dirs):
        Path(folder).mkdir()
        args = runfiles.sumo_options(folder, net, routes, seed, end, teleport=-1)
        args[args.index("--fcd-output.attributes") + 1] += ",signals"
        engine.run_sumo(args + ["--step-length", str(C.STEP), "--lanechange.duration", str(C.LANE_CHANGE_SECONDS),
                                "--vehroute-output.exit-times", "true", "--vehroute-output.speedfactor", "true"],
                        Path(folder) / "console.txt")
        print(d, seed, "SUMO complete", flush=True)


def experiment(out, cases):
    for pct in LOADS:
        base = out / str(pct)
        end = int((base / "end.txt").read_text())
        for case in cases:
            d = base / case
            d.mkdir()
            network(d, case)
            source = journeys.prepare(base / "scheduled.xml", d / "net.xml", end)
            journeys.assign(source, d, {"kind": "base"}, None)
            journeys.verify(base / "scheduled.xml", d, {"kind": "base"})
            simulate(d, end)


def check(out, cases):
    for pct in LOADS:
        for case in cases:
            d = out / str(pct) / case
            control = None if case == "old" else files(d.parent / ("old" if case == "base" else "base"))
            print("Checking", d, flush=True)
            engine.check_runs(d, files(d), control)


def measure(base, cases):
    """Use the same driver book across all cases of a load."""
    end = int((base / "end.txt").read_text())
    arms = sorted(e.get("id") for e in read(base / "base/net.xml").findall("edge")
                  if e.get("to") == C.MERGE_NODE)
    turns = [(C.ROAD["j1_west_in"], C.ROAD["j1_south_out"]),
             (C.ROAD["j2_south_in"], "386643952#0")]
    drivers = {}
    for case in cases:
        d = base / case
        journeys.verify(base / "scheduled.xml", d, {"kind": "base"})
        saved = summary.load(d / "checks.json")
        for seed in checks.SEEDS:
            folder = d / str(seed)
            used = runfiles.options_used(folder / "summary.xml")
            require(float(used["step-length"]) == C.STEP, "wrong step")
            row, valid = summary.measure(d, seed, end, arms, turns, drivers)
            status = saved[str(seed)]
            counts = status["counts"]
            yield dict(load=int(base.name), case=case, scheduled=counts["scheduled"], **row,
                       teleports=counts["teleports"], removed=counts["removed"],
                       collisions=len(read(folder / "collisions.xml").findall("collision")),
                       places=len(status["fronts"]), overall=saved["overall"], valid=valid)


def comparisons(rows, cases):
    metrics = [key for key in rows[0] if key.startswith(("through ", "turn "))]
    metrics += ["entered", "finished", "outside", "wait_s", "mean_s", "locked", "pairs"]
    for pct in LOADS:
        for case in cases:
            if case == "base":
                continue
            pair = [[r for r in rows if r["load"] == pct and r["case"] == name]
                    for name in ("base", case)]
            valid = all(r["valid"] for group in pair for r in group)
            for key in metrics:
                groups = [[r[key] for r in group] for group in pair]
                means = [statistics.mean(g) if g and None not in g else None for g in groups]
                yield dict(load=pct, case=case, metric=key, base=summary.span(groups[0]),
                           alternative=summary.span(groups[1]), means=summary.span(means),
                           combined=summary.span(groups[0] + groups[1]),
                           verdict=summary.verdict(groups, valid))


def table(path, rows):
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(path, len(rows), "rows", flush=True)


def report(out, cases):
    rows = [r for pct in LOADS for r in measure(out / str(pct), cases)]
    table(out / "software-tests.csv", rows)
    table(out / "comparisons.csv", list(comparisons(rows, cases)))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--prepare", type=Path)
    p.add_argument("--simulate", nargs="+", choices=CASES)
    p.add_argument("--check", nargs="+", choices=CASES)
    p.add_argument("--report", action="store_true")
    a = p.parse_args()
    if a.prepare:
        schedule(a.prepare, a.out)
    if a.simulate:
        experiment(a.out, a.simulate)
    if a.check:
        check(a.out, a.check)
    if a.report:
        report(a.out, CASES)
