"""A small, easy-to-use copy of a SUMO road map: what each road piece is, what it leads to,
and how to find the quickest way between two pieces.

Words used here:
  edge        = one road piece in one direction (SUMO's name for it)
  connection  = "from this piece you may continue to that piece"
  heading     = the compass direction a piece points, as a small arrow (dx, dy)
"""
import heapq
import json
import math
import os
import re
import sys

# SUMO ships its own Python tools; try the usual places so nothing has to be set up by hand
for _p in (os.environ.get("SUMO_HOME", "") + "/tools", "/usr/local/lib/python3.13/site-packages/sumo/tools"):
    if os.path.isdir(_p) and _p not in sys.path:
        sys.path.append(_p)
import sumolib  # noqa: E402

# OpenStreetMap road classes that are small local streets
LOCAL = ("residential", "unclassified", "living_street", "service", "road")


def way_number(edge_id):
    """SUMO edge ids come from OpenStreetMap way numbers: '-123#2' or '123-AddedOnRampEdge' -> 123."""
    m = re.match(r"-?(\d+)", edge_id)
    return int(m.group(1)) if m else None


class RoadNet:
    """The parts of a SUMO net file this folder needs."""

    def __init__(self, path):
        net = sumolib.net.readNet(path, withInternal=True)
        self.net = net
        self.length, self.time, self.name, self.head = {}, {}, {}, {}
        self.kind, self.frm, self.to, self.mid, self.lanes = {}, {}, {}, {}, {}
        self.succ, self.via = {}, {}
        for e in net.getEdges(withInternal=False):
            if not e.allows("passenger"):
                continue
            i = e.getID()
            shape = e.getShape()
            dx, dy = shape[-1][0] - shape[0][0], shape[-1][1] - shape[0][1]
            n = math.hypot(dx, dy) or 1.0
            self.length[i] = e.getLength()
            self.time[i] = e.getLength() / max(e.getSpeed(), 1.0)          # empty-road seconds
            self.name[i] = e.getName() or str(way_number(i))
            self.head[i] = (dx / n, dy / n)
            self.kind[i] = (e.getType() or "").replace("highway.", "")
            self.frm[i], self.to[i] = e.getFromNode().getID(), e.getToNode().getID()
            self.mid[i] = shape[len(shape) // 2]
            self.lanes[i] = e.getLaneNumber()
        for e in net.getEdges(withInternal=False):
            i = e.getID()
            if i not in self.length:
                continue
            out = []
            for o, cons in e.getOutgoing().items():
                j = o.getID()
                cars = [c for c in cons if c.allows("passenger")          # not a bus-only turn
                        and c.getFromLane().allows("passenger") and c.getToLane().allows("passenger")]
                if j not in self.length or not cars:
                    continue
                out.append(j)
                self.via[i, j] = (cars[0].getDirection(),
                                  net.getLane(cars[0].getViaLaneID()).getLength() if cars[0].getViaLaneID() else 0.0)
            self.succ[i] = out
        self._path_cache = {}

    # ---- simple questions -------------------------------------------------------
    def direction(self, a, b):
        """'s' straight, 'l' left, 'r' right, 't' turn round (U-turn), 'L'/'R' slight turns."""
        return self.via.get((a, b), ("?", 0.0))[0]

    def opposite_heading(self, a, b):
        """True if two pieces point (roughly) against each other: angle more than about 135 degrees."""
        (x1, y1), (x2, y2) = self.head[a], self.head[b]
        return x1 * x2 + y1 * y2 < -0.7

    def node_xy(self, node_id):
        return self.net.getNode(node_id).getCoord()

    def lonlat(self, x, y):
        """Map metres -> (longitude, latitude). Tiny test maps have no world position: give metres back."""
        return self.net.convertXY2LonLat(x, y) if self.net.hasGeoProj() else (x, y)

    def twin(self, e, max_gap=80.0):
        """The nearest piece of the same street that goes the other way (ASSUMED within 80 m), or None.
        On a two-way street this is simply the other direction; on a divided road the other carriageway."""
        best, bd = None, max_gap
        x, y = self.mid[e]
        for other in self._named().get(self.name[e], []):
            if other == e or not self.opposite_heading(e, other):
                continue
            d = math.hypot(self.mid[other][0] - x, self.mid[other][1] - y)
            if self.frm[other] == self.to[e] and self.to[other] == self.frm[e]:
                d = 0.0
            if d < bd:
                best, bd = other, d
        return best

    def _named(self):
        if not hasattr(self, "_by_name"):
            self._by_name = {}
            for e, n in self.name.items():
                self._by_name.setdefault(n, []).append(e)
        return self._by_name

    def same_road_back(self, a):
        """All pieces of a's street that head the other way ('the way back')."""
        return frozenset(o for o in self._named()[self.name[a]] if self.opposite_heading(a, o))

    def route_time(self, route, times=None):
        t = times or self.time
        return sum(t[e] for e in route[1:])      # the first piece is where we already stand

    def path(self, s, d, banned=frozenset(), times=None, key="free"):
        """Quickest way from piece s to piece d (Dijkstra's method). Returns (seconds, [pieces]) or None.
        `banned` pieces may not be used. `key` names the set of travel times, for the memory cache."""
        k = (s, d, banned, key)
        if k not in self._path_cache:
            self._path_cache[k] = self._dijkstra(s, d, banned, times or self.time)
        return self._path_cache[k]

    def _dijkstra(self, s, d, banned, times):
        if s == d:
            return 0.0, [s]
        best, prev = {s: 0.0}, {}
        todo = [(0.0, s)]
        while todo:
            c, u = heapq.heappop(todo)
            if u == d:
                route = [d]
                while route[-1] != s:
                    route.append(prev[route[-1]])
                return c, route[::-1]
            if c > best[u]:
                continue
            for v in self.succ.get(u, []):
                if v in banned:
                    continue
                nc = c + times[v]
                if nc < best.get(v, 1e18):
                    best[v], prev[v] = nc, u
                    heapq.heappush(todo, (nc, v))
        return None


def turn_backs(net, route, window=1000.0):
    """Places where a route leaves a main road and, at most 1 km later (ASSUMED), is on the same street
    heading the other way.  Returns a list of (index before, index after).  Same rule as the earlier study."""
    last, out, done = {}, [], 0.0
    prev = None
    for i, e in enumerate(route):
        if prev is not None:
            done += net.via.get((prev, e), ("", 0.0))[1]
        if net.kind[e] not in LOCAL:
            name = net.name[e]
            a = last.get(name)
            if a and done - a[0] <= window and net.opposite_heading(route[a[1]], e):
                out.append((a[1], i))
            last[name] = (done + net.length[e], i)
        done += net.length[e]
        prev = e
    return out


class Restrictions:
    """Turn restrictions written in OpenStreetMap (file relations.json): 'no U-turn here' and similar."""

    def __init__(self, relations=None):
        self.rules = []                 # (from way, via node, to way, kind)
        for r in (relations or []):
            tags = r.get("tags", {})
            kind = tags.get("restriction")
            mem = {m["role"]: m for m in r.get("members", [])}
            if kind and "from" in mem and "to" in mem and "via" in mem and mem["via"]["type"] == "node":
                self.rules.append((mem["from"]["ref"], mem["via"]["ref"], mem["to"]["ref"], kind))
        self.by_from = {}
        for f, v, t, k in self.rules:
            self.by_from.setdefault(f, []).append((v, t, k))

    @classmethod
    def load(cls, path):
        with open(path, encoding="utf-8") as f:
            return cls(json.load(f)["elements"])

    def banned(self, edge_a, edge_b, node_id):
        """Does the map forbid going from edge_a to edge_b through this junction?"""
        nodes = {int(x) for x in re.findall(r"\d+", node_id)}       # joined junctions list several node numbers
        a, b = way_number(edge_a), way_number(edge_b)
        for via, to, kind in self.by_from.get(a, []):
            if via not in nodes:
                continue
            if kind.startswith("no_") and to == b and (a != b or edge_a.startswith("-") != edge_b.startswith("-")):
                return kind
            if kind.startswith("only_") and to != b:
                return kind
        return None
