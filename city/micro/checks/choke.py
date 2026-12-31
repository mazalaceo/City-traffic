"""Slow strangling: a place that once let many cars through and later lets far fewer, with cars still waiting.

stuck.py only sees queues whose front NEVER moves.  A junction that still moves, at a tenth of its earlier
rate, passes it.  This check looks for that.

    python3 choke.py --net NET --routes ROUTES --run-dir s42 [--run-dir s43 ...]

STEP 1: PLACES THAT LOST FLOW
  - road entry: cars coming into the map (waiting = their departure time is past, not yet inserted);
  - light approach: cars leaving a road towards a traffic light's junction.
Turns that share a lane are ONE place (their cars stand in one line).
"WAITING" car: it has lost more than 15 s against driving freely (at a road end: over the last 100 m or more
of road up to it).
TIME is cut into windows: whole signal cycles, at least 5 minutes (5 minutes where there is no light).
A WAITING WINDOW: in EVERY second at least 2 cars per lane are waiting, and every direction that carries a
quarter or more of this place's cars has at least one waiting.  Only these windows can be called choked.
So falling demand does not count: when the cars stop coming there is nobody waiting.
BEST LEVEL: the highest average of two waiting windows in a row, earlier than the window being judged.

STEP 2: WHOSE FAULT?  Follow the hold-up downstream to the BOTTLENECK: the last held-up road before a free one.
(Held up = for more than half of the time, at least 2 cars per lane are waiting on it, looking 100 m or more
ahead; on a road too short to hold 2, as many as it can hold.)  Then judge the bottleneck's OWN flow (the cars leaving that road: a light, a give-way, a ring entry):
  bottleneck lost flow  its own flow is down by the FAIL limits, with cars waiting            -> FAIL
  SPILLBACK             its own flow is steady; only the places behind it are down           -> ALERT
                        (an overloaded real street does this too)
  no way out            no free road found: the hold-up runs in a circle, or to where cars
                        end their trips                                  -> FAIL (ALERT if the loss was small)
  unclear               the bottleneck could not be judged      -> INCONCLUSIVE (ALERT if the loss was small)

LIMITS (all PROVISIONAL and ASSUMED; written before the first look at any run)
  ALERT  a later waiting window passes 30 % fewer cars than the best level.
         Why: from one window of 5 minutes to the next, a busy stop line varies by perhaps 10-15 %.
  FAIL   50 % or more fewer, in waiting windows one after another, for 15 minutes or longer.
         Why: half the flow for a quarter of an hour is not chance, a queue starting up, or one slow car.
         (The 15 minutes are rounded up to whole windows.)
  CANNOT JUDGE a place: fewer than 20 cars per window at its best (too much chance), or no two waiting
         windows in a row followed by another waiting window.
  Whole check: PASS "no lasting queues" when no place had a waiting window.  INCONCLUSIVE when places did
         wait but none could be judged.

STEP 2 WAS ADDED AFTER SEEING THE FIRST RESULTS.  Why: a long road that is only filling up lets fewer and
fewer cars IN although the light at its end works steadily, so judging the upstream place alone gave a FAIL
on a healthy overloaded road.  The same day the short-road case of "held up" was added: without it the walk
stopped one piece before a give-way, because a 12 m piece cannot hold 2 waiting cars per lane.  The limits above
did not change.
AT A GIVE-WAY a loss can also mean that the road it gives way to got busier: look at both before blaming the map.

WHAT IT CANNOT SEE: a place choked from the first car on (there is no good level to compare with); a good
level that passed before any queue had formed (also at a bottleneck); places that carry few cars.
"""
import argparse
import collections
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import runfiles                                   # noqa: E402
from netfile import Net, open_text                # noqa: E402
from runfiles import Missing, result              # noqa: E402

SLACK = 15.0         # s lost against free driving before a car counts as waiting (ASSUMED)
LOOK_BACK = 100.0    # m of road before a stop line on which the lost time is measured (ASSUMED)
WINDOW = 300.0       # s; a window is this long or more, in whole cycles (ASSUMED)
PER_LANE = 2         # waiting cars needed per lane, every second (ASSUMED)
CAR_SPACE = 7.5      # m of road one waiting car takes, gap included (ASSUMED)
SHARE = 0.25         # a direction with this share of the cars must have somebody waiting (ASSUMED)
MIN_CARS = 20        # cars per window at the best level, or the place is not judged (ASSUMED)
ALERT_LOSS = 0.30    # see the top of this file (ASSUMED)
FAIL_LOSS = 0.50     # (ASSUMED)
FAIL_SECONDS = 900   # (ASSUMED)


# ---------- reading the run ----------
def read_cars(run_dir, route_files):
    """{car: dict(sched, depart or None, roads, left)}.  left[i] = second it left roads[i] (None = not known)."""
    cars, origins = {}, {}
    for vid, (depart, edges) in runfiles.routes(route_files, origins).items():
        cars[vid] = dict(sched=depart, depart=None, roads=edges or [], left=[], origin=origins[vid])
    path = runfiles.find(run_dir, "vehroutes.xml")
    options = runfiles.options_used(path)
    if options.get("vehroute-output.write-unfinished") != "true":
        raise Missing("need --vehroute-output.write-unfinished true, or cars still on the way are not seen")
    timed = options.get("vehroute-output.exit-times") == "true"
    for el in runfiles.rows(path, "vehicle"):
        found = el.findall("route") or el.findall("routeDistribution/route")
        if not found:
            continue
        roads = found[-1].get("edges").split()
        if el.get("id") not in cars:
            raise Missing(f"no schedule for recorded car {el.get('id')}")
        car = cars[el.get("id")]
        times = [float(x) for x in found[-1].get("exitTimes", "").split() if float(x) >= 0]
        depart = float(el.get("depart"))
        car.update(depart=depart if depart >= 0 else None, roads=roads, left=times[:len(roads)])
        if float(el.get("arrival", -1)) >= 0:
            car["arrive"] = float(el.get("arrival"))
    return cars, timed


def times_from_positions(run_dir, cars, net=None, steps=None):
    """No exit times in the route file: read them from the position file. Returns its first second."""
    if net is None:
        used = runfiles.options_used(runfiles.find(run_dir, "fcd.xml"))
        if "net-file" not in used:
            raise Missing("need the net to match internal lanes or record exit times")
        net = Net(used["net-file"])
    inside = {lane: k for k in net.links for lane in k["chain"]}
    start, last, seen = None, None, {}
    previous, samples = set(), []
    for t, now in runfiles.positions(run_dir):
        samples.append((t, len(now)))
        start = t if start is None else start
        if last is not None and not 0 < t - last <= 1:
            raise Missing(f"gap in positions at second {t:g}, record exit times")
        last = t
        for vid, state in now.items():
            car, lane = cars.get(vid), state[4]
            if car is None or car["depart"] is None:
                raise Missing(f"no recorded departure for {vid}")
            old_lane = seen.get(vid)
            if old_lane and vid not in previous:
                raise Missing(f"gap in positions for {vid}, record exit times")
            if old_lane == lane:
                continue
            # Several internal lanes can belong to one turn.
            if lane in inside and old_lane in inside and runfiles.turn_of(inside[lane]) == runfiles.turn_of(inside[old_lane]):
                continue
            left = car["left"]
            i = runfiles.route_index(car["roads"], len(left), lane, inside)
            exits = i + int(lane in inside)
            if old_lane is None and car["depart"] < start:
                left.extend([None] * exits)
                if exits:
                    car["since"] = (exits, t)
            else:
                left.extend([t] * (exits - len(left)))
            seen[vid] = lane
        previous = now.keys()
    if last is None:
        raise Missing("the position file is empty")
    if steps:
        used = runfiles.options_used(runfiles.find(run_dir, "fcd.xml"))
        runfiles.check_samples(steps, samples, used, runfiles.position_period(used))
    for vid, car in cars.items():                   # cars that have arrived have left every road
        if "arrive" not in car:
            continue
        missing = len(car["roads"]) - len(car["left"])
        gone_before = vid not in seen and car["arrive"] <= start
        car["left"] += [None if gone_before else car["arrive"]] * missing
    return start


def cycles_of_lights(net, used):
    """{light: seconds of one cycle}.  Programs in the add-on files replace those in the net."""
    cycles = {p["tl"]: sum(ph["duration"] for ph in p["phases"]) for p in net.programs}
    for name in filter(None, used.get("additional-files", "").split(",")):
        try:
            with open_text(name) as f:
                root = runfiles.ET.parse(f).getroot()
        except OSError:
            continue
        for t in root.iter("tlLogic"):
            cycles[t.get("id")] = sum(float(p.get("duration")) for p in t.findall("phase"))
    return cycles


def window_length(cycle):
    return cycle * math.ceil(WINDOW / cycle) if cycle else WINDOW


# ---------- places ----------
class Roads:
    """What the check needs to know about each road."""
    def __init__(self, net):
        self.length, self.speed, self.all_lanes = {}, {}, collections.Counter()
        for lane in net.lanes.values():
            self.all_lanes[lane["edge"]] += 1
            self.length[lane["edge"]] = lane["length"]
            self.speed[lane["edge"]] = max(lane["speed"], 0.1)
        turns = collections.defaultdict(lambda: collections.defaultdict(set))    # road -> lane -> next roads
        self.light = {}                                                          # road -> its light
        for k in net.links:
            if k["crossing"]:
                continue
            turns[k["frm"]][k["from_lane"]].add(k["to"])
            if k["tl"]:
                self.light[k["frm"]] = k["tl"]
        by_request = {(k["junction"], k["request"]): (k["frm"], k["to"]) for k in net.links if not k["crossing"]}
        self.gives_way = collections.defaultdict(set)    # (road, next road) -> paths it must give way to, no light
        for k in net.links:
            table = net.junctions.get(k["junction"], {}).get("requests", {})
            if not k["crossing"] and not k["tl"] and k["request"] in table:
                self.gives_way[(k["frm"], k["to"])] |= {by_request[(k["junction"], i)] for i in table[k["request"]][1]
                                                        if (k["junction"], i) in by_request}
        self.group, self.lanes = {}, {}                  # (road, next road) -> group; group -> number of lanes
        for road, by_lane in turns.items():
            groups = []                                  # [next roads, lanes]; join those that share a lane
            for lane, nexts in by_lane.items():
                joined = [set(nexts), {lane}]
                for g in [g for g in groups if g[0] & nexts]:
                    joined[0] |= g[0]
                    joined[1] |= g[1]
                    groups.remove(g)
                groups.append(joined)
            for nexts, lanes in groups:
                key = (road, min(nexts))
                self.lanes[key] = len(lanes)
                for n in nexts:
                    self.group[(road, n)] = key

    def free(self, road):
        return self.length.get(road, 0) / self.speed.get(road, 13.89)

    def queue_needed(self, road, nxt):
        """Waiting cars that make `road` (towards nxt) held up.  A short road cannot hold 2 per lane."""
        group = self.group.get((road, nxt))
        lanes = self.lanes[group] if group else max(self.all_lanes.get(road, 1), 1)
        fits = max(1, int(self.length.get(road, 0) // CAR_SPACE))
        return lanes * min(PER_LANE, fits)


def times_entered(car):
    """[second the car came onto road 0, road 1, ...] as far as known."""
    entered = [car["depart"]] + list(car.get("left", []))
    since = car.get("since")                                   # on this road already when recording began
    if since and since[0] < len(entered) and entered[since[0]] is None:
        entered[since[0]] = since[1]
    return entered


def visits(car, entered, end):
    """(road number, second it left the road or None, that or the end of the run) for every road it has been on."""
    left = car.get("left", [])
    for i in range(min(len(car["roads"]), len(entered))):
        out = left[i] if i < len(left) else None
        if i < len(left) and out is None:
            continue                                           # left before the recording began
        yield i, out, end if out is None else out


def behind(car, entered, i, until, roads):
    """When the car was waiting for the END of road i: time lost over the last stretch before it
    (100 m or more, not back past an earlier light).  (from, to) or None."""
    route = car["roads"]
    k, metres, free = i, roads.length.get(route[i], 0), roads.free(route[i])
    while k > 0 and metres < LOOK_BACK and route[k - 1] not in roads.light:
        k -= 1
        metres += roads.length.get(route[k], 0)
        free += roads.free(route[k])
    if entered[k] is None or until - entered[k] - free <= SLACK:
        return None
    return entered[k] + free + SLACK, until


def ahead(car, entered, i, roads, end):
    """When the car was held up at road i or just beyond: time lost over the next stretch from its start
    (100 m or more, not on past a stop line at a light).  (from, to) or None."""
    route, left = car["roads"], car.get("left", [])
    j, metres, free = i, roads.length.get(route[i], 0), roads.free(route[i])
    while j + 1 < len(route) and metres < LOOK_BACK and route[j] not in roads.light and j < len(left):
        j += 1
        metres += roads.length.get(route[j], 0)
        free += roads.free(route[j])
    until = left[j] if j < len(left) and left[j] is not None else end
    if entered[i] is None or until - entered[i] - free <= SLACK:
        return None
    return entered[i] + free + SLACK, until


def new_places():
    return collections.defaultdict(lambda: dict(passed=[], wait=[], all=collections.Counter()))


def add_road_end(place, car, entered, i, out, until, roads, start):
    """One car's visit to a place at the end of road i."""
    nxt = car["roads"][i + 1]
    place["all"][nxt] += 1
    if out is not None and out >= start:
        place["passed"].append(out)
    waited = behind(car, entered, i, until, roads)
    if waited:
        place["wait"].append((*waited, nxt))


def collect(cars, roads, end, start):
    """(places, held).  places = {(kind, group): dict(passed=[seconds], wait=[(from, to, direction)], all={dir: n})}
    held = {road: [(from, to, next road)]}: when cars were held up there (used to follow a hold-up)."""
    places, held = new_places(), collections.defaultdict(list)
    for car in cars.values():
        route, depart = car["roads"], car["depart"]
        if len(route) < 2:
            continue
        group = roads.group.get((route[0], route[1]))          # the road entry
        if group:
            p = places[("entry", group)]
            p["all"][route[1]] += 1
            if depart is not None:
                p["passed"].append(depart)
            until = end if depart is None else depart
            if until - car["sched"] > SLACK:
                p["wait"].append((car["sched"] + SLACK, until, route[1]))
        if depart is None:
            continue

        entered = times_entered(car)
        for i, out, until in visits(car, entered, end):
            road = route[i]
            nxt = route[i + 1] if i + 1 < len(route) else None
            waited = ahead(car, entered, i, roads, end)
            if waited:
                held[road].append((*waited, nxt))
            group = roads.group.get((road, nxt))
            if road in roads.light and group:
                add_road_end(places[("approach", group)], car, entered, i, out, until, roads, start)
    return places, held


def road_ends(cars, roads, end, start, wanted):
    """The same kind of place for the groups in `wanted`, at ANY road end (no light needed)."""
    places = new_places()
    for car in cars.values():
        route = car["roads"]
        if car["depart"] is None or not wanted:
            continue
        entered = times_entered(car)
        for i, out, until in visits(car, entered, end):
            group = roads.group.get((route[i], route[i + 1])) if i + 1 < len(route) else None
            if group in wanted:
                add_road_end(places[("approach", group)], car, entered, i, out, until, roads, start)
    return places


# ---------- judging one place ----------
def count_by_second(spans, end):
    """How many spans (from, to) cover each second 0 .. end."""
    change = [0] * (int(end) + 2)
    for a, b in spans:
        a, b = max(0, math.ceil(a)), min(int(end) + 1, math.ceil(b))
        if b > a:
            change[a] += 1
            change[b] -= 1
    total = 0
    for i, c in enumerate(change):
        total += c
        change[i] = total
    return change


def judge(place, lanes, start, window, end, only_waiting=True):
    """dict(windows=[cars], waiting=[True/False], waited, judged, low={window number: (loss, best)})."""
    n = int((end - start) / window)
    cars = [0] * max(n, 0)
    for t in place["passed"]:
        k = int((t - start) // window)
        if 0 <= k < n:
            cars[k] += 1
    need = PER_LANE * lanes
    found = dict(windows=cars, waiting=[False] * len(cars), waited=False, judged=False, low={})
    if n < 1 or sum(b - a for a, b, _ in place["wait"]) < need * window:      # too little waiting for one window
        return found
    total = count_by_second([(a, b) for a, b, _ in place["wait"]], end)
    wanted = sum(place["all"].values())
    main = [count_by_second([(a, b) for a, b, d in place["wait"] if d == direction], end)
            for direction, k in place["all"].items() if k >= SHARE * wanted]
    for k in range(n):
        a, b = math.ceil(start + k * window), math.ceil(start + (k + 1) * window)
        found["waiting"][k] = min(total[a:b]) >= need and all(min(m[a:b]) >= 1 for m in main)
    waiting = found["waiting"]
    found["waited"] = any(waiting)
    best = 0.0
    for j in range(2, n):
        if not only_waiting or (waiting[j - 2] and waiting[j - 1]):
            best = max(best, (cars[j - 2] + cars[j - 1]) / 2)
        if waiting[j] and best >= MIN_CARS:
            found["judged"] = True
            loss = 1 - cars[j] / best
            if loss >= ALERT_LOSS:
                found["low"][j] = (loss, best)
    return found


def worst_stretch(found, window):
    """(status, first window, number of windows, loss, best, later level) of one judged place, or None."""
    low = found["low"]
    if not low:
        return None
    stretches, row = [], []
    for j in range(len(found["windows"])):                     # waiting windows at FAIL level, in a row
        if j in low and low[j][0] >= FAIL_LOSS:
            row.append(j)
        elif row:
            stretches.append(row)
            row = []
    stretches += [row] if row else []
    failing = [s for s in stretches if len(s) * window >= FAIL_SECONDS - 1e-6]
    if failing:
        row, status = failing[0], "FAIL"                       # the first time it happened
    else:
        first = min(low)
        row, status = [first], "ALERT"
        while row[-1] + 1 in low:
            row.append(row[-1] + 1)
    best = max(low[j][1] for j in row)
    later = sum(found["windows"][j] for j in row) / len(row)
    recovered = any(found["waiting"][j] and j not in low for j in range(row[-1] + 1, len(found["windows"])))
    return dict(status=status, first=row[0], windows=len(row), loss=1 - later / best, best=best, later=later,
                recovered=recovered)


def follow(road, held, roads, begin, until, end):
    """Follow a hold-up downstream from `road`: (held-up roads, first free road or None, why it stopped).
    Held up = in more than half of the seconds a queue (Roads.queue_needed) is waiting there."""
    path = []
    while True:
        spans = [(max(a, begin), min(b, until), n) for a, b, n in held.get(road, []) if a < until and b > begin]
        onward = collections.Counter()
        for a, b, n in spans:
            onward[n] += b - a
        nxt = onward.most_common(1)[0][0] if onward else None
        busy = count_by_second([(a, b) for a, b, _ in spans], end)[math.ceil(begin):math.ceil(until)]
        need = roads.queue_needed(road, nxt)
        if not spans or sum(1 for c in busy if c >= need) <= len(busy) / 2:
            return path, road, "free"
        path.append(road)
        if nxt is None:
            return path, None, "cars end their trips there"
        if nxt in path:
            return path, None, "the hold-up runs in a circle"
        road = nxt


def passing(cars, paths, origin, window, count):
    """Cars per window that drove one of the `paths` = {(road, next road)}."""
    out = [0] * count
    for car in cars.values():
        for road, nxt, t in zip(car["roads"], car["roads"][1:], car.get("left", [])):
            if (road, nxt) in paths and t is not None:
                k = int((t - origin) // window)
                if 0 <= k < count:
                    out[k] += 1
    return out


def window_of(roads, cycles, road):
    return window_length(cycles.get(roads.light.get(road), 0))


def find_choke(net, cars, cycles, end, start, begin=0):
    """Every place that lost flow, and whose fault it is.  start = first second for which road times are known."""
    roads = Roads(net)
    places, held = collect(cars, roads, end, start)
    longest = max(cycles.values(), default=0)

    def timing(kind, road):                                          # (start of the first window, window length)
        return (begin, window_length(longest)) if kind == "entry" else (start, window_of(roads, cycles, road))

    # ---- step 1: which entries and light approaches lost flow? ----
    out, judged, waited, before_queue = [], 0, 0, []
    for (kind, group), place in places.items():
        if not place["passed"] and not place["wait"]:
            continue
        origin, window = timing(kind, group[0])
        found = judge(place, roads.lanes[group], origin, window, end)
        waited += found["waited"]
        if not found["judged"]:
            found_low = None
        else:
            judged += 1
            found_low = worst_stretch(found, window)
        if found_low is None:
            if found["waited"] and judge(place, roads.lanes[group], origin, window, end, False)["low"]:
                before_queue.append(f"{kind} {group[0]}")            # for information only, see describe
            continue
        begin = origin + found_low["first"] * window
        until = begin + found_low["windows"] * window
        waiting = collections.Counter()
        for a, b, d in place["wait"]:
            waiting[d] += max(0.0, min(b, until) - max(a, begin))
        direction = max(waiting, key=waiting.get)
        out.append(dict(found_low, level=found_low["status"], kind=kind, road=group[0], group=group,
                        to=direction, begin=begin, seconds=until - begin, window=window,
                        waiting_cars=max(count_by_second([(a, b) for a, b, _ in place["wait"]], end)
                                         [math.ceil(begin):math.ceil(until)])))

    # ---- step 2: follow each hold-up to its bottleneck ----
    for f in out:
        first = f["road"] if f["kind"] == "entry" else f["to"]
        path, free, why = follow(first, held, roads, f["begin"], f["begin"] + f["seconds"], end)
        f["held"], f["free"], f["why"] = path, free, why
        if free is None:
            f["neck"] = None
        elif path:
            f["neck"] = ("approach", roads.group.get((path[-1], free)))
        else:                                       # the road ahead is free: the hold-up is at this very place
            f["neck"] = (f["kind"], f["group"])

    wanted = {f["neck"][1] for f in out
              if f["neck"] and f["neck"][1] and f["neck"][0] == "approach" and f["neck"] not in places}
    extra = road_ends(cars, roads, end, start, wanted)
    necks = {}
    for f in out:
        key = f["neck"]
        if key is None or key[1] is None or key in necks:
            continue
        place = places[key] if key in places else extra.get(key)
        if place is None:
            continue
        kind, group = key
        origin, window = timing(kind, group[0])
        found = judge(place, roads.lanes[group], origin, window, end)
        necks[key] = dict(road=group[0], to=place["all"].most_common(1)[0][0], kind=kind, window=window,
                          origin=origin, flow=found["windows"], waiting=found["waiting"],
                          judged=found["judged"],
                          worst=worst_stretch(found, window) if found["judged"] else None)
        neck = necks[key]
        paths = roads.gives_way.get((neck["road"], neck["to"]), set())
        if paths and neck["worst"] and neck["worst"]["status"] == "FAIL":      # to help explain it
            neck["other"] = passing(cars, paths, origin, window, len(neck["flow"]))

    # ---- whose fault? ----
    for f in out:
        neck = necks.get(f["neck"])
        small = f["level"] != "FAIL"
        if f["neck"] is None:
            f["outcome"], f["status"] = "no way out", "ALERT" if small else "FAIL"
        elif neck is None or not neck["judged"]:
            f["outcome"], f["status"] = "unclear", "ALERT" if small else "UNCLEAR"
        elif neck["worst"] is None:
            f["outcome"], f["status"] = "spillback", "ALERT"
        elif neck["worst"]["status"] == "FAIL":
            f["outcome"], f["status"] = "bottleneck lost flow", "FAIL"
        else:
            f["outcome"], f["status"] = "bottleneck lost some flow", "ALERT"
    out.sort(key=lambda f: (f["status"] != "FAIL", f["begin"], -f["waiting_cars"]))
    return dict(places=out, necks=necks, judged=judged, waited=waited, before_queue=before_queue)


def describe(f):
    """One place that lost flow."""
    per = 900 / f["window"]                       # cars per 15 minutes
    name = "road entry" if f["kind"] == "entry" else "light approach"
    where = f"{name} {f['road']}" + (f" -> {f['to']}" if f["kind"] == "approach" else "")
    return (f"{where}: {f['best'] * per:.0f} -> {f['later'] * per:.0f} cars/15 min ({-100 * f['loss']:+.0f} %) "
            f"from second {f['begin']:g} for {f['seconds']:g} s{', later recovered' if f['recovered'] else ''}; "
            f"up to {f['waiting_cars']} waiting")


def describe_neck(neck):
    per = 900 / neck["window"]
    text = f"{neck['road']} -> {neck['to']}" + (" (entering the map)" if neck["kind"] == "entry" else "")
    w = neck["worst"]
    if w:
        text += (f": its own flow {w['best'] * per:.0f} -> {w['later'] * per:.0f} cars/15 min "
                 f"({-100 * w['loss']:+.0f} %) from second {neck['origin'] + w['first'] * neck['window']:g} for "
                 f"{w['windows'] * neck['window']:g} s")
    return text


def report(found):
    """Lines: one group per bottleneck."""
    lines = []
    titles = {"bottleneck lost flow": "BOTTLENECK LOST FLOW", "no way out": "NO WAY OUT",
              "unclear": "BOTTLENECK UNCLEAR", "bottleneck lost some flow": "ALERT bottleneck lost some flow",
              "spillback": "ALERT SPILLBACK (bottleneck's own flow steady)"}
    for outcome, title in titles.items():
        groups = collections.defaultdict(list)
        for f in found["places"]:
            if f["outcome"] == outcome:
                groups[f["neck"] or (f["why"], tuple(f["held"][-3:]))].append(f)
        for key, behind_it in sorted(groups.items(), key=lambda g: min(f["begin"] for f in g[1]))[:4]:
            f = behind_it[0]
            if outcome == "no way out":
                head = f"{title}: {f['why']} ({' > '.join(f['held'][-5:])})"
            elif key in found["necks"]:
                head = f"{title}: {describe_neck(found['necks'][key])}"
            else:
                head = f"{title}: {f['held'][-1] if f['held'] else f['road']} (too few cars or waiting windows)"
            lines.append(head)
            neck = found["necks"].get(key, {}) if outcome == "bottleneck lost flow" else {}
            if "other" in neck:
                total = " ".join(str(a + b) for a, b in zip(neck["flow"], neck["other"]))
                lines.append(f"    for information, it gives way here. Through the merge per {neck['window']:g} s from "
                             f"second {neck['origin']:g}: {total} (of which this entry: "
                             f"{' '.join(map(str, neck['flow']))})")
            lines += ["    down behind it: " + describe(f) for f in behind_it[:3]]
            if len(behind_it) > 3:
                lines.append(f"    ... and {len(behind_it) - 3} more places")
        if len(groups) > 4:
            lines.append(f"{title}: and {len(groups) - 4} more bottlenecks")
    return lines


def check_choke(run_dir, net, route_files):
    try:
        net = net if isinstance(net, Net) else Net(net)
        files = [route_files] if isinstance(route_files, str) else list(route_files)
        steps = runfiles.summary(run_dir)
        used = runfiles.options_used(runfiles.find(run_dir, "summary.xml"))
        step = float(used.get("step-length", 1))
        last = steps[-1]["time"]
        end = round(last + step, 6)
        cars, timed = read_cars(run_dir, files)
        begin = steps[0]["time"]
        cars = {v: c for v, c in cars.items() if begin <= c["sched"] <= last}
        outside = [c for c in cars.values() if c["depart"] is None]
        if "waiting" in steps[-1] and len(outside) != steps[-1]["waiting"]:
            raise Missing(f"{len(outside)} outside in routes, {steps[-1]['waiting']:g} waiting in summary")
        unknown = collections.Counter(c["origin"] or "unknown" for c in outside if not c["roads"])
        if unknown:
            raise Missing(f"unknown turns for waiting cars by start road: {dict(unknown)}")
        start = begin if timed else times_from_positions(run_dir, cars, net, steps)
        if timed and any(abs(b["time"] - a["time"] - step) > 1e-6 for a, b in zip(steps, steps[1:])):
            raise Missing("need summary steps covering the run")
        used = runfiles.options_used(runfiles.find(run_dir, "vehroutes.xml"))
        if end - start < WINDOW:
            raise Missing(f"the run is shorter than one window of {WINDOW:g} s")
        found = find_choke(net, cars, cycles_of_lights(net, used), end, start, begin)
    except Missing as why:
        return result("slow strangling", "INCONCLUSIVE", [str(why)])

    states = {f["status"] for f in found["places"]}
    teleports = int(steps[-1].get("teleports", 0))
    lines = [f"{found['waited']} places (road entries, light approaches) had lasting queues, {found['judged']} "
             f"could be judged (limits PROVISIONAL, ASSUMED; see choke.py)"]
    if not found["waited"]:
        lines.append("no lasting queues")
    if not timed:
        lines.append(f"road times taken from the position file, which starts at second {start:g}")
    lines += report(found)
    if found["before_queue"]:
        lines.append(f"for information: {len(found['before_queue'])} more places passed more before any queue "
                     f"formed than later (first: {found['before_queue'][0]}). A road that is only filling up "
                     "looks the same, so this decides nothing")
    if teleports:
        lines.append(f"{teleports} teleports: SUMO lifts stuck cars away. Run with teleport -1")
    if "FAIL" in states:
        return result("slow strangling", "FAIL", lines, found)
    if "UNCLEAR" in states or teleports or (found["waited"] and not found["judged"]):
        return result("slow strangling", "INCONCLUSIVE", lines, found)
    return result("slow strangling", "PASS", lines, found)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Does a place let far fewer cars through later, with cars waiting?")
    ap.add_argument("--net", required=True)
    ap.add_argument("--routes", required=True, nargs="+", action="append",
                    help="once for all runs, or once per --run-dir in the same order")
    ap.add_argument("--run-dir", required=True, action="append")
    args = ap.parse_args(argv)
    states = set()
    for d, routes in zip(args.run_dir, runfiles.per_run(args.routes, len(args.run_dir))):
        r = check_choke(d, args.net, routes)
        states.add(r["status"])
        print(f"\n{r['status']:12s} {r['check']} [{d}]")
        for line in r["lines"]:
            print("    " + line)
    return 1 if "FAIL" in states else 2 if "INCONCLUSIVE" in states else 0


if __name__ == "__main__":
    sys.exit(main())
