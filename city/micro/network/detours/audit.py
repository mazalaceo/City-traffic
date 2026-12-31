"""Reconcile the CSVs with the routes and replay every credited connection."""
from collections import Counter, defaultdict
import csv
import math
from pathlib import Path
import pickle
import resource
import sys

from scipy.sparse.csgraph import dijkstra

from check import read_paths
from evidence import Evidence
from moves import Move, Candidates, observed, reroute, CROSS_SPEED
from network import Router
from split import PARTS
from study import CAUSES, site


def require(ok, message="ledger mismatch"):
    if not ok:
        raise ValueError(message)


def connection(row, incoming, outgoing):
    return (row[incoming], row[outgoing], float(row["unused_tail_m"]), float(row["unused_head_m"]))


def check_causes(values, cause, placed, extra):
    for label in CAUSES:
        expected = placed if label == cause else 0
        if label == "UNKNOWN":
            expected += extra - placed
        require(abs(values[label] - expected) < 1e-5, "wrong evidence credit")


def check_time(router, fast, m, seconds):
    """Check top examples using full distances from both ends, without shortcuts."""
    start, end = fast[0][0], fast[0][-1]
    forward = dijkstra(router.graph, indices=start)
    backward = dijkstra(router.graph.T, indices=end)
    a, b = router.net.edges[m.a], router.net.edges[m.b]
    x = a.length - m.skip_a
    span = math.dist(a.point(x), b.point(m.skip_b))
    new_turn = round(1e6*(x/a.speed + span/CROSS_SPEED - m.skip_b/b.speed))
    cost = forward[m.a] + new_turn + backward[m.b]
    require(forward[end] - cost == round(1e6*seconds), "independent time check failed")


def replay(router, candidates, evidence, row, route, fast, extra, info):
    net = router.net
    src, dst, tail, head = connection(row, "from", "to")
    m = Move(net.index[src], net.index[dst], row["kind"],
             net.index[row["near"]] if row["near"] else -1, tail, head)
    require(m in candidates.find(fast[0]) and observed(net, route[0], m), "unseen movement")
    result = reroute(router, fast, m)
    require(result is not None, "no time and distance saving")
    saving, seconds, path, jump, gap = result
    # Sum the two remaining paths independently of the reported saving.
    alternative = net.length(path[:jump+1]) + gap + net.length(path[jump+1:]) - tail - head
    require(abs(saving - (net.length(fast[0])-alternative)) < 1e-5)
    credit = min(extra, saving, net.length(route[0])-alternative)
    require(abs(credit-float(row["placed_m"])) < 1e-5 and seconds == float(row["seconds_saved"]))
    if m not in info:
        info[m] = site(net, evidence, m)
    return m, info[m]["cause"], seconds


def check_site(row, movements, amounts, total, n, seconds):
    require(n == int(row["trips"]) and abs(seconds-float(row["seconds_saved"])) <= 0.00051)
    require(abs(total/1000-float(row["extra_car_km"])) <= 0.00000051)
    for c in CAUSES:
        require(abs(amounts[c]/1000-float(row[c+"_km"])) <= 0.00000051)
    # Includes tags, node and way numbers, rule IDs and the stated reasons.
    for field in movements[0]:
        if field in ("kind", "cause", "reason", "near", "way_near", "tags_near"):
            value = " | ".join(sorted({t[field] for t in movements if t[field]}))
        else:
            value = str(movements[0][field])
        require(row[field] == value, "wrong place field " + field)


def audit(data, out):
    net, location = pickle.loads((out / "map.pkl").read_bytes())
    router = Router(net, Path("scratch/paths.so"))
    evidence, candidates = Evidence.read(data, location), Candidates(net)
    totals, exposure, by_kind = Counter(), Counter(), Counter()
    counts, seconds, sites = Counter(), Counter(), Counter()
    amounts, used = defaultdict(Counter), defaultdict(set)
    info, places, examples, seen = {}, {}, set(), set()
    with (out / "places.csv").open() as file:
        previous = math.inf
        for i, row in enumerate(csv.DictReader(file), 1):
            km = float(row["extra_car_km"])
            require(previous >= km > 0 and i == int(row["rank"]))
            previous = km
            key = connection(row, "incoming", "outgoing")
            require(key not in places and set(row["cause"].split(" | ")) <= set(CAUSES))
            places[key] = row
            examples.add((key, row["example"]))
    require(len(places) >= 40)

    with (out / "trips.csv").open() as f, (out / "pairs.csv").open("w", newline="") as file:
        trips = csv.DictReader(f)
        w = csv.writer(file, lineterminator="\n")
        fields = ["street", "junction", "driven_m", "chord_m", *PARTS, *CAUSES]
        w.writerow(["id", *fields])
        for car, main, supplied, fastest in read_paths(out):
            require(car not in seen)
            seen.add(car)
            pair = []
            for side, route, fast in (("main", main, main), ("building", supplied, fastest)):
                path, x, y = route
                row = next(trips)
                require((row["id"],row["ends"]) == (car,side))
                street = math.fsum(net.edges[a].length for a in path)-x-net.edges[path[-1]].length+y
                junction = math.fsum(net.turns[t][1] for t in zip(path,path[1:]))
                chord = math.dist(net.edges[path[0]].point(x), net.edges[path[-1]].point(y))
                v = {k:float(row[k]) for k in fields[2:]}
                v.update(street=street,junction=junction)
                require(abs(street+junction-v["driven_m"]) < 1e-5)
                require(abs(chord-v["chord_m"]) < 1e-5)
                extra = v["driven_m"]-v["chord_m"]
                for keys in (CAUSES, PARTS):
                    require(abs(extra-sum(v[k] for k in keys)) < 1e-5)
                placed = float(row["placed_m"])
                require(0 <= placed <= max(0,extra)+1e-5)
                cause = "UNKNOWN"
                if placed:
                    m, cause, dt = replay(router, candidates, evidence, row, route, fast, extra, info)
                    exposure[side+" replays"] += 1
                    if side == "building":
                        key = connection(row, "from", "to")
                        sites[key] += placed
                        counts[key] += 1
                        seconds[key] += dt
                        amounts[key][cause] += placed
                        used[key].add(m)
                        by_kind[m.kind,cause] += placed
                        if (key,car) in examples:
                            examples.remove((key,car))
                            if int(places[key]["rank"]) <= 40:
                                check_time(router, fast, m, dt)
                                exposure["independent examples"] += 1
                else:
                    require(not any(row[k] for k in ("from","to","near","kind","seconds_saved",
                                                      "unused_head_m","unused_tail_m")))
                check_causes(v, cause, placed, extra)
                if extra < 0:
                    totals[side,"negative"] += extra
                    exposure[side,"negative"] += 1
                pair.append(v)
            d = {k:pair[1][k]-pair[0][k] for k in fields}
            require(abs(d["street"]+d["junction"]-d["chord_m"]-sum(d[k] for k in PARTS)) < 1e-5)
            totals.update(d)
            w.writerow([car, *(d[k] for k in fields)])
        require(next(trips,None) is None and len(seen)==87841)
    require(not examples and set(sites)==set(places) and exposure["independent examples"] == 40)
    for k, row in places.items():
        check_site(row, [info[m] for m in used[k]], amounts[k], sites[k], counts[k], seconds[k])
        if int(row["rank"]) <= 40:
            exposure[row["cause"]] += 1
            for c in CAUSES:
                totals["top40",c] += amounts[k][c]
    router.close()
    print("PASS pairs", len(seen), "sites", len(sites))
    print("counts", dict(exposure))
    print("placed km", {k:round(v/1000,3) for k,v in by_kind.items()})
    print("km", {k:round(v/1000,3) for k,v in totals.items()})
    print("peak KiB", resource.getrusage(0).ru_maxrss)


if __name__ == "__main__":
    audit(*map(Path, sys.argv[1:]))
