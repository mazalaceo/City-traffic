"""Step 1 of PLAN.md: list the small crossings of divided roads that the map cuts in two.  No simulation.

python3 pairs.py --net v25p/working.net.xml.gz --routes routes.rou.xml --trips trips.xml \
    --old-to-new old_to_new.json --osm working.osm.xml --relations working_relations.json \
    --extract roads.json --changes changes.csv --frozen bench60/net.xml.gz --out pairs.csv

--osm is the converter's input (it holds the small streets; its point numbers are the junction names).
"""
import argparse
import collections
import csv
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "working_v2"))
import geometry as g                       # this folder
import speeds                              # working_v2: the map way behind a road name
import sumolib

SHORT = 5.0          # m: a piece under one car length (ASSUMED, PLAN.md)
MAIN = ("highway.trunk", "highway.primary", "highway.secondary", "highway.tertiary")
THROUGH = 45.0       # degrees: a roadway runs on through a junction if in and out differ less (ASSUMED)
OPPOSITE = 135.0     # degrees: two directions are opposite above this (ASSUMED)
ALONG = 45.0         # degrees: for a piece that is a main road itself: a road this close to the piece's
                     # direction is that road's own continuation, not the roadway it crosses (ASSUMED)


def cars(edge):
    return edge.allows("passenger")


def short_pieces(net):
    """{(junction, junction): [roads under 5 m between them]}"""
    out = collections.defaultdict(list)
    for e in net.getEdges():
        a, b = e.getFromNode().getID(), e.getToNode().getID()
        if not e.getFunction() and cars(e) and a != b and e.getLength() < SHORT:
            out[tuple(sorted((a, b)))].append(e)
    return out


def main_roads(node, other):
    """[(road, heading, is it coming in)] main roads at a junction, not counting the roads to `other`."""
    out = []
    for coming, edges in ((True, node.getIncoming()), (False, node.getOutgoing())):
        for e in edges:
            far = e.getFromNode() if coming else e.getToNode()
            if e.getType() in MAIN and cars(e) and far.getID() != other:
                out.append((e, g.heading(e.getShape(), at_end=coming), coming))
    return out


def roadway(roads):
    """The roadway that runs through a junction: (in road, out road, heading), or None."""
    best = None
    for e, h, coming in roads:
        if not coming:
            continue
        for o, k, c in roads:
            if not c and g.apart(h, k) < THROUGH:
                rank = (e.getPriority(), e.getLaneNumber() + o.getLaneNumber())
                if best is None or rank > best[0]:
                    best = (rank, e, o, h)
    return best[1:] if best else None


def classify(net, a, b, pieces):
    """What a short piece is: ("pair", {a: roadway, b: roadway}) or (the reason it is not, None)."""
    A, B = net.getNode(a), net.getNode(b)
    axis = g.direction(A.getCoord(), B.getCoord())
    at = {a: main_roads(A, b), b: main_roads(B, a)}
    if not at[a] and not at[b]:
        return "small street to small street", None
    if all(p.getType() in MAIN for p in pieces):
        along = g.heading(max(pieces, key=lambda p: p.getLength()).getShape(), at_end=True)
        if any(g.apart(along, h, line=True) < 30 for n in at.values() for _, h, _ in n):
            return "end-to-end of main roads", None
        at = {n: [r for r in roads if g.apart(r[1], axis, line=True) >= ALONG] for n, roads in at.items()}
    if not at[a] or not at[b]:
        return "one junction only on a main road", None
    ways = {a: roadway(at[a]), b: roadway(at[b])}
    if not all(ways.values()):
        return "both on main roads: no roadway runs through", None
    if any(g.apart(h, ways[n][2]) > OPPOSITE for n in (a, b) for _, h, _ in at[n]):
        return "both on main roads: a two-way (undivided) road at one end", None
    if g.apart(ways[a][2], ways[b][2]) <= OPPOSITE:
        return "both on main roads: the two roadways do not run in opposite directions", None
    return "pair", ways


def used(routes, pieces_of):
    """Per pair: cars whose route runs over a piece, begins on one, ends on one."""
    which = {e: pair for pair, roads in pieces_of.items() for e in roads}
    over, first, last = collections.Counter(), collections.Counter(), collections.Counter()
    for _, v in g.ET.iterparse(routes):
        if v.tag == "vehicle":
            edges = v.find("route").get("edges").split()
            over.update({which[e] for e in edges if e in which})
            if edges[0] in which:
                first[which[edges[0]]] += 1
            if edges[-1] in which:
                last[which[edges[-1]]] += 1
            v.clear()
    return over, first, last


def trip_ends(trips, pieces_of):
    """Per pair: trips of the demand file that begin or end on a piece."""
    which = {e: pair for pair, roads in pieces_of.items() for e in roads}
    first, last = collections.Counter(), collections.Counter()
    for _, t in g.ET.iterparse(trips):
        if t.tag == "trip":
            if t.get("from") in which:
                first[which[t.get("from")]] += 1
            if t.get("to") in which:
                last[which[t.get("to")]] += 1
            t.clear()
    return first, last


def side(ways, streets, crossing, members, other_members, outward, pos):
    """How the small street goes on beyond one junction: ("same way" / "another way" / "nothing", way)."""
    for w in [crossing] + [w for w in streets.get_at(members) if w != crossing]:
        nodes = ways[w][0]
        for i, n in enumerate(nodes):
            if n not in members:
                continue
            for step in (1, -1):
                j, far = i + step, None
                while 0 <= j < len(nodes) and nodes[j] not in other_members:
                    far = nodes[j]
                    if far not in members and math.dist(pos[far], pos[n]) > 8:
                        break
                    j += step
                if far and far not in members and far not in other_members \
                        and g.apart(g.direction(pos[n], pos[far]), outward) < 60:
                    return ("same way" if w == crossing else "another way"), w
    return "nothing", ""


class Streets:
    """The small-street ways at each map point."""

    def __init__(self, ways):
        self.at = collections.defaultdict(list)
        for w, (nodes, tags) in ways.items():
            if "highway." + tags.get("highway", "") not in MAIN and not tags.get("highway", "").endswith("_link"):
                for n in nodes:
                    self.at[n].append(w)

    def get_at(self, members):
        return list(dict.fromkeys(w for n in members for w in self.at.get(n, [])))


def frozen_crossing(net, frozen, xy_a, xy_b, frozen_roads):
    """Does the frozen map have this crossing: a road across at the same place, and how many junctions."""
    at = lambda p: frozen.convertLonLat2XY(*net.convertXY2LonLat(*p))
    a, b = at(xy_a), at(xy_b)
    mid, axis = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), g.direction(a, b)
    road = any(g.off_line(mid, (p, q)) < 6 and g.apart(g.direction(p, q), axis, line=True) < 30
               for s in frozen_roads for p, q in zip(s, s[1:]))
    near = {n for p in (a, b) for n, q in frozen_roads.nodes if math.dist(p, q) < 8}
    return ("road across" if road else "no road across") + f", {len(near)} junction(s) there"


class Frozen(list):
    """The frozen map's road lines and junction points."""

    def __init__(self, net):
        super().__init__(e.getShape() for e in net.getEdges() if cars(e))
        self.nodes = [(n.getID(), n.getCoord()) for n in net.getNodes()]


def listing(args):
    net = sumolib.net.readNet(args.net)
    frozen = sumolib.net.readNet(args.frozen)
    frozen_roads = Frozen(frozen)
    with open(args.old_to_new, encoding="utf-8") as f:
        names = speeds.raw_names(json.load(f))
    ways, lonlat = g.input_map(args.osm)
    pos = {n: net.convertLonLat2XY(*p) for n, p in lonlat.items()}
    streets = Streets(ways)
    with open(args.extract, encoding="utf-8") as f:
        tagged = {str(e["id"]): e["tags"]["lanes"] for e in json.load(f)["elements"]
                  if e["type"] == "way" and e.get("tags", {}).get("lanes", "").isdigit()}
    with open(args.changes, encoding="utf-8") as f:
        osm_way = {r["way"]: r["source"].split("way ")[-1] for r in csv.DictReader(f)
                   if r["what"] == "local street added"}
    with open(args.relations, encoding="utf-8") as f:
        relations = [r for r in json.load(f)["elements"] if r.get("tags", {}).get("restriction")]

    pieces = short_pieces(net)
    found, other, links = {}, collections.Counter(), 0
    for pair, roads in pieces.items():
        kind, through = classify(net, *pair, roads)
        if kind == "pair":
            found[pair] = through
        else:
            other[kind] += 1
    pieces_of = {pair: [e.getID() for e in pieces[pair]] for pair in found}
    over, _, _ = used(args.routes, pieces_of)
    begin, end = trip_ends(args.trips, pieces_of)
    times = collections.Counter(n for pair in found for n in pair)

    rows = []
    for (a, b), through in sorted(found.items()):
        A, B = net.getNode(a), net.getNode(b)
        roads = pieces[(a, b)]
        members = {n: g.members(n, net.getNode(n), ways, pos) for n in (a, b)}
        crossing = [speeds.way_of(names.get(e.getID(), e.getID())) for e in roads]
        axis = g.direction(A.getCoord(), B.getCoord())
        main_way = crossing[0] in ways and "highway." + ways[crossing[0]][1].get("highway", "") in MAIN
        sides, via = {}, {}
        for n, m, out in ((a, b, axis + 180), (b, a, axis)):
            if crossing[0] in ways:
                sides[n], via[n] = side(ways, streets, crossing[0], members[n], members[m], out, pos)
            else:
                sides[n], via[n] = "nothing", ""
        if sides[a] == sides[b] == "same way":
            evidence = "one mapped way through both roadways"
        elif "nothing" not in (sides[a], sides[b]):
            evidence = "joined ways through both roadways"
        elif (sides[a], sides[b]) != ("nothing", "nothing"):
            evidence = "UNKNOWN: a street goes on beyond one roadway only"
        else:
            evidence = "UNKNOWN: nothing goes on beyond either roadway (only a link between them)"
        bans = collections.Counter(
            r["tags"]["restriction"] for r in relations for m in r.get("members", [])
            if (m["type"] == "node" and str(m["ref"]) in members[a] | members[b])
            or (m["type"] == "way" and str(m["ref"]) in crossing))
        room = g.free_length(net, ways, names, tagged, {a: through[a], b: through[b]}, members, pos, a, b)
        lon, lat = net.convertXY2LonLat((A.getCoord()[0] + B.getCoord()[0]) / 2,
                                        (A.getCoord()[1] + B.getCoord()[1]) / 2)
        light = {n: net.getNode(n).getType().startswith("traffic_light") for n in (a, b)}
        ids = [crossing[0]] + [via[n] for n in (a, b) if via[n]]
        rows.append({
            "junction_a": a, "junction_b": b, "lat": round(lat, 5), "lon": round(lon, 5),
            "road_a": through[a][0].getName(), "road_b": through[b][0].getName(),
            "small_street": next((e.getName() for e in roads if e.getName()), ""),
            "piece_type": roads[0].getType().split(".")[-1],
            "pieces": " ".join(sorted(e.getID() for e in roads)),
            "piece_m": " ".join(f"{e.getLength():.2f}" for e in sorted(roads, key=lambda x: x.getID())),
            "centres_m": round(math.dist(A.getCoord(), B.getCoord()), 1),
            "light_a": "yes" if light[a] else "no", "light_b": "yes" if light[b] else "no",
            "has_light": "yes" if any(light.values()) else "no",
            "planned_cars": over[(a, b)], "trips_begin": begin[(a, b)], "trips_end": end[(a, b)],
            "evidence": evidence, "beyond_a": sides[a], "beyond_b": sides[b],
            "piece_is_main_road": "yes" if main_way else "no",
            "osm_ways": " ".join(dict.fromkeys(osm_way.get(i, i) for i in ids)),
            "turn_bans": "; ".join(f"{k} x{n}" for k, n in sorted(bans.items())) or "none mapped",
            "frozen_map": frozen_crossing(net, frozen, A.getCoord(), B.getCoord(), frozen_roads),
            "lanes_a": room["lanes_a"], "lanes_b": room["lanes_b"], "lanes_source": room["source"],
            "free_across_m": room["across"], "straight_free_m": room["along"],
            "drawn_m": "", "drawn_each_m": "", "room": "", "look": "",
            "junction_in_another_pair": "yes" if times[a] > 1 or times[b] > 1 else "no"})
    # how long netconvert really draws each piece when no outline is wider than its roadway
    import drawings
    plain = [r for r in rows if r["has_light"] == "no"]
    drawn = drawings.measure(args.net, net, plain)
    for r in plain:
        lengths = drawn[r["junction_a"], r["junction_b"]]
        r["drawn_m"], r["drawn_each_m"] = round(min(lengths), 1), " ".join(f"{x:.2f}" for x in lengths)
        r["room"] = g.verdict(r["straight_free_m"], r["drawn_m"])
        r["look"] = g.much_longer(r["straight_free_m"], r["drawn_m"])
    return rows, other


def main(argv=None):
    ap = argparse.ArgumentParser()
    for name in ("--net", "--routes", "--trips", "--old-to-new", "--osm", "--relations", "--extract",
                 "--changes", "--frozen", "--out"):
        ap.add_argument(name, required=True)
    args = ap.parse_args(argv)
    rows, other = listing(args)
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print("pairs", len(rows))
    for light in ("no", "yes"):
        part = [r for r in rows if r["has_light"] == light]
        print(f"  with a light: {light:3s} {len(part):5d} pairs, planned cars over the piece {sum(r['planned_cars'] for r in part)}, "
              f"trips beginning / ending on it {sum(r['trips_begin'] for r in part)} / {sum(r['trips_end'] for r in part)}")
    for key in ("evidence", "room", "look", "piece_type", "junction_in_another_pair"):
        print(" ", key, dict(collections.Counter(r[key] for r in rows if r["has_light"] == "no")))
    print("other short pieces (junction pairs):", dict(other.most_common()))
    best = sorted((r for r in rows if r["room"] == "room" and r["has_light"] == "no"),
                  key=lambda r: -r["planned_cars"])[:3]
    print("pairs with room and most planned cars (chosen by cars only):")
    for r in best:
        print(" ", r["junction_a"], r["junction_b"], r["lat"], r["lon"], r["road_a"], "| cars", r["planned_cars"],
              "| straight", r["straight_free_m"], "drawn", r["drawn_m"], "|", r["evidence"], "|", r["look"])


if __name__ == "__main__":
    main()
