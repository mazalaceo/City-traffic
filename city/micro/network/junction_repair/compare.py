"""List everything that differs between two net files, in road and movement terms.

    python3 compare.py BEFORE.net.xml.gz AFTER.net.xml.gz [--full]

A "movement" is one way through a junction: (from road, from lane, to road, to lane).  SUMO numbers the
inner lanes and light positions in an order that can change without anything else changing, so
everything here is compared movement by movement, never by number.
"""
import math
import sys

import sumolib

import waiting

MOVED = 0.05  # metres: smaller differences in drawn points are rounding, ASSUMED


def movements(net):
    """{junction: {movement: (yields to, inner lane lengths, inner path points)}} plus light strings."""
    lanes, cons, nxt, nodes, lights = net
    by_junction, light_of = {}, {}
    for name, node in nodes.items():
        if node.get("type") == "internal":
            continue
        mine = waiting.connections_at(name, net)
        if not mine:
            continue
        give = waiting.yields_to(name, net)
        keys = [(c.get("from"), c.get("fromLane"), c.get("to"), c.get("toLane")) for c in mine]
        table = {}
        for i, c in enumerate(mine):
            parts = waiting.chain(c.get("via"), nxt)
            table[keys[i]] = (frozenset(keys[j] for j in give.get(i, [])),
                              [waiting.length(lanes[p]) for p in parts],
                              [q for p in parts for q in lanes[p]])
            if c.get("tl"):
                link = int(c.get("linkIndex"))
                light_of[keys[i]] = "".join(state[link] for state in lights[c.get("tl")])
        by_junction[name] = table
    return by_junction, light_of


def redrawn(a, b):
    """Largest distance between two drawn lines (0 if they are the same)."""
    def one_way(p, q):
        return max(waiting.distance(x, q) for x in p)
    return max(one_way(a, b), one_way(b, a))


def compare(before, after):
    a, b = waiting.read(before), waiting.read(after)
    na, nb = sumolib.net.readNet(str(before)), sumolib.net.readNet(str(after))
    ea = {e.getID(): e for e in na.getEdges()}
    eb = {e.getID(): e for e in nb.getEdges()}
    out = {"roads removed": sorted(set(ea) - set(eb)), "roads added": sorted(set(eb) - set(ea)),
           "roads with another number of lanes": sorted(
               e for e in set(ea) & set(eb) if ea[e].getLaneNumber() != eb[e].getLaneNumber())}
    lanes = []
    for name in sorted(set(a[0]) & set(b[0])):
        if not name.startswith(":"):
            d = redrawn(a[0][name], b[0][name])
            if d > MOVED:
                lanes.append(f"{name} moved up to {d:.1f} m")
    out["road lanes redrawn"] = lanes

    (ma, la), (mb, lb) = movements(a), movements(b)
    keys_a = {k for t in ma.values() for k in t}
    keys_b = {k for t in mb.values() for k in t}
    out["movements removed"] = sorted(keys_a - keys_b)
    out["movements added"] = sorted(keys_b - keys_a)
    priority, inside, spots = [], [], []
    for name in sorted(set(ma) | set(mb)):
        ta, tb = ma.get(name, {}), mb.get(name, {})
        common = set(ta) & set(tb)
        if set(ta) != set(tb) or any(ta[k][0] != tb[k][0] for k in common):
            priority.append(name)
        if set(ta) != set(tb) or any(redrawn(ta[k][2], tb[k][2]) > MOVED for k in common):
            inside.append(name)
        for k in sorted(common):
            x, y = ta[k][1], tb[k][1]
            first_a = x[0] if len(x) > 1 else None
            first_b = y[0] if len(y) > 1 else None
            if (first_a is None) != (first_b is None) or (first_a is not None and abs(first_a - first_b) > 0.1):
                spots.append(f"{name[:40]}: {k[0]}_{k[1]}->{k[2]}_{k[3]} waiting spot "
                             f"{fmt(first_a)} -> {fmt(first_b)}")
    out["junctions whose right of way changed"] = priority
    out["junctions whose inside paths changed"] = inside
    out["waiting spots changed"] = spots
    out["movements whose light changed"] = sorted(k for k in set(la) | set(lb) if la.get(k) != lb.get(k))
    return out


def fmt(metres):
    return "none" if metres is None else f"{metres:.1f} m"


def show(out, full=False):
    for title, items in out.items():
        print(f"{title}: {len(items)}")
        for item in items if full else items[:10]:
            print(f"    {item}")
        if not full and len(items) > 10:
            print(f"    ... {len(items) - 10} more (use --full)")


if __name__ == "__main__":
    show(compare(sys.argv[1], sys.argv[2]), "--full" in sys.argv)
