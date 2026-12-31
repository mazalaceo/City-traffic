"""Check every U-turn connection in a SUMO map against what OpenStreetMap says, and write a changed COPY.

A "U-turn connection" is a line in the map file that allows a car to turn back at a junction
(SUMO marks it with direction "t").  Some come from the map data, some were added by the converter.

The rule (each connection gets one verdict):
  FORBID   OpenStreetMap has a turn restriction that bans this very move.
  KEEP     it is the only way out (a dead end), or OpenStreetMap shows a U-turn lane or turning place.
  UNKNOWN  nothing on the map says yes or no.  Left as it is and listed for the owner to check.

Usage:
  python3 uturns.py NET --osm roads.json relations.json --out DIR [--trips trips.rou.xml]
Writes DIR/uturns.csv (all connections), DIR/changes.csv (what was removed) and DIR/net_uturns.net.xml.gz.
The input map is never changed.
"""
import argparse
import csv
import json
import os
import re
import subprocess
import sys

from roadnet import RoadNet, Restrictions, way_number

SUMO_HOME = os.environ.get("SUMO_HOME", "/usr/local/lib/python3.13/site-packages/sumo")
NETCONVERT = SUMO_HOME + "/bin/netconvert"
TURNING_PLACES = ("turning_circle", "turning_loop")


class OSM:
    """The parts of the OpenStreetMap download needed here."""

    def __init__(self, elements):
        self.nodes = {e["id"]: e for e in elements if e["type"] == "node"}
        self.ways = {e["id"]: e for e in elements if e["type"] == "way"}

    @classmethod
    def load(cls, path):
        with open(path, encoding="utf-8") as f:
            return cls(json.load(f)["elements"])

    def has_uturn_lane(self, way, forward=True):
        """Do the lane arrows written on this road piece include 'reverse' for this direction?"""
        tags = self.ways.get(way, {}).get("tags", {})
        keys = ["turn", "turn:lanes"] + ["turn:forward", "turn:lanes:forward"] if forward else \
               ["turn:backward", "turn:lanes:backward"]
        return any("reverse" in tags.get(k, "") for k in keys)

    def turning_place(self, node_id):
        """Is one of this junction's map points tagged as a place to turn around?"""
        for n in re.findall(r"\d+", node_id):
            if self.nodes.get(int(n), {}).get("tags", {}).get("highway") in TURNING_PLACES:
                return True
        return False


def verdict(net, osm, rules, a, b):
    """Return (verdict, reason) for the U-turn a -> b."""
    node = net.to[a]
    ban = rules.banned(a, b, node)
    if ban:
        return "FORBID", f"OpenStreetMap restriction {ban} (MAPPED)"
    if len(net.succ[a]) == 1:
        return "KEEP", "only way out: a dead end or the end of the road"
    if osm.has_uturn_lane(way_number(a), forward=not a.startswith("-")):
        return "KEEP", "U-turn lane written on the road in OpenStreetMap (MAPPED)"
    if osm.turning_place(node):
        return "KEEP", "turning circle or loop on the map (MAPPED)"
    return "UNKNOWN", "nothing on the map allows or bans it: needs a look on the street"


def audit(net, osm, rules):
    """One row for every U-turn connection, plus rows for other moves that break a mapped U-turn ban."""
    rows = []
    for a, outs in net.succ.items():
        for b in outs:
            node = net.to[a]
            is_uturn = net.direction(a, b) == "t"
            ban = rules.banned(a, b, node)
            if not is_uturn and not (ban == "no_u_turn"):
                continue
            v, why = verdict(net, osm, rules, a, b)
            x, y = net.node_xy(node)
            lon, lat = net.lonlat(x, y)
            signal = net.net.getNode(node).getType().startswith("traffic_light")
            rows.append({"from": a, "to": b, "junction": node, "lat": round(lat, 6), "lon": round(lon, 6),
                         "traffic_light": int(signal), "street": net.name[a],
                         "sumo_direction": net.direction(a, b), "verdict": v, "reason": why})
    return rows


def mapped_uturn_lanes(net, osm, max_loop=400.0):
    """For every road piece in OpenStreetMap that says 'reverse' (a U-turn lane or crossover),
    can a car in our map really turn back there within 400 m (ASSUMED)?"""
    by_way = {}
    for e in net.length:
        by_way.setdefault(way_number(e), []).append(e)
    rows = []
    for wid, way in osm.ways.items():
        tags = way.get("tags", {})
        if not any("reverse" in v for k, v in tags.items() if k.startswith("turn")):
            continue
        pts = [osm.nodes[n] for n in (way["nodes"][0], way["nodes"][-1]) if n in osm.nodes]
        if not pts:
            continue
        lon = sum(p["lon"] for p in pts) / len(pts)
        lat = sum(p["lat"] for p in pts) / len(pts)
        row = {"way": wid, "lat": round(lat, 6), "lon": round(lon, 6), "street": tags.get("name", ""),
               "in_map": int(wid in by_way), "can_turn_back": 0}
        preds = {}
        for a, outs in net.succ.items():
            for b in outs:
                preds.setdefault(b, []).append(a)
        for e in by_way.get(wid, []):
            # the road we come from: the piece itself (a lane with a turn arrow) or what leads into it (a link)
            coming = [e] + preds.get(e, [])
            todo, seen = [(e, 0.0)], {e}
            while todo and not row["can_turn_back"]:
                u, gone = todo.pop()
                for v in net.succ.get(u, []):
                    if v in seen:
                        continue
                    seen.add(v)
                    if any(net.opposite_heading(c, v) for c in coming):
                        row["can_turn_back"] = 1
                    elif gone + net.length[v] <= max_loop:
                        todo.append((v, gone + net.length[v]))
        rows.append(row)
    return rows


def lost_uturns(net, osm, lane_rows):
    """For mapped U-turn lanes the converter lost: which connection would give the move back?
    Only proposed when the from-road, the to-road and one shared junction can all be found."""
    out = []
    ways_of = {}
    for wid, w in osm.ways.items():
        for n in w["nodes"]:
            ways_of.setdefault(n, set()).add(wid)
    junctions = list(net.net.getNodes())
    for row in lane_rows:
        if row["can_turn_back"]:
            continue
        way = osm.ways[row["way"]]
        first, last = way["nodes"][0], way["nodes"][-1]
        if row["in_map"]:                       # the arrows are written on the road we drive on
            sources, targets = {row["way"]}, None
            ends = [j for j in junctions if str(last) in re.findall(r"\d+", j.getID())]
        else:                                   # a short crossover road that was melted into a junction
            sources = ways_of.get(first, set()) - {row["way"]}
            targets = ways_of.get(last, set()) - {row["way"]}
            ends = [j for j in junctions if str(first) in re.findall(r"\d+", j.getID())]
        for j in ends:
            for a in (e.getID() for e in j.getIncoming() if e.getID() in net.succ):
                if way_number(a) not in sources:
                    continue
                for b in (e.getID() for e in j.getOutgoing() if e.getID() in net.succ):
                    if (targets is None or way_number(b) in targets) and net.opposite_heading(a, b) \
                            and b not in net.succ[a]:
                        x, y = net.node_xy(j.getID())
                        lon, lat = net.lonlat(x, y)
                        out.append({"from": a, "to": b, "junction": j.getID(), "lat": round(lat, 6),
                                    "lon": round(lon, 6), "traffic_light": int(j.getType().startswith("traffic_light")),
                                    "street": net.name[a], "sumo_direction": "t", "verdict": "ADD",
                                    "reason": f"U-turn lane on OpenStreetMap way {row['way']} lost by the converter (MAPPED)"})
    return out


def reachable_pairs(net, pairs, removed=frozenset()):
    """Which (start piece, end piece) pairs can still be driven when the `removed` connections are gone?"""
    seen_from, ok = {}, set()
    for s, d in pairs:
        if s not in seen_from:
            seen, todo = {s}, [s]
            while todo:
                u = todo.pop()
                for v in net.succ.get(u, []):
                    if v not in seen and (u, v) not in removed:
                        seen.add(v)
                        todo.append(v)
            seen_from[s] = seen
        if d in seen_from[s]:
            ok.add((s, d))
    return ok


def write_copy(net_path, removals, out_path, workdir, additions=(), net=None, lanes=None):
    """Ask SUMO's netconvert to write a copy of the map without (and with) the listed connections."""
    con = os.path.join(workdir, os.path.basename(out_path).split(".")[0] + ".con.xml")
    with open(con, "w", encoding="utf-8") as f:
        f.write("<connections>\n")
        for a, b in removals:
            f.write(f'    <delete from="{a}" to="{b}"/>\n')
        for a, b in additions:
            # turn round from the left-most lane into the left-most lane (SUMO: highest number = left)
            fl, tl = lanes[a, b] if lanes else (net.lanes[a] - 1, net.lanes[b] - 1)
            f.write(f'    <connection from="{a}" to="{b}" fromLane="{fl}" toLane="{tl}"/>\n')
        f.write("</connections>\n")
    env = dict(os.environ, SUMO_HOME=SUMO_HOME)
    done = subprocess.run([NETCONVERT, "-s", net_path, "-x", con, "-o", out_path],
                          capture_output=True, text=True, check=True, env=env)
    return done.stderr


def read_trips(path):
    """The (first piece, last piece) pairs and the piece-to-piece steps of a route file."""
    pairs, steps = set(), {}
    for line in open(path, encoding="utf-8"):
        m = re.search(r'edges="([^"]+)"', line)
        if m:
            r = m.group(1).split()
            pairs.add((r[0], r[-1]))
            for s in zip(r, r[1:]):
                steps[s] = steps.get(s, 0) + 1
    return pairs, steps


def write_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        if rows:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("net")
    ap.add_argument("--osm", nargs=2, required=True, metavar=("ROADS", "RELATIONS"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--trips", help="route file, to check that every start and end stays reachable")
    ap.add_argument("--add-lost", action="store_true",
                    help="also put back mapped U-turn lanes the converter lost (test this before trusting it)")
    args = ap.parse_args(argv)
    os.makedirs(args.out, exist_ok=True)

    net = RoadNet(args.net)
    osm, rules = OSM.load(args.osm[0]), Restrictions.load(args.osm[1])
    rows = audit(net, osm, rules)
    write_csv(os.path.join(args.out, "uturns.csv"), rows)
    lanes = mapped_uturn_lanes(net, osm)
    write_csv(os.path.join(args.out, "mapped_uturn_lanes.csv"), lanes)
    for v in ("KEEP", "UNKNOWN", "FORBID"):
        sel = [r for r in rows if r["verdict"] == v]
        print(f"{v:8s} {len(sel):4d}  of which at traffic lights: {sum(r['traffic_light'] for r in sel)}")
    print(f"mapped U-turn lanes in OpenStreetMap: {len(lanes)}; inside our map: {sum(r['in_map'] for r in lanes)}; "
          f"a car can turn back there: {sum(r['can_turn_back'] for r in lanes)}")

    removals = [(r["from"], r["to"]) for r in rows if r["verdict"] == "FORBID"]
    lost = lost_uturns(net, osm, lanes)
    print(f"connections that would give back a lost mapped U-turn lane: {len(lost)} "
          f"({'added to the copy' if args.add_lost else 'listed only; use --add-lost to include them'})")
    write_csv(os.path.join(args.out, "lost_uturns.csv"), lost)
    additions = [(r["from"], r["to"]) for r in lost] if args.add_lost else []
    changes = [r for r in rows if r["verdict"] == "FORBID"] + (lost if args.add_lost else [])
    write_csv(os.path.join(args.out, "changes.csv"), changes)
    out_net = os.path.join(args.out, "net_uturns.net.xml.gz")
    write_copy(args.net, removals, out_net, args.out, additions, net)
    # netconvert itself shifts some lane lengths when it re-reads a map, even with no changes.
    # So an honest before/after test compares the changed copy with this "nothing changed" copy.
    write_copy(args.net, [], os.path.join(args.out, "net_control.net.xml.gz"), args.out, net=net)
    new = RoadNet(out_net)
    gone = {(a, b) for a in net.succ for b in net.succ[a]} - {(a, b) for a in new.succ for b in new.succ[a]}
    added = {(a, b) for a in new.succ for b in new.succ[a]} - {(a, b) for a in net.succ for b in net.succ[a]}
    print(f"copy written: removed connections {len(gone)} (asked {len(removals)}), added {len(added)}")
    if args.trips:
        pairs, steps = read_trips(args.trips)
        before = reachable_pairs(net, pairs)
        after = reachable_pairs(new, pairs)
        print(f"start/end pairs reachable before {len(before)} of {len(pairs)}, after {len(after)}; "
              f"lost {len(before - after)}")
        broken = sum(n for s, n in steps.items() if s in set(removals))
        print(f"planned route steps that use a removed connection: {broken} (those trips need a new route)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
