"""Two directions of a street drawn on top of each other along the whole road, not only at a junction.

    python3 stretch.py NET [ub.osm.xml]     # how many km, longest first (the map file tells bridges from streets)
    moves(pieces_net_path, levels)          # the sideways shift that would separate them (used by repair tests)

SUMO lets cars on different roads ignore each other between junctions, so this does not change the flow,
but the cars are seen on top of each other on screen.

The rule, for one-way roads only: where the other direction is closer than the lanes need, move BOTH
directions to their own right by half of what is missing, smoothed so the road gets no kinks.
No lane is removed.  A road end that would come closer to another junction than to its own is not moved.
"""
import collections
import gzip
import math
import sys
import xml.etree.ElementTree as ET

import numpy as np
import sumolib
from scipy.spatial import cKDTree

LANE = 3.2       # m, SUMO's lane width (ASSUMED to be the real one too)
CLOSE = 3.1      # m: lane centres closer than this count as sharing ground (ASSUMED)
SEEN = 1.8       # m: closer than a car's width, so two cars are seen on top of each other (ASSUMED)
STEP = 5.0       # m between the points we look at
CROSSED = 3.0    # m: the other line may be this far on the wrong side and still be moved apart (ASSUMED)
MOST = 8.0       # m: never move a road further than this (ASSUMED)
SMOOTH = 15.0    # m: how far along the road the shift is spread (ASSUMED)


def points(shape, step=STEP):
    """[(x, y, direction x, direction y, metres from the start)] every `step` metres along a line."""
    out, done = [], 0.0
    for (x1, y1), (x2, y2) in zip(shape, shape[1:]):
        length = math.hypot(x2 - x1, y2 - y1)
        if length < 0.01:
            continue
        dx, dy = (x2 - x1) / length, (y2 - y1) / length
        k = max(1, math.ceil(length / step))
        for i in range(k + (1 if (x2, y2) == tuple(shape[-1][:2]) else 0)):
            f = i / k
            out.append((x1 + (x2 - x1) * f, y1 + (y2 - y1) * f, dx, dy, done + length * f))
        done += length
    return out


def car_edges(net):
    return [e for e in net.getEdges() if e.getFunction() in ("", None) and e.allows("passenger")]


def levels_of(osm):
    """{OSM road id: level}: bridges are above and tunnels below, so they cannot share ground with the street."""
    out = {}
    for _, e in ET.iterparse(str(osm)):
        if e.tag == "way":
            tags = {t.get("k"): t.get("v") for t in e.findall("tag")}
            guess = "1" if tags.get("bridge", "no") != "no" else "-1" if tags.get("tunnel", "no") != "no" else "0"
            level = tags.get("layer", guess)
            if level != "0":
                out[e.get("id")] = level
            e.clear()
    return out


def level(levels, edge_id):
    return levels.get(base(edge_id.lstrip("-")).split("-")[0], "0")


# ---- 1. how much of it is there ----------------------------------------------------
def measure(net, levels={}):
    """Road by road: {edge id: dict(length=metres sharing ground, seen=metres visibly, gap, other)}."""
    rows, owner = [], []
    for e in car_edges(net):
        for lane in e.getLanes():
            if not lane.allows("passenger"):
                continue
            for p in points([q[:2] for q in lane.getShape()]):
                rows.append(p)
                owner.append(e.getID())
    a = np.array(rows)
    tree = cKDTree(a[:, :2])
    near = tree.query_ball_point(a[:, :2], CLOSE)
    hit = {}  # (edge, 5 m slot) -> (smallest distance, other edge)
    for i, others in enumerate(near):
        for j in others:
            if owner[i] == owner[j] or a[i, 2] * a[j, 2] + a[i, 3] * a[j, 3] > -0.9 \
                    or level(levels, owner[i]) != level(levels, owner[j]):
                continue
            d = math.dist(a[i, :2], a[j, :2])
            key = (owner[i], int(a[i, 4] // STEP))
            if d < hit.get(key, (CLOSE,))[0]:
                hit[key] = (d, owner[j])
    out = {}
    for (edge, _), (d, other) in hit.items():
        r = out.setdefault(edge, dict(length=0.0, seen=0.0, gap=d, others=collections.Counter()))
        r["length"] += STEP
        r["seen"] += STEP if d < SEEN else 0
        r["gap"] = min(r["gap"], d)
        r["others"][other] += 1
    for edge, r in out.items():
        r["length"] = min(r["length"], net.getEdge(edge).getLength())
        r["seen"] = min(r["seen"], r["length"])
    return out


def by_street(net, found):
    """Both directions of one stretch together: [(metres, metres seen, closest, road, other road)], longest first."""
    out = {}
    for edge, r in found.items():
        other = r["others"].most_common(1)[0][0]
        key = tuple(sorted((base(edge), base(other))))
        row = out.setdefault(key, {})
        side = row.setdefault(base(edge), [0.0, 0.0, r["gap"], edge, other])
        side[0] += r["length"]
        side[1] += r["seen"]
        side[2] = min(side[2], r["gap"])
    rows = []
    for row in out.values():
        longest = max(row.values(), key=lambda v: v[0])
        rows.append((longest[0], max(v[1] for v in row.values()), min(v[2] for v in row.values()),
                     longest[3], longest[4]))
    return sorted(rows, reverse=True)


def base(edge_id):
    """'-123#4' -> '-123': the same OpenStreetMap road, same direction."""
    return edge_id.split("#")[0]


# ---- 2. the rule --------------------------------------------------------------------
def centre_spread(path):
    """Ids of roads whose lanes are drawn either side of the road's line (SUMO's one-way roads)."""
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rb") as f:
        return {e.get("id") for _, e in ET.iterparse(f) if e.tag == "edge" and e.get("spreadType") == "center"}


def moves(net_path, levels={}):
    """{road id: (new line, largest shift in m)} and a list of notes.  net_path: a net with unmerged pieces."""
    net = sumolib.net.readNet(str(net_path))
    centre = centre_spread(net_path)
    edges = [e for e in car_edges(net) if e.getID() in centre]
    rows, owner, lanes = [], [], []
    for e in edges:
        for p in points([q[:2] for q in e.getRawShape()]):
            rows.append(p)
            owner.append(e.getID())
            lanes.append(e.getLaneNumber())
    a, lanes = np.array(rows), np.array(lanes)
    tree = cKDTree(a[:, :2])
    widest = lanes.max()

    # what is missing at each point, if anything (half for each direction)
    raw, crossed = np.zeros(len(a)), set()
    for i, (x, y, dx, dy, _) in enumerate(a):
        for j in tree.query_ball_point((x, y), (lanes[i] + widest) * LANE / 2 + STEP):
            if dx * a[j, 2] + dy * a[j, 3] > -0.9 or owner[i] == owner[j] \
                    or level(levels, owner[i]) != level(levels, owner[j]):
                continue
            ex, ey = a[j, 0] - x, a[j, 1] - y
            if abs(ex * dx + ey * dy) > STEP:
                continue
            left = dx * ey - dy * ex  # how far the other line is to my left
            need = (lanes[i] + lanes[j]) * LANE / 2
            if -CROSSED < left < need - (LANE - CLOSE):
                raw[i] = max(raw[i], min((need - left) / 2, MOST))
                if left <= 0:
                    crossed.add(owner[i])

    # smooth along the road (and across piece ends): take the largest nearby value, then average
    around = [[j for j in js if a[i, 2] * a[j, 2] + a[i, 3] * a[j, 3] > 0.7]
              for i, js in enumerate(tree.query_ball_point(a[:, :2], SMOOTH))]
    high = np.array([raw[js].max() for js in around])
    shift = np.array([high[js].mean() for js in around])

    nodes = net.getNodes()
    node_tree = cKDTree([n.getCoord()[:2] for n in nodes])
    notes = [f"{e}: the two lines are crossed or on top of each other" for e in sorted(crossed)]
    out, at = {}, collections.defaultdict(list)
    for i, e in enumerate(owner):
        at[e].append(i)
    for e in edges:
        mine = at[e.getID()]
        if not mine or shift[mine].max() < 0.05:
            continue
        d = shift[mine].copy()
        s = a[mine, 4]
        for end, node in ((0, e.getFromNode()), (-1, e.getToNode())):
            x, y, dx, dy, _ = a[mine[end]]
            new = (x + dy * d[end], y - dx * d[end])
            closest = nodes[node_tree.query(new)[1]]
            if d[end] > 0.05 and closest.getID() != node.getID() \
                    and math.dist(new, closest.getCoord()[:2]) < math.dist(new, node.getCoord()[:2]) - 1.0:
                d *= np.clip(np.abs(s - s[end]) / (2 * SMOOTH), 0, 1)
                notes.append(f"{e.getID()}: end not moved, it would reach junction {closest.getID()}")
        line = [(a[i, 0] + a[i, 3] * v, a[i, 1] - a[i, 2] * v) for i, v in zip(mine, d)]
        out[e.getID()] = (line, float(d.max()))
    return out, notes


def edge_patch(net_path, levels={}):
    """The netconvert edge patch {road id: "lon,lat ..."} of moves()."""
    net = sumolib.net.readNet(str(net_path))
    found, notes = moves(net_path, levels)
    patch = {e: " ".join("%.7f,%.7f" % net.convertXY2LonLat(*q) for q in line) for e, (line, _) in found.items()}
    return patch, {e: round(m, 1) for e, (_, m) in found.items()}, notes


if __name__ == "__main__":
    net = sumolib.net.readNet(sys.argv[1])
    found = measure(net, levels_of(sys.argv[2]) if len(sys.argv) > 2 else {})
    rows = by_street(net, found)
    print(f"street length where the two directions share ground: {sum(r[0] for r in rows) / 1000:.1f} km in "
          f"{len(rows)} stretches; cars seen on top of each other: {sum(r[1] for r in rows) / 1000:.1f} km")
    print("metres  seen  closest  road | opposite road  (lanes each)  name")
    for length, seen, gap, edge, other in rows:
        e, o = net.getEdge(edge), net.getEdge(other)
        lon, lat = net.convertXY2LonLat(*e.getShape()[len(e.getShape()) // 2][:2])
        print(f"{length:6.0f} {seen:5.0f} {gap:6.2f}  {edge} | {other} ({e.getLaneNumber()}+{o.getLaneNumber()})  "
              f"{lat:.5f},{lon:.5f}  {e.getName()}")
