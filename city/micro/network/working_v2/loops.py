"""Find "leave and come back" loops in routes and take them out.

A loop: a route could stay on (or go straight onto) a main road for at most 200 m, but leaves it
for side pieces and joins the same road again.  There are two kinds:
  detour    the straight way is at least as quick on an empty road.  Such a loop only comes from a
            route planner's traffic times.  It is replaced by the straight way (same start, same end).
  shortcut  the side pieces are quicker even on an empty road (for example a slip lane).  Drivers may
            really use it, so it is counted and left alone.

    python3 loops.py --net NET --routes ROUTES [--list 15] [--out CLEANED]      # count them, by place
"""
import argparse
import collections
import re
import sys

from common import MAIN_CLASSES
from roadnet import RoadNet

DIRECT = 200.0       # metres: the straight way that was skipped is at most this long (ASSUMED)
LOOK_BACK = 12       # road pieces: how far back the loop may have started (ASSUMED)
SAVES = 0.5          # seconds: a side way must be at least this much quicker to count as a real shortcut; less
                     # is only the way road lengths are measured up to the edge of each junction (ASSUMED)


def is_road(net, edge):
    """A named main road (slip roads and unnamed pieces do not count as "the road")."""
    return net.kind[edge] in MAIN_CLASSES and not net.name[edge].isdigit()


def straight_way(net, start, goal, name):
    """Pieces between `start` and `goal` when driving only along road `name`, without turning round:
    the shortest such list up to DIRECT metres, or None."""
    todo, seen = [(0.0, start, [])], {start}
    while todo:
        todo.sort(key=lambda x: x[0])
        far, piece, way = todo.pop(0)
        for nxt in net.succ.get(piece, []):
            if net.direction(piece, nxt) == "t":
                continue
            if nxt == goal:
                return way
            length = far + net.length[nxt]
            if nxt not in seen and net.name[nxt] == name and length <= DIRECT:
                seen.add(nxt)
                todo.append((length, nxt, way + [nxt]))
    return None


def find(net, route, cache):
    """[(i, j, straight way)]: between positions i and j the route made a loop."""
    out, last_end = [], 0
    for j in range(2, len(route)):
        goal = route[j]
        name = net.name[goal]
        if not is_road(net, goal) or net.name[route[j - 1]] == name:
            continue                                       # the route did not just join this road
        for i in range(j - 2, max(last_end, j - LOOK_BACK) - 1, -1):
            if net.name[route[i + 1]] == name:
                continue                                   # it had not left the road yet
            key = (route[i], goal)
            if key not in cache:
                cache[key] = straight_way(net, route[i], goal, name)
            way = cache[key]
            if way and way != route[i + 1:j] and not set(way) & set(route[i + 1:j]):
                out.append((i, j, way))
                last_end = j
                break
    return out


def is_shortcut(net, loop, way):
    return sum(net.time[e] for e in loop) < sum(net.time[e] for e in way) - SAVES


def remove(net, route, cache):
    """(route without its detours, detours taken out, shortcuts left in); the loops are given as
    (piece before, piece after)."""
    new, done, out, kept = [], 0, [], []
    for i, j, way in find(net, route, cache):
        if is_shortcut(net, route[i + 1:j], way):
            kept.append((route[i], route[j]))
        else:
            new += route[done:i + 1] + way
            done = j
            out.append((route[i], route[j]))
    return new + route[done:], out, kept


def clean_file(net, path, out_path):
    """Write `path` without detours to `out_path` (the two may be the same file).
    Returns (routes changed, detours {(before, after): count}, shortcuts left {(before, after): count})."""
    cache, detours, shortcuts, changed = {}, collections.Counter(), collections.Counter(), 0

    def fix(match):
        nonlocal changed
        route, out, kept = remove(net, match.group(1).split(), cache)
        shortcuts.update(kept)
        if not out:
            return match.group(0)
        changed += 1
        detours.update(out)
        return f'<route edges="{" ".join(route)}"'

    with open(path, encoding="utf-8") as f:
        lines = [re.sub(r'<route edges="([^"]+)"', fix, line) for line in f]
    if out_path:
        with open(out_path, "w", encoding="utf-8") as f:
            f.writelines(lines)
    return changed, detours, shortcuts


def by_place(net, places, reach=60.0):
    """Join loops whose "after" pieces are within `reach` metres: [(count, lon, lat, streets, pairs)]."""
    out = []
    for (before, after), n in places.most_common():
        x, y = net.mid[after]
        for p in out:
            if (p["x"] - x) ** 2 + (p["y"] - y) ** 2 <= reach ** 2:
                p["count"] += n
                p["pairs"].append((before, after, n))
                break
        else:
            out.append({"x": x, "y": y, "count": n, "pairs": [(before, after, n)]})
    for p in out:
        p["lon"], p["lat"] = net.lonlat(p["x"], p["y"])
        p["street"] = net.name[p["pairs"][0][1]]
    return sorted(out, key=lambda p: -p["count"])


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--net", required=True)
    ap.add_argument("--routes", required=True)
    ap.add_argument("--list", type=int, default=15)
    ap.add_argument("--out", help="write a copy of the routes without detours")
    args = ap.parse_args(argv)
    net = RoadNet(args.net)
    changed, detours, shortcuts = clean_file(net, args.routes, args.out)
    for label, places in (("detours", detours), ("shortcuts", shortcuts)):
        spots = by_place(net, places)
        print(f"{label}: {sum(places.values())} loops at {len(spots)} places")
        for p in spots[:args.list]:
            before, after, n = p["pairs"][0]
            print(f"{p['count']:6d}  {p['lat']:.5f},{p['lon']:.5f}  {p['street']}  (e.g. {before} ... {after}: {n})")
    print(f"routes with a detour: {changed}" + (f"; cleaned copy: {args.out}" if args.out else ""))


if __name__ == "__main__":
    sys.exit(main())
