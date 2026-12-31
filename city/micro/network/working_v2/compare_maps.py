"""Every lane-count, junction and light-plan difference between two builds, each with its cause.

    python3 compare_maps.py --old OLD_BUILD --new NEW_BUILD --out differences.csv

Roads are compared by the map way they come from and their place along it, not by their names, which
change when the converter cuts a way differently.  It also answers: is a lane count that the map states
lost, or a turn between two ways?
"""
import argparse
import collections
import csv
import gzip
import json
import math
import os
import xml.etree.ElementTree as ET

from common import SUMO_HOME  # noqa: F401  (puts the SUMO tools on the path)
import speeds
import sumolib

STEP = 10.0       # metres between the points compared along a road
NEAR = 8.0        # metres: the same place on the other map (ASSUMED)
TURN_NEAR = 150.0  # metres: the same turn may move this far when a guessed ramp goes (ASSUMED)


def way_side(edge):
    """(map way, direction) a road piece comes from."""
    return speeds.way_of(edge.getID()), "-" if edge.getID().startswith("-") else "+"


def cars(net):
    return [e for e in net.getEdges() if not e.getFunction() and e.allows("passenger")]


def car_lanes(edge):
    return sum(lane.allows("passenger") for lane in edge.getLanes())


def along(shape, step):
    """Points along a line, leaving out the first and last tenth (lines bend into junctions)."""
    lengths = [math.dist(a, b) for a, b in zip(shape, shape[1:])]
    total, done, out = sum(lengths), 0.0, []
    wanted = [total * 0.1 + step * k for k in range(int(total * 0.8 // step) + 1)]
    for (a, b), d in zip(zip(shape, shape[1:]), lengths):
        while wanted and d and wanted[0] <= done + d:
            f = (wanted.pop(0) - done) / d
            out.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))
        done += d
    return out


def off_line(point, shape):
    """Distance from a point to a line."""
    best = 1e9
    for a, b in zip(shape, shape[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        t = 0 if not dx and not dy else max(0, min(1, ((point[0] - a[0]) * dx + (point[1] - a[1]) * dy)
                                                   / (dx * dx + dy * dy)))
        best = min(best, math.hypot(point[0] - a[0] - t * dx, point[1] - a[1] - t * dy))
    return best


def stated_lanes(tags, side):
    """Lanes in this direction as the map states them, or None."""
    one_way = tags.get("oneway") == "yes"
    named = tags.get("lanes:forward" if side == "+" else "lanes:backward", "")
    if named.isdigit():
        return int(named)
    total = tags.get("lanes", "")
    if not total.isdigit():
        return None
    return int(total) if one_way else (int(total) // 2 if int(total) % 2 == 0 else None)


def lane_differences(old, new, tags):
    pieces = collections.defaultdict(list)
    for e in cars(new):
        pieces[way_side(e)].append(e)
    found = collections.defaultdict(lambda: {"metres": 0.0, "where": None, "ramp": False})
    for e in cars(old):
        key, n = way_side(e), car_lanes(e)
        points = along(e.getShape(), STEP)
        for p in points:
            near = min(((off_line(p, o.getShape()), o) for o in pieces[key]), key=lambda x: x[0], default=None)
            m = car_lanes(near[1]) if near and near[0] <= NEAR else None
            if m == n:
                continue
            row = found[(key, n, m, near[1].getID() if m is not None else "")]
            row["metres"] += e.getLength() * 0.8 / len(points)
            row["where"], row["road"] = p, e.getID()
            row["ramp"] |= "Added" in e.getID() or any("Added" in j.getID()
                                                       for j in (e.getFromNode(), e.getToNode()))
    rows = []
    for (key, n, m, _), row in found.items():
        stated = stated_lanes(tags.get(key[0], {}), key[1])
        cause = "ramp guess gone" if row["ramp"] else "other"
        rows.append({"kind": "lanes", "what": row["road"], "old": n, "new": "no road here" if m is None else m,
                     "metres": round(row["metres"]), "stated by the map": stated if stated else "",
                     "cause": cause, "xy": row["where"],
                     "lost": bool(stated) and n == stated and m is not None and m < stated})
    return rows


def junction_differences(old, new):
    ids_old = {j.getID(): j for j in old.getNodes()}
    ids_new = {j.getID(): j for j in new.getNodes()}
    rows = []
    roads = [(e.getShape(), e) for e in cars(new)]
    grid = collections.defaultdict(list)
    for shape, e in roads:
        for x, y in along(shape, 20.0) + [shape[0], shape[-1]]:
            grid[(int(x // 100), int(y // 100))].append(shape)

    def inside_a_road(point):
        x, y = int(point[0] // 100), int(point[1] // 100)
        return any(off_line(point, s) < 6 and min(math.dist(point, s[0]), math.dist(point, s[-1])) > 6
                   for i in (-1, 0, 1) for k in (-1, 0, 1) for s in grid.get((x + i, y + k), []))

    for name in sorted(set(ids_old) - set(ids_new)):
        p = ids_old[name].getCoord()
        cause = "ramp guess gone" if "Added" in name else "pieces merged" if inside_a_road(p) else "other"
        rows.append({"kind": "junction gone", "what": name, "old": ids_old[name].getType(), "new": "",
                     "cause": cause, "xy": p})
    for name in sorted(set(ids_new) - set(ids_old)):
        rows.append({"kind": "junction new", "what": name, "old": "", "new": ids_new[name].getType(),
                     "cause": "other", "xy": ids_new[name].getCoord()})
    for name in sorted(set(ids_new) & set(ids_old)):
        a, b = ids_old[name].getType(), ids_new[name].getType()
        if a != b:
            rows.append({"kind": "junction type", "what": name, "old": a, "new": b, "cause": "other",
                         "xy": ids_new[name].getCoord()})
    return rows


def turns(net):
    """{(way from, way to): [places]} for turns between two different ways (U-turns on one way apart)."""
    out = collections.defaultdict(list)
    for e in cars(net):
        for o, links in e.getOutgoing().items():
            a, b = way_side(e), way_side(o)
            if a[0] != b[0] and o.allows("passenger") and any(c.getDirection() != "t" for c in links):
                out[(a, b)].append(e.getShape()[-1])
    return out


def lost_turns(old, new):
    a, b = turns(old), turns(new)
    return [(k, p) for k, places in a.items() for p in places
            if not any(math.dist(p, q) < TURN_NEAR for q in b.get(k, []))]


def plans(path):
    """{light: [(colours, seconds)]} without loading the whole map."""
    out = {}
    with gzip.open(path, "rb") as f:
        for _, e in ET.iterparse(f):
            if e.tag == "tlLogic":
                out[e.get("id")] = [(p.get("state"), float(p.get("duration"))) for p in e.findall("phase")]
            elif e.tag in ("edge", "junction", "connection"):
                e.clear()
    return out


def light_differences(old, new):
    rows = []
    for name in sorted(set(old) | set(new)):
        a, b = old.get(name), new.get(name)
        if a == b:
            continue
        if a is None or b is None:
            what = "light new" if a is None else "light gone"
        elif [s for s, _ in a] != [s for s, _ in b]:
            what = "light stages"
        else:
            what = "light times"
        text = lambda p: "" if p is None else " ".join(f"{d:g}{'y' if 'y' in s else ''}" for s, d in p)
        rows.append({"kind": what, "what": name, "old": text(a), "new": text(b), "cause": "other", "xy": None})
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser()
    for name in ("--old", "--new", "--out"):
        ap.add_argument(name, required=True)
    args = ap.parse_args(argv)
    raw = [sumolib.net.readNet(os.path.join(d, "raw.net.xml.gz")) for d in (args.old, args.new)]
    tags = {}
    for way in ET.parse(os.path.join(args.new, "working.osm.xml")).getroot().iter("way"):
        tags[way.get("id")] = {t.get("k"): t.get("v") for t in way.findall("tag")}
    rows = lane_differences(*raw, tags) + junction_differences(*raw)
    rows += light_differences(*(plans(os.path.join(d, "working.net.xml.gz")) for d in (args.old, args.new)))
    for r in rows:                                    # where to look on a map
        if r.get("xy") is not None:
            r["lon"], r["lat"] = (round(v, 5) for v in raw[0 if r["kind"] != "junction new" else 1]
                                  .convertXY2LonLat(*r["xy"][:2]))
    lost = lost_turns(*raw)
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["kind", "cause", "what", "old", "new", "metres", "stated by the map",
                                          "lat", "lon", "lost"], restval="", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    summary = {f"{k} | {c}": n for (k, c), n in sorted(collections.Counter(
        (r["kind"], r["cause"]) for r in rows).items())}
    print(json.dumps({"differences": summary,
                      "stated lane counts lost": sum(bool(r.get("lost")) for r in rows),
                      "turns between two ways lost": len(lost),
                      "first lost turns": [[f"{a[1]}{a[0]}", f"{b[1]}{b[0]}"] for (a, b), _ in lost[:12]]}, indent=1))


if __name__ == "__main__":
    main()
