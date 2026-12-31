"""Where does a turning car stand while it waits inside a junction, and is that spot in someone's way?

SUMO lets some turning cars drive into the junction and stop at a "waiting spot" until the road is
clear.  If that spot lies on the path of the traffic it is waiting FOR, that traffic drives straight
through the waiting car.  This module measures that from the drawing of the net alone.

    python3 waiting.py NET.net.xml[.gz] NODE_ID [NODE_ID ...]
"""
import gzip
import math
import sys
import xml.etree.ElementTree as ET

CAR_LENGTH = 5.0  # SUMO's default car, metres
CLEAR = 1.8       # a car's centre line must stay this far from another path (two half widths), ASSUMED


def read(path):
    """Read the parts of a net file we need."""
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rb") as f:
        root = ET.parse(f).getroot()
    lanes = {l.get("id"): [tuple(map(float, p.split(",")[:2])) for p in l.get("shape").split()]
             for e in root.findall("edge") for l in e.findall("lane")}
    cons = root.findall("connection")
    nxt = {(c.get("from"), c.get("fromLane")): c.get("via") for c in cons if c.get("from").startswith(":")}
    nodes = {j.get("id"): j for j in root.findall("junction")}
    lights = {t.get("id"): [p.get("state") for p in t.findall("phase")] for t in root.findall("tlLogic")}
    return lanes, cons, nxt, nodes, lights


def chain(via, nxt):
    """All inner lanes of one connection, in driving order (one or two of them)."""
    out = []
    while via:
        out.append(via)
        edge, lane = via.rsplit("_", 1)
        via = nxt.get((edge, lane))
    return out


def length(shape):
    return sum(math.dist(a, b) for a, b in zip(shape, shape[1:]))


def point_at(shape, s):
    """Point at distance s along a line."""
    for a, b in zip(shape, shape[1:]):
        d = math.dist(a, b)
        if s <= d and d > 0:
            return (a[0] + (b[0] - a[0]) * s / d, a[1] + (b[1] - a[1]) * s / d)
        s -= d
    return shape[-1]


def distance(p, shape):
    best = math.inf
    for (ax, ay), (bx, by) in zip(shape, shape[1:]):
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy
        t = 0 if l2 == 0 else max(0, min(1, ((p[0] - ax) * dx + (p[1] - ay) * dy) / l2))
        best = min(best, math.hypot(p[0] - ax - t * dx, p[1] - ay - t * dy))
    return best


_grouped = {}


def grouped_by_junction(cons):
    """{junction: its own movements}, worked out once per net (searching all of them each time is too slow for a city)."""
    if id(cons) not in _grouped or _grouped[id(cons)][0] is not cons:
        groups = {}
        for c in cons:
            via = c.get("via", "")
            if via and not c.get("from").startswith(":"):
                groups.setdefault(via[1:].rsplit("_", 2)[0], []).append(c)
        _grouped[id(cons)] = (cons, groups)
    return _grouped[id(cons)][1]


def connections_at(node, net):
    """The junction's own movements, in the order of SUMO's right-of-way table."""
    lanes, cons, nxt, nodes = net[:4]
    order = nodes[node].get("incLanes").split()
    mine = list(grouped_by_junction(cons).get(node, []))
    mine.sort(key=lambda c: (order.index(f"{c.get('from')}_{c.get('fromLane')}"), int(c.get("via").split("_")[-2]),
                             int(c.get("via").split("_")[-1])))
    return mine


def path_of(c, net, tail=25.0):
    """A movement's drawn path: end of the arriving lane, the inner lanes, start of the leaving lane."""
    lanes, nxt = net[0], net[2]
    come = lanes[f"{c.get('from')}_{c.get('fromLane')}"]
    go = lanes[f"{c.get('to')}_{c.get('toLane')}"]
    come_tail = [point_at(come, max(length(come) - tail, 0))] + [come[-1]]
    head = [go[0], point_at(go, min(tail, length(go)))]
    return come_tail + [p for l in chain(c.get("via"), nxt) for p in lanes[l]] + head


def body(c, s, net):
    """Points along a car of this movement whose front is s metres inside the junction."""
    lanes, nxt = net[0], net[2]
    come = lanes[f"{c.get('from')}_{c.get('fromLane')}"]
    first = lanes[c.get("via")]
    pts = []
    for k in range(int(CAR_LENGTH / 0.25) + 1):
        d = s - k * 0.25
        pts.append(point_at(first, d) if d >= 0 else point_at(come, max(length(come) + d, 0)))
    return pts


def yields_to(node, net):
    """{index of movement: indexes of the movements it has to give way to} from the net's request table."""
    nodes = net[3]
    out = {}
    for r in nodes[node].findall("request"):
        response = r.get("response")[::-1]
        out[int(r.get("index"))] = [j for j, bit in enumerate(response) if bit == "1"]
    return out


def green_together(a, b, net):
    """Can movements a and b move at the same time?  Always, unless one traffic light keeps them apart."""
    if not a.get("tl") or a.get("tl") != b.get("tl"):
        return True
    i, j = int(a.get("linkIndex")), int(b.get("linkIndex"))
    return any(state[i] in "Gg" and state[j] in "Ggy" for state in net[4][a.get("tl")])


def waiting_spots(node, net):
    """One row per movement with a waiting spot inside the junction:
    how close the waiting car is to each path it waits for, and the furthest spot that is clear."""
    lanes, nxt = net[0], net[2]
    mine = connections_at(node, net)
    give = yields_to(node, net)
    rows = []
    for i, c in enumerate(mine):
        parts = chain(c.get("via"), nxt)
        if len(parts) < 2:
            continue
        spot = length(lanes[parts[0]])
        foes = [(mine[j], path_of(mine[j], net)) for j in give.get(i, [])
                if mine[j].get("from") != c.get("from")]
        if not foes:
            continue

        def gaps(s):
            b = body(c, s, net)
            return [min(distance(p, path) for p in b) for _, path in foes]

        now = gaps(spot)
        clear = None
        s = spot
        while s >= 0.1:
            if min(gaps(s)) >= CLEAR:
                clear = round(s, 1)
                break
            s -= 0.25
        # third value: True if both lights can be green at once, False if the other one only gets
        # green later (the waiting car is then still standing there when its own green has ended)
        blocking = [(f"{f.get('from')}_{f.get('fromLane')}->{f.get('to')}", round(g, 2), green_together(c, f, net))
                    for (f, _), g in zip(foes, now) if g < CLEAR]
        rows.append(dict(index=i, move=f"{c.get('from')}_{c.get('fromLane')}->{c.get('to')}_{c.get('toLane')}",
                         spot=round(spot, 1), clear_spot=clear, blocks=blocking))
    return rows


if __name__ == "__main__":
    net = read(sys.argv[1])
    for node in sys.argv[2:]:
        print(node)
        for r in waiting_spots(node, net):
            print(f"  {r['move']:50s} waits {r['spot']:5.1f} m in; furthest clear spot {r['clear_spot']}; "
                  f"in the way of {r['blocks']}")
