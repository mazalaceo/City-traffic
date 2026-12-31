"""Reproduce the reported place and access counts from the CSVs."""
from collections import Counter
import csv
import json
import re
from pathlib import Path
import sys


def read(file):
    with file.open() as stream:
        return list(csv.DictReader(stream))


def review(file, earlier=None):
    rows = read(file)
    if earlier:
        keys = ("rank", "incoming", "outgoing", "near", "trips", "extra_car_km", "seconds_saved")

        def values(data):
            return [tuple(r[k] for k in keys) for r in data]

        if values(rows) != values(read(earlier)):
            raise ValueError("evidence review changed the accounting")
        print("PASS unchanged ranks and savings", len(rows))
    print("connections", len(rows))
    for label, part in (("top 40", rows[:40]), ("ranks 2-4", rows[1:4]),
                        ("matched rules", [r for r in rows if r["reason"].startswith("restriction ")]),
                        ("all", rows)):
        print(label, len(part), "trips", sum(int(r["trips"]) for r in part),
              "km", round(sum(float(r["extra_car_km"]) for r in part), 3))
    print("causes", dict(Counter(r["cause"] for r in rows)))
    print("top 40 unknown ranks", [int(r["rank"]) for r in rows[:40] if r["cause"] == "UNKNOWN"])
    print("first OUR CHOICE", next((r["rank"] for r in rows if r["cause"] == "OUR CHOICE"), None))


def access_summary(file):
    rows = read(file)
    keys = {(r["id"],r["screen"],r["side"]) for r in rows}
    if len(keys) != len(rows):
        raise ValueError("duplicate access row")
    cars = {}
    for name in ("across", "reverse"):
        part = [r for r in rows if r["screen"] == name]
        cars[name] = {r["id"] for r in part}
        print(name, "cars", len(cars[name]), "ends", dict(Counter(r["side"] for r in part)),
              "max shift", max(float(r["shift_m"]) for r in part))
        for side in ("0", "1"):
            print(next(r for r in part if r["side"] == side))
    print("both screens", len(cars["across"] & cars["reverse"]))


def ledger(file):
    causes = ("MAPPED", "OUR CHOICE", "UNKNOWN")
    gross = {"building": Counter(), "main": Counter()}
    counts = Counter()
    with file.open() as stream:
        for row in csv.DictReader(stream):
            side = row["ends"]
            totals = gross[side]
            counts[side] += 1
            for k in causes:
                totals[k] += float(row[k])/1000
            part = float(row["blocked"])
            if part > 0:
                counts[side+" blocked"] += 1
            if row["near"] and part == 0:
                counts[side+" other access"] += 1
            if row["near"]:
                totals["boundary savings"] += float(row["placed_m"])/1000
    print("ledger counts", dict(counts))
    for side, values in gross.items():
        print(side, "km", {k:round(v,3) for k,v in values.items()})
    b, m = gross["building"], gross["main"]
    for name, values in (("building", b), ("difference", {k:b[k]-m[k] for k in causes})):
        total = sum(values[k] for k in causes)
        print(name, "excess km", round(total,3), "unknown %", round(100*values["UNKNOWN"]/total,2))
        for k in causes[:2]:
            print(k, "km", round(values[k],3), "to", round(values[k]+values["UNKNOWN"],3))


def sources(data, file):
    """Inspect the original ways and rules at uncertain top sites."""
    from evidence import Evidence
    roads, relations = [json.loads((data / "osm" / name).read_text())["elements"]
                        for name in ("roads.json", "relations.json")]
    osm = Evidence(roads, relations)
    print("way classes", dict(Counter(w["tags"].get("highway") for w in osm.ways.values())))
    for r in read(file)[:40]:
        if r["cause"] == "MAPPED":
            continue
        print("rank", r["rank"], r["reason"])
        nodes = re.findall(r"\d+", r["node_in"]+" "+r["node_out"])
        for node in dict.fromkeys(nodes):
            if not (node in osm.at or node in osm.rules):
                continue
            print("node", node, "rules", osm.rules.get(node, []))
            for way, _ in osm.at.get(node, []):
                tags = osm.ways[way]["tags"]
                print(way, {k:tags[k] for k in ("name", "highway", "oneway", "bridge",
                                                  "tunnel", "layer", "access") if k in tags})


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[0] == "--sources":
        sources(Path(args[1]), Path(args[2]))
    elif args[0] == "--ledger":
        ledger(Path(args[1]))
    elif args[0] == "--access":
        access_summary(Path(args[1]))
    else:
        review(*map(Path, args))
