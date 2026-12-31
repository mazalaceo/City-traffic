"""Give the old main roads their old names back.

When streets join a main road, SUMO's converter cuts that road into more pieces and numbers them again.
Here each piece of the new map that lies on an old road gets the OLD name (first piece) or old name~1,
old name~2 ... so old routes and the old model can still be compared.  A change table lists the rest.

    pieces(old_net, new_net)      {old road: [new names in driving order]}
    rename(path_in, path_out, names)   rewrite the names inside a net file (nothing else changes)
"""
import collections
import gzip
import math
import re

import numpy as np
from scipy.spatial import cKDTree

NEAR = 6.0        # metres: a new piece this close to an old road, heading the same way, lies on it (ASSUMED)


def car_edges(net):
    return [e for e in net.getEdges() if e.getFunction() in ("", None) and e.allows("passenger")]


def sample(shape, step=5.0):
    """[(x, y, dx, dy, distance along)] every `step` metres."""
    out, done = [], 0.0
    for (x1, y1), (x2, y2) in zip(shape, shape[1:]):
        length = math.hypot(x2 - x1, y2 - y1)
        if length == 0:
            continue
        dx, dy = (x2 - x1) / length, (y2 - y1) / length
        k = max(1, int(length // step))
        for i in range(k + 1):
            out.append((x1 + (x2 - x1) * i / k, y1 + (y2 - y1) * i / k, dx, dy, done + length * i / k))
        done += length
    return out


def base(edge_id):
    """'-123#4' -> '-123': same OpenStreetMap way, same direction."""
    return re.sub(r"#\d+.*$", "", edge_id)


def pieces(old, new):
    """Which new pieces lie on which old road.  Both nets must use the same map projection."""
    owner, points, headings, along = [], [], [], []
    kind = {e.getID(): e.getType() for e in car_edges(old)}
    # the two maps may put their zero point in different places: move new points into the old map's metres
    (ox, oy), (nx, ny) = old.getLocationOffset(), new.getLocationOffset()
    move = (ox - nx, oy - ny)
    for e in car_edges(old):
        for x, y, dx, dy, s in sample(e.getShape(), 2.0):
            owner.append(e.getID())
            points.append((x, y))
            headings.append((dx, dy))
            along.append(s)
    tree = cKDTree(points)
    headings = np.array(headings)
    found = collections.defaultdict(list)
    for e in car_edges(new):
        pts = sample([(x + move[0], y + move[1]) for x, y in [p[:2] for p in e.getShape()]])
        inner = pts[len(pts) // 5: len(pts) - len(pts) // 5] or pts     # ends bend into junctions
        votes = collections.defaultdict(list)
        for x, y, dx, dy, _ in inner:
            for i in tree.query_ball_point((x, y), NEAR):
                if headings[i][0] * dx + headings[i][1] * dy > 0.8:
                    d = math.hypot(x - points[i][0], y - points[i][1])
                    votes[owner[i]].append((d, len(votes[owner[i]]), along[i], (x, y)))
        total = len({(p[0], p[1]) for p in inner})
        groups = collections.defaultdict(list)     # old roads that are parts of the same OpenStreetMap way
        for name, hits in votes.items():
            if kind[name] == e.getType():          # a small street never takes a main road's name
                groups[base(name)].append((name, hits))
        best = None
        for way, members in groups.items():
            # a new piece may straddle two old pieces of one way: judge them together
            matched = {h[3] for _, hits in members for h in hits}
            if len(matched) / total < 0.7:
                continue
            name, hits = max(members, key=lambda m: (len({h[3] for h in m[1]}), m[0]))
            closest = {}
            for d, _, s, where in hits:
                if where not in closest or d < closest[where][0]:
                    closest[where] = (d, s)
            mean = sum(v[0] for v in closest.values()) / len(closest)
            rank = (round(mean, 1), way != base(e.getID()), -len(matched), name)
            if best is None or rank < best[0]:
                best = (rank, name, sum(v[1] for v in closest.values()) / len(closest))
        if best:
            found[best[1]].append((best[2], e.getID()))
    return {name: [new_id for _, new_id in sorted(v)] for name, v in found.items()}


def new_names(found, all_new):
    """{name in the new map: name it should have}.  Unrelated pieces that happen to hold an old name move aside."""
    names = {}
    for old_id, parts in found.items():
        for k, part in enumerate(parts):
            names[part] = old_id if k == 0 else f"{old_id}~{k}"
    taken = set(names.values())
    for part in sorted(all_new):
        if part not in names and part in taken:
            names[part] = part + "+new"
    return {a: b for a, b in names.items() if a != b}


def lane_name(lane_id, names):
    edge, _, index = lane_id.rpartition("_")
    return f"{names.get(edge, edge)}_{index}"


def rename_line(line, names):
    """Rename road and lane names in one line of a net file.  Junction and light names stay."""
    tag = line.lstrip().split(" ", 1)[0]

    def swap(attr, fn):
        return re.sub(rf' {attr}="([^"]*)"', lambda m: f' {attr}="{fn(m.group(1))}"', line)

    if tag == "<edge":
        line = swap("id", lambda v: names.get(v, v))
    elif tag == "<lane":
        line = swap("id", lambda v: v if v.startswith(":") else lane_name(v, names))
    elif tag == "<connection":
        for attr in ("from", "to"):
            line = swap(attr, lambda v: names.get(v, v))
    elif tag == "<junction":
        line = swap("incLanes", lambda v: " ".join(x if x.startswith(":") else lane_name(x, names) for x in v.split()))
    elif tag == "<roundabout":
        line = swap("edges", lambda v: " ".join(names.get(x, x) for x in v.split()))
    return line


def rename(path_in, path_out, names):
    opener = gzip.open if str(path_in).endswith(".gz") else open
    out_opener = gzip.open if str(path_out).endswith(".gz") else open
    with opener(path_in, "rt", encoding="utf-8") as f, out_opener(path_out, "wt", encoding="utf-8") as g:
        for line in f:
            g.write(rename_line(line, names))


def expand(route, found):
    """An old route written in the new map's road names."""
    out = []
    for e in route:
        out += [e if k == 0 else f"{e}~{k}" for k in range(len(found.get(e, ())))] or [e]
    return out


def way_to(net, start, goal, reach):
    """Road pieces after `start` up to and including `goal` (shortest, at most `reach` metres between
    them), or None."""
    todo, seen = [(0.0, start, [])], {start}
    while todo:
        todo.sort(key=lambda x: x[0])
        far, piece, way = todo.pop(0)
        for o, links in net.getEdge(piece).getOutgoing().items():
            name = o.getID()
            if not any(c.allows("passenger") for c in links):
                continue
            if name == goal:
                return way + [name]
            length = far + o.getLength()
            if name not in seen and length <= reach:
                seen.add(name)
                todo.append((length, name, way + [name]))
    return None


def translate(net, route, found, reach=250.0, memo=None):
    """An old route as a route that can be driven on the new (renamed) map, or None.
    It goes through the pieces of each old road in turn.  Short new pieces in between are filled in,
    and an old road that has no piece (or a mis-matched one) is passed over, if the next is still
    within `reach` metres (ASSUMED) and no more than 3 are passed over in a row."""
    memo = {} if memo is None else memo
    points = [p for p in expand(route, found) if net.hasEdge(p)]
    if not points or (not net.hasEdge(route[0]) and not found.get(route[0])):
        return None
    out, skipped = [points[0]], 0
    for goal in points[1:]:
        key = (out[-1], goal)
        if key not in memo:
            memo[key] = way_to(net, out[-1], goal, reach)
        if memo[key]:
            out += memo[key]
            skipped = 0
        else:
            skipped += 1
            if skipped > 3:
                return None
    return None if skipped else out


def change_rows(old, new, found):
    """One row per old road that did not stay exactly one piece of about the same length.
    `new` is the renamed map; `found` still holds the names before renaming."""
    rows = []
    length = {e.getID(): e.getLength() for e in car_edges(new)}
    for e in car_edges(old):
        parts = [e.getID() if k == 0 else f"{e.getID()}~{k}" for k in range(len(found.get(e.getID(), [])))]
        total = sum(length[p] for p in parts)
        if not parts:
            status = "no piece found (absorbed into a junction, or redrawn)"
        elif len(parts) > 1:
            status = f"cut into {len(parts)} pieces"
        elif abs(total - e.getLength()) > max(5.0, 0.1 * e.getLength()):
            status = "one piece, length changed"
        else:
            continue
        rows.append({"old_road": e.getID(), "change": status, "old_length_m": round(e.getLength(), 1),
                     "new_length_m": round(total, 1), "new_pieces": " ".join(parts)})
    return rows
