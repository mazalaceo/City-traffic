"""Send the SAME trips through SUMO's planner (duarouter) and ours; compare routes and busy junctions.

python3 planner_check.py MAP.net.xml.gz ROUTES.rou.xml     (ROUTES made by duarouter on that map)
duarouter adds 1.5 s to every turn that must give way.  --weights.minor-penalty 0 takes that away.
"""
import collections
import csv
import re
import sys
from pathlib import Path

import numpy as np

import routing
import streets


def read_routes(path, index):
    routes, car = {}, None
    with open(path, encoding="utf-8") as file:
        for line in file:
            if m := re.search(r'<vehicle id="([^"]+)"', line):
                car = m[1]
            if m := re.search(r'edges="([^"]+)"', line):
                routes[car] = [index[e] for e in m[1].split()]
    return {car: r for car, r in routes.items() if len(r) > 1}


def main(map_file, route_file):
    net = streets.Network(map_file)
    theirs = read_routes(route_file, net.index)
    cars = list(theirs)
    start = np.array([theirs[c][0] for c in cars], np.int32)
    end = np.array([theirs[c][-1] for c in cars], np.int32)
    router = routing.Router(net.turns)
    at, path = router.batch(start, end)          # at most 25,000 cars
    best = routing.check_routes(net.turns, start, end, at, path)
    ours = {c: path[at[k]:at[k + 1]].tolist() for k, c in enumerate(cars)}
    extra = np.array([sum(net.turns[a, b] for a, b in zip(r, r[1:])) for r in theirs.values()]) - best
    if extra.min() < 0:
        raise ValueError("their route is quicker than ours: our planner is wrong")
    print("cars", len(cars), "same route", sum(ours[c] == theirs[c] for c in cars))
    print("longest extra time of their routes", round(extra.max() / 1e6, 1), "s")

    def cars_at(routes):                         # each car once per junction, like the study
        return collections.Counter(n for r in routes.values() for n in set(net.nodes[r[:-1]].tolist()))
    a, b = cars_at(ours), cars_at(theirs)
    number = {name: i for i, name in enumerate(net.junctions)}
    with open(Path(__file__).with_name("results") / "junctions.csv", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            n = number[row["junction"]]
            print(row["rank"], row["junction"], "ours", a[n], "theirs", b[n], f"{100 * (b[n] / a[n] - 1):+.1f} %")


if __name__ == "__main__":
    main(*sys.argv[1:])
