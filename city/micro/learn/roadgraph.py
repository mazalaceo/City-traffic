"""Read a SUMO road map (.net.xml or .net.xml.gz) into plain number arrays.

Words: an "edge" is one road piece driven in one direction. A "connection" is a legal way from the end of
one edge to the start of the next. Inside a junction SUMO has short "internal" edges; the time spent there
(for example waiting to turn left) belongs to the connection, so we keep them too.

Numbering: road edges are 0 .. n_road-1, internal edges follow them (n_road .. n_all-1).
"""
import gzip
import math
import xml.etree.ElementTree as ET

import numpy as np


def cars_may_use(lane):
    """Is a normal car (SUMO class "passenger") allowed on this lane?"""
    if lane.get("allow"):
        return "passenger" in lane.get("allow").split()
    return "passenger" not in (lane.get("disallow") or "").split()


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


class RoadGraph:
    def __init__(self, path):
        opener = gzip.open if str(path).endswith(".gz") else open
        road, inner, conns = [], [], []                       # road = normal edges, inner = internal edges
        with opener(path, "rb") as f:
            for _, el in ET.iterparse(f):
                if el.tag == "edge":
                    kind = el.get("function", "")
                    lanes = el.findall("lane")
                    car_lanes = [l for l in lanes if cars_may_use(l)]
                    if kind in ("crossing", "walkingarea") or not car_lanes:
                        el.clear()
                        continue
                    shape = [tuple(map(float, p.split(",")[:2])) for p in car_lanes[0].get("shape").split()]
                    row = dict(id=el.get("id"), name=el.get("name", ""), length=float(car_lanes[0].get("length")),
                               speed=max(float(l.get("speed")) for l in car_lanes), shape=shape,
                               lanes={int(l.get("index")) for l in car_lanes})
                    (inner if kind == "internal" else road).append(row)
                    el.clear()
                elif el.tag == "connection":
                    conns.append((el.get("from"), el.get("to"), int(el.get("fromLane")), int(el.get("toLane")),
                                  el.get("via"), el.get("dir")))
                    el.clear()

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
        self._build_connections(rows, conns)
        self._build_opposites(road)

    def _build_connections(self, rows, conns):
        """For every pair of roads that connect, note which internal edges lie between them."""
        lanes_ok = {r["id"]: r["lanes"] for r in rows}
        inner_next = {}                                        # (internal edge, lane, target road) -> next internal lane
        for frm, to, fl, tl, via, _ in conns:
            if frm.startswith(":"):
                inner_next[(frm, fl, to)] = via
        pairs = {}                                             # (road, road) -> [list of internal chains, is U-turn]
        for frm, to, fl, tl, via, direction in conns:
            if frm.startswith(":") or frm not in lanes_ok or to not in lanes_ok:
                continue
            if fl not in lanes_ok[frm] or tl not in lanes_ok[to]:
                continue
            chain, seen = [], set()
            while via and via not in seen:                     # follow the internal lanes to the other side
                seen.add(via)
                edge, lane = via.rsplit("_", 1)
                if edge not in self.index:
                    break
                chain.append(self.index[edge])
                via = inner_next.get((edge, int(lane), to))
            key = (self.index[frm], self.index[to])
            entry = pairs.setdefault(key, [[], False])
            entry[0].append(chain)
            entry[1] = entry[1] or direction == "t"            # "t" = turnaround

        keys = sorted(pairs)
        self.n_arcs = len(keys)
        self.arc_from = np.array([k[0] for k in keys], np.int64)
        self.arc_to = np.array([k[1] for k in keys], np.int64)
        self.arc_uturn = np.array([pairs[k][1] for k in keys], np.bool_)
        self.out_start = np.searchsorted(self.arc_from, np.arange(self.n_road + 1)).astype(np.int64)
        # flat lists to average the internal times of one connection over its lanes
        self.chain_arc = np.array([a for a, k in enumerate(keys) for c in pairs[k][0] for _ in c], np.int64)
        self.chain_edge = np.array([e for k in keys for c in pairs[k][0] for e in c], np.int64)
        self.arc_chains = np.array([len(pairs[k][0]) for k in keys], float)
        self.arc_set = set(keys)

    def _build_opposites(self, road):
        """For each road, the roads that carry the opposite direction of the same street (for turn-backs).

        Same street = same name, or SUMO's "x" / "-x" pair. Opposite = heading differs by over 150 degrees.
        Close = within 80 m (ASSUMED; covers the two halves of a divided road)."""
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
                turn = abs((heading(r["shape"]) - heading(road[j]["shape"]) + 180) % 360 - 180)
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
