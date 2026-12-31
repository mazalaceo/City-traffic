"""Why are some main roads not in the frozen OpenStreetMap download?

    python3 diagnose.py --roads roads.json --relations relations.json --overture FOLDER --out DIR

Compares every main road of the Overture map (made from OpenStreetMap, an EARLIER date than our download)
with our download, by place (not only by number), and sorts the missing length by cause.
"""
import argparse
import collections
import csv
import os

from common import OurMainRoads, main_segments, read_json

ASKED = ("trunk", "primary", "secondary", "tertiary")     # road classes present in the frozen download


def cause(seg, ours, asked):
    """One reason per missing piece."""
    if seg["way"] in ours.ids:
        return "way is in our download but drawn differently"
    if seg["class"] not in asked:
        return "class filter: the download did not ask for this road class"
    return "asked class, older than the download, inside the box, yet not returned"


def main(argv=None):
    ap = argparse.ArgumentParser()
    for name in ("--roads", "--relations", "--overture", "--out"):
        ap.add_argument(name, required=True)
    args = ap.parse_args(argv)
    os.makedirs(args.out, exist_ok=True)
    elements = read_json(args.roads)
    ours = OurMainRoads(elements)
    asked = {e["tags"]["highway"].split("_link")[0] for e in elements if e["type"] == "way"}
    segs = main_segments(args.overture, ours)

    total = collections.Counter()
    missing = collections.Counter()
    ways = collections.defaultdict(lambda: collections.defaultdict(float))
    rows = {}
    for s in segs:
        total[s["class"]] += s["km"]
        gone = s["km"] * (1 - s["covered"])
        if gone <= 0.001:
            continue
        why = cause(s, ours, asked)
        missing[why] += gone
        ways[why][s["way"]] += gone
        row = rows.setdefault(s["way"], {"osm_way": s["way"], "name": s["name"], "class": s["class"],
                                         "missing_km": 0.0, "last_edit": s["edited"], "cause": why,
                                         "lat": round(float(s["middle"][1]), 5),
                                         "lon": round(float(s["middle"][0]), 5), "longest": 0.0})
        row["missing_km"] += gone
        if gone > row["longest"]:
            row.update(longest=gone, lat=round(float(s["middle"][1]), 5), lon=round(float(s["middle"][0]), 5))

    print("main roads in the Overture map, km:", {k: round(v, 1) for k, v in sorted(total.items())})
    print(f"{'cause':72s} {'km':>7s} {'ways':>5s}")
    for why, km in missing.most_common():
        print(f"{why:72s} {km:7.1f} {len(ways[why]):5d}")
    print(f"{'newer than our download':72s} {0:7.1f} {0:5d}   (the Overture map is older than the download)")
    print(f"{'outside the box':72s} {0:7.1f} {0:5d}   (only points inside the box are counted)")
    unreturned = {w for why, d in ways.items() if why.startswith("asked") for w in d}
    named_by = collections.defaultdict(set)
    for r in read_json(args.relations):
        for m in r["members"]:
            if m["type"] == "way" and m["ref"] in unreturned:
                named_by[r.get("tags", {}).get("type")].add(m["ref"])
    print("relations downloaded the same day name roads that the road query did not return (so they existed "
          "that day):", {k: len(v) for k, v in named_by.items()} or "none")
    print("latest edit date in the Overture map among them:",
          max(s["edited"] for s in segs if s["way"] in unreturned and s["edited"] != "None"))
    listed = sorted(rows.values(), key=lambda r: -r["missing_km"])
    with open(os.path.join(args.out, "missing_main_roads.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=[k for k in listed[0] if k != "longest"], extrasaction="ignore")
        w.writeheader()
        for r in listed:
            w.writerow(dict(r, missing_km=round(r["missing_km"], 2)))
    print("\n15 longest, named roads first:")
    for r in sorted(listed, key=lambda r: (not r["name"], -r["missing_km"]))[:15]:
        print(f"  {r['missing_km']:6.2f} km  {r['class']:9s} {r['lat']},{r['lon']}  way {r['osm_way']}  {r['name']}")
    return 0


if __name__ == "__main__":
    main()
