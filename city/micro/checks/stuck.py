"""Stuck cars: a car at the FRONT of a queue that never gets going.

A long queue that still moves is a result, not a fault.  A queue whose front never moves is a fault (FAIL).
A car is followed every 10 s.  It "stands" while it has not moved more than 2 m.  Standing longer than the limit
counts as long.  The limit is tied to the signal cycle (PROVISIONAL, ASSUMED): 3 cycles, at least 300 s.

At the end of the run every long-standing car is traced to the head of its queue: the car it waits for, then the
car that one waits for, and so on, until a car with nobody to wait for, or a circle.
A LANE-SWAP LOCK is a circle where each car stands beside the other in the lane the other one needs.

A long wait that ENDED (the car moved again) is only an ALERT, even if its light was green and the road out free.
"""
import collections

import runfiles
from gridlock import STANDING, Paths
from netfile import Net, open_text
from overlaps import car_sizes, place_of
from runfiles import Missing, result

EVERY = 10              # s between looks
MOVED = 2.0             # m; less than this is still the same place (ASSUMED)
CYCLES = 3              # a long wait is this many signal cycles (ASSUMED, provisional)
AT_LEAST = 300          # s, and never less than this (ASSUMED, provisional)
NO_LIGHT_CYCLE = 120    # s, used when there is no light at all (ASSUMED)
LEADER = 7.5            # m; a standing car this close ahead in the same lane is what you wait for (ASSUMED)
GAP = 2.5               # m, SUMO's usual gap; a car needs this much around it to slide in (ASSUMED)
SHORT = 15.0            # m; a road this short leaves no room to change lane, so look one road further (ASSUMED)


def longest_cycle(net, used):
    """Seconds of the longest signal cycle of the run.  Programs in the add-on files replace those in the net."""
    cycles = {p["tl"]: sum(ph["duration"] for ph in p["phases"]) for p in net.programs}
    for name in filter(None, used.get("additional-files", "").split(",")):
        try:
            with open_text(name) as f:
                root = runfiles.ET.parse(f).getroot()
        except OSError:
            continue
        for t in root.iter("tlLogic"):
            cycles[t.get("id")] = sum(float(p.get("duration")) for p in t.findall("phase"))
    return max(cycles.values(), default=NO_LIGHT_CYCLE)


def driven(run_dir):
    """{car: (roads, second it left each road)}.  A car still on the way has fewer times than roads."""
    out = {}
    for el in runfiles.rows(runfiles.find(run_dir, "vehroutes.xml"), "vehicle"):
        found = el.findall("route") or el.findall("routeDistribution/route")
        if found:
            times = [float(x) for x in found[-1].get("exitTimes", "").split()]
            depart = float(el.get("depart", -1))
            out[el.get("id")] = (found[-1].get("edges").split(), times, depart if depart >= 0 else None)
    return out


class Road:
    """What one car is waiting for, at one look."""
    def __init__(self, net, size):
        self.net, self.size, self.paths = net, size, Paths(net)
        self.links = collections.defaultdict(list)              # (lane, next road) -> links
        self.turns = collections.defaultdict(set)              # (road, next road) -> {(lane number, lane number)}
        self.length = {l["edge"]: l["length"] for l in net.lanes.values()}
        self.inside = {}                                        # lane inside a junction -> its link
        for k in net.links:
            if not k["crossing"]:
                self.links[(k["from_lane"], k["to"])].append(k)
                self.turns[(k["frm"], k["to"])].add((net.lanes[k["from_lane"]]["index"],
                                                     net.lanes[k["to_lane"]]["index"]))
                for lane in k["chain"]:
                    self.inside[lane] = k

    def next_road(self, lane, route, i):
        """(this road, the next road) for a car on a normal lane, or (road, None)."""
        edge = self.net.lanes[lane]["edge"]
        return edge, route[i + 1] if i + 1 < len(route) and route[i] == edge else None

    def wrong_lane(self, lane, route, i):
        """Lane numbers the car would have to be in, if its own lane does not lead on.  Else empty."""
        if lane.startswith(":"):
            return set()
        if self.next_road(lane, route, i)[1] is None:
            return set()
        wanted = self.good_lanes(route, i)
        return set() if self.net.lanes[lane]["index"] in wanted else wanted

    def good_lanes(self, route, i):
        """Lane numbers on road route[i] from which the car can go on without having to change lane."""
        turns = self.turns.get((route[i], route[i + 1]), set())
        if self.length.get(route[i + 1], 0) < SHORT and i + 2 < len(route):
            onward = self.good_lanes(route, i + 1)
            through = {a for a, b in turns if b in onward}
            if through:
                return through
        return {a for a, _ in turns}

    def beside(self, v, wanted, cars, standing_on):
        """The standing car next to v in the lane v has to move into, or None."""
        car = cars[v]
        mine = self.net.lanes[car["lane"]]["index"]
        towards = min(wanted, key=lambda n: abs(n - mine))
        lane = "%s_%d" % (self.net.lanes[car["lane"]]["edge"], mine + (1 if towards > mine else -1))
        back, front = car["pos"] - self.size(v)[0] - GAP, car["pos"] + GAP
        near = [u for u in standing_on.get(lane, ())
                if cars[u]["pos"] > back and cars[u]["pos"] - self.size(u)[0] < front]
        return min(near, key=lambda u: abs(cars[u]["pos"] - car["pos"])) if near else None

    def waits_for(self, v, cars, standing_on, route, i):
        """(the car v waits for or None, True if that is because v needs its lane)."""
        car = cars[v]
        ahead = [u for u in standing_on.get(car["lane"], ())
                 if u != v and 0 < cars[u]["pos"] - car["pos"] <= self.size(u)[0] + LEADER]
        if ahead:
            return min(ahead, key=lambda u: cars[u]["pos"]), False
        wanted = self.wrong_lane(car["lane"], route, i)
        if wanted:
            other = self.beside(v, wanted, cars, standing_on)
            return other, other is not None
        return self.paths.blocker(v, cars, standing_on, route, i), False

    def link_of(self, lane, route, i):
        if lane.startswith(":"):
            return self.inside.get(lane)
        found = self.links.get((lane, self.next_road(lane, route, i)[1]))
        return found[0] if found else None

    def uncertain_link(self, lane, route, i, state):
        """Report only. A missing signal sample or an ambiguous turn cannot prove red."""
        if lane.startswith(":"):
            return False
        links = self.links.get((lane, self.next_road(lane, route, i)[1]), [])
        if len(links) != 1:
            return True
        link = links[0]
        if not link["tl"]:
            return False
        index = link["li"]
        return state.get(link["tl"], "")[index:index + 1] not in ("G", "g", "r")

    def full_exit(self, v, cars, on_lane, route, i):
        """Look past pieces too short to store this car. Only follow a unique path."""
        lane = cars[v]["lane"]
        if self.net.lanes[lane]["length"] - cars[v]["pos"] > LEADER:
            return None
        need = self.size(v)[0] + GAP
        if lane.startswith(":"):
            link = self.inside.get(lane)
            if not link or i + 1 >= len(route) or link["to"] != route[i + 1]:
                return None
            lane = link["from_lane"]
        while i + 1 < len(route) and self.net.lanes[lane]["edge"] == route[i]:
            links = self.links.get((lane, route[i + 1]), [])
            if len(links) != 1:
                return None
            link = links[0]
            # Do not look past traffic in the junction.
            if any(u != v for part in link["chain"] for u in on_lane.get(part, ())):
                return None
            lane = link["to_lane"]
            here = on_lane.get(lane, ())
            if here:
                tail = min(here, key=lambda u: cars[u]["pos"])
                room = cars[tail]["pos"] - self.size(tail)[0]
                return tail if tail != v and room < need and cars[tail]["speed"] < STANDING else None
            if self.net.lanes[lane]["length"] >= need:
                return None
            i += 1
        return None

    def reason(self, v, cars, route, i, blocker, state, on_lane):
        """Why the front car v stands, as far as it can be known.  on_lane = {lane: all cars on it}."""
        lane, pos = cars[v]["lane"], cars[v]["pos"]
        if self.wrong_lane(lane, route, i):
            return "needs another lane"
        if any(u != v and 0 < cars[u]["pos"] - pos <= self.size(u)[0] + LEADER for u in on_lane.get(lane, ())):
            return "behind a car that does move"             # a creeping queue, not its front
        if blocker is not None:
            same = cars[blocker]["lane"] == lane
            return "behind a car that does move" if same else "way out full"
        link = self.link_of(lane, route, i)
        if link is None:
            return "unknown"
        if lane.startswith(":") or not link["tl"]:
            table = self.net.junctions.get(link["junction"], {}).get("requests", {})
            yields = link["request"] in table and table[link["request"]][1]
            return "waits on a give-way" if yields else "unknown"
        letter = state.get(link["tl"], "")[link["li"]:link["li"] + 1]
        if letter == "g":
            return "waits on a give-way"
        if letter == "G":
            return "unknown: green with priority and nothing seen in the way"
        return "red"


def green_seconds(lights, link, start, end):
    """(seconds of green, number of separate greens) the link had between two moments."""
    seconds, greens, on, last = 0.0, 0, False, start
    for t, state in lights:
        if t < start or t > end:
            continue
        now = state.get(link["tl"], "")[link["li"]:link["li"] + 1] in ("G", "g")
        if now:
            seconds += t - last
            greens += not on
        on, last = now, t
    return seconds, greens


def main_reason(counts):
    """The most common reason; 'red' only if nothing else was ever seen."""
    other = {k: n for k, n in counts.items() if k != "red"}
    return max(other, key=other.get) if other else ("red" if counts else "unknown")


def circle_from(v, graph, allowed):
    """Follow who-waits-for-whom from v among the `allowed` cars.  Returns the head: one car, or a circle."""
    path = [v]
    while True:
        u = graph.get(path[-1], (None, False))[0]
        if u is None or u not in allowed:
            return [path[-1]]
        if u in path:
            return path[path.index(u):]
        path.append(u)


def explain_queue(start, road, graph, cars, on_lane, routes, cursor, state, original):
    """Extra evidence for an unknown head. Never add these links to the verdict graph."""
    path = {}
    v = start
    while v not in path:
        path[v] = len(path)
        u = graph[v][0]
        lane = cars[v]["lane"]
        route, i = routes.get(v, ([],))[0], cursor.get(v, 0)
        if u is not None and cars[u]["lane"] == lane:
            # The ring check searches the entire path. A queue needs a close leader.
            room = cars[u]["pos"] - road.size(u)[0] - cars[v]["pos"]
            if room >= road.size(v)[0] + GAP or cars[u]["speed"] >= STANDING:
                return f"way out full: queue ends at {v} (unknown)"
        elif road.uncertain_link(lane, route, i, state):
            return original if v == start else f"way out full: queue ends at {v} (unknown)"
        elif u is None:
            # The downstream car may have only just stopped. Use this same snapshot.
            why = original if v == start else road.reason(v, cars, route, i, None, state, on_lane)
            if not why.startswith("unknown"):
                return f"way out full: {v} ({why})"
            u = road.full_exit(v, cars, on_lane, route, i)
            if u is None:
                return original if v == start else f"way out full: queue ends at {v} ({why})"
        elif cars[u]["speed"] >= STANDING:
            return f"way out full: queue ends at {v} (unknown)"
        v = u
    circle = list(path)[path[v]:]
    return "way out full: circle of cars " + ", ".join(circle)


def find_stuck(net, frames, routes, size, lights, limit):
    """frames: (second, {car: state}) every 10 s.  routes: {car: (roads, exit times, depart)}.

    Returns dict(groups, ended, queue, first, last)."""
    road = Road(net, size)
    light_at = dict(lights)
    cursor, anchor, seen, reasons = {}, {}, {}, collections.defaultdict(collections.Counter)
    watched = collections.Counter()                  # looks at a car while it was waiting long
    ended, queue, first, t = [], (0, None, None), None, None
    cars, standing_on = {}, {}

    def close(v, until):
        """Car v moved (or left) after standing: keep it if the wait was long, mostly at the front, not just red."""
        since, _, lane, pos, i = anchor.pop(v)
        counts, looks = reasons.pop(v, None), watched.pop(v, 0)
        if until - since < limit or not counts or sum(counts.values()) < looks / 2:
            return
        why = main_reason(counts)
        if why in ("red", "way out full", "behind a car that does move"):
            return
        link = road.link_of(lane, routes.get(v, ([],))[0], i)
        green, greens = green_seconds(lights, link, since, until) if link and link["tl"] else (None, None)
        if green == 0:
            return
        ended.append(dict(car=v, lane=lane, since=since, seconds=until - since, reason=why,
                          green_s=green, greens=greens))

    for t, cars in frames:
        first = t if first is None else first
        state = light_at.get(t, {})
        standing_on, on_lane = {}, {}
        for v, c in cars.items():
            on_lane.setdefault(c["lane"], []).append(v)
            if c["speed"] < STANDING:
                standing_on.setdefault(c["lane"], []).append(v)
            if not c["lane"].startswith(":"):                   # how far along its route is each car
                route, i = routes.get(v, ([],))[0], cursor.get(v, 0)
                edge = net.lanes[c["lane"]]["edge"]
                if edge in route[i:]:
                    cursor[v] = route.index(edge, i)
        for v in [v for v in anchor if v not in cars]:
            close(v, t)
        for v, c in cars.items():
            old = anchor.get(v)                                 # (since, road, lane, pos, road number)
            place = c["lane"] if c["lane"].startswith(":") else net.lanes[c["lane"]]["edge"]
            if old and old[1] == place and abs(c["pos"] - old[3]) <= MOVED:
                continue                                        # changing lane is not getting anywhere
            if old:
                close(v, t)
            anchor[v] = (t, place, c["lane"], c["pos"], cursor.get(v, 0))

        # why do the front cars stand?  Noted from half the limit on, so a wait that ends is still explained
        waiting = {v for v, c in cars.items() if t - anchor[v][0] >= limit / 2 and c["speed"] < STANDING}
        for v in waiting:
            watched[v] += 1
            route = routes.get(v, ([],))[0]
            u, _ = road.waits_for(v, cars, standing_on, route, cursor.get(v, 0))
            if u is None or u not in waiting or road.wrong_lane(cars[v]["lane"], route, cursor.get(v, 0)):
                reasons[v][road.reason(v, cars, route, cursor.get(v, 0), u, state, on_lane)] += 1

        # the longest queue of standing cars on one road, for the report
        count = collections.Counter(net.lanes[lane]["edge"] for lane, ids in standing_on.items()
                                    if not lane.startswith(":") for _ in ids)
        if count and count.most_common(1)[0][1] > queue[0]:
            queue = (count.most_common(1)[0][1], count.most_common(1)[0][0], t)

    # ---- the end of the run: who never moved again? ----
    stuck = {v for v in cars if t - anchor[v][0] >= limit}
    for v in stuck:                                            # rolling a little does not count as going
        if cars[v]["speed"] >= STANDING:
            standing_on.setdefault(cars[v]["lane"], []).append(v)
    graph = {v: road.waits_for(v, cars, standing_on, routes.get(v, ([],))[0], cursor.get(v, 0))
             for ids in standing_on.values() for v in ids}
    heads, moving_front = {}, collections.Counter()           # front car -> stuck cars behind a front that moves
    for v in sorted(stuck):
        head = circle_from(v, graph, graph)                    # to the front of the queue, or into a circle
        creeping = len(head) == 1 and main_reason(reasons.get(head[0], {})) == "behind a car that does move"
        if not creeping and all(h in stuck for h in head):
            heads[frozenset(head)] = head
        else:
            moving_front[head[0]] += 1                         # the queue it is in still moves at the front
    behind_of = collections.defaultdict(list)
    for v, (u, _) in graph.items():
        behind_of[u].append(v)

    groups = []
    for head in heads.values():
        queued, todo = set(), list(head)
        while todo:                                            # everyone who waits for the head, at any distance
            for v in behind_of.get(todo.pop(), []):
                if v not in queued and v not in head:
                    queued.add(v)
                    todo.append(v)
        lane_links = [graph[v][1] for v in head] if len(head) > 1 else []
        if len(head) > 1:
            kind = ("lane-swap lock" if all(lane_links) else
                    "ring with a lane change in it" if any(lane_links) else "ring")
            why = "needs another lane" if any(lane_links) else "each waits for the next"
        else:
            kind, why = "front never moves", main_reason(reasons.get(head[0], {}))
            if why in ("red", "waits on a give-way"):
                front = head[0]
                if road.uncertain_link(cars[front]["lane"], routes.get(front, ([],))[0], cursor.get(front, 0), state):
                    why = "unknown"
            elif why.startswith("unknown"):
                why = explain_queue(head[0], road, graph, cars, on_lane, routes, cursor, state, why)
        v = min(head, key=lambda x: (anchor[x][0], x))
        since, lane = anchor[v][0], cars[v]["lane"]
        closed = max(anchor[x][0] for x in head)               # a circle exists only once its LAST car stands
        on_road = None
        if since == first:                                     # already standing when the recording began
            roads, times, depart = routes.get(v, ([], [], None))
            i = cursor.get(v)
            if i is not None and not lane.startswith(":"):
                # A late first look may show a later visit to the same road.
                if times:
                    i = sum(0 <= t <= first for t in times)
                    if i >= len(roads) or roads[i] != net.lanes[lane]["edge"]:
                        i = None
                if i == 0 and (times or roads.count(roads[0]) == 1):
                    on_road = depart
                elif i is not None and 0 < i <= len(times) and 0 <= times[i - 1] <= first:
                    on_road = times[i - 1]
        link = road.link_of(lane, routes.get(v, ([],))[0], cursor.get(v, 0))
        green, greens = green_seconds(lights, link, since, t) if link and link["tl"] else (None, None)
        groups.append(dict(kind=kind, reason=why, cars=sorted(head), lane=lane, pos=cars[v]["pos"],
                           x=cars[v]["x"], y=cars[v]["y"], since=since, closed=closed,
                           on_road_since=on_road, seconds=t - since,
                           queued=len(queued), green_s=green, greens=greens))
    groups.sort(key=lambda g: (g["since"], g["on_road_since"] is None, g["on_road_since"], -g["queued"]))
    return dict(groups=groups, ended=sorted(ended, key=lambda e: -e["seconds"]), queue=queue, first=first, last=t,
                moving_front=sum(moving_front.values()),
                slow_fronts=[(v, cars[v]["lane"], n) for v, n in moving_front.most_common(5)])


def describe(g):
    since = f"since second {g['since']:g}"
    if g["on_road_since"] is not None:
        since = (f"already when the recording began at {g['since']:g} (the car came onto this road at second "
                 f"{g['on_road_since']:g})")
    if len(g["cars"]) > 1:
        since += f" (its first car; the circle closed at second {g['closed']:g})"
    green = "" if g["green_s"] is None else f", its light was green {g['greens']} times meanwhile"
    return (f"{g['kind'].upper()} at {place_of(g['lane'])} (lane {g['lane']}, x {g['x']:.0f}, y {g['y']:.0f}): "
            f"cars {', '.join(g['cars'][:4])}{' ...' if len(g['cars']) > 4 else ''}, standing {since}; "
            f"reason: {g['reason']}{green}; {g['queued']} cars queued behind")


def check_stuck(run_dir, net, route_files):
    try:
        net = net if isinstance(net, Net) else Net(net)
        steps = runfiles.summary(run_dir)
        path = runfiles.find(run_dir, "fcd.xml")
        used = runfiles.options_used(path)
        if runfiles.options_used(runfiles.find(run_dir, "vehroutes.xml")).get(
                "vehroute-output.write-unfinished") != "true":
            raise Missing("need --vehroute-output.write-unfinished true, or the roads of stuck cars are unknown")
        routes = driven(run_dir)
        files = [route_files] if isinstance(route_files, str) else list(route_files)
        size, _ = car_sizes(run_dir, files)
        lights = sorted(runfiles.light_states(run_dir).items()) if net.programs else []
        cycle = longest_cycle(net, used)
        limit = max(AT_LEAST, CYCLES * cycle)
        found = find_stuck(net, runfiles.checked_frames(run_dir, steps, EVERY), routes, size, lights, limit)
        if found["first"] is None:
            raise Missing("the position file is empty")
    except Missing as why:
        return result("stuck cars", "INCONCLUSIVE", [str(why)])

    groups, ended = found["groups"], found["ended"]
    teleports = int(steps[-1].get("teleports", 0))
    lines = [f"a long wait is {limit:.0f} s (cycle {cycle:.0f} s; PROVISIONAL, ASSUMED); looked at second "
             f"{found['first']:g} to {found['last']:g}"]
    if groups:
        kinds = collections.Counter(g["kind"] for g in groups)
        lines.append(f"{len(groups)} places where the front never moves again ("
                     + ", ".join(f"{n} x {k}" for k, n in kinds.most_common()) + ")")
        lines.append("  FIRST: " + describe(groups[0]))
        lines += ["  then:  " + describe(g) for g in sorted(groups[1:], key=lambda g: -g["queued"])[:5]]
    else:
        lines.append("no car at the front of a queue stood to the end longer than that")
    if ended:
        by_reason = collections.Counter(e["reason"] for e in ended)
        lines.append(f"ALERT {len(ended)} long waits at the front that ENDED (not a fault): "
                     + ", ".join(f"{n} x {k}" for k, n in by_reason.most_common()))
        e = ended[0]
        green = "" if e["green_s"] is None else f", green {e['green_s']:.0f} s of it"
        lines.append(f"  longest: {e['car']} at {place_of(e['lane'])}, {e['seconds']:.0f} s from second "
                     f"{e['since']:g}, {e['reason']}{green}")
    if found["moving_front"]:
        v, lane, n = found["slow_fronts"][0]
        lines.append(f"ALERT {found['moving_front']} more cars have not moved for that long although the front of "
                     f"their queue does move, very slowly. Most ({n}) are behind {v} at {place_of(lane)}")
    n, edge, when = found["queue"]
    if n:
        lines.append(f"longest queue standing on one road: {n} cars on {edge} at second {when:g} (a result)")
    data = dict(limit=limit, cycle=cycle, groups=groups, ended=ended, queue=found["queue"],
                moving_front=found["moving_front"], slow_fronts=found["slow_fronts"])

    if groups:
        return result("stuck cars", "FAIL", lines, data)
    if teleports:
        lines.append(f"{teleports} teleports: SUMO lifts stuck cars away. Run with teleport -1")
        return result("stuck cars", "INCONCLUSIVE", lines, data)
    if found["last"] - found["first"] < limit:
        lines.append(f"the recording is shorter than {limit:.0f} s: too short to judge")
        return result("stuck cars", "INCONCLUSIVE", lines, data)
    return result("stuck cars", "PASS", lines, data)
