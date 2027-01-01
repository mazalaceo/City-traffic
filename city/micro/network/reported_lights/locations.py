"""Locate long-stop lanes in the supplied generated map, not on the street."""

from collections import Counter, defaultdict
import csv
import json
import math
import xml.etree.ElementTree as ET

import pyproj

from common import DATA, HERE, NET, attrs, blocks


def main():
    counts, cases = Counter(), defaultdict(set)
    for p in (HERE / "evidence/runs").glob("*.json"):
        r = json.loads(p.read_text())
        for lane in r["probe"]["standing_by_lane"]:
            counts[lane] += 1
            cases[lane].add(r["case"])
    wanted = {lane.rsplit("_", 1)[0] for lane in counts}
    projection, offset = None, None
    found = []
    for tag, text in blocks(DATA / NET):
        if tag == "location":
            a = attrs(text)
            projection = pyproj.Proj(a["projParameter"])
            offset = [float(v) for v in a["netOffset"].split(",")]
        elif tag == "edge" and attrs(text)["id"] in wanted:
            e = ET.fromstring(text)
            for lane in e.findall("lane"):
                lid = lane.get("id")
                if lid not in counts:
                    continue
                points = [[float(v) for v in p.split(",")[:2]] for p in lane.get("shape").split()]
                x, y = [(points[0][i] + points[-1][i]) / 2 for i in (0, 1)]
                lon, lat = projection(x - offset[0], y - offset[1], inverse=True)
                found.append(dict(lane=lid, edge=e.get("id"), road_name=e.get("name", ""),
                                  lat=round(lat, 7), lon=round(lon, 7),
                                  centre_distance_m=round(math.hypot(x - 32649.27, y - 32785.56), 1),
                                  runs_with_stand300=counts[lid], cases=";".join(sorted(cases[lid])),
                                  status="VERIFIED midpoint of generated lane endpoints; physical stop position UNKNOWN",
                                  source=NET))
    if len(found) != len(counts):
        raise ValueError("Missing long-stop lane geometry")
    path = HERE / "evidence/long_stop_locations.csv"
    fields = list(found[0]) if found else ["lane", "edge", "lat", "lon", "status", "source"]
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fields)
        writer.writeheader()
        writer.writerows(sorted(found, key=lambda r: r["lane"]))
    print("Located", len(found), "long-stop lanes in the generated map; street positions remain UNKNOWN")


if __name__ == "__main__":
    main()
