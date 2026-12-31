"""For the turns that are missing from our SUMO map: what does OpenStreetMap itself say?

For each missing turn (from turnbacks.py --out) we walk the raw OpenStreetMap roads and sort it into:
  (a) banned or impossible in OpenStreetMap:
      'a-rule'  = a turn restriction, or lane arrows without that direction;
      'a-shape' = the roads as drawn give no DIRECT way to make the turn (median, one-way, not joined).
                  This rests on OpenStreetMap being drawn completely, so the owner can confirm it.
  (b) lost by our converter: OpenStreetMap allows it (roads joined, right direction, no ban).
      'b-arrows' = the lane arrows even show it; 'b-default' = allowed only because nothing bans it.
  (c) OpenStreetMap says nothing useful: the move is a U-turn in all but name, and no lane arrow or
      rule says it is allowed. For the owner to look at; never filled in.

Usage:
  python3 missing_turns.py --net NET --events events.csv --osm roads.json relations.json
                           --places places.json --out DIR
Writes DIR/missing_turns.csv and, for the (b) ones that can be added, DIR/net_turns.net.xml.gz.
"""
import argparse
import collections
import csv
import heapq
import json
import math
import os
import sys

from roadnet import RoadNet, Restrictions, way_number
from uturns import OSM, write_copy, write_csv

REACH = 300.0        # metres of OpenStreetMap road a turn through one big crossroads may use (ASSUMED)
MARGIN = 40.0        # degrees a road may wobble outside the angle of the turn and still be "direct" (ASSUMED)
KX, KY = 74700.0, 111200.0      # metres per degree of longitude / latitude in Ulaanbaatar


def metres(p, q):
    return math.hypot((p[0] - q[0]) * KX, (p[1] - q[1]) * KY)


class OsmRoads:
    """OpenStreetMap roads as one-way steps from map point to map point."""

    def __init__(self, osm, rules):
        self.osm, self.rules = osm, rules
        self.pos = {i: (n["lon"], n["lat"]) for i, n in osm.nodes.items()}
        self.out = collections.defaultdict(list)           # point -> [(next point, way, forward?)]
        for wid, way in osm.ways.items():
            tags = way.get("tags", {})
            one = tags.get("oneway")
            if tags.get("junction") == "roundabout" and one is None:
                one = "yes"
            pts = [n for n in way["nodes"] if n in self.pos]
            for a, b in zip(pts, pts[1:]):
                if one != "-1":
                    self.out[a].append((b, wid, True))
                if one not in ("yes", "1", "true"):
                    self.out[b].append((a, wid, False))

    def allowed(self, prev_way, node, way):
        """Is it legal to continue from prev_way onto way at this point (turn restrictions)?"""
        for via, to, kind in self.rules.by_from.get(prev_way, []):
            if via != node:
                continue
            if kind.startswith("no_") and to == way and prev_way != way:
                return False
            if kind.startswith("only_") and to != way:
                return False
        return True

    def angle(self, step, h0):
        """How far this step points away from heading h0 (degrees, + = to the left)."""
        (x1, y1), (x2, y2) = self.pos[step[0]], self.pos[step[1]]
        h = math.degrees(math.atan2((y2 - y1) * KY, (x2 - x1) * KX))
        return (h - h0 + 180) % 360 - 180

    def path(self, starts, goal_steps, h0, turn, reach=REACH):
        """Shortest legal DIRECT drive from any step in `starts` to any step in goal_steps, or None.
        "Direct" = no piece of road on the way points outside the angle of the turn: going past,
        turning round and coming back does not count. h0 = heading of the approach, turn = angle of the turn."""
        low, high = min(0.0, turn) - MARGIN, max(0.0, turn) + MARGIN
        todo = [(0.0, k, [start]) for k, start in enumerate(starts)]
        seen, n = set(), len(todo)
        while todo:
            cost, _, steps = heapq.heappop(todo)
            u, v, way = steps[-1]
            if (u, v, way) in goal_steps:
                return steps
            if (u, v) in seen:
                continue
            seen.add((u, v))
            for w, way2, _ in self.out.get(v, []):
                if w == u:                                   # no turning round on the spot
                    continue
                if way2 != way and not self.allowed(way, v, way2):
                    continue
                d = self.angle((v, w, way2), h0)
                if not (low <= d <= high or (high > 200 and d + 360 <= high)):
                    continue
                # cost = metres from the end of the start piece to the BEGINNING of this step
                c = cost + (metres(self.pos[u], self.pos[v]) if len(steps) > 1 else 0.0)
                if c <= reach:
                    n += 1
                    heapq.heappush(todo, (c, n, steps + [(v, w, way2)]))
        return None


def point_on(net, edge, from_end, back=20.0):
    """A point of the piece about 20 m before its end (from_end=True) or after its start."""
    pts = list(net.net.getEdge(edge).getShape())
    if from_end:
        pts.reverse()
    left = back
    for p, q in zip(pts, pts[1:]):
        d = math.hypot(q[0] - p[0], q[1] - p[1])
        if d >= left:
            return p[0] + (q[0] - p[0]) * left / d, p[1] + (q[1] - p[1]) * left / d
        left -= d
    return pts[-1]


def matching_steps(roads, lonlat, heading, near=25.0, tilt=35.0):
    """The OpenStreetMap steps that lie at this place and point this way.
    (Matching by place, not by number: one piece of our map can be made of several OpenStreetMap ways.)"""
    out = []
    px, py = lonlat[0] * KX, lonlat[1] * KY
    for u, steps in roads.out.items():
        ux, uy = roads.pos[u][0] * KX, roads.pos[u][1] * KY
        for v, way, _ in steps:
            vx, vy = roads.pos[v][0] * KX, roads.pos[v][1] * KY
            dx, dy = vx - ux, vy - uy
            length2 = dx * dx + dy * dy or 1.0
            t = max(0.0, min(1.0, ((px - ux) * dx + (py - uy) * dy) / length2))
            d = math.hypot(px - ux - t * dx, py - uy - t * dy)
            turn = (math.degrees(math.atan2(dy, dx)) - heading + 180) % 360 - 180
            if d <= near and abs(turn) <= tilt:
                out.append((d, (u, v, way)))
    return [step for _, step in sorted(out)]


def heading_at(net, edge, at_end, span=40.0):
    """Which way a piece points at its end (or at its start), over about 40 m: roads curve,
    so the direction from one end of a long piece to the other can be misleading."""
    pts = list(net.net.getEdge(edge).getShape())
    if at_end:
        pts.reverse()
    x0, y0 = pts[0]
    far = next((p for p in pts[1:] if math.hypot(p[0] - x0, p[1] - y0) >= span), pts[-1])
    dx, dy = far[0] - x0, far[1] - y0
    if at_end:
        dx, dy = -dx, -dy
    return math.degrees(math.atan2(dy, dx))


def turn_angle(net, a, b):
    """Degrees to turn from the end of piece a onto the start of piece b (+ = to the left)."""
    return (heading_at(net, b, False) - heading_at(net, a, True) + 180) % 360 - 180


def turn_kind(net, a, b):
    """'left', 'right', 'through' or 'u-turn', from the headings of the two pieces."""
    angle = turn_angle(net, a, b)
    if abs(angle) > 150:
        return "u-turn"
    if abs(angle) < 30:
        return "through"
    return "left" if angle > 0 else "right"


def lane_arrows(osm, way, forward):
    """The arrows painted on each lane, e.g. ['left', 'through;right'], or None if not mapped."""
    tags = osm.ways.get(way, {}).get("tags", {})
    if forward:
        text = tags.get("turn:lanes") if tags.get("oneway") == "yes" else tags.get("turn:lanes:forward")
        text = text or tags.get("turn:lanes")
    else:
        text = tags.get("turn:lanes:backward")
    return text.split("|") if text else None


def arrows_say(arrows, kind):
    """True = some lane shows this direction, False = every lane has an arrow and none does, None = can't tell."""
    want = {"left": ("left", "slight_left", "sharp_left"), "right": ("right", "slight_right", "sharp_right"),
            "through": ("through",), "u-turn": ("reverse",)}[kind]
    if not arrows:
        return None
    if any(any(w in lane.split(";") for w in want) for lane in arrows):
        return True
    return False if all(lane not in ("", "none") for lane in arrows) else None


def sort_turn(net, roads, rules, a, q, lonlat):
    """Put one missing turn a -> q into a group. Returns (group, reason, OpenStreetMap way steps)."""
    begins = matching_steps(roads, lonlat(point_on(net, a, True)), heading_at(net, a, True))
    near_goals = set(matching_steps(roads, lonlat(point_on(net, q, False)), heading_at(net, q, False)))
    if not begins or not near_goals:
        return "c", "road piece could not be matched to the OpenStreetMap file", None
    way_a, forward = begins[0][2], next(f for v, w, f in roads.out[begins[0][0]]
                                        if v == begins[0][1] and w == begins[0][2])
    kind = turn_kind(net, a, q)
    h0 = heading_at(net, a, True)
    turn = turn_angle(net, a, q)
    reach = REACH
    if kind == "u-turn":                  # turning round AT the crossroads: keep it short, count it leftwards
        turn, reach = 180.0, 100.0
    arrows = lane_arrows(roads.osm, way_a, forward)
    say = arrows_say(arrows, kind)
    if rules.banned(a, q, net.to[a]):
        return "a-rule", f"turn restriction {rules.banned(a, q, net.to[a])} in OpenStreetMap", None
    steps = roads.path(begins, near_goals, h0, turn, reach)
    if steps is None:
        if OsmRoads(roads.osm, Restrictions()).path(begins, near_goals, h0, turn, reach):
            return "a-rule", "a turn restriction on the way through the junction forbids it", None
        return "a-shape", "OpenStreetMap has no direct road for it (median, one-way or not joined)", None
    if say is False:
        return "a-rule", f"lane arrows on the approach show no {kind} ({'|'.join(arrows)})", steps
    if say is True:
        return "b-arrows", f"joined in OpenStreetMap and the lane arrows show {kind}", steps
    if kind == "u-turn":
        return "c", "would be a turn back at the junction; no arrow or rule says if it is allowed", steps
    return "b-default", f"roads joined in the right direction, no restriction ({kind} turn)", steps


def missing_connection(net, a, q, steps):
    """Where exactly is our map broken? Follow the OpenStreetMap ways over our pieces and return the first
    pair of touching pieces that are not connected (or (a, q) itself if they touch)."""
    if net.to[a] == net.frm[q]:
        return a, q
    order = []
    for _, _, way in steps:
        if not order or order[-1] != way:
            order.append(way)
    here = a
    for way in order[1:]:
        options = [b for b in net.net.getNode(net.to[here]).getOutgoing()]
        options = [b.getID() for b in options if way_number(b.getID()) == way and b.getID() in net.length
                   and not net.opposite_heading(here, b.getID())]
        if not options:
            continue                      # this short way was melted into the junction
        nxt = options[0]
        if nxt not in net.succ[here]:
            return here, nxt
        here = nxt
    if q not in net.succ[here] and net.to[here] == net.frm[q]:
        return here, q
    return None


def landmark(places, lonlat):
    """The nearest well-known public place, to help find the spot."""
    best, bd = "", 400.0
    for p in places:
        d = metres((p[0], p[1]), lonlat)
        if d < bd:
            best, bd = p[2], d
    return f"{best} ({bd:.0f} m)" if best else ""


def read_places(path):
    good = {"school", "university", "college", "kindergarten", "hospital", "fuel", "marketplace", "bank",
            "cinema", "theatre", "police", "townhall", "place_of_worship", "bus_station", "post_office"}
    out = []
    for e in json.load(open(path, encoding="utf-8"))["elements"]:
        t = e.get("tags", {})
        name = t.get("name")
        lat = e.get("lat") or e.get("center", {}).get("lat")
        lon = e.get("lon") or e.get("center", {}).get("lon")
        if name and lat and (t.get("amenity") in good or t.get("shop") in ("mall", "department_store")):
            out.append((lon, lat, name))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--net", required=True)
    ap.add_argument("--events", required=True, help="CSV written by turnbacks.py --out")
    ap.add_argument("--osm", nargs=2, required=True, metavar=("ROADS", "RELATIONS"))
    ap.add_argument("--places", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    os.makedirs(args.out, exist_ok=True)

    net = RoadNet(args.net)
    osm, rules = OSM.load(args.osm[0]), Restrictions.load(args.osm[1])
    roads = OsmRoads(osm, rules)
    places = read_places(args.places)
    lonlat = lambda xy: net.lonlat(*xy)
    with open(args.events, encoding="utf-8") as f:
        count = collections.Counter((r["missed_from"], r["missed_to"]) for r in csv.DictReader(f)
                                    if r.get("missed_from"))

    rows, additions = [], []
    for (a, q), n in count.most_common():
        group, reason, steps = sort_turn(net, roads, rules, a, q, lonlat)
        lon, lat = lonlat(net.node_xy(net.to[a]))
        fix = None
        if group.startswith("b"):
            fix = missing_connection(net, a, q, steps)
            if fix:
                additions.append((fix, turn_kind(net, a, q)))
        rows.append({"turn_backs": n, "group": group, "turn": turn_kind(net, a, q), "from": a, "to": q,
                     "from_street": net.name[a], "to_street": net.name[q], "lat": round(lat, 5),
                     "lon": round(lon, 5), "near": landmark(places, (lon, lat)), "reason": reason,
                     "repair": f"{fix[0]} -> {fix[1]}" if fix else ""})
    write_csv(os.path.join(args.out, "missing_turns.csv"), rows)
    total = sum(count.values())
    by_group = collections.Counter()
    for r in rows:
        by_group[r["group"]] += r["turn_backs"]
    print(f"{len(rows)} different missing turns, {total} turn-backs")
    for g in ("a-rule", "a-shape", "b-arrows", "b-default", "c"):
        print(f"  {g:10s} {by_group[g]:6d}  {100 * by_group[g] / max(total, 1):5.1f} %")
    for r in rows[:20]:
        print(f"  [{r['group']}] {r['turn_backs']:4d}  {r['turn']:7s} {r['lat']},{r['lon']}  "
              f"{r['from_street']} -> {r['to_street']}  near {r['near']}  | {r['reason']}  {r['repair']}")

    # write the repair copy: the (b) turns, added with the outer lane on the side of the turn
    con = sorted({fix for fix, _ in additions})
    if con:
        kinds = {fix: kind for fix, kind in additions}
        lanes = {}
        for a, b in con:
            left = kinds[a, b] in ("left", "u-turn")
            lanes[a, b] = (net.lanes[a] - 1, net.lanes[b] - 1) if left else (0, 0)
        out_net = os.path.join(args.out, "net_turns.net.xml.gz")
        write_copy(args.net, [], out_net, args.out, con, net=net, lanes=lanes)
        write_copy(args.net, [], os.path.join(args.out, "net_control.net.xml.gz"), args.out, net=net)
        new = RoadNet(out_net)
        added = [p for p in con if p[1] in new.succ.get(p[0], [])]
        print(f"repair copy: {len(added)} of {len(con)} connections added -> {out_net}")
    else:
        print("no connection to add")
    return 0


if __name__ == "__main__":
    sys.exit(main())
