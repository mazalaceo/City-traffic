"""One list of questions for the owner, the most important first (top 15 marked).

    python3 questions.py --build DIR --places places.json --out questions.csv \\
        [--load worst_places.csv] [--turns missing_turns.csv] [--signals-check signals_to_check.csv]

DIR is a build.py output folder.  "trips" says how much traffic depends on the answer; the column
"counted" says what was counted.  These are model estimates for one hour, not traffic counts, so
the order is a rough guide only.
"""
import argparse
import csv
import json
import os
import re
import sys

import numpy as np
from scipy.spatial import cKDTree

from common import HERE, KX, KY
import sumolib

SAME_PLACE = 60.0        # metres: questions this close become one row (ASSUMED)
THROUGH = 30.0           # metres: a route using a road this close passes the place (ASSUMED)
NEAR_ENDS = 150.0        # metres: a trip starting or ending this close may depend on a small street (ASSUMED)
TOP = 15
GATES = 5                # how many gate places to ask about


def table(path):
    if not path or not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def xy(lat, lon):
    return float(lon) * KX, float(lat) * KY


class Traffic:
    """How many of the hour's routes pass a place, or start or end near it."""

    def __init__(self, net_path, routes_path):
        net = sumolib.net.readNet(net_path)
        names, points = [], []
        self.street = {}                               # road -> street name
        for e in net.getEdges():
            if e.getFunction() in ("", None) and e.allows("passenger"):
                self.street[e.getID()] = e.getName()
                shape = [net.convertXY2LonLat(*p[:2]) for p in e.getShape()]
                for (a, b), (c, d) in zip(shape, shape[1:]):
                    n = max(1, int(np.hypot((c - a) * KX, (d - b) * KY) // 15))
                    for k in range(n + 1):
                        names.append(e.getID())
                        points.append(((a + (c - a) * k / n) * KX, (b + (d - b) * k / n) * KY))
        self.names, self.tree = names, cKDTree(points)
        self.users, ends = {}, []                      # road -> set of trip numbers
        with open(routes_path, encoding="utf-8") as f:
            trip = 0
            for line in f:
                m = re.search(r'<route edges="([^"]+)"', line)
                if m:
                    route = m.group(1).split()
                    for e in route:
                        self.users.setdefault(e, set()).add(trip)
                    ends += [route[0], route[-1]]
                    trip += 1
        where = {}
        for name, p in zip(names, points):
            where.setdefault(name, []).append(p)
        self.ends = cKDTree([np.mean(where[e], axis=0) for e in ends if e in where])

    def passing(self, lat, lon):
        near = {self.names[i] for i in self.tree.query_ball_point(xy(lat, lon), THROUGH)}
        return len(set().union(*[self.users.get(e, set()) for e in near])) if near else 0

    def streets(self, lat, lon):
        near = {self.names[i] for i in self.tree.query_ball_point(xy(lat, lon), THROUGH)}
        return " / ".join(sorted({self.street[e] for e in near if self.street[e]})[:3])

    def ending_near(self, lat, lon):
        return len(self.ends.query_ball_point(xy(lat, lon), NEAR_ENDS))


class Landmarks:
    def __init__(self, path):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        items = data["elements"] if isinstance(data, dict) else data
        self.names, points = [], []
        for e in items:
            tags = e.get("tags", {})
            where = e if "lat" in e else e.get("center")
            if tags.get("name") and where:
                kind = tags.get("amenity") or tags.get("shop") or tags.get("office") or "place"
                self.names.append(f"{tags['name']} ({kind})")
                points.append(xy(where["lat"], where["lon"]))
        self.tree = cKDTree(points)

    def near(self, lat, lon, count=2, reach=250.0):
        found = self.tree.query(xy(lat, lon), k=count, distance_upper_bound=reach)[1]
        return "; ".join(self.names[i] for i in np.atleast_1d(found) if i < len(self.names))


def ask(place, lat, lon, question, trips, counted, source):
    return {"place": place, "lat": round(float(lat), 6), "lon": round(float(lon), 6), "question": question,
            "trips": trips, "counted": counted, "source": source}


def collect(args, traffic):
    """Every question from every list, before merging."""
    build = args.build
    passing = "trips an hour passing here"
    out = []
    audit = table(os.path.join(build, "light_audit.csv"))
    confirmed = [xy(r["lat"], r["lon"]) for r in audit if r["group"].startswith(("confirmed", "already"))]
    light_questions = {
        "likely": "Is there a working traffic light here? (The map has none; the evidence only says 'likely'.)",
        "named": "A traffic report names a light here. Is there one? (The map has none.)",
        "no evidence": "Is there a traffic light for cars here? (The map has one; we found no support for it.)",
        "removed": "Is there still a traffic light here? (The map has one; a report says it was taken down.)"}
    for r in audit:
        g = r["group"]
        kind = ("likely" if g.startswith("likely signal, not") else "named" if g.startswith("named in a report")
                else "no evidence" if "no evidence" in g else "removed" if "removed" in g else None)
        if kind:
            out.append(ask(r["place"], r["lat"], r["lon"], light_questions[kind],
                           traffic.passing(r["lat"], r["lon"]), passing, "light audit"))
    for r in table(args.signals_check):
        here = xy(r["lat"], r["lon"])
        if not any(np.hypot(here[0] - a, here[1] - b) <= SAME_PLACE for a, b in confirmed):     # not yet answered
            out.append(ask(r["streets"], r["lat"], r["lon"], "Is there a working traffic light here?",
                           traffic.passing(r["lat"], r["lon"]), passing, "earlier signal check list"))
    for r in table(args.turns):
        out.append(ask(f"{r['from_street']} -> {r['to_street']}", r["lat"], r["lon"],
                       f"Can a car turn {r['turn']} here from {r['from_street']} into {r['to_street']}? "
                       "(Our map has no such turn.)", int(r["turn_backs"]),
                       "turn-backs in the planned routes (turn study)", "missing turns"))
    for r in table(os.path.join(HERE, "asked_places.csv")):
        trips = int(r["trips"]) if r["trips"] else traffic.passing(r["lat"], r["lon"])
        out.append(ask("", r["lat"], r["lon"], r["question"], trips, r["counted"] or passing, "turn and time study"))
    streets = {"cut-off street ends close to a connected street":
               "Do these two small streets join? (Their ends are a few metres apart on the map.)"}
    for r in table(os.path.join(build, "street_questions.csv")):
        out.append(ask("", r["lat"], r["lon"], streets.get(r["kind"], f"Small street: {r['kind']}. Is the map right?"),
                       traffic.ending_near(r["lat"], r["lon"]), "trip starts and ends within 150 m",
                       "local streets"))
    gates = [ask(r["name"], r["lat"], r["lon"], "Can ordinary cars drive through the gate or posts here?",
                 traffic.ending_near(r["lat"], r["lon"]), "trip starts and ends within 150 m", "gates")
             for r in table(os.path.join(build, "changes.csv")) if r["what"] == "street cut at a gate or bollard"]
    out += merge(gates)[:GATES]
    for r in table(os.path.join(build, "shortcuts.csv")):
        out.append(ask(r["street"], r["lat"], r["lon"],
                       "Planned cars leave the road here and come back through a side way because it is quicker "
                       "even when empty. Can ordinary cars really drive through there?", int(r["routes"]),
                       "planned routes that use it in the hour", "side ways in routes"))
    for r in table(args.load):
        if r["cause guess"] == "unknown":
            out.append(ask(r["streets"], r["lat"], r["lon"],
                           "Cars got stuck here in a map test. How is this junction really laid out "
                           "(lanes, who gives way)?", traffic.passing(r["lat"], r["lon"]), passing, "load test"))
    return out


def merge(rows):
    """Rows within SAME_PLACE become one; the row with most traffic leads."""
    out = []
    for r in sorted(rows, key=lambda r: -r["trips"]):
        a = xy(r["lat"], r["lon"])
        for kept in out:
            b = xy(kept["lat"], kept["lon"])
            if np.hypot(a[0] - b[0], a[1] - b[1]) <= SAME_PLACE:
                if r["question"] not in kept["question"]:
                    kept["question"] += " ALSO: " + r["question"]
                if r["source"] not in kept["source"]:
                    kept["source"] += ", " + r["source"]
                kept["place"] = kept["place"] or r["place"]
                break
        else:
            out.append(dict(r))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    for name in ("--build", "--places", "--out"):
        ap.add_argument(name, required=True)
    for name in ("--load", "--turns", "--signals-check"):
        ap.add_argument(name)
    args = ap.parse_args(argv)
    traffic = Traffic(os.path.join(args.build, "working.net.xml.gz"), os.path.join(args.build, "routes.rou.xml"))
    landmarks = Landmarks(args.places)
    rows = merge(collect(args, traffic))
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["rank", "top15", "place", "lat", "lon", "landmark", "question", "trips",
                                          "counted", "source", "map"])
        w.writeheader()
        for k, r in enumerate(rows, 1):
            r.update(rank=k, top15="yes" if k <= TOP else "", place=r["place"] or traffic.streets(r["lat"], r["lon"]),
                     landmark=landmarks.near(r["lat"], r["lon"]),
                     map=f"https://www.openstreetmap.org/?mlat={r['lat']}&mlon={r['lon']}"
                         f"#map=18/{r['lat']}/{r['lon']}")
            w.writerow(r)
    print(f"{len(rows)} questions written to {args.out}")


if __name__ == "__main__":
    sys.exit(main())
