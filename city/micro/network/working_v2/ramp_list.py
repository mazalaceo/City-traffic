"""List the lanes the converter's ramp guessing added, and whether the map supports each place.

    python3 ramp_list.py --with RAW.net.xml.gz --without NO_RAMPS.net.xml.gz --osm working.osm.xml --out ramps.csv

The two maps are the same conversion, with ramp guessing on and off.  A place is "needed" if its lanes, or a
road that turns into or out of them, is a slip road (*_link) or carries a merge or slight-turn tag; else
it was "invented".  Nothing is changed.
"""
import argparse
import collections
import csv
import json
import xml.etree.ElementTree as ET

from common import SUMO_HOME  # noqa: F401  (puts the SUMO tools on the path)
from compare_maps import NEAR, STEP, along, car_lanes, cars, off_line, way_side
import sumolib


def support(edge, tags):
    """What the map says about a slip road or a merge here ('' if nothing)."""
    way, side = way_side(edge)
    t = tags.get(way, {})
    if t.get("highway", "").endswith("_link"):
        return f"slip road, way {way}"
    keys = ("turn:lanes", "turn:lanes:forward") if side == "+" else ("turn:lanes:backward",)
    for k in keys:
        if "merge_to" in t.get(k, "") or "slight_" in t.get(k, ""):
            return f"{k}={t[k]}, way {way}"
    return ""


def extra_lanes(guessed, plain):
    """{road of the guessed map: (extra lanes x metres, lanes without guessing, lanes with)} where they differ."""
    pieces = collections.defaultdict(list)
    for e in cars(plain):
        pieces[way_side(e)].append(e)
    out = {}
    for e in cars(guessed):
        n, points = car_lanes(e), along(e.getShape(), STEP)
        metres, fewest = 0.0, n
        for p in points:
            near = min(((off_line(p, o.getShape()), o) for o in pieces[way_side(e)]),
                       key=lambda x: x[0], default=None)
            if near and near[0] <= NEAR and car_lanes(near[1]) != n:
                metres += (n - car_lanes(near[1])) * e.getLength() / len(points)
                fewest = min(fewest, car_lanes(near[1]))
        if metres:
            out[e] = (metres, fewest, n)
    return out


def places(found):
    """Group road pieces that follow one another into one place each."""
    left, out = set(found), []
    while left:
        group, todo = set(), [left.pop()]
        while todo:
            e = todo.pop()
            group.add(e)
            more = {o for o in list(e.getIncoming()) + list(e.getOutgoing()) if o in left}
            left -= more
            todo += more
        out.append(sorted(group, key=lambda x: x.getID()))
    return out


def judge(group, tags):
    """The first piece of support found in the place itself or in a road that turns into or out of it."""
    for e in group:
        near = [e] + [o for o, links in list(e.getIncoming().items()) + list(e.getOutgoing().items())
                      if any(c.getDirection() != "t" for c in links)]
        for o in sorted(near, key=lambda x: x.getID()):
            if support(o, tags):
                return support(o, tags)
    return ""


def main(argv=None):
    ap = argparse.ArgumentParser()
    for name in ("--with", "--without", "--osm", "--out"):
        ap.add_argument(name, required=True, dest=name.strip("-"))
    args = ap.parse_args(argv)
    guessed = sumolib.net.readNet(getattr(args, "with"))
    plain = sumolib.net.readNet(args.without)
    tags = {}
    for _, e in ET.iterparse(args.osm):
        if e.tag == "way":
            tags[e.get("id")] = {t.get("k"): t.get("v") for t in e.findall("tag")}
            e.clear()
        elif e.tag == "node":
            e.clear()
    found = extra_lanes(guessed, plain)
    rows = []
    for group in places(found):
        longest = max(group, key=lambda x: x.getLength())
        x, y = longest.getShape()[len(longest.getShape()) // 2][:2]
        lon, lat = guessed.convertXY2LonLat(x, y)
        why = judge(group, tags)
        metres = sum(found[e][0] for e in group)
        rows.append({"class": ("needed" if why else "invented") if metres > 0 else "fewer lanes",
                     "lat": round(lat, 5), "lon": round(lon, 5), "street": longest.getName(),
                     "extra lane metres": round(metres),
                     "lanes": " ".join(sorted({f"{found[e][1]}->{found[e][2]}" for e in group})),
                     "pieces": " ".join(e.getID() for e in group), "map support": why})
    rows.sort(key=lambda r: (r["class"], -r["extra lane metres"]))
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    total = {c: {"places": sum(r["class"] == c for r in rows),
                 "extra lane metres": sum(r["extra lane metres"] for r in rows if r["class"] == c)}
             for c in sorted({r["class"] for r in rows})}
    print(json.dumps(total))
    for r in rows:
        if r["class"] != "needed":
            print(f"  {r['class']}: {r['lat']}, {r['lon']}  {r['street']}  {r['extra lane metres']} m  "
                  f"lanes {r['lanes']}  {r['pieces'][:60]}")


if __name__ == "__main__":
    main()
