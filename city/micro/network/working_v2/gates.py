"""Quality gates for a working map.  Each gate is one small function with PASS, FAIL or INFO.

    python3 gates.py --net working.net.xml.gz --bench net.xml.gz --report report.json \\
        --osm roads.json relations.json --out DIR

PASS/FAIL limits are PROVISIONAL (ASSUMED) until reviewed.  INFO means: a number to watch, no limit yet.
Exit code 1 if any gate fails.
"""
import argparse
import collections
import json
import math
import os
import re
import sys

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components

from common import KX, KY, BOX
import netfile
import shortlanes
import signals
import stable_ids
import sumolib
from roadnet import Restrictions

CONNECTED_SHARE = 0.98       # share of street length from which you can reach all the rest (ASSUMED limit)
SHORT = 15.0                 # metres: a road piece shorter than this is counted as short (ASSUMED)
SCRAP = 5.0                  # metres: a new main-road piece shorter than this is not allowed (ASSUMED)
SAME_SPOT = 15.0             # metres: junctions this close in the two maps are the same place (ASSUMED)
BRIDGE = 60.0                # metres: a turn may pass over this much new road inside a junction (ASSUMED)
# turns of the benchmark that are meant to be gone, with the reason
ACCEPTED = {("356036679#1", "248862098#0"): "turn-back the U-turn study judged not real (47.85685, 106.78336)"}
# new main-road pieces under 5 m that are accepted, each by its place (lat, lon) with the reason
NAMED_SCRAPS = [
    (47.90328, 106.89336, "joining the two ends would make one junction 51 m wide (the limit is 40 m)"),
    (47.91363, 106.70716, "both ends are junctions of the frozen map (and joined they would be 62 m wide)"),
    (47.89755, 106.92705, "one end is the converter's own ramp-lane point, which a join cannot name"),
    (47.92976, 106.92523, "one end is the converter's own ramp-lane point, which a join cannot name"),
    (47.90606, 106.78578, "one end is the converter's own ramp-lane point, which a join cannot name"),
]
EDGE_OF_MAP = 300.0          # metres: a road may simply end this close to the box border (ASSUMED)
MAIN = ("motorway", "trunk", "primary", "secondary", "tertiary")
SMALL = ("residential", "living_street", "unclassified", "service", "road")


def kind(edge):
    return edge.getType().split(".")[-1]


def is_main(edge):
    return kind(edge).split("_link")[0] in MAIN


def car_edges(net):
    return stable_ids.car_edges(net)


def car_next(edge):
    """Road pieces a car may continue to."""
    return [o for o, links in edge.getOutgoing().items()
            if o.allows("passenger") and any(c.allows("passenger") for c in links)]


def parts(net):
    """(edges, strongly-connected label of each, weakly-connected label of each, label of the main part)."""
    edges = car_edges(net)
    index = {e.getID(): i for i, e in enumerate(edges)}
    a, b = [], []
    for e in edges:
        for o in car_next(e):
            if o.getID() in index:
                a.append(index[e.getID()])
                b.append(index[o.getID()])
    graph = csr_matrix((np.ones(len(a)), (a, b)), shape=(len(edges), len(edges)))
    strong = connected_components(graph, connection="strong")[1]
    weak = connected_components(graph, connection="weak")[1]
    return edges, strong, weak, int(np.bincount(strong).argmax())


def connected(net):
    edges, strong, _, core = parts(net)
    total = sum(e.getLength() for e in edges)
    inside = sum(e.getLength() for e, s in zip(edges, strong) if s == core)
    return {"km": round(inside / 1000), "of km": round(total / 1000), "share": round(inside / total, 4)}


def traps(net):
    """Pieces joined to the main part on paper but, because of one-way rules, not both reachable and leavable."""
    edges, strong, weak, core = parts(net)
    core_weak = weak[int(np.argmax(strong == core))]
    stuck = [e for e, s, w in zip(edges, strong, weak) if s != core and w == core_weak]
    return {"pieces": len(stuck), "km": round(sum(e.getLength() for e in stuck) / 1000, 1),
            "main road pieces": sorted(e.getID() for e in stuck if is_main(e))}


def near_border(net, node):
    if not net.hasGeoProj():
        return False
    lon, lat = net.convertXY2LonLat(*node.getCoord()[:2])
    return min((lon - BOX[0]) * KX, (BOX[2] - lon) * KX, (lat - BOX[1]) * KY, (BOX[3] - lat) * KY) < EDGE_OF_MAP


def dead_ends(net):
    """Main-road pieces after which a car can only turn back (not counting the border of the map)."""
    out = []
    for e in car_edges(net):
        if not is_main(e) or near_border(net, e.getToNode()):
            continue
        onward = [o for o in car_next(e) if o.getToNode() != e.getFromNode()]
        if not onward:
            out.append(e.getID())
    return sorted(out)


def heading(edge, at_end):
    shape = edge.getShape()
    (x1, y1), (x2, y2) = (shape[-2], shape[-1]) if at_end else (shape[0], shape[1])
    n = math.hypot(x2 - x1, y2 - y1) or 1.0
    return (x2 - x1) / n, (y2 - y1) / n


def missing_turns(net, rules):
    """Junctions where the drawn roads meet but a turn (not a U-turn, not banned by the map) is not there."""
    out = {}
    for node in net.getNodes():
        arriving = [e for e in node.getIncoming() if e.getFunction() in ("", None) and e.allows("passenger")]
        leaving = [e for e in node.getOutgoing() if e.getFunction() in ("", None) and e.allows("passenger")]
        for a in arriving:
            have = {o.getID() for o in car_next(a)}
            for b in leaving:
                (x1, y1), (x2, y2) = heading(a, True), heading(b, False)
                if x1 * x2 + y1 * y2 < -0.8 or b.getToNode() == a.getFromNode() or b.getID() in have:
                    continue
                if rules.banned(a.getID(), b.getID(), node.getID()):
                    continue
                out.setdefault(node.getID(), []).append((a.getID(), b.getID()))
    return out


def reachable(net, start, goal, others, reach=BRIDGE):
    """Can a car get from road piece `start` to one of the pieces in `goal`, directly or over at most `reach` metres of pieces
    that are not another old road?  (A junction may now be drawn with an extra piece in the middle.)"""
    todo, seen = [(start, 0.0)], {start}
    while todo:
        piece, far = todo.pop()
        for o in car_next(net.getEdge(piece)):
            name = o.getID()
            if name in goal:
                return True
            length = far + o.getLength()
            if name not in seen and name not in others and length <= reach:
                seen.add(name)
                todo.append((name, length))
    return False


def lost_turns(bench, net, found):
    """Turns the benchmark has that the new map no longer allows (old road names).
    Returns [(from road, to road, direction)]."""
    lost = []
    others = {e.getID() for e in bench.getEdges() if net.hasEdge(e.getID())}
    for e in car_edges(bench):
        a = e.getID()
        if not found.get(a):
            continue
        start = stable_ids.expand([a], found)[-1]
        for o, links in e.getOutgoing().items():
            b = o.getID()
            if not (o.allows("passenger") and any(c.allows("passenger") for c in links)):
                continue
            if not found.get(b) or not net.hasEdge(start) or not net.hasEdge(b):
                continue
            goal = {b}
            if links[0].getDirection() != "t":             # any piece of road b will do
                goal = set(stable_ids.expand([b], found))
            direct = bool(goal & {x.getID() for x in car_next(net.getEdge(start))})
            if not direct and not (links[0].getDirection() != "t" and reachable(net, start, goal, others - {a, b})):
                lost.append((a, b, links[0].getDirection()))
    return sorted(lost)


def base(name):
    """'12#1~3' is a piece of the old road '12#1'."""
    return name.split("~")[0]


def point(net, node):
    """(x, y) in metres of a junction, on the same scale for any map."""
    x, y = node.getCoord()[:2]
    if not net.hasGeoProj():
        return x, y
    lon, lat = net.convertXY2LonLat(x, y)
    return lon * KX, lat * KY


def ends(net, name):
    """Where a road piece starts and ends, and which way it points."""
    e = net.getEdge(name)
    a, b = point(net, e.getFromNode()), point(net, e.getToNode())
    length = math.dist(a, b) or 1.0
    return a, b, ((b[0] - a[0]) / length, (b[1] - a[1]) / length)


def same_ends(one, two):
    """Do two road pieces (from two maps) run from the same place to the same place?"""
    return math.dist(one[0], two[0]) <= SAME_SPOT and math.dist(one[1], two[1]) <= SAME_SPOT


def along(one, two):
    return one[2][0] * two[2][0] + one[2][1] * two[2][1] > 0.5


def short_in_benchmark(bench, limit):
    """Where the benchmark's main-road pieces under `limit` metres are."""
    return [ends(bench, e.getID()) for e in car_edges(bench) if is_main(e) and e.getLength() < limit]


def as_short_before(net, short, edge):
    """Has the benchmark a short piece between the same two places?  (Names are not used: a piece may be
    called differently in the two maps.)"""
    here = ends(net, edge.getID())
    return any(same_ends(here, there) for there in short)


def short_by_cause(net, bench):
    """Main-road pieces under 15 m, sorted by where they come from."""
    old_points = {n.getID() for n in bench.getNodes()}
    short = short_in_benchmark(bench, SHORT)
    out = collections.Counter()
    for e in car_edges(net):
        if not is_main(e) or e.getLength() >= SHORT:
            continue
        old_ends = sum(n.getID() in old_points for n in (e.getFromNode(), e.getToNode()))
        if as_short_before(net, short, e):
            out["short in the benchmark too"] += 1
        elif old_ends == 2:
            out["between two benchmark junctions, now shorter"] += 1
        elif old_ends == 1:
            out["between a benchmark junction and a new one"] += 1
        else:
            out["between two new junctions"] += 1
    return dict(out)


def new_scraps_than(net, short):
    """Main-road pieces under 5 m that are not at one of the benchmark's short places."""
    return sorted(e.getID() for e in car_edges(net)
                  if is_main(e) and e.getLength() < SCRAP and not as_short_before(net, short, e))


def new_scraps(net, bench):
    return new_scraps_than(net, short_in_benchmark(bench, SCRAP))


def middle(net, name):
    """(latitude, longitude) of a road piece."""
    shape = net.getEdge(name).getShape()
    x, y = ((shape[0][k] + shape[-1][k]) / 2 for k in (0, 1))
    lon, lat = net.convertXY2LonLat(x, y) if net.hasGeoProj() else (x / KX, y / KY)
    return round(lat, 5), round(lon, 5)


def split_named(net, scraps, named):
    """New scraps as (accepted by name, not accepted).  A named place covers every piece within 15 m of it."""
    accepted, left = [], []
    for name in scraps:
        lat, lon = middle(net, name)
        why = [r for a, b, r in named if math.hypot((lat - a) * KY, (lon - b) * KX) <= SAME_SPOT]
        if why:
            accepted.append({"road": name, "lat": lat, "lon": lon, "reason": why[0]})
        else:
            left.append(name)
    return accepted, left


def forced_changes(path):
    return shortlanes.find(netfile.Net(path), shortlanes.car_lanes(path))


def forced_places(net, found):
    """(first road, first short road, last road) of each movement, as places."""
    return [tuple(ends(net, f["roads"][k]) for k in (0, 1, -1)) for f in found]


def forced_before(net, f, places):
    """Is this movement one the benchmark has: same short road, coming from and going the same way?"""
    first, short, last = forced_places(net, [f])[0]
    return any(same_ends(short, s) and along(first, a) and along(last, b) for a, s, b in places)


def new_forced_changes(net, bench, net_path, bench_path):
    """Forced lane changes on short roads that the benchmark does not have."""
    places = forced_places(bench, forced_changes(bench_path))
    return [f for f in forced_changes(net_path) if not forced_before(net, f, places)]


def fast_starts(net, trips_path):
    """Trips that start at full speed on a small street."""
    bad = 0
    with open(trips_path, encoding="utf-8") as f:
        for line in f:
            m = re.search(r'from="([^"]+)".*departSpeed="max"', line)
            if m and net.hasEdge(m.group(1)) and kind(net.getEdge(m.group(1))) in SMALL:
                bad += 1
    return bad


def gate(name, ok, value):
    return {"gate": name, "result": "INFO" if ok is None else "PASS" if ok else "FAIL", "value": value}


def all_gates(net, bench, report, rules_new, rules_old, found, trips_path):
    out = []
    c = connected(net)
    out.append(gate("largest connected part", c["share"] >= CONNECTED_SHARE, c))
    t, t0 = traps(net), traps(bench)
    old_name = lambda e: e.split("~")[0]                       # '12#1~3' is a piece of old road '12#1'
    was_trap = set(t0["main road pieces"])
    new_main_traps = [e for e in t["main road pieces"] if bench.hasEdge(old_name(e)) and old_name(e) not in was_trap]
    out.append(gate("one-way traps", None, {"pieces": t["pieces"], "km": t["km"],
                                            "on main roads": len(t["main road pieces"]),
                                            "on main roads in benchmark": len(t0["main road pieces"])}))
    out.append(gate("no new one-way trap on an old main road", not new_main_traps,
                    {"pieces": len(new_main_traps), "old roads": sorted({old_name(e) for e in new_main_traps})[:20]}))
    d, d0 = dead_ends(net), dead_ends(bench)
    new_dead = [e for e in d if bench.hasEdge(old_name(e)) and old_name(e) not in set(d0)]
    out.append(gate("dead ends on main roads", None, {"now": len(d), "benchmark": len(d0)}))
    out.append(gate("no new dead end on an old main road", not new_dead, new_dead[:20]))
    lost = lost_turns(bench, net, found)
    turns = [(a, b) for a, b, d in lost if d != "t"]
    real = [t for t in turns if t not in ACCEPTED]
    out.append(gate("no benchmark turn lost", not real,
                    {"lost": len(real), "first": real[:20], "lost on purpose": [ACCEPTED[t] for t in turns if t in ACCEPTED]}))
    out.append(gate("benchmark U-turns gone", None, {"count": len(lost) - len(turns),
                    "why": "the converter allows turning round only where a road ends; many ends now continue"}))
    m, m0 = missing_turns(net, rules_new), missing_turns(bench, rules_old)
    main_nodes = lambda n, table: sum(any(n.hasEdge(a) and is_main(n.getEdge(a)) for a, _ in v) for v in table.values())
    out.append(gate("junctions with a missing turn", None,
                    {"now": len(m), "of which from a main road": main_nodes(net, m), "benchmark": len(m0),
                     "benchmark from a main road": main_nodes(bench, m0)}))
    main_short = lambda n, limit: sum(is_main(e) and e.getLength() < limit for e in car_edges(n))
    out.append(gate("main-road pieces under 15 m, by cause", None,
                    {"now": main_short(net, SHORT), "benchmark": main_short(bench, SHORT),
                     "by cause": short_by_cause(net, bench)}))
    named, scraps = split_named(net, new_scraps(net, bench), NAMED_SCRAPS)
    out.append(gate("no new main-road piece under 5 m", not scraps,
                    {"new, not explained": len(scraps), "first": scraps[:10], "named exceptions": named,
                     "all under 5 m": main_short(net, SCRAP), "benchmark": main_short(bench, SCRAP)}))
    out.append(gate("small-street pieces under 5 m", None,
                    {"now": sum(not is_main(e) and e.getLength() < SCRAP for e in car_edges(net))}))
    forced = new_forced_changes(net, bench, report["net"], report["bench"])
    out.append(gate("no new forced lane change on a short road", not forced,
                    {"new": len(forced), "benchmark has": len(forced_changes(report["bench"])),
                     "first": [f["roads"] for f in forced[:5]],
                     "all": [{"roads": f["roads"], "metres": round(f["metres"], 1),
                              "lat": middle(net, f["roads"][1])[0], "lon": middle(net, f["roads"][1])[1]}
                             for f in forced]}))
    errors = [f for f in signals.find_conflicts(report["net"]) if f["severity"] == "error"]
    out.append(gate("no traffic-light error", not errors,
                    {"errors": len(errors), "refused by repair": report["light check"]["lights the repair refused"],
                     "first": [signals.describe(f) for f in errors[:10]]}))
    out.append(gate("no light added without evidence", report.get("lights", {}).get("still new", 0) == 0,
                    report.get("lights", "not rebuilt")))
    audit = report.get("light audit", {})
    missing = audit.get("confirmed, missing, could not be added", 0)
    out.append(gate("every confirmed light is in the map", None if not audit else missing == 0, audit))
    out.append(gate("every trip can be driven", report["routing"]["no route"] == 0, report["routing"]))
    ends = report["trip ends"]
    out.append(gate("zone to zone totals unchanged", ends["zone pairs that differ"] == 0,
                    {"trips": ends["trips"], "pairs that differ": ends["zone pairs that differ"]}))
    wrong = ends["geography"]["start"]["new point outside its zone"] + ends["geography"]["end"]["new point outside its zone"]
    out.append(gate("no trip end moved to another zone", wrong == 0, ends["geography"]))
    out.append(gate("trip starts spread over streets", ends["starts after"]["different street pieces used"]
                    > ends["starts before"]["different street pieces used"],
                    {"before": ends["starts before"], "after": ends["starts after"]}))
    fast = fast_starts(net, trips_path)
    out.append(gate("no full-speed start on a small street", fast == 0, fast))
    return out


def write_forced(results, path):
    """Every forced lane change the gate complains about, one a line, so none is hidden in a count."""
    rows = next((r["value"].get("all", []) for r in results if "forced lane change" in r["gate"]), [])
    with open(path, "w", encoding="utf-8") as f:
        f.write("lat,lon,metres of short road,roads\n" + "".join(
            f'{r["lat"]},{r["lon"]},{r["metres"]},{" ".join(r["roads"])}\n' for r in rows))


def main(argv=None):
    ap = argparse.ArgumentParser()
    for name in ("--net", "--bench", "--report", "--out"):
        ap.add_argument(name, required=True)
    ap.add_argument("--osm", nargs=2, required=True, metavar=("ROADS", "RELATIONS"))
    args = ap.parse_args(argv)
    net = sumolib.net.readNet(args.net)
    bench = sumolib.net.readNet(args.bench)
    with open(args.report, encoding="utf-8") as f:
        report = json.load(f)
    report["net"], report["bench"] = args.net, args.bench
    rules_old = Restrictions.load(args.osm[1])
    rules_new = Restrictions.load(os.path.join(args.out, "working_relations.json"))
    with open(os.path.join(args.out, "old_to_new.json"), encoding="utf-8") as f:
        found = json.load(f)
    results = all_gates(net, bench, report, rules_new, rules_old, found, os.path.join(args.out, "trips.xml"))
    with open(os.path.join(args.out, "gates.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, indent=1, ensure_ascii=False)
    write_forced(results, os.path.join(args.out, "forced_lane_changes.csv"))
    for r in results:
        print(f"{r['result']:4s} {r['gate']:45s} {json.dumps(r['value'], ensure_ascii=False)[:230]}")
    count = collections.Counter(r["result"] for r in results)
    print(dict(count))
    return 1 if count["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
