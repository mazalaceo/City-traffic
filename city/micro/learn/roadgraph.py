"""Read a SUMO road map (.net.xml or .net.xml.gz) into plain number arrays.

Words: an "edge" is one road piece driven in one direction. A "connection" is a legal way from the end of
one edge to the start of the next. Inside a junction SUMO has short "internal" edges; the time spent there
(for example waiting to turn left) belongs to the connection, so we keep them too.

Numbering: road edges are 0 .. n_road-1, internal edges follow them (n_road .. n_all-1).
"""
import gzip
import math
from xml.parsers import expat

import numpy as np


def cars_may_use(lane):
    """Is a normal car (SUMO class "passenger") allowed on this lane?"""
    classes = {"passenger", "all"}
    if "allow" in lane and not classes.intersection(lane["allow"].split()):
        return False
    return not classes.intersection(lane.get("disallow", "").split())


def heading(points):
    """Direction of a road from its first to its last point, in degrees."""
    (x0, y0), (x1, y1) = points[0], points[-1]
    return math.degrees(math.atan2(y1 - y0, x1 - x0))


def point_to_line(p, line):
    """Shortest distance from point p to a line made of several straight pieces."""
    best = 1e18
    for (ax, ay), (bx, by) in zip(line, line[1:]):
        dx, dy = bx - ax, by - ay
        length2 = dx * dx + dy * dy
        k = 0.0 if length2 == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / length2))
        best = min(best, math.hypot(p[0] - ax - k * dx, p[1] - ay - k * dy))
    return best


def read_network(path):
    """Keep just the car lanes and connections as the XML arrives."""
    road, inner, conns = [], [], []
    inner_next = {}
    edge, lanes = None, []

    def start(tag, attrs):
        nonlocal edge
        if tag == "edge":
            edge = attrs
        elif tag == "lane" and edge is not None and cars_may_use(attrs):
            lanes.append(attrs)
        elif tag == "connection" and cars_may_use(attrs):
            frm, to = attrs["from"], attrs["to"]
            fl, tl = int(attrs["fromLane"]), int(attrs["toLane"])
            if frm.startswith(":"):
                inner_next[(frm, fl, to, tl)] = attrs.get("via")
            else:
                conns.append((frm, to, fl, tl, attrs.get("via"), attrs.get("dir")))

    def end(tag):
        nonlocal edge
        if tag != "edge":
            return
        kind = edge.get("function")
        if lanes and kind not in ("crossing", "walkingarea"):
            row = dict(id=edge["id"], length=float(lanes[0]["length"]),
                       speed=max(float(l["speed"]) for l in lanes), lanes={int(l["index"]) for l in lanes})
            if kind == "internal":
                inner.append(row)
            else:
                row["name"] = edge.get("name", "")
                row["shape"] = [tuple(map(float, p.split(",")[:2])) for p in lanes[0]["shape"].split()]
                road.append(row)
        edge = None
        lanes.clear()

    parser = expat.ParserCreate()
    parser.StartElementHandler = start
    parser.EndElementHandler = end
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rb") as f:
        parser.ParseFile(f)
    return road, inner, conns, inner_next


class RoadGraph:
    def __init__(self, path):
        road, inner, conns, inner_next = read_network(path)
        self.n_road = len(road)
        rows = road + inner
        self.n_all = len(rows)
        self.ids = [r["id"] for r in rows]
        self.index = {r["id"]: i for i, r in enumerate(rows)}
        self.length = np.array([r["length"] for r in rows])
        self.speed = np.array([r["speed"] for r in rows])
        self.free_time = self.length / self.speed              # empty-road seconds, from the map's speed limits
        self.start_xy = np.array([r["shape"][0] for r in road])
        self.end_xy = np.array([r["shape"][-1] for r in road])
        self.vmax = float(self.speed.max())
        self._build_connections(rows, conns, inner_next)
        self._build_opposites(road)

    def _build_connections(self, rows, conns, inner_next):
        """For every pair of roads that connect, note which internal edges lie between them."""
        lanes_ok = {r["id"]: r["lanes"] for r in rows}
        # Keep lane order within each pair so the sum of times rounds the same way.
        pairs = {}  # (road, road) -> [internal edges, number of lanes, is U-turn]
        for frm, to, fl, tl, via, direction in conns:
            if frm not in lanes_ok or to not in lanes_ok:
                continue
            if fl not in lanes_ok[frm] or tl not in lanes_ok[to]:
                continue
            # Validate the whole lane chain before counting this way through.
            chain = []
            seen = set()
            while via:
                edge, lane = via.rsplit("_", 1)
                link = (edge, int(lane), to, tl)
                if (via in seen or int(lane) not in lanes_ok.get(edge, ())
                        or link not in inner_next):
                    break
                seen.add(via)
                chain.append(self.index[edge])
                via = inner_next[link]
            if via:
                continue
            key = (self.index[frm], self.index[to])
            entry = pairs.setdefault(key, [[], 0, False])
            entry[0].extend(chain)
            entry[1] += 1
            entry[2] = entry[2] or direction in ("t", "T")

        keys = sorted(pairs)
        self.n_arcs = len(keys)
        self.arc_from = np.array([k[0] for k in keys], np.int64)
        self.arc_to = np.array([k[1] for k in keys], np.int64)
        self.arc_uturn = np.array([pairs[k][2] for k in keys], np.bool_)
        self.out_start = np.searchsorted(self.arc_from, np.arange(self.n_road + 1)).astype(np.int64)
        # flat lists to average the internal times of one connection over its lanes
        self.chain_arc = np.array([a for a, k in enumerate(keys) for _ in pairs[k][0]], np.int64)
        self.chain_edge = np.array([e for k in keys for e in pairs[k][0]], np.int64)
        self.arc_chains = np.array([pairs[k][1] for k in keys], float)
        self.arc_set = set(keys)

    def _build_opposites(self, road):
        """For each road, the roads that carry the opposite direction of the same street (for turn-backs).

        Same street = same name, or SUMO's "x" / "-x" pair. Opposite = heading differs by over 150 degrees.
        Close = within 80 m (ASSUMED; covers the two halves of a divided road)."""
        angles = [heading(r["shape"]) for r in road]
        groups = {}
        for i, r in enumerate(road):
            if r["name"]:
                groups.setdefault(r["name"], []).append(i)
        self.opposite = [set() for _ in road]
        for i, r in enumerate(road):
            candidates = set(groups.get(r["name"], []))
            twin = r["id"][1:] if r["id"].startswith("-") else "-" + r["id"]
            if twin in self.index:
                candidates.add(self.index[twin])
            mid = r["shape"][len(r["shape"]) // 2] if len(r["shape"]) > 2 else \
                ((r["shape"][0][0] + r["shape"][-1][0]) / 2, (r["shape"][0][1] + r["shape"][-1][1]) / 2)
            for j in candidates:
                if j == i:
                    continue
                turn = abs((angles[i] - angles[j] + 180) % 360 - 180)
                if turn > 150 and point_to_line(mid, road[j]["shape"]) < 80:
                    self.opposite[i].add(j)
                    self.opposite[j].add(i)

    def arc_times(self, edge_times):
        """Turn a table [time slice, edge] of seconds into [time slice, connection] internal seconds."""
        out = np.zeros((edge_times.shape[0], self.n_arcs))
        if len(self.chain_arc):
            for s in range(edge_times.shape[0]):
                out[s] = np.bincount(self.chain_arc, edge_times[s, self.chain_edge], self.n_arcs) / self.arc_chains
        return out

    def valid_route(self, edges):
        """Can a car really drive this list of road numbers, one after the other?"""
        return all((a, b) in self.arc_set for a, b in zip(edges, edges[1:]))

    def turns_back(self, route, within_m=1000.0):
        """Does the route come back along the same street in the other direction within `within_m` metres?"""
        for k, e in enumerate(route):
            driven = 0.0
            for f in route[k + 1:]:
                if f in self.opposite[e]:
                    return True
                driven += self.length[f]
                if driven > within_m:
                    break
        return False
