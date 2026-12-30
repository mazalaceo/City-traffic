"""
THE CITY MODEL - one morning rush hour (08:00-09:00) for all of Ulaanbaatar.

It answers four questions, in this order:
  1. How many car trips start in each neighbourhood?       (from where people live)
  2. Where do they go?                                     ("gravity": near + attractive wins)
  3. Which way do they drive?                              (everybody takes the fastest route)
  4. How slow does each road get?                          (the fuller, the slower)
Steps 3 and 4 depend on each other, so we repeat them until nobody can save time by
switching route. Traffic engineers call that a "user equilibrium".

Roads slow down by the standard BPR formula:
    time = empty-road time x (1 + alpha x (traffic / capacity)^4)
"""
import csv
import pathlib

import numpy as np
from numba import njit, prange

ROOT = pathlib.Path(__file__).resolve().parent.parent
KX, KY = 74.7, 111.2      # km per degree of longitude / latitude here
CENTRE = (47.9189, 106.9176)      # Sukhbaatar Square
CENTRE_KM = 3.0                   # "the centre" = within 3 km of the square (ASSUMED boundary)


def km_from_centre(points):
    return np.hypot((points[:, 0] - CENTRE[0]) * KY, (points[:, 1] - CENTRE[1]) * KX)


# Cars per hour that one lane can carry. ASSUMED textbook-style values; calibration scales
# all of them together. First number: lane ends at a traffic light. Second: it does not.
CAPACITY = {"trunk": (900, 1600), "primary": (850, 1400), "secondary": (750, 1100), "tertiary": (600, 800)}


def rows(name):
    with open(ROOT / "data" / name, encoding="utf-8") as f:
        return list(csv.DictReader(f))


class City:
    """The road network and the neighbourhoods, ready for fast calculation."""

    def __init__(self):
        L = rows("links.csv")
        self.name = [r["name"] for r in L]
        self.kind = [r["type"].replace("_link", "") for r in L]
        self.length = np.array([float(r["length_m"]) for r in L])
        self.lanes = np.array([max(1, int(r["lanes"])) for r in L], float)
        self.speed = np.array([float(r["speed_kmh"]) for r in L])
        self.signal = np.array([int(r["signal"]) for r in L])
        self.a = np.array([[float(r["lat1"]), float(r["lon1"])] for r in L])   # start of each piece
        self.b = np.array([[float(r["lat2"]), float(r["lon2"])] for r in L])   # end of each piece
        self.shape = [[tuple(map(float, p.split())) for p in r["shape"].split(";")] for r in L]
        self.fnode, self.tnode = [r["from_node"] for r in L], [r["to_node"] for r in L]
        self.turns = [(int(r["from_link"]), int(r["to_link"])) for r in rows("turns.csv")]
        self.is_new = np.zeros(len(L), bool)
        self.closed = np.zeros(len(L), bool)
        Z = rows("zones.csv")
        self.zone = np.array([[float(r["lat"]), float(r["lon"])] for r in Z])
        self.people = np.array([float(r["people"]) for r in Z])
        self.attraction = np.array([float(r["attraction"]) for r in Z])
        # 8 "pizza slices" of the city around the square: 0 = east, then counter-clockwise
        east, north = (self.zone[:, 1] - CENTRE[1]) * KX, (self.zone[:, 0] - CENTRE[0]) * KY
        self.sector = ((np.degrees(np.arctan2(north, east)) % 360) // 45).astype(int) % 8

    def node_positions(self):
        pos = {}
        for i in range(len(self.length)):
            pos.setdefault(self.fnode[i], self.a[i])
            pos.setdefault(self.tnode[i], self.b[i])
        return pos

    # ---- changes you can test -------------------------------------------------
    def nearest_node(self, lat, lon):
        pos = self.node_positions()
        ids = list(pos)
        p = np.array([pos[i] for i in ids])
        d = np.hypot((p[:, 0] - lat) * KY, (p[:, 1] - lon) * KX)
        return ids[d.argmin()], float(d.min())

    def add_road(self, points, lanes=2, speed=60, kind="primary", oneway=False, signals=False):
        """Build a road through `points` [[lat, lon], ...]. Both ends join the nearest junction.
        `lanes` is per direction. Bends in between do NOT connect to roads they cross (like a bridge)."""
        pos = self.node_positions()
        (n1, d1), (n2, d2) = self.nearest_node(*points[0]), self.nearest_node(*points[-1])
        if n1 == n2:
            raise ValueError("both ends of the new road join the same junction")
        if max(d1, d2) > 0.4:
            raise ValueError(f"the road ends {max(d1, d2):.2f} km from any junction in the model (limit 0.4 km)")
        line = [tuple(pos[n1])] + [tuple(p) for p in points[1:-1]] + [tuple(pos[n2])]
        for A, B, pts in [(n1, n2, line), (n2, n1, line[::-1])][:1 if oneway else 2]:
            km = sum(np.hypot((q[0] - p[0]) * KY, (q[1] - p[1]) * KX) for p, q in zip(pts, pts[1:]))
            i = len(self.length)
            self.turns += [(j, i) for j in range(i) if self.tnode[j] == A and self.fnode[j] != B]
            self.turns += [(i, j) for j in range(i) if self.fnode[j] == B and self.tnode[j] != A]
            self.name.append("NEW ROAD"); self.kind.append(kind); self.shape.append(pts)
            self.fnode.append(A); self.tnode.append(B)
            self.length = np.append(self.length, km * 1000)
            self.lanes = np.append(self.lanes, lanes)
            self.speed = np.append(self.speed, speed)
            self.signal = np.append(self.signal, int(signals))
            self.is_new = np.append(self.is_new, True)
            self.closed = np.append(self.closed, False)
            self.a = np.vstack([self.a, pts[0]]); self.b = np.vstack([self.b, pts[-1]])
        return km

    def links_on(self, name=None, box=None):
        """Road pieces whose name contains `name` and/or that lie inside box [lat1, lon1, lat2, lon2]."""
        ok = np.ones(len(self.length), bool)
        if name:
            ok &= np.array([name.lower() in n.lower() for n in self.name])
        if box:
            m = (self.a + self.b) / 2
            ok &= (m[:, 0] >= min(box[0], box[2])) & (m[:, 0] <= max(box[0], box[2]))
            ok &= (m[:, 1] >= min(box[1], box[3])) & (m[:, 1] <= max(box[1], box[3]))
        return np.nonzero(ok)[0]

    # ---- numbers the solver needs --------------------------------------------
    def prepare(self, p):
        """Free-flow time and capacity of every road piece, and the graph to search."""
        centre = km_from_centre((self.a + self.b) / 2) < CENTRE_KM
        cap = np.array([CAPACITY[k][0 if s else 1] for k, s in zip(self.kind, self.signal)], float)
        self.cap = cap * self.lanes * p["capacity"] * np.where(centre, p["centre_cap"], 1.0)
        self.t0 = self.length / (self.speed / 3.6 * np.where(centre, p["speed_in"], p["speed_out"])) + self.signal * p["signal_s"]
        if getattr(self, "graph_size", None) != len(self.length):
            self.build_graph()

    def build_graph(self):
        n, nz = len(self.length), len(self.zone)
        self.graph_size = n
        # graph points: 0..n-1 = road pieces, then one "leave home" and one "arrive" point per zone
        out = [[] for _ in range(n + 2 * nz)]
        for i, j in self.turns:
            if not self.closed[i] and not self.closed[j]:
                out[i].append((j, 0.0))
        for z in range(nz):          # side streets are not in the model: reach the nearest roads at 20 km/h
            # leave home -> the START of a road piece; arrive <- the END of one, so whole pieces are driven
            for ends, leaving in ((self.a, True), (self.b, False)):
                d = np.hypot((ends[:, 0] - self.zone[z, 0]) * KY, (ends[:, 1] - self.zone[z, 1]) * KX)
                d[self.is_new | self.closed] = np.inf          # nobody joins at a new or a closed road
                for i in np.argsort(d)[:8]:
                    sec = d[i] / 20 * 3600
                    if leaving:
                        out[n + z].append((i, sec))
                    else:
                        out[i].append((n + nz + z, sec))
        self.ptr = np.cumsum([0] + [len(o) for o in out]).astype(np.int64)
        self.to = np.array([j for o in out for j, _ in o], np.int64)
        self.extra = np.array([c for o in out for _, c in o])


@njit(cache=True, fastmath=False)
def _tree(src, ptr, to, extra, t, n):
    """Fastest time from one point to everywhere: Dijkstra's algorithm.
    `heap` is a waiting list kept half-sorted so the nearest point is always on top."""
    N = len(ptr) - 1
    dist = np.full(N, np.inf); prev = np.full(N, -1)
    where = np.full(N, -1)                 # position of each point in the heap (-1 = not in it)
    heap = np.empty(N, np.int64); size = 1
    order = np.empty(N, np.int64); k = 0
    heap[0] = src; where[src] = 0; dist[src] = 0.0
    while size > 0:
        u = heap[0]; order[k] = u; k += 1
        size -= 1
        if size > 0:                       # move the last one to the top and let it sink
            x = heap[size]; dx = dist[x]; i = 0
            while True:
                c = 2 * i + 1
                if c >= size:
                    break
                if c + 1 < size and dist[heap[c + 1]] < dist[heap[c]]:
                    c += 1
                if dx <= dist[heap[c]]:
                    break
                heap[i] = heap[c]; where[heap[i]] = i; i = c
            heap[i] = x; where[x] = i
        for e in range(ptr[u], ptr[u + 1]):
            v = to[e]
            nd = dist[u] + extra[e] + (t[v] if v < n else 0.0)
            if nd < dist[v]:
                dist[v] = nd; prev[v] = u
                i = where[v]
                if i < 0:
                    i = size; size += 1
                while i > 0:               # let it rise to its place
                    q = (i - 1) // 2
                    if dist[heap[q]] <= nd:
                        break
                    heap[i] = heap[q]; where[heap[i]] = i; i = q
                heap[i] = v; where[v] = i
    return dist, prev, order[:k]


@njit(parallel=True, cache=True)
def load(od, ptr, to, extra, t, n):
    """Send every trip along its currently fastest route. Returns traffic per road and zone-to-zone times."""
    nz = od.shape[0]
    flow = np.zeros((nz, n)); skim = np.zeros((nz, nz))
    for z in prange(nz):
        dist, prev, order = _tree(n + z, ptr, to, extra, t, n)
        amount = np.zeros(len(dist))
        for q in range(nz):
            skim[z, q] = dist[n + nz + q]
            if q != z and dist[n + nz + q] < np.inf:
                amount[n + nz + q] = od[z, q]
        for k in range(len(order) - 1, 0, -1):       # walk back from far to near, adding up
            u = order[k]
            if amount[u] > 0:
                amount[prev[u]] += amount[u]
        flow[z] = amount[:n]
    total = np.zeros(n)
    for z in range(nz):
        total += flow[z]
    return total, skim


def solve(city, od, p, iters=100, target=0.002, record=None):
    """Find the balance between route choice and congestion. Returns flow, time per road, zone times, gap.
    `gap` = how much total time could still be saved by switching routes (0 = perfectly settled).
    `record` is optional (used only by export_view.py to draw moving cars). Give it an empty dict and
    it is filled with: "times" = road times each round's routes were chosen under, "loads" = the traffic
    of each round, "weights" = each round's share of the final flow (final flow = sum of weight x load).
    With record=None nothing extra happens and the results are exactly the same as before."""
    n = len(city.length)
    time = lambda v: city.t0 * (1 + p["alpha"] * (v / city.cap) ** 4)
    slope = lambda v: city.t0 * p["alpha"] * 4 * v ** 3 / city.cap ** 4
    trips = np.where(od > 0, od, 0)

    def fastest(t):       # everybody on today's fastest route; `side` = time spent on side streets
        y, skim = load(od, city.ptr, city.to, city.extra, t, n)
        total = float((trips * np.where(np.isfinite(skim), skim, 0)).sum())
        return y, skim, total, total - float(y @ t)

    v, _, _, side_v = fastest(city.t0)
    s, gap = None, 1.0
    if record is not None:        # round 0 = everybody on the empty-road routes; it is all of v at the start
        record["times"], record["loads"] = [city.t0.copy()], [v.copy()]
        wv, ws = np.zeros(iters + 1), None      # shares of v and of s, one number per round
        wv[0] = 1.0
    for k in range(iters):
        t = time(v)
        y, skim, total, side_y = fastest(t)
        gap = 1 - total / (float(v @ t) + side_v)
        if gap < target:
            break
        if record is not None:
            record["times"].append(t.copy()); record["loads"].append(y.copy())
        if s is None:
            s, side_s = y, side_y
            if record is not None:
                ws = np.zeros(iters + 1); ws[k + 1] = 1.0
        else:                                         # "conjugate" step: remember the last direction, settles faster
            h, last = slope(v), s - v
            down = float(last @ (h * (y - s)))
            mix = float(np.clip((last @ (h * (y - v))) / down, 0, 0.95)) if down else 0.0
            s, side_s = mix * s + (1 - mix) * y, mix * side_s + (1 - mix) * side_y
            if record is not None:
                ws = mix * ws; ws[k + 1] += 1 - mix
        d, lo, hi = s - v, 0.0, 1.0                   # best mix of old and new routes, found by halving
        ds = side_s - side_v
        for _ in range(18):
            m = (lo + hi) / 2
            lo, hi = (m, hi) if d @ time(v + m * d) + ds < 0 else (lo, m)
        m = (lo + hi) / 2
        v, side_v = v + m * d, side_v + m * ds
        if record is not None:
            wv = (1 - m) * wv + m * ws
        if m > 0.99:
            s = None
    t = time(v)
    if record is not None:
        record["weights"] = wv[:len(record["times"])]
    _, skim, total, _ = fastest(t)
    return v, t, skim, 1 - total / (float(v @ t) + side_v)


def make_od(city, p, skim):
    """Trips between every pair of zones: home -> attractive places, plus a smaller flow the other way."""
    pop = city.people * np.exp(-km_from_centre(city.zone) / p["rate_km"])   # fewer car trips per person far out
    pop = pop * np.array(p.get("home", [1] * 8))[city.sector]            # some parts of town drive more ...
    pop = pop / pop.sum()
    att = city.attraction * np.array(p.get("work", [1] * 8))[city.sector]  # ... or attract more trips
    att = att / att.sum()
    att = 0.75 * att + 0.25 * pop                     # ASSUMED: unmapped shops and jobs exist everywhere
    f = np.exp(-skim / 60 / p["tau_min"])
    np.fill_diagonal(f, 0)
    f[~np.isfinite(skim)] = 0
    m = f * pop[:, None] * att[None, :]
    for _ in range(40):                               # balance so rows and columns add up
        m *= (pop / m.sum(1))[:, None]
        m *= (att / m.sum(0))[None, :]
    return p["trips"] * (0.75 * m + 0.25 * m.T * (f > 0))       # ASSUMED: a quarter of traffic runs the other way


def route_time(city, t, olat, olon, dlat, dlon):
    """Fastest driving time (minutes) between two points at the given road times."""
    n = len(city.length)
    near = lambda pts, la, lo: np.hypot((pts[:, 0] - la) * KY, (pts[:, 1] - lo) * KX)
    end = np.nonzero(near(city.b, dlat, dlon) < 0.08)[0]
    best = np.inf
    for s in np.nonzero(near(city.a, olat, olon) < 0.08)[0]:
        dist = _tree(s, city.ptr, city.to, city.extra, t, n)[0] + t[s]
        best = min(best, dist[end].min() if len(end) else np.inf)
    return best / 60


def junction_inflow(city, v, lat, lon, radius_km):
    """Vehicles per hour entering a junction (everything that crosses into a small circle)."""
    inside = lambda p: np.hypot((p[:, 0] - lat) * KY, (p[:, 1] - lon) * KX) < radius_km
    return float(v[inside(city.b) & ~inside(city.a)].sum())
