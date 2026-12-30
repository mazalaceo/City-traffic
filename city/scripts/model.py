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
        Z = rows("zones.csv")
        self.zone = np.array([[float(r["lat"]), float(r["lon"])] for r in Z])
        self.people = np.array([float(r["people"]) for r in Z])
        self.attraction = np.array([float(r["attraction"]) for r in Z])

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
        n, nz = len(self.length), len(self.zone)
        cap = np.array([CAPACITY[k][0 if s else 1] for k, s in zip(self.kind, self.signal)], float)
        self.cap = cap * self.lanes * p["capacity"]
        self.t0 = self.length / (self.speed / 3.6 * p["speed"]) + self.signal * p["signal_s"]
        # graph points: 0..n-1 = road pieces, then one "leave home" and one "arrive" point per zone
        out = [[] for _ in range(n + 2 * nz)]
        for i, j in self.turns:
            out[i].append((j, 0.0))
        mid = (self.a + self.b) / 2
        for z in range(nz):          # side streets are not in the model: reach the 6 nearest roads at 20 km/h
            d = np.hypot((mid[:, 0] - self.zone[z, 0]) * KY, (mid[:, 1] - self.zone[z, 1]) * KX)
            d[self.is_new] = np.inf
            for i in np.argsort(d)[:6]:
                sec = d[i] / 20 * 3600
                out[n + z].append((i, sec))
                out[i].append((n + nz + z, sec))
        self.ptr = np.cumsum([0] + [len(o) for o in out]).astype(np.int64)
        self.to = np.array([j for o in out for j, _ in o], np.int64)
        self.extra = np.array([c for o in out for _, c in o])


@njit(cache=True)
def _tree(src, ptr, to, extra, t, n):
    """Fastest time from one point to everywhere (Dijkstra's algorithm with a binary heap)."""
    N = len(ptr) - 1
    dist = np.full(N, np.inf); prev = np.full(N, -1); done = np.zeros(N, np.bool_)
    order = np.empty(N, np.int64); k = 0
    heap = [(0.0, src)]; dist[src] = 0.0
    import_heap = heap
    while len(import_heap) > 0:
        d, u = _pop(import_heap)
        if done[u]:
            continue
        done[u] = True; order[k] = u; k += 1
        for e in range(ptr[u], ptr[u + 1]):
            v = to[e]
            nd = d + extra[e] + (t[v] if v < n else 0.0)
            if nd < dist[v]:
                dist[v] = nd; prev[v] = u
                _push(import_heap, (nd, v))
    return dist, prev, order[:k]


@njit(cache=True)
def _push(h, x):
    h.append(x); i = len(h) - 1
    while i > 0:
        p = (i - 1) // 2
        if h[p][0] <= h[i][0]:
            break
        h[p], h[i] = h[i], h[p]; i = p


@njit(cache=True)
def _pop(h):
    top = h[0]; last = h.pop()
    if len(h) > 0:
        h[0] = last; i = 0
        while True:
            c = 2 * i + 1
            if c >= len(h):
                break
            if c + 1 < len(h) and h[c + 1][0] < h[c][0]:
                c += 1
            if h[i][0] <= h[c][0]:
                break
            h[i], h[c] = h[c], h[i]; i = c
    return top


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


def solve(city, od, p, iters=60, start=None):
    """Find the balance between route choice and congestion. Returns flow, time per road, zone times, gap."""
    n = len(city.length)
    time = lambda v: city.t0 * (1 + p["alpha"] * (v / city.cap) ** 4)
    v = start if start is not None else load(od, city.ptr, city.to, city.extra, city.t0, n)[0]
    gap = 1.0
    for _ in range(iters):
        t = time(v)
        y, skim = load(od, city.ptr, city.to, city.extra, t, n)
        gap = float((v @ t - y @ t) / (v @ t))        # 0 = nobody can save time by switching
        if gap < 0.002:
            break
        d, lo, hi = y - v, 0.0, 1.0                   # Frank-Wolfe: best mix of old and new routes
        for _ in range(18):
            m = (lo + hi) / 2
            lo, hi = (m, hi) if d @ time(v + m * d) < 0 else (lo, m)
        v = v + (lo + hi) / 2 * d
    t = time(v)
    return v, t, load(od, city.ptr, city.to, city.extra, t, n)[1], gap


def make_od(city, p, skim):
    """Trips between every pair of zones: home -> attractive places, plus a smaller flow the other way."""
    pop = city.people / city.people.sum()
    att = city.attraction / city.attraction.sum()
    att = 0.75 * att + 0.25 * pop                     # unmapped shops and jobs exist everywhere
    f = np.exp(-skim / 60 / p["tau_min"])
    np.fill_diagonal(f, 0)
    f[~np.isfinite(skim)] = 0
    m = f * pop[:, None] * att[None, :]
    for _ in range(40):                               # balance so rows and columns add up
        m *= (pop / m.sum(1))[:, None]
        m *= (att / m.sum(0))[None, :]
    return p["trips"] * (0.75 * m + 0.25 * m.T)       # ASSUMED: a quarter of traffic runs the other way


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
