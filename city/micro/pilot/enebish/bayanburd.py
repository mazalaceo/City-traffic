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
# Version 4.2: at both splits (3 lanes into a 2-lane slip and a 3-lane avenue) no lane feeds two lanes of
# the SAME road: cars from one lane on two paths side by side drove into each other. The middle avenue lane
# is reached by changing lane; it has no turn at junction 2, so no car has to. ASSUMED
SPLIT_TURNS = {"1528252073#0": [("427358482#0", 0, 0), ("427358482#0", 1, 1),
                                ("1528252073#1", 1, 0), ("1528252073#1", 2, 2)],
               "198492224#1": [("427358483", 0, 0), ("427358483", 1, 1),
                               ("198492224#2", 1, 0), ("198492224#2", 2, 2)]}
# metres the slip road is drawn further right at the split: smallest 0.5 m step that leaves CLEAR
# between it and the avenue (measured on the built map, see the test)
SPLIT_SHIFT = 5.5

# ---- where a slip joins the avenue west of junction 1 (version 4.1) ---------------------------
# The slip ran into the avenue on top of it. Only the slip is cut back to where it is clear: moving
# its line instead made a bend of 4 m radius. ASSUMED
MERGE_NODE = "1774294901"
MERGE_AVENUE = ["1191585932#1", "1191585932#2"]


# ---- the slip south-west of the ring (version 4.1) --------------------------------------------
# The exit splits into the avenue and a slip road that goes off to the LEFT. Both were drawn from the
# same middle point, so the slip lay on the avenue. The slip (and the one-lane road branching off it)
# is drawn this many metres further left, full for 30 m and fading over the next 30. Smallest 0.5 m
# step that keeps the two clear (measured on the built map, see the test). ASSUMED
# Where the south road enters the ring its last piece is under 9 m. With the corners taken arm by arm, a car
# waiting there stood ON the ring's lane; taken in order round the middle it stands clear. ASSUMED
SOUTH_ENTRY = "2086224559"

SLIP_SPLIT = "3398626970"
SLIP_ROADS = ["332726687#0", "332726687#1", "1475201391"]
SLIP_BRANCH = "1475201391"
SLIP_FORK = "13827045669"       # where the one-lane road branches off: moves with the slip
SLIP_SHIFT = 4.5
SLIP_BACK = 10.0                  # the move fades out over the last metres before the far junction. ASSUMED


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
def outline(arms, wide=(), short=(), round_order=False):
    """The junction's shape. arms = [(road, lanes, line leading AWAY from the node)].
    A ring piece gives up RING_CUT metres, except those named in `wide`, and so do the roads named in
    `short`. Any other road is cut back to where its lanes are clear of the roads beside it (but at
    most ARM_SHARE of a short road). round_order: take the corners in order round the middle."""
    corners = []
    for road, lanes, line in sorted(arms, key=lambda arm: math.atan2(*along(arm[2], 1.0)[1][::-1])):
        cut = RING_CUT
        if road not in short and (road not in RING or road in wide):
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
    # reorder ONLY an outline that crosses itself: reordering a good one moves where its roads end
    return in_order(corners) if round_order or crosses(corners) else corners


def crosses(points):
    """Does the outline through these points cross itself?"""
    def turn(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    sides = list(zip(points, points[1:] + points[:1]))
    return any(turn(a, b, c) * turn(a, b, d) < -1e-9 and turn(c, d, a) * turn(c, d, b) < -1e-9
               for k, (a, b) in enumerate(sides) for c, d in sides[k + 1:])


def in_order(corners):
    """The same points, going round their middle once: such an outline never crosses itself."""
    cx, cy = sum(p[0] for p in corners) / len(corners), sum(p[1] for p in corners) / len(corners)
    return sorted(corners, key=lambda p: math.atan2(p[1] - cy, p[0] - cx))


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


def move_slip(nodes, edges, metres=None):
    """Draw the slip road `metres` to the left of the avenue at their split. The road that runs on from
    the fork fades back to where it was, and the branch only starts at the new fork: their far ends
    must stay where they were, or cars waiting there stand on another road."""
    metres = SLIP_SHIFT if metres is None else metres
    points, roads = tables(nodes, edges)
    u = along(line_of(roads[SLIP_ROADS[0]], points), 0.0)[1]
    left = (-u[1], u[0])

    def moved(p, share):
        return p[0] + left[0] * metres * share, p[1] + left[1] * metres * share
    for name in SLIP_ROADS:
        line = line_of(roads[name], points)
        if name == SLIP_BRANCH:                     # only its start follows the fork
            roads[name].set("shape", " ".join("%.2f,%.2f" % p for p in [moved(line[0], 1.0)] + line[1:]))
            continue
        dense = [line[0]]
        for a, b in zip(line, line[1:]):            # a point every 5 m at most, so it fades smoothly
            n = max(1, int(math.dist(a, b) / 5.0) + 1)
            dense += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(1, n + 1)]
        fades = roads[name].get("from") == SLIP_FORK        # the first road moves whole
        done, out = 0.0, []
        for k, p in enumerate(dense):
            done += math.dist(dense[k - 1], p) if k else 0.0
            out.append(moved(p, min((length(dense) - done) / SLIP_BACK, 1.0) if fades else 1.0))
        roads[name].set("shape", " ".join("%.2f,%.2f" % p for p in out))
    fork = nodes.getroot().find("node[@id='%s']" % SLIP_FORK)
    x, y = moved(points[SLIP_FORK], 1.0)
    fork.set("x", "%.2f" % x)
    fork.set("y", "%.2f" % y)


def set_outline(nodes, node, corners):
    element = nodes.getroot().find("node[@id='%s']" % node)
    element.set("shape", " ".join("%.2f,%.2f" % p for p in corners))


def draw_roundabout(nodes, edges, links):
    points, roads = tables(nodes, edges)
    speed = ring_speed(ring_radius(roads, points))
    move_slip(nodes, edges)
    points, roads = tables(nodes, edges)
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
        # where a road enters the ring, the ring piece that ARRIVES is cut back like a joining road:
        # with 3 m its last metres lay under the entering lanes
        wide = [r for r in RING if node in ENTRY_NODES and roads[r].get("to") == node]
        set_outline(nodes, node, outline(arms_at(node, roads, points), wide, round_order=node == SOUTH_ENTRY))


def draw_merge(nodes, edges):
    points, roads = tables(nodes, edges)
    set_outline(nodes, MERGE_NODE, outline(arms_at(MERGE_NODE, roads, points), short=MERGE_AVENUE))


def draw_split(nodes, edges, links, shift_road, metres=SPLIT_SHIFT):
    """The split before junction 2. shift_road = the function that moves a drawn line sideways."""
    if metres:
        shift_road(nodes, edges, SPLIT_SLIP, SPLIT_NODE, metres)
    set_turns(links, SPLIT_TURNS)
    points, roads = tables(nodes, edges)
    corners = []
    for road, lanes, line in arms_at(SPLIT_NODE, roads, points):
        corners += corners_at(line, SPLIT_CUT, lanes)
    set_outline(nodes, SPLIT_NODE, in_order(corners))
