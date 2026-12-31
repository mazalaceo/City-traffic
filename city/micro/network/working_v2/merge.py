"""One junction where small streets meet a main road a few metres apart.

Without this the converter cuts the main road at every street end, leaving scraps a few metres (or
centimetres) long that can lock a simulated road solid.  The rule, on the map BEFORE conversion:

    A street's end on a main road moves along that road, at most D metres, to
      1. an existing junction within D (never moved itself), or else
      2. another street's end that was kept, within D.
    It never moves past an existing junction or branch of the main road, over a bridge or tunnel, or
    onto a point a turn restriction names.  Near a junction WITH A LIGHT the street is not added to the
    light: it is slid away to D metres from it, if there is room.

So no two kept points on a main road are closer than D, and no street, lane or turn is removed.
"""
import collections

from common import KX, KY, MAIN_CLASSES


def is_main(way):
    return way["tags"].get("highway", "").split("_link")[0] in MAIN_CLASSES


def off_ground(tags):
    """True for a bridge, a tunnel or any other level than the ground."""
    return tags.get("bridge", "no") != "no" or tags.get("tunnel", "no") != "no" or tags.get("layer", "0") != "0"


def metres(pos, a, b):
    return (((pos[a][0] - pos[b][0]) * KX) ** 2 + ((pos[a][1] - pos[b][1]) * KY) ** 2) ** 0.5


class MainRoads:
    """The main roads as points joined by segments."""

    def __init__(self, ways):
        self.next = collections.defaultdict(dict)            # point -> {neighbour: the way of that segment}
        for w in ways:
            for a, b in zip(w["nodes"], w["nodes"][1:]):
                if a != b:
                    self.next[a][b] = w
                    self.next[b][a] = w

    def walk(self, pos, start, first, reach):
        """Points along the road from `start` going through `first`: [(point, metres from start)].
        Stops after a branch or end of the main road, at a bridge or tunnel, and beyond `reach`."""
        out, before, here, far = [], start, first, 0.0
        while True:
            if off_ground(self.next[before][here]["tags"]):
                return out
            far += metres(pos, before, here)
            if far > reach or here == start:
                return out
            out.append((here, far))
            onward = [n for n in self.next[here] if n != before]
            if len(self.next[here]) != 2:
                return out
            before, here = here, onward[0]


def nearest(roads, pos, m, wanted, reach):
    """The closest point of `wanted` along the road within `reach`: (metres, point, path) or None."""
    best = None
    for first in sorted(roads.next[m]):
        walked = roads.walk(pos, m, first, reach)
        for k, (n, far) in enumerate(walked):
            if n in wanted:
                if best is None or (far, n) < best[:2]:
                    best = (far, n, [m] + [p for p, _ in walked[:k + 1]])
                break
    return best


def slide_point(roads, pos, signal, path, reach, fixed, new_id):
    """A point `reach` metres from `signal`, going along `path` (signal first) and beyond.
    Returns (point, segment (a, b) a new point goes into, or None for a point that is there already),
    or None if there is no room."""
    done, k = 0.0, 0
    path = list(path)
    while True:
        if k + 1 == len(path):                               # go further along the road
            here, before = path[k], path[k - 1]
            if here in fixed or len(roads.next[here]) != 2:
                return None
            path.append(next(n for n in roads.next[here] if n != before))
        a, b = path[k], path[k + 1]
        step = metres(pos, a, b)
        if off_ground(roads.next[a][b]["tags"]):
            return None
        if done + step >= reach:
            for n, gap in ((a, reach - done), (b, done + step - reach)):
                if gap < 1.0 and n not in fixed:             # as good as there: no new point on top of it
                    return n, None
            t = (reach - done) / step
            node = next(new_id)
            pos[node] = (pos[a][0] + t * (pos[b][0] - pos[a][0]), pos[a][1] + t * (pos[b][1] - pos[a][1]))
            return node, (a, b)
        done += step
        k += 1
        if b in fixed:
            return None


def remove_from_road(roads, segment, node):
    """Undo add_to_road."""
    a, b = segment
    way = roads.next[a][node]
    way["nodes"] = [n for n in way["nodes"] if n != node]
    del roads.next[node], roads.next[a][node], roads.next[b][node]
    roads.next[a][b] = way
    roads.next[b][a] = way


def add_to_road(roads, segment, node):
    """Put `node` into the way that holds `segment`."""
    a, b = segment
    way = roads.next[a][b]
    nodes = way["nodes"]
    k = next(i for i in range(len(nodes) - 1) if {nodes[i], nodes[i + 1]} == {a, b})
    way["nodes"] = nodes[:k + 1] + [node] + nodes[k + 1:]
    del roads.next[a][b], roads.next[b][a]
    for x, y in ((a, node), (node, b)):
        roads.next[x][y] = way
        roads.next[y][x] = way


def merge(ways, pos, fixed, signalled, reach, new_id):
    """Change the small streets' node lists (and add slide points to main ways).
    fixed = points that must not move (existing junctions, signals, restriction points, barriers);
    signalled = those of them that have a light.  new_id = source of fresh point numbers.
    Returns (moves [(point, new point, metres moved, how)], points where streets still attach)."""
    main = [w for w in ways if is_main(w)]
    small = [w for w in ways if not is_main(w)]
    roads = MainRoads(main)
    used = collections.defaultdict(list)                     # point -> small streets through it
    for w in small:
        for n in set(w["nodes"]):
            used[n].append(w)
    fixed = set(fixed) | {n for n, out in roads.next.items() if len(out) != 2}
    movable = sorted((n for n in used if n in roads.next and n not in fixed), key=lambda n: (-len(used[n]), n))

    moves, kept, waiting = [], set(), []
    for m in movable:                                        # 1. next to an existing junction
        hit = nearest(roads, pos, m, fixed, reach)
        if not hit:
            waiting.append(m)
            continue
        far, anchor, path = hit
        if anchor in signalled:
            slid = slide_point(roads, pos, anchor, path[::-1], reach, fixed, new_id)
            if slid:
                node, segment = slid
                if segment:
                    add_to_road(roads, segment, node)
                other = node if node in kept else None              # a street end already kept there?
                if not other:
                    hit = nearest(roads, pos, node, kept, reach)
                    other = hit and hit[1]
                use = other or node
                if use == m:                                        # it is far enough already
                    kept.add(m)
                    continue
                if other or not nearest(roads, pos, node, fixed - {anchor}, reach):
                    kept.add(use)
                    if segment and use != node:
                        remove_from_road(roads, segment, node)
                    moves.append((m, use, metres(pos, m, use), "slid away from a junction with a light"))
                    continue
                if segment:
                    remove_from_road(roads, segment, node)
        moves.append((m, anchor, far, "joined to an existing junction"))
    for m in waiting:                                        # 2. next to another street's end
        hit = nearest(roads, pos, m, kept, reach)
        if hit:
            moves.append((m, hit[1], hit[0], "joined to the next street's end"))
        else:
            kept.add(m)

    done = []
    for m, target, far, how in moves:
        ok = True
        for w in used[m]:
            if target in w["nodes"] and abs(w["nodes"].index(target) - w["nodes"].index(m)) > 1 or off_ground(w["tags"]):
                ok = False                                   # would make a loop, or moves a bridge
        new_lists = []
        for w in used[m]:
            nodes = [target if n == m else n for n in w["nodes"]]
            nodes = [n for k, n in enumerate(nodes) if k == 0 or n != nodes[k - 1]]
            ok = ok and len(nodes) > 1                       # never lose a street
            new_lists.append(nodes)
        if not ok:
            kept.add(m)
            continue
        for w, nodes in zip(used[m], new_lists):
            w["nodes"] = nodes
        used[target] += [w for w in used.pop(m) if w not in used[target]]
        done.append((m, target, far, how))
    return done, sorted(n for n in used if n in roads.next and n not in fixed)


# ---- added roads that lie on top of a road already there --------------------------------
DOUBLE = 2.0             # metres: an added stretch this close to and along a road of the download IS that road (ASSUMED)


def without_doubles(added, frozen, pos):
    """Some added main roads repeat a stretch of a road the download already has.  Cut those stretches
    out of the added road, keeping every other part.  Returns (ways to add, metres cut out)."""
    cell, grid = 50.0, collections.defaultdict(list)
    xy = lambda n: (pos[n][0] * KX, pos[n][1] * KY)
    for w in frozen:
        for a, b in zip(w["nodes"], w["nodes"][1:]):
            (x1, y1), (x2, y2) = xy(a), xy(b)
            steps = int(max(abs(x2 - x1), abs(y2 - y1)) // 20) + 1
            for k in range(steps + 1):
                grid[int((x1 + (x2 - x1) * k / steps) // cell), int((y1 + (y2 - y1) * k / steps) // cell)].append((a, b))

    def lies_on(p, along):
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                for a, b in grid.get((int(p[0] // cell) + i, int(p[1] // cell) + j), ()):
                    (x1, y1), (x2, y2) = xy(a), xy(b)
                    vx, vy = x2 - x1, y2 - y1
                    length = (vx * vx + vy * vy) ** 0.5
                    if not length or abs(vx * along[0] + vy * along[1]) / length < 0.9:
                        continue
                    t = max(0.0, min(1.0, ((p[0] - x1) * vx + (p[1] - y1) * vy) / length ** 2))
                    if ((p[0] - x1 - vx * t) ** 2 + (p[1] - y1 - vy * t) ** 2) ** 0.5 <= DOUBLE:
                        return True
        return False

    def doubled(a, b):
        (x1, y1), (x2, y2) = xy(a), xy(b)
        length = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
        if not length:
            return False
        along = ((x2 - x1) / length, (y2 - y1) / length)
        return all(lies_on((x1 + (x2 - x1) * t, y1 + (y2 - y1) * t), along) for t in (0.0, 0.5, 1.0))

    out, cut = [], 0.0
    for w in added:
        runs, run = [], w["nodes"][:1]
        for a, b in zip(w["nodes"], w["nodes"][1:]):
            if doubled(a, b):
                cut += metres(pos, a, b)
                runs.append(run)
                run = [b]
            else:
                run.append(b)
        runs = [r for r in runs + [run] if len(r) > 1]
        out += [dict(w, nodes=r, id=w["id"] if k == 0 else f"{w['id']}_9{k}") for k, r in enumerate(runs)]
    return out, cut
