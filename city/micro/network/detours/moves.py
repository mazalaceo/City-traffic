"""Find returns and test a single extra connection at a time."""
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
import math

from scipy.spatial import cKDTree
from shapely import STRtree
from shapely.geometry import Point

from evidence import heading, opposite

GAP = 35.0
CROSS_SPEED = 5.0


@dataclass(frozen=True)
class Move:
    a: int
    b: int
    kind: str
    near: int = -1
    skip_a: float = 0.0   # unused tail of a
    skip_b: float = 0.0   # unused head of b


def limits(net, path):
    main = [i for i, a in enumerate(path) if not net.edges[a].small]
    return (main[0], main[-1]) if main else (len(path), -1)


class Candidates:
    def __init__(self, net):
        self.net = net
        self.out, self.inc = defaultdict(list), defaultdict(list)
        self.main = []
        for i, e in enumerate(net.edges):
            if not e.small:
                self.main.append(i)
                self.inc[e.end].append(i)
                self.out[e.start].append(i)
        self.tree = STRtree([net.edges[i].line for i in self.main])
        nodes = list(net.xy)
        self.nearby = defaultdict(list)
        for i, j in cKDTree(list(net.xy.values())).query_pairs(GAP, output_type="ndarray"):
            self.nearby[nodes[i]].append(nodes[j])
            self.nearby[nodes[j]].append(nodes[i])

    @lru_cache(None)
    def access(self, street, near, leaving):
        """Other main exits at this junction and the closest opposing carriageway."""
        net = self.net
        road = net.edges[near]
        node = road.start if leaving else road.end
        candidates = []
        for far in (self.out if leaving else self.inc)[node]:
            a, b = (street, far) if leaving else (far, street)
            if (a, b) not in net.turns:
                candidates.append(Move(a, b, "turn", near))
        point = Point(net.xy[node])
        pair = []
        for k in self.tree.query(point, predicate="dwithin", distance=GAP):
            far = self.main[k]
            e = net.edges[far]
            if (node in (e.start, e.end) or not road.name or road.name != e.name
                    or not opposite(road, e)):
                continue
            pos = e.position(net.xy[node])
            pair.append((point.distance(e.line), far, pos))
        if pair:
            _, far, pos = min(pair)
            if leaving:
                candidates.append(Move(street, far, "cross", near, skip_b=pos))
            else:
                candidates.append(Move(far, street, "cross", near, skip_a=net.edges[far].length-pos))
        return candidates

    def find(self, path):
        net = self.net
        first, last = limits(net, path)
        moves = {}
        if 0 < first < len(path):
            for m in self.access(path[first-1], path[first], True):
                moves[m.a, m.b] = m
        if 0 <= last < len(path)-1:
            for m in self.access(path[last+1], path[last], False):
                moves[m.a, m.b] = m
        # Match an earlier arrival to a later departure. Require at least
        # 100 m of intervening street for a gap between different nodes.
        seen = {}
        distance = 0
        for i, b in enumerate(path):
            e = net.edges[b]
            for node in (e.start, *self.nearby.get(e.start, ())):
                if node not in seen:
                    continue
                a, before = seen[node]
                same = node == e.start
                if ((a, b) in net.turns or (a, b) in moves or a == b
                        or not same and distance-before < 100):
                    continue
                moves[a, b] = Move(a, b, "turn" if same else "gap")
            distance += e.length
            seen.setdefault(e.end, (b, distance))
        return moves.values()


def observed(net, path, move):
    """Require the same access or return on the route being measured."""
    a, b = move.a, move.b
    if move.near >= 0:
        first, last = limits(net, path)
        if net.edges[a].small:
            return 0 < first < len(path) and path[first-1:first+1] == [a, move.near]
        return 0 <= last < len(path)-1 and path[last:last+2] == [move.near, b]
    if a not in path or b not in path:
        return False
    i, j = path.index(a), path.index(b)
    if j <= i+1:
        return False
    return move.kind == "turn" or sum(net.edges[k].length for k in path[i+1:j]) >= 100


def wrong_way(net, move, hx, hy):
    """Compare the two main-road arrows with the start-to-finish direction."""
    a, b = net.edges[move.a], net.edges[move.b]
    if move.kind == "turn":
        x, y = heading(a)
        u, v = heading(b)
        if x*v - y*u <= 0:  # not a left turn
            return False
    near = net.edges[move.near]
    far = b if a.small else a
    if move.skip_a + move.skip_b >= far.length:
        return False
    x, y = heading(near)
    u, v = heading(far)
    return x*hx + y*hy < 0 < u*hx + v*hy


def connector(net, m):
    a, b = net.edges[m.a], net.edges[m.b]
    return math.dist(a.point(a.length-m.skip_a), b.point(m.skip_b))


def reroute(router, trip, move):
    """Exact one-link query. A fastest route either avoids it or uses it once."""
    net = router.net
    path, start, end = trip
    a, b = move.a, move.b
    if (a, b) in net.turns:
        raise ValueError("already possible")
    ea, eb = net.edges[a], net.edges[b]
    if (a == path[0] and ea.length-move.skip_a < start or
            b == path[-1] and move.skip_b > end):
        return None
    left = router.path(path[0], a, optional=True)
    right = router.path(b, path[-1], optional=True)
    if not left or not right:
        return None
    gap = connector(net, move)
    cost = (net.cost(left) + net.cost(right) +
            round(1e6*((ea.length-move.skip_a)/ea.speed + gap/CROSS_SPEED - move.skip_b/eb.speed)))
    seconds = (net.cost(path) - cost) / 1e6
    if seconds <= 0:
        return None
    metres = net.length(path) - (net.length(left) + net.length(right) + gap - move.skip_a - move.skip_b)
    if metres <= 0:
        return None
    return metres, seconds, left + right, len(left)-1, gap
