"""Version 4: the Bayanburd roundabout and the split before junction 2, drawn by hand.

Road lines: MAPPED. They are OpenStreetMap's own ways, which edges.edg.xml already carries.
Lanes per road: MAPPED (OpenStreetMap "lanes" tag).
Which lane leads to which, right of way, junction outlines, speeds: ASSUMED (rules below).
What the map converter had done instead: junction outlines so big that the ring pieces shrank to
10-34 m, extra lanes (6 lanes on a two-lane exit ring's neighbour) and 100 km/h on 10 m pieces.
"""
import math
import xml.etree.ElementTree as ET

# the ring, in driving order (all one way)
RING = ["1527901564#0", "1527901564#1", "1527901564#2", "58269120#0", "58269120#1", "58269120#2"]
# the nodes where a road joins the ring. A light can be added at any of them without redrawing.
ENTRY_NODES = ["722658336", "2086224559", "1653146478"]

# lanes of the pieces we redraw (MAPPED: OpenStreetMap lanes tag)
LANES = dict({r: 2 for r in RING}, **{
    "356298483#0": 2, "356298483#1": 2, "356298483#2": 2, "32297473": 2, "198492220": 2,
    "332726687#0": 2, "332726687#1": 2, "1475201391": 1, "198492224#0": 3})
# pieces with no mapped speed limit (the converter had given them 80 or 100 km/h): ring speed
NO_LIMIT_MAPPED = ["356298483#0", "356298483#1", "356298483#2", "32297473", "198492220",
                   "332726687#0", "332726687#1"]

SIDE_ACCEL = 2.0        # m/s2 sideways in a curve: ring speed = root of (this x ring radius). ASSUMED
RING_PRIORITY = 13      # higher than every road that joins: cars on the ring go first. ASSUMED
RING_CUT = 3.0          # metres of a ring piece that belong to the junction at each end. ASSUMED
SPLIT_CUT = 10.0        # the same for the three roads at the split before junction 2. ASSUMED
ARM_SHARE = 0.35        # one junction may take at most this share of a short road. ASSUMED
LANE = 3.2              # metres
CLEAR = 2.8             # lane centres of two roads must be this far apart outside a junction. ASSUMED

# ---- which lane leads where -------------------------------------------------------------------
# {from road: [(to road, from lane, to lane)]}. Lane 0 is the right-hand (outer) lane.
SAME = lambda road: [(road, 0, 0), (road, 1, 1)]          # both lanes straight on  # noqa: E731
# Ring rule: a car keeps its lane, and BOTH ring lanes may leave, each into its own side of the
# exit. So no car ever has to change lane on the ring. ASSUMED.
TURNS = {
    "1447107119": SAME("1527901564#0"),
    "58269120#2": SAME("1527901564#0"),
    "1527901564#0": SAME("1527901564#1") + [("198492224#0", 0, 0), ("198492224#0", 1, 1),
                                            ("198492224#0", 1, 2)],
    "1527901564#1": SAME("1527901564#2"),
    "356298483#2": SAME("1527901564#2"),
    "1527901564#2": SAME("58269120#0") + SAME("262059430"),
    "58269120#0": SAME("58269120#1"),
    "1543026278": SAME("58269120#1") + [("58269120#1", 2, 1)],      # three lanes become two
    "58269120#1": SAME("58269120#2") + SAME("58269091"),
    # the roads on the south-west side
    # (the slip road leaves on the LEFT, so only the leftmost lane feeds it: no crossing paths)
    "198492224#0": SAME("198492224#1") + [("198492224#1", 2, 2), ("332726687#0", 2, 0),
                                          ("332726687#0", 2, 1)],
    "332726687#0": SAME("332726687#1") + [("1475201391", 1, 0)],
    "332726687#1": [("262059428#0", 0, 0), ("262059428#0", 1, 1), ("262059428#0", 1, 2),
                    ("356298483#0", 1, 1)],
    "386644347#3": SAME("356298483#0") + [("356298483#0", 2, 1)],   # three lanes become two
    "356298483#0": SAME("356298483#1") + [("198492220", 0, 0), ("198492220", 0, 1)],
    "356298475": SAME("356298483#1") + [("198492220", 0, 0), ("198492220", 0, 1)],
    "1475201391": [("356298483#1", 0, 1), ("198492220", 0, 0), ("198492220", 0, 1)],
    "356298483#1": SAME("356298483#2"),
    "32297473": SAME("356298483#2"),
    "198492220": [("198492223#0", 0, 0), ("32297473", 1, 1)],
    "-198492223#0": [("32297473", 0, 0), ("32297473", 0, 1)],
}

# ---- the split before junction 2 (avenue > slip road) -----------------------------------------
# Each slip lane gets its own avenue lane, so one lane no longer feeds both. ASSUMED.
SPLIT_NODE = "2496989353"
SPLIT_SLIP = "427358482#0"
SPLIT_TURNS = {"1528252073#0": [("427358482#0", 0, 0), ("427358482#0", 1, 1), ("1528252073#1", 1, 0),
                                ("1528252073#1", 1, 1), ("1528252073#1", 2, 2)]}
# metres the slip road is drawn further right at the split: smallest 0.5 m step that leaves CLEAR
# between it and the avenue (measured on the built map, see the test)
SPLIT_SHIFT = 5.5


# ---- small geometry helpers -------------------------------------------------------------------
def line_of(edge, points):
    """The road's drawn line as a list of (x, y)."""
    if edge.get("shape"):
        return [tuple(map(float, p.split(",")[:2])) for p in edge.get("shape").split()]
    return [points[edge.get("from")], points[edge.get("to")]]


def length(line):
    return sum(math.dist(a, b) for a, b in zip(line, line[1:]))


def along(line, metres):
    """(point, direction) after `metres` along the line."""
    for a, b in zip(line, line[1:]):
        step = math.dist(a, b)
        if metres <= step and step > 0:
            u = ((b[0] - a[0]) / step, (b[1] - a[1]) / step)
            return (a[0] + u[0] * metres, a[1] + u[1] * metres), u
        metres -= step
    a, b = line[-2], line[-1]
    step = math.dist(a, b) or 1.0
    return b, ((b[0] - a[0]) / step, (b[1] - a[1]) / step)


def away(p, line):
    """Distance from a point to a line."""
    best = math.inf
    for (ax, ay), (bx, by) in zip(line, line[1:]):
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy
        t = 0 if l2 == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / l2))
        best = min(best, math.hypot(p[0] - ax - t * dx, p[1] - ay - t * dy))
    return best


def ring_radius(edges, points):
    pts = [p for r in RING for p in line_of(edges[r], points)[1:]]
    cx, cy = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
    return sum(math.dist(p, (cx, cy)) for p in pts) / len(pts)


def ring_speed(radius):
    return math.sqrt(SIDE_ACCEL * radius)


# ---- the drawing ------------------------------------------------------------------------------
def outline(node, arms):
    """The junction's shape. arms = [(road, lanes, line leading AWAY from the node)].
    A ring piece gives up RING_CUT metres. A road that joins or leaves is cut back to where its
    lanes are clear of the other roads there (but at most ARM_SHARE of a short road)."""
    corners = []
    for road, lanes, line in sorted(arms, key=lambda arm: math.atan2(*along(arm[2], 1.0)[1][::-1])):
        cut = RING_CUT
        if road not in RING:
            u = along(line, 1.0)[1]
            beside = [(n, other) for r, n, other in arms if r not in (road, "-" + road)
                      and road != "-" + r          # a road's own other direction does not count
                      and u[0] * along(other, 1.0)[1][0] + u[1] * along(other, 1.0)[1][1] > 0]
            most = max(RING_CUT, ARM_SHARE * length(line))
            while cut < most:
                p = along(line, cut)[0]
                if all(away(p, other) >= (lanes + n) * LANE / 2 - (LANE - CLEAR) for n, other in beside):
                    break
                cut += 0.5
        corners += corners_at(line, cut, lanes)
    return corners


def corners_at(line, cut, lanes):
    """The two corners of a road where the junction ends: its right side first."""
    p, u = along(line, cut)
    side = lanes * LANE / 2 + 0.5
    return [(p[0] + u[1] * side, p[1] - u[0] * side), (p[0] - u[1] * side, p[1] + u[0] * side)]


def set_turns(links, turns):
    """Replace ALL turns of the roads named in `turns`."""
    root = links.getroot()
    for c in root.findall("connection"):
        if c.get("from") in turns:
            root.remove(c)
    for a, ways in turns.items():
        for b, i, j in ways:
            ET.SubElement(root, "connection", {"from": a, "to": b, "fromLane": str(i), "toLane": str(j)})


def tables(nodes, edges):
    points = {n.get("id"): (float(n.get("x")), float(n.get("y"))) for n in nodes.getroot().findall("node")}
    return points, {e.get("id"): e for e in edges.getroot().findall("edge")}


def arms_at(node, roads, points):
    """[(road, lanes, line leading away from the node)] for every road at this node."""
    out = []
    for name, e in roads.items():
        if node in (e.get("from"), e.get("to")):
            line = line_of(e, points)
            out.append((name, int(e.get("numLanes")), line if e.get("from") == node else line[::-1]))
    return out


def set_outline(nodes, node, corners):
    element = nodes.getroot().find("node[@id='%s']" % node)
    element.set("shape", " ".join("%.2f,%.2f" % p for p in corners))


def draw_roundabout(nodes, edges, links):
    points, roads = tables(nodes, edges)
    speed = ring_speed(ring_radius(roads, points))
    for name, lanes in LANES.items():
        e = roads[name]
        e.set("numLanes", str(lanes))
        for child in list(e):
            e.remove(child)
        if name in RING or name in NO_LIMIT_MAPPED:
            e.set("speed", "%.2f" % speed)
        if name in RING:
            e.set("priority", str(RING_PRIORITY))
    set_turns(links, TURNS)
    for c in links.getroot().findall("connection"):
        if c.get("to") in RING:                             # entering the ring at ring speed
            c.set("speed", "%.2f" % speed)
        # leaving from the inner lane crosses the outer lane: wait BEFORE the junction, not in the
        # middle of it (in the middle, trial runs had cars hit side-on). ASSUMED
        if c.get("from") in RING and c.get("to") not in RING and c.get("fromLane") == "1":
            c.set("contPos", "0")
    mine = {roads[r].get(end) for r in LANES for end in ("from", "to")}
    for node in sorted(mine):
        set_outline(nodes, node, outline(node, arms_at(node, roads, points)))


def draw_split(nodes, edges, links, shift_road, metres=SPLIT_SHIFT):
    """The split before junction 2. shift_road = the function that moves a drawn line sideways."""
    if metres:
        shift_road(nodes, edges, SPLIT_SLIP, SPLIT_NODE, metres)
    set_turns(links, SPLIT_TURNS)
    points, roads = tables(nodes, edges)
    corners = []
    for road, lanes, line in sorted(arms_at(SPLIT_NODE, roads, points),
                                    key=lambda arm: math.atan2(*along(arm[2], 1.0)[1][::-1])):
        corners += corners_at(line, SPLIT_CUT, lanes)
    set_outline(nodes, SPLIT_NODE, corners)
