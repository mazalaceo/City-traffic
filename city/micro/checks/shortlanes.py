"""Map only, no simulation: very short roads on which a car must change lane to go on.

    python3 shortlanes.py NET [--csv FILE] [--short 15] [--top 30]

A car comes off a longer road, crosses one or more short roads, and goes on to a longer road.  The lane it can
arrive in and the lane it must leave by come from the map's lane-to-lane connections.  Lane changes are only
possible on the short roads (not inside junctions), so the fewest changes needed are set against their length.
Ranked by changes per metre.  A spot on this list is a suspect to look at, not a proven fault.
U-turns are left out.
"""
import argparse
import collections
import csv

from netfile import Net, open_text
from runfiles import ET

SHORT = 15.0        # m, a road shorter than this leaves little room to change lane (ASSUMED)
CHAIN = 5           # most short roads in a row that are followed (ASSUMED)


def car_lanes(path):
    """The lanes a car may not use (sidewalks, bus lanes, tracks)."""
    with open_text(path) as f:
        root = ET.parse(f).getroot()
    closed = set()
    for lane in root.iter("lane"):
        allow, deny = lane.get("allow"), (lane.get("disallow") or "").split()
        if (allow is not None and not {"passenger", "all"} & set(allow.split())) or {"passenger", "all"} & set(deny):
            closed.add(lane.get("id"))
    return closed


def turns_of(net, closed):
    """{(road, next road): [(lane number, lane number)]} for cars."""
    turns = collections.defaultdict(list)
    for k in net.links:
        if k["crossing"] or k["dir"] in ("t", "T") or k["from_lane"] in closed or k["to_lane"] in closed:
            continue
        turns[(k["frm"], k["to"])].append((net.lanes[k["from_lane"]]["index"], net.lanes[k["to_lane"]]["index"]))
    return turns


def changes_needed(turns, roads):
    """Fewest lane changes on the short roads roads[1:-1], coming from roads[0] and leaving to roads[-1]."""
    cost = {b: 0 for _, b in turns[(roads[0], roads[1])]}       # the lanes the car can arrive in: free choice
    for here, after in zip(roads[1:], roads[2:]):
        new = {}
        for a, b in turns[(here, after)]:                      # change on this road to lane a, then go on
            c = min(n + abs(lane - a) for lane, n in cost.items())
            new[b] = min(c, new.get(b, c))
        cost = new
    return min(cost.values())


def find(net, closed, short=SHORT):
    """One entry per movement that needs a lane change on short roads."""
    turns = turns_of(net, closed)
    length = {l["edge"]: l["length"] for l in net.lanes.values()}
    normal = {e for e, info in net.edges.items() if not info["function"]}
    after, before = collections.defaultdict(list), collections.defaultdict(list)
    for a, b in turns:
        if a in normal and b in normal:
            after[a].append(b)
            before[b].append(a)

    found = []

    def follow(roads):
        for nxt in after[roads[-1]]:
            if nxt in roads:
                continue
            if length[nxt] < short and len(roads) <= CHAIN:
                follow(roads + [nxt])
            else:
                whole = roads + [nxt]
                n = changes_needed(turns, whole)
                if n:
                    metres = sum(length[e] for e in whole[1:-1])
                    found.append(dict(roads=whole, changes=n, metres=metres, per_metre=n / max(metres, .1)))

    for first in normal:
        if length[first] >= short:                             # start on a road long enough to choose a lane
            for nxt in after[first]:
                if length[nxt] < short:
                    follow([first, nxt])
    found.sort(key=lambda f: (-f["per_metre"], -f["changes"], f["roads"]))
    return found


def worst(found, top):
    """The worst `top` places: a road already listed is not listed again with another movement."""
    listed, out = set(), []
    for f in found:
        middle = set(f["roads"][1:-1])
        if not middle & listed:
            same = sum(1 for g in found if middle & set(g["roads"][1:-1]))
            out.append(dict(f, movements=same))
            listed |= middle
        if len(out) == top:
            break
    return out


def position(net_path, net, roads):
    """(x, y, longitude, latitude) of the middle of the first short road."""
    shape = net.lanes[roads[1] + "_0"]["shape"]
    x = (shape[0][0] + shape[-1][0]) / 2
    y = (shape[0][1] + shape[-1][1]) / 2
    lon = lat = ""
    with open_text(net_path) as f:
        for _, el in ET.iterparse(f):
            if el.tag == "location" and el.get("projParameter", "!") != "!":
                try:
                    import pyproj
                    ox, oy = (float(v) for v in el.get("netOffset").split(","))
                    lon, lat = pyproj.Proj(el.get("projParameter"))(x - ox, y - oy, inverse=True)
                    lon, lat = round(lon, 6), round(lat, 6)
                except ImportError:
                    pass                                        # without pyproj only x and y are given
                break
    return round(x, 1), round(y, 1), lon, lat


def main(argv=None):
    ap = argparse.ArgumentParser(description="Short roads where cars must change lane (map only)")
    ap.add_argument("net")
    ap.add_argument("--csv", help="write the worst places to this file")
    ap.add_argument("--short", type=float, default=SHORT)
    ap.add_argument("--top", type=int, default=30)
    args = ap.parse_args(argv)
    net = Net(args.net)
    found = find(net, car_lanes(args.net), args.short)
    roads = {e for f in found for e in f["roads"][1:-1]}
    print(f"{len(found)} movements need a lane change on roads under {args.short:g} m ({len(roads)} short roads)")
    rows = []
    for rank, f in enumerate(worst(found, args.top), 1):
        x, y, lon, lat = position(args.net, net, f["roads"])
        rows.append(dict(rank=rank, changes=f["changes"], metres=round(f["metres"], 2), from_road=f["roads"][0],
                         short_roads=" ".join(f["roads"][1:-1]), to_road=f["roads"][-1],
                         movements_here=f["movements"], x=x, y=y, lon=lon, lat=lat))
        print("%3d  %d change(s) in %5.2f m  %s -> [%s] -> %s  at %s %s" % (
            rank, f["changes"], f["metres"], f["roads"][0], " ".join(f["roads"][1:-1]), f["roads"][-1], lat, lon))
    if args.csv and rows:
        with open(args.csv, "w", newline="", encoding="utf-8") as out:
            w = csv.DictWriter(out, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)


if __name__ == "__main__":
    main()
