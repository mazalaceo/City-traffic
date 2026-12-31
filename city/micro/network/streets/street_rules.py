"""The rules for adding local streets, on plain OpenStreetMap-style data.

A street ("way") is  {"id": ..., "nodes": [node ids in order], "tags": {...}}.
A node is            id -> (longitude, latitude).
Nothing here needs SUMO, so each rule can be tested on a few made-up streets.
"""
import collections
import math

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components

KX, KY = 74700.0, 111200.0          # metres per degree of longitude / latitude in Ulaanbaatar

LOCAL = ("residential", "unclassified", "living_street", "service", "road")
NO_THROUGH_SERVICE = ("parking_aisle", "driveway", "parking_access", "drive-through")
CLOSED = ("private", "no")
BLOCKING = ("gate", "lift_gate", "swing_gate", "sliding_gate", "bollard", "block", "chain", "wall", "fence",
            "jersey_barrier", "bump_gate", "sally_port", "debris")
TOUCH = 0.5          # metres: closer than this, a street end is really touching another street (ASSUMED)
NEAR = 10.0          # metres: a near miss, listed as a question (ASSUMED)


def why_not_for_cars(tags):
    """None if an ordinary car may use this street, else the reason."""
    if tags.get("highway") not in LOCAL:
        return "not a street for cars"
    if tags.get("area") == "yes":
        return "an area, not a street"
    if tags.get("highway") == "service" and tags.get("service") in NO_THROUGH_SERVICE:
        return "driveway or parking aisle"
    for key in ("motorcar", "motor_vehicle", "vehicle", "access"):       # the most exact rule wins
        if key in tags:
            return "private or closed to cars" if tags[key] in CLOSED else None
    return None


def blocks_cars(barrier_tags):
    """Is this barrier point (a gate, bollard ...) closed to ordinary cars?"""
    if barrier_tags.get("barrier") not in BLOCKING:
        return False
    return not any(barrier_tags.get(k) in ("yes", "permissive") for k in ("motorcar", "motor_vehicle", "access"))


def split_at_barriers(ways, barrier_nodes, new_id):
    """Cut streets at closed barriers: both sides stay, but no car can pass.
    A barrier node is replaced by a separate copy on each side.  Returns (ways, number of cuts)."""
    out, cuts = [], 0
    for way in ways:
        nodes = way["nodes"]
        pieces, current = [], []
        for n in nodes:
            if n in barrier_nodes:
                cuts += 1
                stop_a, stop_b = new_id(n), new_id(n)
                current.append(stop_a)
                pieces.append(current)
                current = [stop_b]
            else:
                current.append(n)
        pieces.append(current)
        pieces = [p for p in pieces if len(p) > 1]
        for k, p in enumerate(pieces):
            out.append({"id": way["id"] if len(pieces) == 1 else f'{way["id"]}_{k}', "nodes": p,
                        "tags": way["tags"]})
    return out, cuts


def level(tags):
    """Which height a street is on: bridges and tunnels do not meet the streets they cross."""
    if "layer" in tags:
        return tags["layer"]
    return "1" if tags.get("bridge") == "yes" else "-1" if tags.get("tunnel") == "yes" else "0"


def one_way(tags):
    """+1 only forwards, -1 only backwards, 0 both ways."""
    value = tags.get("oneway")
    if value is None and tags.get("junction") == "roundabout":
        return 1
    return 1 if value in ("yes", "1", "true") else -1 if value == "-1" else 0


def connectivity(ways):
    """Which map points are (a) in the main connected part, (b) in a one-way trap, (c) cut off?
    Main part = every point can reach every other one, obeying one-way signs."""
    ids = {}
    for w in ways:
        for n in w["nodes"]:
            ids.setdefault(n, len(ids))
    a, b = [], []
    for w in ways:
        direction = one_way(w["tags"])
        for u, v in zip(w["nodes"], w["nodes"][1:]):
            if direction >= 0:
                a.append(ids[u])
                b.append(ids[v])
            if direction <= 0:
                a.append(ids[v])
                b.append(ids[u])
    graph = csr_matrix((np.ones(len(a)), (a, b)), shape=(len(ids), len(ids)))
    _, strong = connected_components(graph, connection="strong")
    _, weak = connected_components(graph, connection="weak")
    core = np.bincount(strong).argmax()
    core_weak = weak[np.argmax(strong == core)]
    state = {}
    for n, i in ids.items():
        state[n] = "main" if strong[i] == core else "one-way trap" if weak[i] == core_weak else "cut off"
    return state


class Segments:
    """Finds the street segments close to a point (a simple grid, 100 m squares)."""

    def __init__(self, ways, pos):
        self.pos, self.cells = pos, collections.defaultdict(list)
        for k, w in enumerate(ways):
            for i, (u, v) in enumerate(zip(w["nodes"], w["nodes"][1:])):
                (x1, y1), (x2, y2) = self.xy(u), self.xy(v)
                for cx in range(int(min(x1, x2) - NEAR) // 100, int(max(x1, x2) + NEAR) // 100 + 1):
                    for cy in range(int(min(y1, y2) - NEAR) // 100, int(max(y1, y2) + NEAR) // 100 + 1):
                        self.cells[cx, cy].append((k, i))

    def xy(self, node):
        lon, lat = self.pos[node]
        return lon * KX, lat * KY

    def around(self, x, y):
        return self.cells.get((int(x) // 100, int(y) // 100), [])


def point_to_segment(p, a, b):
    """(distance, how far along 0..1) from point p to the line piece a-b, in metres."""
    ax, ay, bx, by = *a, *b
    dx, dy = bx - ax, by - ay
    length2 = dx * dx + dy * dy
    t = 0.0 if length2 == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / length2))
    return math.hypot(p[0] - ax - t * dx, p[1] - ay - t * dy), t


def crossing(p1, p2, q1, q2):
    """Where two line pieces cross each other (not merely touch), as a fraction along each, or None."""
    d = (p2[0] - p1[0]) * (q2[1] - q1[1]) - (p2[1] - p1[1]) * (q2[0] - q1[0])
    if abs(d) < 1e-9:
        return None
    t = ((q1[0] - p1[0]) * (q2[1] - q1[1]) - (q1[1] - p1[1]) * (q2[0] - q1[0])) / d
    u = ((q1[0] - p1[0]) * (p2[1] - p1[1]) - (q1[1] - p1[1]) * (p2[0] - p1[0])) / d
    return (t, u) if 0 < t < 1 and 0 < u < 1 else None


def join_touching(ways, pos, never_join, new_node):
    """Join a cut-off piece to the main part ONLY where the drawn geometry really meets on the same level:
    a street end lying on another street (within 0.5 m), or two streets crossing each other.
    Near misses (within 10 m) are returned as questions and NOT joined.
    Street ends in `never_join` (barriers, noexit) are left alone.  Changes `ways` in place."""
    state = connectivity(ways)
    main_ways = [all(state[n] == "main" for n in w["nodes"]) for w in ways]
    ends = collections.Counter(n for w in ways for n in (w["nodes"][0], w["nodes"][-1]))
    grid = Segments([w if main_ways[k] else {"nodes": []} for k, w in enumerate(ways)], pos)
    insert = collections.defaultdict(list)          # main way -> [(segment, fraction, node)]
    add = collections.defaultdict(list)             # cut-off way -> [(segment, fraction, node)]
    joined, questions = [], []
    for k, w in enumerate(ways):
        if not any(state[n] == "cut off" for n in w["nodes"]):
            continue
        lev = level(w["tags"])
        found = False
        for n in (w["nodes"][0], w["nodes"][-1]):               # 1. a loose end lying on a main street
            if ends[n] != 1 or n in never_join:
                continue
            p = grid.xy(n)
            best = None
            for m, i in grid.around(*p):
                if level(ways[m]["tags"]) != lev:
                    continue
                u, v = ways[m]["nodes"][i], ways[m]["nodes"][i + 1]
                dist, t = point_to_segment(p, grid.xy(u), grid.xy(v))
                if best is None or dist < best[0]:
                    best = (dist, t, m, i)
            if best and best[0] <= TOUCH:
                insert[best[2]].append((best[3], best[1], n))
                joined.append(("end touches", w["id"], ways[best[2]]["id"], pos[n]))
                found = True
            elif best and best[0] <= NEAR and str(ways[best[2]]["id"]).split("_")[0] != str(w["id"]).split("_")[0]:
                # (the other half of the same street, cut at a gate, is not a question)
                questions.append({"kind": "cut-off street ends close to a connected street", "way": w["id"],
                                  "other_way": ways[best[2]]["id"], "gap_m": round(best[0], 1),
                                  "lon": round(pos[n][0], 6), "lat": round(pos[n][1], 6)})
        if found:
            continue
        for i, (u, v) in enumerate(zip(w["nodes"], w["nodes"][1:])):     # 2. a real crossing
            p1, p2 = grid.xy(u), grid.xy(v)
            cells = set(grid.around(*p1)) | set(grid.around(*p2))
            for m, j in sorted(cells):
                if level(ways[m]["tags"]) != lev:
                    continue
                c, d = ways[m]["nodes"][j], ways[m]["nodes"][j + 1]
                hit = crossing(p1, p2, grid.xy(c), grid.xy(d))
                if hit and not found:
                    t = hit[0]
                    lon = pos[u][0] + t * (pos[v][0] - pos[u][0])
                    lat = pos[u][1] + t * (pos[v][1] - pos[u][1])
                    node = new_node(lon, lat)
                    add[k].append((i, t, node))
                    insert[m].append((j, hit[1], node))
                    joined.append(("streets cross", w["id"], ways[m]["id"], (lon, lat)))
                    found = True
    for table in (insert, add):
        for k, items in table.items():
            seq = list(ways[k]["nodes"])
            for seg, _, node in sorted(items, key=lambda x: (x[0], x[1]), reverse=True):
                seq.insert(seg + 1, node)
            ways[k] = dict(ways[k], nodes=seq)
    return joined, questions
