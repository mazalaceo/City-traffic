"""Small geometry helpers, and the free length between two roadways."""
import math
import re
import xml.etree.ElementTree as ET

LANE_WIDTH = 3.2     # m, ASSUMED (SUMO's default; the map gives no widths)
ROOM = 5.0           # m: a car can stand in the middle only from this length (ASSUMED, PLAN.md)


def direction(a, b):
    """Degrees, from point a to point b."""
    return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))


def apart(h, k, line=False):
    """Degrees between two directions (0-180); with line=True between two lines (0-90)."""
    d = abs((h - k + 180) % 360 - 180)
    return min(d, 180 - d) if line else d


def heading(shape, at_end, over=25.0):
    """Direction of travel on the last (or first) `over` metres of a road."""
    points = shape[::-1] if at_end else shape
    here, done = points[0], 0.0
    for a, b in zip(points, points[1:]):
        done += math.dist(a, b)
        here = b
        if done >= over:
            break
    return direction(here, points[0]) if at_end else direction(points[0], here)


def off_line(point, shape):
    """Distance from a point to a line."""
    best = 1e18
    for a, b in zip(shape, shape[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        t = 0 if not dx and not dy else max(0, min(1, ((point[0] - a[0]) * dx + (point[1] - a[1]) * dy)
                                                   / (dx * dx + dy * dy)))
        best = min(best, math.hypot(point[0] - a[0] - t * dx, point[1] - a[1] - t * dy))
    return best


def input_map(path):
    """The converter's input: {way: (points, tags)} and {point: (lon, lat)}."""
    ways, nodes = {}, {}
    for _, e in ET.iterparse(path):
        if e.tag == "node":
            nodes[e.get("id")] = (float(e.get("lon")), float(e.get("lat")))
            e.clear()
        elif e.tag == "way":
            ways[e.get("id")] = ([n.get("ref") for n in e.findall("nd")],
                                 {t.get("k"): t.get("v") for t in e.findall("tag")})
            e.clear()
    return ways, nodes


def members(name, node, ways, pos):
    """The map points that make up one junction (its name holds their numbers)."""
    out = {n for n in re.findall(r"\d{5,}", name) if n in pos}
    if "#" in name or not out:                      # a long name is cut short: add the points close by
        out |= {n for n, p in pos.items() if math.dist(p, node.getCoord()) < 20}
    return out


def verdict(straight, drawn):
    """`room` needs BOTH the straight free distance and the drawn piece to reach the limit."""
    if straight == "":
        return "UNKNOWN"
    return "room" if straight >= ROOM and drawn >= ROOM else "no room"


def much_longer(straight, drawn):
    """Flag a drawn piece over 1.5 times the straight free distance (ASSUMED), for a person to look at."""
    if straight == "" or drawn == "":
        return ""
    return "look: drawn much longer than straight" if drawn > 1.5 * max(straight, 0) and drawn >= ROOM else ""


def free_length(net, ways, names, tagged, through, in_junction, pos, a, b):
    """The length really free between the two facing roadway edges, from mapped centre lines and lanes.

    across: at right angles to the roadways.  along: along the crossing (what a waiting car gets).
    """
    import speeds
    line, lanes, road_heading, mapped = {}, {}, {}, {}
    for n in (a, b):
        coming, leaving, road_heading[n] = through[n]
        way = speeds.way_of(names.get(coming.getID(), coming.getID()))
        if way not in ways:
            return dict(lanes_a="", lanes_b="", source="", across="", along="")
        line[n] = [pos[p] for p in ways[way][0]]
        mapped[n] = way in tagged
        lanes[n] = int(tagged[way]) if way in tagged else max(coming.getLaneNumber(), leaving.getLaneNumber())
    centre = {n: net.getNode(n).getCoord() for n in (a, b)}
    # the point of each roadway's centre line nearest to the junction, then the distance to the other line
    on = {}
    for n in (a, b):
        points = [pos[p] for p in in_junction[n] if off_line(pos[p], line[n]) < 0.5]
        on[n] = min(points or line[n], key=lambda p: math.dist(p, centre[n]))
    between = (off_line(on[a], line[b]) + off_line(on[b], line[a])) / 2
    across = between - (lanes[a] + lanes[b]) * LANE_WIDTH / 2
    angle = apart(direction(centre[a], centre[b]), road_heading[a], line=True)
    along = across / math.sin(math.radians(max(angle, 10)))
    source = "lanes tagged on the map" if all(mapped.values()) else "lanes ASSUMED by the converter at one end"
    return dict(lanes_a=lanes[a], lanes_b=lanes[b], source=source + f"; lane width {LANE_WIDTH} m ASSUMED",
                across=round(across, 1), along=round(along, 1))
