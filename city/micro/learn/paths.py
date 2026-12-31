"""Fast route calculations (compiled by numba).

Road times change over the morning, so they are kept in tables: E[slice, road] and T[slice, connection].
A car's clock decides which slice is used when it reaches each road.

Every driver has a small personal taste: road e feels (1 + spread*u) times as long to driver d, where u is a
fixed number between -1 and 1 worked out from (seed, d, e). Same driver, same road -> same feeling every day.
"""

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
def slice_of(t, begin, slice_s, n_slices):
    return min(max(int((t - begin) / slice_s), 0), n_slices - 1)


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
        if right < last and (cost[right], road[right]) < (cost[child], road[child]):
            child = right
        if (value, other) <= (cost[child], road[child]):
            break
        cost[pos], road[pos] = cost[child], road[child]
        pos = child
    cost[pos], road[pos] = value, other
    return edge


@nb.njit(cache=True)
def shortest_paths(origins, dests, drivers, starts, E, T, begin, slice_s, out_start, arc_to, arc_uturn,
                   start_xy, end_xy, vmax, uturn_penalty, spread, seed, banned_roads, ban_uturn):
    """Best route for each (origin road, destination road, start time), at the times in E and T.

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
        self.g, self.begin, self.slice_s = graph, float(begin), float(slice_s)
        self.uturn_penalty, self.seed = float(uturn_penalty), int(seed)

    def times(self, routes, drivers, starts, E, T, spread):
        flat, off = pack(routes)
        g = self.g
        return route_times(flat, off, np.asarray(drivers, np.int64), np.asarray(starts, float), E, T, self.begin,
                           self.slice_s, g.out_start, g.arc_to, g.arc_uturn, self.uturn_penalty, float(spread), self.seed)

    def best(self, origins, dests, drivers, starts, E, T, spread, banned=None, ban_uturn=False):
        g = self.g
        if banned is None:
            banned = np.zeros(g.n_road, np.bool_)
        flat, off, plain, felt = shortest_paths(
            np.asarray(origins, np.int64), np.asarray(dests, np.int64), np.asarray(drivers, np.int64),
            np.asarray(starts, float), E, T, self.begin, self.slice_s, g.out_start, g.arc_to, g.arc_uturn,
            g.start_xy, g.end_xy, g.vmax, self.uturn_penalty, float(spread), self.seed, banned, bool(ban_uturn))
        routes = [flat[off[i]:off[i + 1]].copy() for i in range(len(off) - 1)]
        return routes, plain, felt
