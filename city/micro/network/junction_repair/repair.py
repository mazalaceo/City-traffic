"""Apply junction repairs to a COPY of the benchmark net and list every change.

    python3 repair.py --bench net.xml.gz --osm ub.osm.xml --out repaired.net.xml.gz
                      [--repairs accepted.json] [--box lon_min,lat_min,lon_max,lat_max]

The benchmark file is only read.  Two kinds of repair (see README.md):
  separate  move one direction of a street sideways so the two directions no longer share ground
  wait      move a turning car's waiting spot back out of the path of the traffic it waits for
"""
import argparse
import json
import math
import os
import re
import tempfile

import sumolib

import build
import carriageway
import compare
import waiting

LANE = carriageway.LANE
FULL = 30.0      # metres from the junction that a moved road gets the full sideways shift, ASSUMED
TAPER = 30.0     # metres over which the shift then fades to nothing, ASSUMED
SAME_ROAD = 1.5  # metres: a piece lying this close to the merged road belongs to it, ASSUMED


def densify(shape, step=5.0):
    """The same line with a point at least every `step` metres (so that it can fade smoothly)."""
    out = [shape[0]]
    for a, b in zip(shape, shape[1:]):
        n = max(int(math.dist(a, b) / step), 1)
        out += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(1, n + 1)]
    return out


def shifted(shape, metres, junction):
    """Move the line `metres` to the right of the direction of travel, near the point `junction` only."""
    shape = densify(shape)
    out = []
    for i, p in enumerate(shape):
        a, b = shape[max(i - 1, 0)], shape[min(i + 1, len(shape) - 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        d = math.hypot(dx, dy) or 1.0
        share = min(max((FULL + TAPER - math.dist(p, junction)) / TAPER, 0.0), 1.0)
        out.append((p[0] + dy / d * metres * share, p[1] - dx / d * metres * share))
    return out


def base_id(edge):
    """'-1415716399#1' -> '-1415716399' (same OpenStreetMap way, same direction)."""
    return re.sub(r"#\d+.*$", "", edge)


def pieces_of(edge, final, pieces):
    """The unmerged road pieces that together make up one road of the finished net."""
    line = final.getEdge(edge).getShape()
    out = []
    for p in pieces.getEdges():
        if base_id(p.getID()) == base_id(edge):
            shape = p.getShape()
            middle = waiting.point_at(shape, waiting.length(shape) / 2)
            if waiting.distance(middle, line) < SAME_ROAD:
                out.append(p)
    return out


def separations(final, nodes):
    """Which road to move, how far, and where its junction is.  Returns {road id: (metres, point)}."""
    moves = {}
    for _, e_in, e_out, gap in carriageway.overlaps(final, nodes=[final.getNode(n) for n in nodes],
                                                    limit=LANE - 0.4):
        # move the wider road (it is the one that was widened into the other); a tie moves the arriving road
        wider = e_out if final.getEdge(e_out).getLaneNumber() > final.getEdge(e_in).getLaneNumber() else e_in
        metres = math.ceil((LANE - gap) * 10) / 10
        line = final.getEdge(wider).getShape()
        end = line[-1] if wider == e_in else line[0]
        if metres > moves.get(wider, (0, None))[0]:
            moves[wider] = (metres, end)
    return moves


def edge_patch(moves, final, pieces):
    """netconvert edge patch: the new drawn line (in longitude, latitude) of every piece to move."""
    patch = {}
    for edge, (metres, junction) in moves.items():
        for p in pieces_of(edge, final, pieces):
            old = p.getRawShape()  # the full drawn line (getShape is cut off at the junctions)
            if min(math.dist(q, junction) for q in densify(old)) > FULL + TAPER:
                continue
            line = shifted(old, metres, junction)
            patch[p.getID()] = " ".join("%.7f,%.7f" % pieces.convertXY2LonLat(*q) for q in line)
    return patch


def spot_patch(net_path, nodes, mode):
    """Connection patch that moves blocking waiting spots.  mode: "green" or "all".
    netconvert replaces ALL turns of a road it is given one turn for, so we list all of them."""
    net = waiting.read(net_path)
    wanted, skipped = {}, []
    for node in nodes:
        for row in waiting.waiting_spots(node, net):
            blocking = [b for b in row["blocks"] if mode == "all" or b[2]]
            if not blocking:
                continue
            clear = row["clear_spot"] if mode == "all" else clear_of(net, node, row["index"])
            if clear is None:
                skipped.append((node, row["move"], "no clear spot: the road drawing itself is in the way"))
                continue
            move = next(c for i, c in enumerate(waiting.connections_at(node, net)) if i == row["index"])
            wanted[(node, move.get("from"), move.get("fromLane"), move.get("to"), move.get("toLane"))] = clear
    patch = []
    # netconvert adds these after it has merged the road pieces, so the finished road names are used
    for node, start in sorted({(k[0], k[1]) for k in wanted}):
        for c in net[1]:
            if c.get("from") != start:
                continue
            key = (node, start, c.get("fromLane"), c.get("to"), c.get("toLane"))
            patch.append({"from": start, "to": c.get("to"), "fromLane": c.get("fromLane"), "toLane": c.get("toLane"),
                          "contPos": f"{max(wanted[key], 0.1):.2f}" if key in wanted else None})
    return patch, skipped


def clear_of(net, node, index):
    """Furthest spot that is clear of the paths that can be green at the same time (or None)."""
    lanes, nxt = net[0], net[2]
    mine = waiting.connections_at(node, net)
    c = mine[index]
    paths = [waiting.path_of(mine[j], net) for j in waiting.yields_to(node, net)[index]
             if mine[j].get("from") != c.get("from") and waiting.green_together(c, mine[j], net)]
    s = waiting.length(lanes[waiting.chain(c.get("via"), nxt)[0]])
    while s >= 0.1:
        body = waiting.body(c, s, net)
        if all(min(waiting.distance(p, path) for p in body) >= waiting.CLEAR for path in paths):
            return round(s, 1)
        s -= 0.25
    return None


def repair(bench, osm, out, repairs, box=None):
    """Build `out`.  repairs = [{"name", "nodes": [...], "separate": bool, "wait": false|"green"|"all"}]."""
    options = build.options_of(bench)
    with tempfile.TemporaryDirectory() as tmp:
        base, unmerged, step = (os.path.join(tmp, n) for n in ("base.net.xml.gz", "pieces.net.xml.gz",
                                                              "step.net.xml.gz"))
        build.build(options, osm, base, box=box)
        if box is None:
            # safety: without any patch we must get the benchmark back, else stop
            differences = {k: v for k, v in compare.compare(bench, base).items() if v}
            if differences:
                raise SystemExit(f"rebuilding {osm} does not give the benchmark back: {list(differences)}")
        build.build(options, osm, unmerged, box=box, keep_pieces=True)
        final = sumolib.net.readNet(base)
        pieces = sumolib.net.readNet(unmerged)
        edges, moved, skipped = {}, {}, []
        for r in repairs:
            nodes = [n for n in r["nodes"] if final.hasNode(n)]
            if r.get("separate"):
                moves = separations(final, nodes)
                moved.update({road: metres for road, (metres, _) in moves.items()})
                edges.update(edge_patch(moves, final, pieces))
        build.build(options, osm, step, edges=edges, box=box)
        connections = []
        for r in repairs:
            if r.get("wait"):
                nodes = [n for n in r["nodes"] if final.hasNode(n)]
                patch, skip = spot_patch(step, nodes, r["wait"])
                connections += patch
                skipped += skip
        build.build(options, osm, out, edges=edges, connections=connections, box=box)
        return dict(moved=moved, skipped=skipped, base_changes=compare.compare(base, out))


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bench", required=True)
    ap.add_argument("--osm", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--repairs", default=os.path.join(here, "accepted.json"))
    ap.add_argument("--box")
    args = ap.parse_args()
    if os.path.realpath(args.out) == os.path.realpath(args.bench):
        raise SystemExit("--out must not be the benchmark itself")
    with open(args.repairs, encoding="utf-8") as f:
        repairs = json.load(f)
    box = tuple(map(float, args.box.split(","))) if args.box else None
    result = repair(args.bench, args.osm, args.out, repairs, box)
    for road, metres in sorted(result["moved"].items()):
        print(f"road {road} moved {metres} m to its right")
    for row in result["skipped"]:
        print("left as it was:", *row)
    compare.show(result["base_changes"], full=True)
