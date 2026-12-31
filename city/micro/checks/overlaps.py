"""Cars on top of each other.

Main test: draw every car as a rectangle (its own length and width) at every recorded position and see
whether two rectangles cover common ground.  SUMO's own collision list is a second source: it does not see
cars sliding sideways into each other.

DEPTH = how far one car would have to be pushed to stop overlapping.
LANE-CHANGE CLIP = one of the two cars was changing lane within 3 s.  Everything else is OTHER.
Between two recorded steps the cars are also moved in a straight line ("sweep"), because a fast car can pass
through another between steps.  Those hits are guesses about unrecorded moments, so they are listed apart.
"""
import collections
import math
import os
import statistics

import runfiles
from netfile import Net, junction_of_lane, open_text
from runfiles import Missing, result

SLACK = 0.05          # m; touching less than 5 cm is not an overlap (ASSUMED)
NEAR_CHANGE = 3       # s around an overlap in which a lane change makes it a "clip" (ASSUMED)
SIDEWAYS = 10         # degrees a car points off its road when it is changing lane (ASSUMED)
SWEEP_STEP = 0.9      # m of movement towards each other between two looks of the sweep (ASSUMED)
SIDE_JUMP = 1.5       # m sideways in one step = SUMO moved the car a lane at once; its path is unknown
# SUMO's own length and width for a car type that does not say
SUMO_SIZES = {"passenger": (5.0, 1.8), "bus": (12.0, 2.5), "coach": (14.0, 2.6), "truck": (7.1, 2.4),
              "trailer": (16.5, 2.55), "motorcycle": (2.2, 0.9), "delivery": (6.5, 2.16), "taxi": (5.0, 1.8)}


# ------------------------------------------ the rectangle test ----------------------------------------------

def rect(x, y, angle, length, width):
    """A car as (middle x, middle y, forward x, forward y, half length, half width, half diagonal).

    (x, y) is the middle of the front bumper, as SUMO records it; angle is a compass direction in degrees."""
    a = math.radians(angle)
    fx, fy = math.sin(a), math.cos(a)
    return (x - fx * length / 2, y - fy * length / 2, fx, fy, length / 2, width / 2,
            math.hypot(length, width) / 2)


def depth(a, b, slack=SLACK):
    """Depth of overlap of two rectangles in metres, or 0 if they are apart (separating line test)."""
    ax, ay, afx, afy, al, aw, _ = a
    bx, by, bfx, bfy, bl, bw, _ = b
    dx, dy = bx - ax, by - ay
    c, s = abs(afx * bfx + afy * bfy), abs(afx * bfy - afy * bfx)
    # look along the four edge directions; if the cars are apart along any one of them, they are apart
    lowest = aw + bl * s + bw * c - abs(dx * afy - dy * afx)
    if lowest <= slack:
        return 0.0
    for gap in (al + bl * c + bw * s - abs(dx * afx + dy * afy),
                bw + al * s + aw * c - abs(dx * bfy - dy * bfx),
                bl + al * c + aw * s - abs(dx * bfx + dy * bfy)):
        if gap <= slack:
            return 0.0
        lowest = min(lowest, gap)
    return lowest


def _stayed_apart(a0, b0, a1, b1, turned):
    """True if two rectangles were apart on the same side before (a0, b0) and after (a1, b1) a step.

    Moving in straight lines they then stayed apart.  turned = degrees the two cars turned (extra margin)."""
    _, _, fx, fy, al, aw, _ = a1
    bfx, bfy, bl, bw = b1[2], b1[3], b1[4], b1[5]
    c, s = abs(fx * bfx + fy * bfy), abs(fx * bfy - fy * bfx)
    margin = 0.05 * turned
    for x, y, reach in ((fx, fy, al + bl * c + bw * s), (fy, -fx, aw + bl * s + bw * c)):
        before = (b0[0] - a0[0]) * x + (b0[1] - a0[1]) * y
        after = (b1[0] - a1[0]) * x + (b1[1] - a1[1]) * y
        if min(before, after) > reach + margin or max(before, after) < -reach - margin:
            return True
    return False


def _near_pairs(spots, still=()):
    """spots = {id: (x, y, reach)}.  Pairs closer than their two reaches, found with a grid of squares.

    Pairs of two cars that are both in `still` are left out."""
    if not spots:
        return
    side = max(15.0, 2 * max(s[2] for s in spots.values()))     # so neighbours are always in the next square
    cells = {}
    for vid, (x, y, reach) in spots.items():
        cells.setdefault((int(x // side), int(y // side)), []).append((vid, x, y, reach))
    for (gx, gy), here in cells.items():
        others = []                       # half of the neighbouring squares, so each pair comes once
        for square in ((gx + 1, gy - 1), (gx + 1, gy), (gx + 1, gy + 1), (gx, gy + 1)):
            others += cells.get(square, ())
        moving = [c for c in others if c[0] not in still]
        for i, (vid, x, y, reach) in enumerate(here):
            later = here[i + 1:]
            partners = [c for c in later if c[0] not in still] + moving if vid in still else later + others
            for other, ox, oy, other_reach in partners:
                both = reach + other_reach
                if -both < x - ox < both and -both < y - oy < both and (x - ox) ** 2 + (y - oy) ** 2 < both ** 2:
                    yield vid, other


def overlaps_in_step(vehicles, size, slack=SLACK):
    """vehicles = {id: (x, y, angle, ...)}, size(id) -> (length, width).  Returns [(id, id, depth), ...]."""
    boxes = {vid: rect(v[0], v[1], v[2], *size(vid)) for vid, v in vehicles.items()}
    found = []
    for a, b in _near_pairs({vid: (r[0], r[1], r[6]) for vid, r in boxes.items()}):
        d = depth(boxes[a], boxes[b], slack)
        if d:
            found.append((a, b, d))
    return found


def road_heading(shape, x, y):
    """Compass direction of the lane at the point of it nearest to (x, y)."""
    best, heading = 1e18, 0
    for (ax, ay), (bx, by) in zip(shape, shape[1:]):
        dx, dy = bx - ax, by - ay
        f = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy or 1)))
        d = math.hypot(x - ax - f * dx, y - ay - f * dy)
        if d < best:
            best, heading = d, math.degrees(math.atan2(dx, dy)) % 360
    return heading


class Finder:
    """Feed it the recorded steps one after another, then read .pairs() and .between_steps().

    A step is {id: (x, y, angle, speed, lane, ...)}.  lane_shapes = {lane: [(x, y), ...]} or None."""

    def __init__(self, size, lane_shapes=None, sweep=True):
        self.size, self.shapes, self.sweep = size, lane_shapes or {}, sweep
        self.seen, self.swept = {}, {}                       # pair -> first time, deepest, lane
        self.changes = collections.defaultdict(list)         # car -> times it was changing lane
        self.lane, self.before, self.before_t = {}, {}, None
        self.boxes = {}                                      # car -> (where it was, its rectangle)
        self.headings = {}                                   # (lane, x, y) -> direction of the road there
        self.present, self.touching = {}, {}                 # cars of the step before; pairs overlapping then

    def step(self, t, vehicles):
        sweep = self.sweep and self.before_t is not None and t - self.before_t <= 1.01
        before = self.before if sweep else {}
        boxes, spots, moves, still = {}, {}, {}, set()      # still = exactly where it was a step ago
        lanes, known_boxes, present = self.lane, self.boxes, self.present
        for vid, v in vehicles.items():
            lane, old = v[4], lanes.get(vid)
            if old != lane:
                if old and old.rsplit("_", 1)[0] == lane.rsplit("_", 1)[0]:
                    self.changes[vid].append(t)
                lanes[vid] = lane

            x, y, angle = v[0], v[1], v[2]
            known = known_boxes.get(vid)                     # (x, y, angle, rectangle, (middle, reach))
            if known and known[0] == x and known[1] == y and known[2] == angle and vid in present:
                # a standing car: everything is as it was
                still.add(vid)
                boxes[vid], spots[vid] = known[3], known[4]
                u = before.get(vid)
                if u is not None:
                    moves[vid] = (0.0, 0.0, 0.0, 0.0, u, known[3])
                continue
            box = rect(x, y, angle, *self.size(vid))
            spot = (box[0], box[1], box[6])
            known_boxes[vid] = (x, y, angle, box, spot)
            boxes[vid], spots[vid] = box, spot

            u = before.get(vid)
            if u is not None:
                move = self._move(u, v, t - self.before_t)
                if move:
                    moves[vid] = move + (known[3] if known else None,)
                    spots[vid] = (box[0], box[1], box[6] + move[0])  # also find cars it was near a moment ago

        # two standing cars are as they were: if they overlapped they still do, if not they still do not
        touching = {(a, b): d for (a, b), d in self.touching.items() if a in still and b in still}
        for (a, b), d in touching.items():
            self._note(self.seen, a, b, d, t, vehicles)
        for a, b in _near_pairs(spots, still):
            d = depth(boxes[a], boxes[b])
            if d:
                touching[(a, b)] = d
                self._note(self.seen, a, b, d, t, vehicles)
            elif a in moves and b in moves and (moves[a][0] or moves[b][0]):      # both standing: no
                turned = abs(moves[a][3]) + abs(moves[b][3])
                if not _stayed_apart(moves[a][5], moves[b][5], boxes[a], boxes[b], turned):
                    self._look_between(a, b, moves, t, vehicles)
        self.present, self.touching = vehicles, touching
        if self.sweep:
            self.before, self.before_t = vehicles, t

    def _move(self, u, v, dt):
        """(distance, dx, dy, turn, position before) from one step to the next, or None if unknown."""
        dx, dy = v[0] - u[0], v[1] - u[1]
        turn = (v[2] - u[2] + 180) % 360 - 180
        far = math.hypot(dx, dy)
        if far > SIDE_JUMP:
            mean = math.radians(u[2] + turn / 2)
            if abs(dx * math.cos(mean) - dy * math.sin(mean)) > SIDE_JUMP or far > max(u[3], v[3]) * dt + 3:
                return None                                  # SUMO moved it at once: path unknown
        return far, dx, dy, turn, u

    def _look_between(self, a, b, moves, t, now):
        """Move two cars in a straight line from the step before to this one and look on the way."""
        towards = math.hypot(moves[a][1] - moves[b][1], moves[a][2] - moves[b][2])
        if towards <= SWEEP_STEP or (min(a, b), max(a, b)) in self.seen:
            return
        looks = math.ceil(towards / SWEEP_STEP)
        for k in range(1, looks):
            f = k / looks
            one, two = (rect(u[0] + f * dx, u[1] + f * dy, u[2] + f * turn, *self.size(vid))
                        for vid, (_, dx, dy, turn, u, _) in ((a, moves[a]), (b, moves[b])))
            d = depth(one, two)
            if d:
                self._note(self.swept, a, b, d, t, now)

    def _note(self, book, a, b, d, t, vehicles):
        pair = (min(a, b), max(a, b))
        entry = book.setdefault(pair, dict(time=t, depth=0.0, lane=vehicles[pair[0]][4]))
        entry["depth"] = max(entry["depth"], d)
        for vid in pair:                     # a car pointing well off its road is in the middle of a lane change
            x, y, angle, lane = vehicles[vid][0], vehicles[vid][1], vehicles[vid][2], vehicles[vid][4]
            if not lane.startswith(":") and lane in self.shapes:
                key = (lane, x, y)
                if key not in self.headings:
                    self.headings[key] = road_heading(self.shapes[lane], x, y)
                if abs((angle - self.headings[key] + 180) % 360 - 180) > SIDEWAYS:
                    self.changes[vid].append(t)

    def _finish(self, book):
        for (a, b), e in book.items():
            e["clip"] = any(abs(c - e["time"]) <= NEAR_CHANGE for v in (a, b) for c in self.changes.get(v, []))
        return book

    def pairs(self):
        """{(id, id): dict(time, depth, lane, clip)} seen at recorded steps."""
        return self._finish(self.seen)

    def between_steps(self):
        """Same, for pairs that overlap only between recorded steps (interpolated, not recorded)."""
        return self._finish({p: e for p, e in self.swept.items() if p not in self.seen})


# ------------------------------------------- the check on a run ----------------------------------------------

def place_of(lane):
    """A junction if the lane is inside one, else the road."""
    return "junction " + junction_of_lane(lane) if lane.startswith(":") else "road " + lane.rsplit("_", 1)[0]


def _files(run_dir, used, option):
    """The files named in the run's own options (tried as written, then inside the run folder)."""
    out = []
    for name in filter(None, used.get(option, "").split(",")):
        here = name if os.path.exists(name) else os.path.join(run_dir, name)
        if os.path.exists(here):
            out.append(here)
    return out


def car_sizes(run_dir, route_files):
    """A function id -> (length, width), from the car types in the route and add-on files.

    Also returns the set that fills up with cars whose type is unknown (5.0 x 1.8 m ASSUMED for them)."""
    types, kind = {"DEFAULT_VEHTYPE": SUMO_SIZES["passenger"]}, {}
    for path in route_files:
        with open_text(path) as f:
            root = runfiles.ET.parse(f).getroot()
        for t in root.iter("vType"):
            length, width = SUMO_SIZES.get(t.get("vClass", "passenger"), SUMO_SIZES["passenger"])
            types[t.get("id")] = (float(t.get("length", length)), float(t.get("width", width)))
        for v in root:
            if v.tag in ("vehicle", "trip"):
                kind[v.get("id")] = v.get("type", "DEFAULT_VEHTYPE")
    try:            # the run's own record says which type each car really got
        for el in runfiles.rows(runfiles.find(run_dir, "tripinfo.xml"), "tripinfo"):
            if el.get("vType"):
                kind[el.get("id")] = el.get("vType")
    except Missing:
        pass
    unknown = set()

    def size(vid):
        found = types.get(kind.get(vid))
        if found is None:
            unknown.add(vid)
            return SUMO_SIZES["passenger"]
        return found
    return size, unknown


def recorded_steps(run_dir):
    """Every recorded step: (second, {id: (x, y, angle, speed, lane, pos)})."""
    return runfiles.positions(run_dir, need_pos=False)


def from_positions(run_dir, route_files=None, net=None):
    """Rectangle test over a run.  Returns (pairs, between-step pairs, what was looked at)."""
    path = runfiles.find(run_dir, "fcd.xml")
    used = runfiles.options_used(path)
    route_files = [route_files] if isinstance(route_files, str) else route_files
    files = list(route_files or _files(run_dir, used, "route-files")) + _files(run_dir, used, "additional-files")
    if net is None:
        named = _files(run_dir, used, "net-file")
        net = Net(named[0]) if named else None
    elif not isinstance(net, Net):
        net = Net(net)
    size, unknown = car_sizes(run_dir, files)
    finder = Finder(size, {i: l["shape"] for i, l in net.lanes.items()} if net else None)
    first = previous = None
    gap = 0.0
    samples = []
    for t, vehicles in recorded_steps(run_dir):
        first = t if first is None else first
        gap = max(gap, t - previous) if previous is not None else gap
        previous = t
        samples.append((t, len(vehicles)))
        finder.step(t, vehicles)
    if first is None:
        raise Missing("the position file is empty")
    info = dict(first=first, last=previous, step=gap, unknown_sizes=len(unknown), net=net is not None)
    try:
        steps = runfiles.summary(run_dir)
        runfiles.check_samples(steps, samples, used, runfiles.position_period(used))
    except Missing as why:
        info["coverage_error"] = str(why)
    return finder.pairs(), finder.between_steps(), info


def check_overlaps(run_dir, route_files=None, net=None):
    """route_files and net are found in the run's own options if not given."""
    bad_data, lines = [], []

    # first source: the rectangle test
    pairs, between, info = {}, {}, None
    try:
        pairs, between, info = from_positions(run_dir, route_files, net)
    except (Missing, OSError) as why:
        bad_data.append(f"no rectangle test: {why}")

    # second source: SUMO's own list
    sumo, used = {}, {}
    try:
        path = runfiles.find(run_dir, "collisions.xml")
        used = runfiles.options_used(path)
        for h in runfiles.rows(path, "collision"):
            sumo.setdefault(tuple(sorted((h.get("collider"), h.get("victim")))),
                            dict(lane=h.get("lane"), type=h.get("type", "?"), time=float(h.get("time"))))
    except Missing as why:
        bad_data.append(f"no SUMO collision list: {why}")
    action = used.get("collision.action", "teleport")
    if used.get("collision.check-junctions") != "true" or action != "warn":
        bad_data.append("SUMO's list needs --collision.check-junctions true --collision.action warn")

    sumo_only = {p: e for p, e in sumo.items() if p not in pairs}
    clips = sum(e["clip"] for e in pairs.values())
    by_kind = collections.Counter("lane-change clip" if e["clip"] else "other" for e in pairs.values())
    by_kind.update({"seen by SUMO only": len(sumo_only)} if sumo_only else {})
    by_place = collections.Counter(place_of(e["lane"]) for e in list(pairs.values()) + list(sumo_only.values()))
    deepest = max((e["depth"] for e in pairs.values()), default=0.0)
    total = len(pairs) + len(sumo_only)
    data = dict(overlaps=total, lane_change_clips=clips, other=len(pairs) - clips, deepest_m=round(deepest, 2),
                between_steps=len(between), by_kind=dict(by_kind), by_place=dict(by_place), sumo_pairs=len(sumo),
                sumo_by_kind=dict(collections.Counter(e["type"] for e in sumo.values())),
                recorded=info)

    lines.append(f"{total} overlapping pairs: {clips} lane-change clips, {len(pairs) - clips} other, "
                 f"{len(sumo_only)} seen by SUMO only (SUMO's own list: {len(sumo)})")
    if pairs:
        depths = [e["depth"] for e in pairs.values()]
        lines.append(f"  depth: middle {statistics.median(depths):.2f} m, deepest {deepest:.2f} m")
        for (a, b), e in sorted(pairs.items(), key=lambda kv: -kv[1]["depth"])[:3]:
            lines.append(f"  e.g. {a} and {b} at second {e['time']:g}, {e['depth']:.2f} m, {place_of(e['lane'])}"
                         f"{', lane-change clip' if e['clip'] else ''}")
    lines += [f"  {place}: {n}" for place, n in by_place.most_common(20)]
    if between:
        worst = max(e["depth"] for e in between.values())
        lines.append(f"{len(between)} more pairs overlap only BETWEEN recorded steps (straight-line guess, "
                     f"deepest {worst:.2f} m)")
    if info:
        lines.append(f"positions looked at: second {info['first']:g} to {info['last']:g}, step up to {info['step']:g} s")
        if "coverage_error" in info:
            bad_data.append(info["coverage_error"])
        if info["last"] <= info["first"]:
            bad_data.append("need at least two position samples")
        if info["step"] > 1.01:
            bad_data.append("positions are more than 1 s apart: too much can happen unseen")
        if info["unknown_sizes"]:
            bad_data.append(f"{info['unknown_sizes']} cars have an unknown type; 5.0 x 1.8 m ASSUMED for them")
        if not info["net"]:
            bad_data.append("no net file: lane-change clips were judged from lane names only")
    if action not in ("warn", "none") and used:
        lines.append(f"collision.action was '{action}': SUMO moved or removed cars, so the run itself was changed")

    if total:
        return result("overlaps", "FAIL", lines + bad_data, data)
    if bad_data or between:
        return result("overlaps", "INCONCLUSIVE", lines + bad_data, data)
    return result("overlaps", "PASS", lines, data)
