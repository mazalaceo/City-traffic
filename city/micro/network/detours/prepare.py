"""Match the files, route the translated trips and check the two quoted ratios."""
from collections import Counter
import json
import math
from pathlib import Path
import pickle
import random
import resource
import sys
import xml.etree.ElementTree as ET

from network import piece, ramps, read_map, Router


def records(file, tag):
    seen = set()
    for _, el in ET.iterparse(file):
        if el.tag in ("trip", "vehicle", "flow"):
            key = el.get("id")
            if el.tag != tag or not key or key in seen:
                raise ValueError(("unexpected or duplicate", key))
            seen.add(key)
            yield key, el
            el.clear()


def pairs(data, net, location, parts):
    fallback = ramps(data, net, location, parts)
    frozen, trips = {}, {}
    lost = Counter()
    for key, el in records(data / "bench60/trips_100.rou.xml", "vehicle"):
        roads = el.find("route").get("edges").split()
        a, b = roads[0], roads[-1]
        if a not in net.index:
            lost[a] += 1
        start, pos = fallback.get(a, (a, 0.0))
        last = piece(b, max(0, len(parts.get(b, []))-1))
        frozen[key] = float(el.get("depart")), net.index[start], net.index[last], pos
    print("literal translation missing", dict(lost))
    folder = data / "v25p"
    for key, el in records(folder / "trips.xml", "trip"):
        trips[key] = el.attrib.copy()
    if len(trips) != 87841 or json.loads((folder / "trip_ends.json").read_text())["trips"] != len(trips):
        raise ValueError("wrong number of trips")
    for key, el in records(folder / "routes.rou.xml", "vehicle"):
        trip = trips.pop(key)
        time, a, b, pos = frozen.pop(key)
        path = [net.index[s] for s in el.find("route").get("edges").split()]
        if (time != float(trip["depart"]) or time != float(el.get("depart"))
                or net.edges[path[0]].id != trip["from"] or net.edges[path[-1]].id != trip["to"]
                or any(el.get(k) != trip[k] for k in ("fromTaz", "toTaz"))
                or any(float(el.get(k)) != float(trip[k]) for k in ("departPos", "arrivalPos"))):
            raise ValueError(("trip mismatch", key))
        yield key, (a, b, pos), (path, float(trip["departPos"]), float(trip["arrivalPos"]))
    if trips or frozen:
        raise ValueError("unpaired cars")


def measure(net, path, start, end):
    edges = [net.edges[i] for i in path]
    first, last = edges[0], edges[-1]
    if len(edges) == 1 and start > end:
        raise ValueError("backwards trip")
    chord = math.dist(first.point(start), last.point(end))
    junction = sum(net.turns[a, b][1] for a, b in zip(path, path[1:]))
    full = sum(e.length for e in edges)
    main = sum(e.length for e in edges if not e.small)
    tail = last.length - end
    main -= (0 if first.small else start) + (0 if last.small else tail)
    return chord, full-start-tail, junction, main, full, math.dist(net.xy[first.start], net.xy[last.end])


def compare(rows, sample):
    for ids in (sample, list(rows)):
        totals = []
        for i, label in enumerate(("main", "building")):
            values = [rows[k][i] for k in ids]
            chord, street, inside, main, full, nodes = map(math.fsum, zip(*values))
            totals.append((street/chord, main))
            print(len(ids), label, "km chord/street/junction/main",
                  *(round(x/1000, 3) for x in (chord, street, inside, main)),
                  "ratio street/with-junction/whole-node", round(street/chord, 6),
                  round((street+inside)/chord, 6), round(full/nodes, 6))
        rise = 100*(totals[1][1]/totals[0][1]-1)
        passed = (round(totals[0][0], 2), round(totals[1][0], 2)) == (1.06, 1.19) and 11 <= rise <= 13
        print("main km rise %", round(rise, 4), "PASS" if passed else "FAIL")


def prepare(data, out):
    out.mkdir(exist_ok=True)
    net, location, parts = read_map(data / "v25p")
    print("streets, turns", len(net.edges), len(net.turns))
    with (out / "map.pkl").open("wb") as f:
        pickle.dump((net, location), f)
    router = Router(net, Path("scratch/paths.so"))
    rows = {}
    changed = 0
    with (out / "paths.pkl").open("wb") as f:
        for n, (key, (a, b, pos), supplied) in enumerate(pairs(data, net, location, parts)):
            check = n % 10000 == 0
            main = router.path(a, b, check), pos, net.edges[b].length
            path, x, y = supplied
            fast = router.path(path[0], path[-1], check)
            if net.cost(fast) > net.cost(path):
                raise ValueError("slower than supplied")
            changed += fast != path
            rows[key] = measure(net, *main), measure(net, *supplied)
            pickle.dump((key, main, supplied, (fast, x, y)), f)
    router.close()
    print("building paths differing from supplied", changed)
    compare(rows, random.Random(42).sample(list(rows), 26352))
    print("peak KiB", resource.getrusage(0).ru_maxrss)


if __name__ == "__main__":
    prepare(*map(Path, sys.argv[1:]))
