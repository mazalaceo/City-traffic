"""Fast route calculations (compiled by numba).

Road times change over the morning, so they are kept in tables: E[slice, road] and T[slice, connection].
A car's clock decides which slice is used when it reaches each road.

Every driver has a small personal taste: road e feels (1 + spread*u) times as long to driver d, where u is a
fixed number between -1 and 1 worked out from (seed, d, e). Same driver, same road -> same feeling every day.
"""

import heapq

import numba as nb
import numpy as np


@nb.njit(cache=True)
def taste(seed, driver, edge, spread):
    """The personal factor for one driver on one road (a repeatable scramble of the three numbers)."""
    if spread == 0.0:
        return 1.0
    x = np.uint64(seed) * np.uint64(0x9E3779B97F4A7C15) ^ np.uint64(driver + 1) * np.uint64(0xBF58476D1CE4E5B9) \
        ^ np.uint64(edge + 1) * np.uint64(0x94D049BB133111EB)
    x ^= x >> np.uint64(30)
    x *= np.uint64(0xBF58476D1CE4E5B9)
    x ^= x >> np.uint64(27)
    x *= np.uint64(0x94D049BB133111EB)
    x ^= x >> np.uint64(31)
    u = float(x >> np.uint64(11)) / 9007199254740992.0          # 0 .. 1
    return 1.0 + spread * (2.0 * u - 1.0)


@nb.njit(cache=True)
def slice_start(begin, width, index):
    """Build the boundary in SUMO milliseconds before converting to seconds."""
    return (round(begin * 1000) + index * round(width * 1000)) / 1000.


@nb.njit(cache=True)
def slice_of(t, begin, slice_s, n_slices):
    s = min(max(int((t - begin) / slice_s), 0), n_slices - 1)
    # Decimal division can put a boundary on the wrong side, e.g. 0.3 / 0.1.
    if slice_s != int(slice_s):
        if s > 0 and t < slice_start(begin, slice_s, s):
            return s - 1
        if s + 1 < n_slices and t >= slice_start(begin, slice_s, s + 1):
            return s + 1
    return s


@nb.njit(cache=True)
def route_times(flat, offsets, drivers, starts, E, T, begin, slice_s, out_start, arc_to, arc_uturn,
                uturn_penalty, spread, seed):
    """For many routes at once: (plain seconds, felt seconds).

    Route i is flat[offsets[i]:offsets[i+1]], driven by drivers[i], starting at clock time starts[i].
    plain = what a stopwatch would say. felt = plain with personal taste and the U-turn penalty."""
    n = len(offsets) - 1
    plain, felt = np.zeros(n), np.zeros(n)
    for i in range(n):
        d, t, f = drivers[i], starts[i], 0.0
        for k in range(offsets[i], offsets[i + 1]):
            e = flat[k]
            s = slice_of(t, begin, slice_s, E.shape[0])
            t += E[s, e]
            f += E[s, e] * taste(seed, d, e, spread)
            if k + 1 < offsets[i + 1]:
                for a in range(out_start[e], out_start[e + 1]):
                    if arc_to[a] == flat[k + 1]:
                        s = slice_of(t, begin, slice_s, E.shape[0])
                        t += T[s, a]
                        f += T[s, a] + (uturn_penalty if arc_uturn[a] else 0.0)
                        break
        plain[i], felt[i] = t - starts[i], f
    return plain, felt


# Keep each road's search data together. A mark of i+1 means queued, -(i+1) means done.
ROAD = np.dtype([("mark", "i8"), ("came", "i8"), ("clock", "f8"), ("felt", "f8"),
                 ("x", "f8"), ("y", "f8"), ("first", "i8"), ("last", "i8")])


@nb.njit(inline="always")
def push(cost, road, size, value, edge):
    """Insert into the queue, cheapest first. Break ties by road number as in heapq."""
    pos = size
    while pos:
        parent = (pos - 1) // 2
        if (cost[parent], road[parent]) <= (value, edge):
            break
        cost[pos], road[pos] = cost[parent], road[parent]
        pos = parent
    cost[pos], road[pos] = value, edge


@nb.njit(inline="always")
def pop(cost, road, size):
    """Remove the cheapest road. Move the last entry down until the order is restored."""
    edge = road[0]
    last = size - 1
    value, other = cost[last], road[last]
    pos = 0
    while 2 * pos + 1 < last:
        child = 2 * pos + 1
        right = child + 1
        if right < last:
            # Add 1 for the right child. Compare road numbers only on a tie.
            if cost[right] == cost[child]:
                child += int(road[right] < road[child])
            else:
                child += int(cost[right] < cost[child])
        if (value, other) <= (cost[child], road[child]):
            break
        cost[pos], road[pos] = cost[child], road[child]
        pos = child
    cost[pos], road[pos] = value, other
    return edge


@nb.njit(cache=True)
def shortest_paths(origins, dests, drivers, starts, E, T, begin, slice_s, out_start, arc_to, arc_uturn,
                   start_xy, end_xy, vmax, uturn_penalty, spread, seed, banned_roads, ban_uturn):
    """Fast candidate for each (origin road, destination road, start time), at the times in E and T.

    Method: A* search (Dijkstra's shortest path, helped by the straight-line distance to the destination).
    banned_roads[road] = True means "may not drive onto it"; ban_uturn forbids turnarounds.
    Returns (flat, offsets, plain seconds, felt seconds); an empty route means "no way found"."""
    n, n_road = len(origins), len(out_start) - 1
    roads = np.empty(n_road, ROAD)
    for e in range(n_road):
        r = roads[e]
        r.mark = 0
        r.x, r.y = end_xy[e, 0], end_xy[e, 1]
        r.first, r.last = out_start[e], out_start[e + 1]
    # Each connection can add at most one entry. Reuse the queue across searches.
    costs = np.empty(len(arc_to) + 1)
    edges = np.empty(len(arc_to) + 1, np.int64)
    flat = nb.typed.List.empty_list(nb.types.int64)
    offsets = np.zeros(n + 1, np.int64)
    plain, felt = np.zeros(n), np.zeros(n)
    # the straight-line guess must never be too high: allow for fast drivers and the lowest taste
    per_metre = (1.0 - spread) / (vmax * 1.5)
    for i in range(n):
        o, goal, d = origins[i], dests[i], drivers[i]
        gx, gy = start_xy[goal, 0], start_xy[goal, 1]
        mark = i + 1
        origin = roads[o]
        origin.felt, origin.clock, origin.mark, origin.came = 0.0, starts[i], mark, -1
        costs[0], edges[0], size = 0.0, o, 1
        found = False
        while size:
            e = pop(costs, edges, size)
            size -= 1
            r = roads[e]
            if r.mark == -mark:
                continue
            r.mark = -mark
            if e == goal:
                found = True
                break
            s = slice_of(r.clock, begin, slice_s, E.shape[0])
            t = r.clock + E[s, e]
            f = r.felt + E[s, e] * taste(seed, d, e, spread)
            s2 = slice_of(t, begin, slice_s, E.shape[0])
            for a in range(r.first, r.last):
                j = arc_to[a]
                dest = roads[j]
                if dest.mark == -mark or banned_roads[j] or (ban_uturn and arc_uturn[a]):
                    continue
                g = f + T[s2, a] + (uturn_penalty if arc_uturn[a] else 0.0)
                if dest.mark != mark or g < dest.felt:
                    dest.felt, dest.clock, dest.came, dest.mark = g, t + T[s2, a], e, mark
                    guess = np.hypot(dest.x - gx, dest.y - gy) * per_metre
                    push(costs, edges, size, g + guess, j)
                    size += 1
        if found:
            s = slice_of(roads[goal].clock, begin, slice_s, E.shape[0])
            plain[i] = roads[goal].clock + E[s, goal] - starts[i]
            felt[i] = roads[goal].felt + E[s, goal] * taste(seed, d, goal, spread)
            back = []
            e = goal
            while e >= 0:
                back.append(e)
                e = roads[e].came
            for k in range(len(back) - 1, -1, -1):
                flat.append(back[k])
        offsets[i + 1] = len(flat)
    out = np.empty(len(flat), np.int64)
    for k in range(len(flat)):
        out[k] = flat[k]
    return out, offsets, plain, felt


# ASSUMED limits. Listing all routes can grow exponentially, even without loops.
EXACT_ROADS = 64
CHECK_DRIVERS = 64
CHECK_STEPS = 500_000


@nb.njit(cache=True)
def last_entry(deadline, times, item, begin, width):
    """Latest possible entry to finish by deadline, allowing a wait before entry."""
    for s in range(slice_of(deadline, begin, width, len(times)), -1, -1):
        t = deadline - times[s, item]
        if s == 0 or t >= slice_start(begin, width, s):
            if s + 1 < len(times):
                # The slice end itself may be too late. Keep it as a safe upper bound.
                t = min(t, slice_start(begin, width, s + 1))
            return t
    return -np.inf


@nb.njit(cache=True)
def deadlines(goal, start, limit, E, T, begin, width, incoming, order, tail):
    """Work backwards from a known finish time. Waiting is allowed only for this bound."""
    latest = np.full(len(incoming) - 1, -np.inf)
    latest[goal] = last_entry(start + limit + 1e-7, E, goal, begin, width)
    # Negative times put the latest deadline first in the queue.
    queue = [(-latest[goal], goal)]
    while queue:
        neg, j = heapq.heappop(queue)
        if -neg < latest[j]:
            continue
        for k in range(incoming[j], incoming[j + 1]):
            a = order[k]
            i = tail[a]
            end = last_entry(-neg, T, a, begin, width)
            t = last_entry(end, E, i, begin, width)
            if t >= start and t > latest[i]:
                latest[i] = t
                heapq.heappush(queue, (-t, i))
    return latest


@nb.njit(cache=True)
def enumerate_paths(origin, goal, driver, start, E, T, begin, width, first, head, uturn,
                    penalty, spread, seed, banned, ban_uturn, latest, limit, budget):
    """Explore simple routes. Never merge two different arrivals at a road."""
    n = len(first) - 1
    route = np.empty(n, np.int64)
    next_arc = np.empty(n, np.int64)
    clock = np.empty(n)
    felt = np.empty(n)
    used = np.zeros(n, np.bool_)
    best = np.empty(0, np.int64)
    depth = 0
    route[0], next_arc[0], clock[0], felt[0] = origin, first[origin], start, 0.
    used[origin] = True
    steps = 0
    while depth >= 0:
        i = route[depth]
        t = clock[depth]
        s = slice_of(t, begin, width, len(E))
        t += E[s, i]
        cost = felt[depth] + E[s, i] * taste(seed, driver, i, spread)
        if i == goal and cost < limit:
            best = route[:depth + 1].copy()
            limit = cost
        a = next_arc[depth]
        if i == goal or cost >= limit or a == first[i + 1]:
            used[i] = False
            depth -= 1
            continue
        steps += 1
        if budget and steps > budget:
            return best, limit, False
        next_arc[depth] += 1
        j = head[a]
        if used[j] or banned[j] or (ban_uturn and uturn[a]):
            continue
        turn = T[slice_of(t, begin, width, len(T)), a]
        if t + turn > latest[j]:
            continue
        depth += 1
        route[depth], next_arc[depth] = j, first[j]
        clock[depth] = t + turn
        felt[depth] = cost + (turn + (penalty if uturn[a] else 0.))
        used[j] = True
    return best, limit, True


def pack(routes):
    """List of routes -> (one long array, where each route starts)."""
    offsets = np.zeros(len(routes) + 1, np.int64)
    if len(routes):
        np.cumsum([len(r) for r in routes], out=offsets[1:])
    flat = np.concatenate(routes).astype(np.int64) if len(routes) else np.zeros(0, np.int64)
    return flat, offsets


class Router:
    """Holds the map and the settings so callers only pass what changes."""

    def __init__(self, graph, begin, slice_s, uturn_penalty, seed):
        self.exact = graph.n_road <= EXACT_ROADS
        self.g, self.begin, self.slice_s = graph, float(begin), float(slice_s)
        self.uturn_penalty, self.seed = float(uturn_penalty), int(seed)

    def times(self, routes, drivers, starts, E, T, spread):
        flat, off = pack(routes)
        g = self.g
        return route_times(flat, off, np.asarray(drivers, np.int64), np.asarray(starts, float), E, T, self.begin,
                           self.slice_s, g.out_start, g.arc_to, g.arc_uturn, self.uturn_penalty, float(spread), self.seed)

    def candidate(self, origins, dests, drivers, starts, E, T, spread, banned=None, ban_uturn=False):
        """Fast proposal for driver choice. It can miss a faster route."""
        g = self.g
        if banned is None:
            banned = np.zeros(g.n_road, np.bool_)
        flat, off, plain, felt = shortest_paths(
            np.asarray(origins, np.int64), np.asarray(dests, np.int64), np.asarray(drivers, np.int64),
            np.asarray(starts, float), E, T, self.begin, self.slice_s, g.out_start, g.arc_to, g.arc_uturn,
            g.start_xy, g.end_xy, g.vmax, self.uturn_penalty, float(spread), self.seed, banned, bool(ban_uturn))
        routes = [flat[off[i]:off[i + 1]].copy() for i in range(len(off) - 1)]
        return routes, plain, felt

    def best(self, origins, dests, drivers, starts, E, T, spread, banned=None, ban_uturn=False):
        """Exact on small maps. Use check_sample to measure error on larger ones."""
        g = self.g
        if banned is None:
            banned = np.zeros(g.n_road, np.bool_)
        routes, plain, felt = self.candidate(origins, dests, drivers, starts, E, T, spread, banned, ban_uturn)
        if self.exact:
            # The fast route supplies an upper bound and breaks ties as before.
            latest = np.full(g.n_road, np.inf)
            for i, route in enumerate(routes):
                if not len(route):
                    continue
                better, cost, _ = enumerate_paths(
                    origins[i], dests[i], drivers[i], starts[i], E, T, self.begin, self.slice_s,
                    g.out_start, g.arc_to, g.arc_uturn, self.uturn_penalty, float(spread), self.seed,
                    banned, ban_uturn, latest, felt[i], 0)
                if len(better):
                    routes[i], felt[i] = better, cost
                    plain[i] = self.times([better], [drivers[i]], [starts[i]], E, T, spread)[0][0]
        return routes, plain, felt

    def check_sample(self, origins, dests, drivers, starts, E, T, fast):
        """Driving seconds lost by fast search, on a fixed sample of the gap sample."""
        g = self.g
        if self.exact:
            return dict(method="exact")
        order = np.argsort(g.arc_to)
        incoming = np.searchsorted(g.arc_to[order], np.arange(g.n_road + 1))
        tail = np.repeat(np.arange(g.n_road), np.diff(g.out_start))
        banned = np.zeros(g.n_road, bool)
        rng = np.random.default_rng([self.seed, 8])
        sample = rng.choice(len(drivers), min(CHECK_DRIVERS, len(drivers)), replace=False)
        errors = []
        for i in sample:
            latest = deadlines(dests[i], starts[i], fast[i], E, T, self.begin, self.slice_s,
                               incoming, order, tail)
            _, best, complete = enumerate_paths(
                origins[i], dests[i], drivers[i], starts[i], E, T, self.begin, self.slice_s,
                g.out_start, g.arc_to, g.arc_uturn, 0., 0., self.seed, banned, False,
                latest, fast[i], CHECK_STEPS)
            if complete:
                errors.append(float(fast[i] - best))
        return dict(method="approximate", checked=len(errors), unresolved=len(sample) - len(errors),
                    misses=sum(x > 1e-8 for x in errors),
                    mean_s=round(sum(errors) / len(errors), 6) if errors else None,
                    max_s=round(max(errors), 6) if errors else None)
