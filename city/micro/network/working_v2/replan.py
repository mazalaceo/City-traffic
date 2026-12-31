"""Plan the same trips again on another map: same cars, departures, start and end roads.

    python3 replan.py --net NET --trips trips_100.rou.xml --out DIR/trips_100.rou.xml    quickest routes
    python3 replan.py --net NET --trips trips.xml --out DIR/routes.rou.xml --like-build   as build.py does
"""
import argparse
import json
import os
import subprocess
import types
import xml.etree.ElementTree as ET

from common import SUMO_HOME


def as_trips(path, out):
    """Turn a route file into a trip file (first and last road; every other setting of the car is kept)."""
    n = 0
    with open(out, "w", encoding="utf-8") as f:
        f.write("<routes>\n")
        for _, v in ET.iterparse(path):
            if v.tag == "vehicle":
                roads = v.find("route").get("edges").split()
                trip = ET.Element("trip", dict(v.attrib, **{"from": roads[0], "to": roads[-1]}))
                f.write(ET.tostring(trip, encoding="unicode").rstrip() + "\n")
                n += 1
                v.clear()
        f.write("</routes>\n")
    return n


def main(argv=None):
    ap = argparse.ArgumentParser()
    for name in ("--net", "--trips", "--out"):
        ap.add_argument(name, required=True)
    ap.add_argument("--like-build", action="store_true", help="also take out detours, as build.py does")
    args = ap.parse_args(argv)
    folder = os.path.dirname(os.path.abspath(args.out))
    os.makedirs(folder, exist_ok=True)
    if args.like_build:                                  # writes routes.rou.xml and shortcuts.csv
        import build
        report = {}
        build.route_all(types.SimpleNamespace(out=folder), args.net, args.trips, report)
        print(json.dumps(report, indent=1))
        saved = os.path.join(folder, "report.json")      # the gates read the routing numbers from here
        if os.path.exists(saved):
            with open(saved, encoding="utf-8") as f:
                report = dict(json.load(f), **report)
            with open(saved, "w", encoding="utf-8") as f:
                json.dump(report, f, indent=1, ensure_ascii=False)
        return
    trips = args.out + ".trips.xml"
    wanted = as_trips(args.trips, trips)
    subprocess.run([SUMO_HOME + "/bin/duarouter", "-n", args.net, "-r", trips, "-o", args.out, "--no-step-log",
                    "--ignore-errors", "--alternatives-output", os.devnull], check=True, capture_output=True,
                   env=dict(os.environ, SUMO_HOME=SUMO_HOME))
    with open(args.out, encoding="utf-8") as f:
        print("trips", wanted, "| routed", f.read().count("<vehicle "))


if __name__ == "__main__":
    main()
