"""Find places where the two directions of one street are drawn on top of each other.

A road in OpenStreetMap drawn as two one-way lines is turned by SUMO into two strips of
lanes, each centred on its line.  If the lines are closer than the strips are wide, lanes of
the two directions share the same ground, and cars drive through each other in the junction.

    python3 carriageway.py NET.net.xml[.gz] [--near x,y radius]
"""
import math
import sys

import sumolib

LANE = 3.2        # SUMO's default lane width in metres
LOOK = 15.0       # how far from the junction we compare the lanes, ASSUMED
NEAR = 20.0       # also look at roads of a neighbouring junction node this close, ASSUMED
OPPOSITE = 150.0  # headings differing by more than this (degrees) count as "opposite ways", ASSUMED


def heading(a, b):
    """Direction of travel from point a to point b, in degrees."""
    return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))


def points_near_end(shape, at_end, look=LOOK, step=0.5):
    """Points every `step` metres along the last (or first) `look` metres of a lane."""
    line = list(shape[::-1] if at_end else shape)  # always walk away from the junction
    points, left = [], look
    for a, b in zip(line, line[1:]):
        length = math.dist(a, b)
        if length == 0:
            continue
        for k in range(int(min(length, left) / step) + 1):
            f = k * step / length
            points.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))
        left -= length
        if left <= 0:
            break
    return points


def side_distance(p, shape):
    """Distance from point p to a lane's line, but only if p is beside it (not beyond its ends)."""
    best = math.inf
    for a, b in zip(shape, shape[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        length2 = dx * dx + dy * dy
        if length2 == 0:
            continue
        t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / length2
        if 0 <= t <= 1:
            best = min(best, math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy))
    return best


def lane_gap(lane_in, lane_out):
    """Smallest sideways distance between an arriving lane and a leaving lane near the junction."""
    a, b = lane_in.getShape(), lane_out.getShape()
    return min(min((side_distance(p, b) for p in points_near_end(a, True)), default=math.inf),
               min((side_distance(p, a) for p in points_near_end(b, False)), default=math.inf))


def overlaps(net, nodes=None, limit=LANE - 0.4):
    """List (junction, edge in, edge out, smallest distance between their lane centres).
    Lanes side by side without overlap are 3.2 m apart; `limit` leaves 0.4 m of slack (ASSUMED)."""
    found = []
    every = net.getNodes()
    for node in nodes or every:
        close = [n for n in every if math.dist(n.getCoord(), node.getCoord()) <= NEAR]
        for e_in in node.getIncoming():
            for e_out in [e for n in close for e in n.getOutgoing()]:
                if ":" in (e_in.getID()[0], e_out.getID()[0]):
                    continue
                s, t = e_in.getShape(), e_out.getShape()
                turn = abs((heading(s[-2], s[-1]) - heading(t[0], t[1]) + 180) % 360 - 180)
                if turn < OPPOSITE:
                    continue
                gap = min(lane_gap(a, b) for a in e_in.getLanes() for b in e_out.getLanes()
                          if a.allows("passenger") and b.allows("passenger"))
                if gap < limit:
                    found.append((node.getID(), e_in.getID(), e_out.getID(), round(gap, 2)))
    return sorted(found, key=lambda r: r[3])


if __name__ == "__main__":
    net = sumolib.net.readNet(sys.argv[1])
    rows = overlaps(net)
    print(f"{len(rows)} arriving/leaving road pairs drawn on top of each other, "
          f"at {len({r[0] for r in rows})} junctions")
    for row in rows[:40]:
        print("  junction %s  in %s  out %s  lane centres %.2f m apart" % row)
