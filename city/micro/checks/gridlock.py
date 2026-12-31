"""False gridlock: a ring of standing cars, each waiting for the next one, so nobody can ever move.

Every 10 s each standing car points at ONE car: the nearest standing car met anywhere along the rest of its own
path through the junction (its lane, the inside of the junction), or the car filling the road it wants to leave
by. At the end a 300 s circle or a 300 s standing jam with gradual replacements is a fault.

Blind spot: a car waiting to change lane next to a car in another lane is not linked to it.
"""
import bisect
import math

import runfiles
from netfile import HALF_WIDTHS, Net, along, junction_of_lane
from runfiles import Missing, result

STANDING = 0.1      # m/s, SUMO's own waiting limit
CAR_LEN = 5.0       # m, SUMO's default car (ASSUMED for every car)
NEED_SPACE = 7.5    # m, car plus gap needed to leave the junction (ASSUMED)
EVERY = 10          # s between looks
LASTING = 300       # s a ring must last
MOVED = 2.0         # m, same standing place as stuck.py (ASSUMED)


def body(car):
    """Points from the front of a car to 5 m behind it (angle: 0 = north, clockwise)."""
    a = math.radians(car["angle"])
    return [(car["x"] - d * math.sin(a), car["y"] - d * math.cos(a)) for d in (0, 1.25, 2.5, 3.75, CAR_LEN)]


def strongly_connected(graph):
    """Groups of 2+ cars that wait for each other in a circle (Tarjan's method, without recursion)."""
    index, low, stack, on, out, n = {}, {}, [], set(), [], 0
    for root in graph:
        if root in index:
            continue
        todo = [(root, iter(graph.get(root, ())))]
        index[root] = low[root] = n
        n += 1
        stack.append(root)
        on.add(root)
        while todo:
            v, it = todo[-1]
            w = next(it, None)
            if w is None:
                todo.pop()
                if todo:
                    low[todo[-1][0]] = min(low[todo[-1][0]], low[v])
                if low[v] == index[v]:
                    group = []
                    while True:
                        u = stack.pop()
                        on.discard(u)
                        group.append(u)
                        if u == v:
                            break
                    if len(group) > 1:
                        out.append(group)
            elif w not in index:
                index[w] = low[w] = n
                n += 1
                stack.append(w)
                on.add(w)
                todo.append((w, iter(graph.get(w, ()))))
            elif w in on:
                low[v] = min(low[v], index[w])
    return out


class Paths:
    """What lies ahead of a car."""
    def __init__(self, net):
        self.net = net
        self.shapes = {}
        self.memory, self.joined = {}, {}    # see covered()
        self.now, self.answers = None, {}    # see hits_on()
        self.distances = {}                  # lane -> how far along it each of its points is
        self.onward = {}                     # (lane, next road) -> lanes through the junction and out
        self.by_road = {}                    # (road, next road) -> the same, from any lane of the road
        self.through = {}                    # internal lane -> lanes after it
        self.near = {}                       # junction -> lanes inside it or leading out of it
        for k in net.links:
            if k["crossing"]:
                continue
            path = k["chain"] + [k["to_lane"]]
            self.onward.setdefault((k["from_lane"], k["to"]), path)
            self.by_road.setdefault((k["frm"], k["to"]), path)
            for i, lane in enumerate(k["chain"]):
                self.through[lane] = path[i + 1:]
        for lane in net.lanes:
            if lane.startswith(":"):
                self.near.setdefault(junction_of_lane(lane), set()).add(lane)
        for k in net.links:
            self.near.setdefault(k["junction"], set()).add(k["to_lane"])

    def points(self, lane):
        if lane not in self.shapes:
            self.shapes[lane] = along(self.net.lanes[lane]["shape"])
        return self.shapes[lane]

    def covered(self, way, car):
        """Numbers of the points along `way` (a row of lanes) that this car's body covers.  Remembered."""
        key = (way, car["x"], car["y"], car["angle"])
        if key not in self.memory:
            pts = body(car)
            left, right = min(p for p, _ in pts) - HALF_WIDTHS, max(p for p, _ in pts) + HALF_WIDTHS
            low, high = min(q for _, q in pts) - HALF_WIDTHS, max(q for _, q in pts) + HALF_WIDTHS
            if way not in self.joined:
                self.joined[way] = [(x, y) for lane in way for _, x, y in self.points(lane)]
            self.memory[key] = [n for n, (x, y) in enumerate(self.joined[way])
                                if left <= x <= right and low <= y <= high
                                and any(math.hypot(x - p, y - q) < HALF_WIDTHS for p, q in pts)]
        return self.memory[key]

    def hits_on(self, way, junction, look, cars, standing_on):
        """[(point number, rank, car)] of all standing cars on this way, in order along it.

        Every car queued on the same way asks the same question, so the answer is kept for this one look."""
        if standing_on is not self.now:
            self.now, self.answers = standing_on, {}
        if (way, junction) not in self.answers:
            others = [u for lane in look for u in standing_on.get(lane, ())]
            self.answers[(way, junction)] = sorted(
                (n, rank, u) for rank, u in enumerate(others) for n in self.covered(way, cars[u]))
        return self.answers[(way, junction)]

    def ahead(self, car, route, i):
        """(lanes on the way through the next junction, the lane the car wants to leave by, road number)."""
        lane = car["lane"]
        if lane.startswith(":"):
            rest = self.through.get(lane, [])
            return [lane] + rest[:-1], rest[-1] if rest else None, i + 1
        edge = self.net.lanes[lane]["edge"]
        if i + 1 >= len(route) or route[i] != edge:
            return [lane], None, i
        path = self.onward.get((lane, route[i + 1])) or self.by_road.get((edge, route[i + 1]))
        if not path:
            return [lane], None, i
        return [lane] + path[:-1], path[-1], i + 1

    def blocker(self, v, cars, standing_on, route, i):
        """The one standing car that car v is waiting for, or None."""
        car = cars[v]
        way, leave_by, j = self.ahead(car, route, i)
        junction = None
        for lane in way + [leave_by]:
            if lane and lane.startswith(":"):
                junction = junction_of_lane(lane)
                break
        look = set(way) | self.near.get(junction, set())
        # the first point of the way, from the car's own place on, that another standing car covers
        hits = self.hits_on(tuple(way), junction, look, cars, standing_on)
        if hits:
            if way[0] not in self.distances:
                self.distances[way[0]] = [s for s, _, _ in self.points(way[0])]
            start = bisect.bisect_left(self.distances[way[0]], car["pos"])
            for k in range(bisect.bisect_left(hits, (start,)), len(hits)):
                if hits[k][2] != v:
                    return hits[k][2]
        # nothing on the way: is the road out full?  Short pieces are followed until there is room for one car
        room, lane = 0.0, leave_by
        for _ in range(8):
            if lane is None:
                return None
            here = [u for u in standing_on.get(lane, ()) if u != v]
            if here:
                last = min(here, key=lambda u: cars[u]["pos"])
                return last if room + cars[last]["pos"] - CAR_LEN < NEED_SPACE else None
            room += self.net.lanes[lane]["length"]
            if room >= NEED_SPACE:
                return None
            if lane.startswith(":"):
                rest = self.through.get(lane, [])
                lane = rest[0] if rest else None
            else:
                if j + 1 >= len(route):
                    return None
                path = self.onward.get((lane, route[j + 1]))
                lane = path[0] if path else None
                j += 1
        return None


def find_rings(net, snapshots, routes):
    """snapshots: (second, {car: state}) every 10 s.  routes: {car: [roads]}.

    Returns (rings still there at the end, longest time any ring lasted)."""
    paths = Paths(net)
    cursor, since, places = {}, {}, {}
    longest, active, previous = 0, [], None
    for t, cars in snapshots:
        if previous is not None and t - previous != EVERY:
            since, places = {}, {}
        previous = t
        standing_on = {}
        for v, c in cars.items():
            if c["speed"] < STANDING:
                standing_on.setdefault(c["lane"], []).append(v)
        for v, c in cars.items():                       # how far along its route is each car
            if not c["lane"].startswith(":"):
                route, i = routes.get(v, []), cursor.get(v, 0)
                edge = net.lanes[c["lane"]]["edge"]
                if edge in route[i:]:
                    cursor[v] = route.index(edge, i)
        graph = {}
        for ids in standing_on.values():
            for v in ids:
                u = paths.blocker(v, cars, standing_on, routes.get(v, []), cursor.get(v, 0))
                graph[v] = [u] if u else []
        circles, jams, active = {}, {}, []
        groups = strongly_connected(graph)
        old_cars = {v for group in places for v in group}
        new_cars = {v for group in groups for v in group}
        for group in groups:
            circle = frozenset((v, graph[v][0]) for v in group)
            circles[circle] = since.get(circle, t)
            seconds = t - circles[circle]
            longest = max(longest, seconds)

            # A place can survive one replacement. Do not join two different queues.
            members = frozenset(group)
            positions = {v: (cars[v]["lane"], cars[v]["pos"]) for v in members}
            matches = []
            for old, (start, anchors) in places.items():
                gained, lost = members - old, old - members
                if len(gained) > 1 or len(lost) > 1 or gained & old_cars or lost & new_cars:
                    continue
                # A replacement takes the old car's place. Keep that original position.
                previous_places = {v: anchors[v] for v in members & old}
                if gained and lost:
                    previous_places[next(iter(gained))] = anchors[next(iter(lost))]
                if all(positions[v][0] == lane and abs(positions[v][1] - pos) <= MOVED
                       for v, (lane, pos) in previous_places.items()):
                    matches.append((start, positions | previous_places))
            jams[members] = matches[0] if len(matches) == 1 else (t, positions)
            start = jams[members][0]
            if seconds >= LASTING or t - start >= LASTING:
                active.append((members, seconds, t - start))
        since, places = circles, jams

    rings = []
    for group, seconds, place_seconds in active:
        lanes = {v: cars[v]["lane"] for v in group}

        def junction(lane):
            return junction_of_lane(lane) if lane.startswith(":") else net.edges[net.lanes[lane]["edge"]]["to"]
        where = {junction(l) for l in lanes.values()}
        kind = "junction" if len(where) == 1 and any(l.startswith(":") for l in lanes.values()) else "queue"
        rings.append(dict(kind=kind, cars=len(group), seconds=seconds, place_seconds=place_seconds,
                          junctions=sorted(where), members=lanes))
    return rings, longest


def check_gridlock(run_dir, net, route_files):
    try:
        net = net if isinstance(net, Net) else Net(net)
        steps = runfiles.summary(run_dir)
        # planned roads from the route file, replaced by the roads really driven
        routes = {v: e for v, (_, e) in runfiles.routes(route_files).items() if e}
        path = runfiles.find(run_dir, "vehroutes.xml")
        routes.update(runfiles.driven_routes(run_dir))
        complete = runfiles.options_used(path).get("vehroute-output.write-unfinished") == "true"
        first, last, unknown = None, None, set()

        def counted():
            nonlocal first, last
            for t, cars in runfiles.checked_frames(run_dir, steps, EVERY):
                first = t if first is None else first
                last = t
                unknown.update(v for v in cars if v not in routes)
                yield t, cars
        rings, longest = find_rings(net, counted(), routes)
    except Missing as why:
        return result("gridlock", "INCONCLUSIVE", [str(why)])
    teleports = int(steps[-1].get("teleports", 0))
    lines = [f"{len(rings)} rings of standing cars at the end; longest any ring lasted {longest:.0f} s"]
    for r in rings[:10]:
        lines.append(f"  {r['kind']} ring: {r['cars']} cars, same circle {r['seconds']:.0f} s, "
                     f"jam at this place {r['place_seconds']:.0f} s at {r['junctions']}")
    data = dict(rings=rings, longest=longest)
    if rings:
        return result("gridlock", "FAIL", lines, data)
    if teleports:
        lines.append(f"{teleports} teleports: SUMO lifts stuck cars away, so rings may be hidden. Run with teleport -1")
        return result("gridlock", "INCONCLUSIVE", lines, data)
    if unknown or not complete:
        lines.append("the roads of some stuck cars may be unknown (need --vehroute-output.write-unfinished true)")
        return result("gridlock", "INCONCLUSIVE", lines, data)
    if first is None or last - first < LASTING:
        lines.append(f"the run or its position file is too short to hold a ring for {LASTING} s")
        return result("gridlock", "INCONCLUSIVE", lines, data)
    return result("gridlock", "PASS", lines, data)
