"""Run one local seed at a time. Save compact check evidence before freeing the recording."""
import gc
import gzip
import json
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

from cuts import PLACES, require
from shared import checks, runfiles
import engine
import service
import summary
import journeys


def crossings(d, net, nodes, routes, end):
    due = runfiles.routes(routes)
    inside = {v for t, cars in runfiles.positions(d, every=end-1) if t == end-1
              for v, pos in cars.items() if pos[4].startswith(":")}
    moves = Counter()
    total = sum(end-t for t, _ in due.values())
    through = 0
    for car in runfiles.rows(d / "vehroutes.xml", "vehicle"):
        name = car.get("id")
        require(journeys.path(car) == due[name][1], "different route")
        if car.get("arrival"):
            total -= end - float(car.get("arrival"))
        passed = summary.crossings(car, inside)
        moves.update(passed)
        through += any(net.edges[a]["to"] in nodes for a, b in passed)
    return through, {" ".join(k): v for k, v in moves.items()}, total / len(due)


def collisions(d, net):
    lanes = {lane: k["from_lane"] + ">" + k["to_lane"] for k in net.links for lane in k["chain"]}
    # SUMO reports the collider lane. Locate both drivers at the recorded step.
    events = {}
    for el in runfiles.rows(d / "collisions.xml", "collision"):
        events.setdefault(float(el.get("time")), []).append(el.attrib)
    pairs = Counter()
    for t, frame in runfiles.positions(d):
        for event in events.get(t, []):
            a, b = event["collider"], event["victim"]
            first = event["lane"]
            second = frame[b][4] if b in frame else "?"
            pair = sorted(lanes.get(l, l) for l in (first, second))
            pairs[" ".join(pair)] += 1
    require(sum(pairs.values()) == sum(map(len, events.values())), "missing collision frame")
    return pairs


def record(net, nodes, d, routes, seed, end):
    account = checks.check_accounting(d, routes)
    totals = account["data"]
    require(account["status"] == "PASS" and not totals["removed"] and not totals["teleports"], account)
    overlap = checks.check_overlaps(d, routes, net)
    ring = checks.check_gridlock(d, net, routes)
    stuck = checks.check_stuck(d, net, routes)
    choke = checks.check_choke(d, net, routes)
    data = service._one_run(net, d, routes, set(net.junctions))
    require(data["seed"] == seed and data["times"] == (0, 0, end-1, 1), "wrong run")
    turns = {}
    for turn, row in data["seen"].items():
        if data["demand"][turn]:
            node = data["turns"][turn][0]["junction"]
            turns[" ".join(turn)] = dict(node=node, demand=data["demand"][turn],
                                         jam=node in data["jammed"], **row)
    through, passed, mean = crossings(d, net, nodes, routes, end)
    results = [checks.check_signals(net), account, overlap, ring, stuck, choke]
    return dict(seed=seed, checks={r["check"]: r["status"] for r in results},
                lines={r["check"]: r["lines"] for r in results}, counts=totals,
                overlap=overlap["data"], groups=stuck["data"]["groups"], rings=ring["data"]["rings"],
                choke=choke["data"]["places"], turns=turns, through=through,
                passed=passed, mean=mean, pairs=collisions(d, net))


def run(folder, seed, end=3600):
    start = time.monotonic()
    p = int(folder.parent.name)
    nodes = set(PLACES[p])
    path = folder / "net.xml"
    routes = [str(folder / "cars.xml")]
    output = folder / f"{seed}.json.gz"
    if output.exists():
        raise FileExistsError(output)
    net = checks.Net(path)
    if p == 4 and "joined" in net.junctions:
        nodes = {"joined"}
    require(nodes <= net.junctions.keys(), "missing target")
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        d = Path(tmp)
        args = runfiles.sumo_options(tmp, path, routes, seed, end)
        engine.run_sumo(args + ["--vehroute-output.exit-times", "true",
                                 "--vehroute-output.speedfactor", "true"], d / "console.txt")
        print(folder, seed, "SUMO", round(time.monotonic()-start, 1), flush=True)
        gc.disable()
        try:
            row = record(net, nodes, d, routes, seed, end)
        finally:
            runfiles._kept.clear()
            gc.enable()
        with gzip.open(d / "result.gz", "wt") as f:
            json.dump(row, f, default=sorted)
        (d / "result.gz").rename(output)
        print(folder, seed, row["through"], row["checks"], round(time.monotonic()-start, 1), flush=True)


if __name__ == "__main__":
    for folder in sys.argv[2:]:
        for seed in map(int, sys.argv[1].split(",")):
            run(Path(folder), seed)
