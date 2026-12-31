"""Keep the original SUMO drawing. End roads at the outer boundary."""
import gzip
import json
import math
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "variants"))
from shared import read, write, require

PLACES = {p["place"]: p["nodes"] for p in json.loads((HERE / "places.json").read_text())}
PLACES[3].append("3371333575")


def items(path):
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rb") as src:
        it = ET.iterparse(src, events=("start", "end"))
        _, root = next(it)
        yield ET.Element(root.tag, root.attrib)
        depth = 0
        for event, el in it:
            depth += 1 if event == "start" else -1
            if depth == 0:
                yield el
                root.clear()


def nodes(path):
    return {j.get("id"): (float(j.get("x")), float(j.get("y")), j.get("type"))
            for j in items(path) if j.tag == "junction" and not j.get("id").startswith(":")}


def areas(data):
    city = data / "v25p/working.net.xml.gz"
    old = nodes(data / "bench60/net.xml.gz")
    xy = nodes(city)
    result = {}
    for p, names in PLACES.items():
        print(p, *[(n, old[n][2], xy[n][2]) for n in names])
        center = tuple(sum(xy[n][i] for n in names) / len(names) for i in range(2))
        result[p] = {n for n, pos in xy.items() if math.dist(pos[:2], center) <= 600}
    return city, result


def cuts(city, areas):
    it = items(city)
    header = next(it)
    roots = {p: ET.Element("net", header.attrib) for p in areas}
    where = defaultdict(set)
    for p, names in areas.items():
        for n in names:
            where[n].add(p)
    incoming, lights = defaultdict(set), {}
    ends = defaultdict(set)
    lanes = defaultdict(list)
    points = {}
    for el in it:
        name, a, b = el.get("id", ""), el.get("from"), el.get("to")
        if el.tag == "edge" and a:
            use = where.get(a, set()) | where.get(b, set())
            if use:
                incoming[name] = where.get(b, set())
                for p in use:
                    ends[p].update((a, b))
                    lanes[p, b].extend(l.get("id") for l in el.findall("lane"))
        elif el.tag == "edge":
            use = where.get(name[1:].rsplit("_", 1)[0], ())
        elif el.tag == "junction":
            if name.startswith(":"):
                use = where.get(name[1:].rsplit("_", 2)[0], ())
            else:
                use = where.get(name, ())
                points[name] = dict(x=el.get("x"), y=el.get("y"))
        elif el.tag == "connection":
            use = where.get(a[1:].rsplit("_", 1)[0], ()) if a.startswith(":") else incoming.get(a, ())
        elif el.tag == "tlLogic":
            lights[name] = el
            continue
        elif el.tag in ("type", "location"):
            use = roots
        else:
            continue
        for p in use:
            roots[p].append(el)
    for p, root in roots.items():
        first = list(root).index(root.find("junction"))
        signals = sorted({c.get("tl") for c in root.findall("connection") if c.get("tl")})
        root[first:first] = [lights[n] for n in signals]
        first = list(root).index(root.find("connection"))
        root[first:first] = [ET.Element("junction", id=n, type="dead_end", **points[n],
                                       incLanes=" ".join(lanes[p, n]), intLanes="")
                             for n in sorted(ends[p] - areas[p])]
    return roots


def visits(path, owners, links):
    """Keep even a one-road visit. A return from outside starts another visit."""
    current = {}
    for i, road in enumerate(path):
        for p in owners.get(road, ()):
            if p in current:
                start, end = current[p]
                if end != i or (path[i-1], road) not in links[p]:
                    yield p, start, end
                    current[p] = i, i + 1
                else:
                    current[p] = start, i + 1
            else:
                current[p] = i, i + 1
    for p, (start, end) in current.items():
        yield p, start, end


def schedule(routes, roots, delay=False):
    owners, links, times = defaultdict(list), {}, {}
    cars = {p: ET.Element("routes") for p in roots}
    for p, root in roots.items():
        for e in root.findall("edge"):
            if e.get("from"):
                owners[e.get("id")].append(p)
        links[p] = {(c.get("from"), c.get("to")) for c in root.findall("connection")}
    if delay:
        times = {e.get("id"): float(e[0].get("length")) / float(e[0].get("speed"))
                 for e in items(routes.parent / "working.net.xml.gz") if e.tag == "edge" and e.get("from")}
    for car in read(routes):
        require(car.tag == "vehicle", "expected vehicles")
        path = car[0].get("edges").split()
        for p, start, end in visits(path, owners, links):
            attrs = dict(car.attrib)
            attrs["id"] += f".{start}"
            if start:
                attrs.pop("departPos", None)
                attrs["departSpeed"] = "max"
                if delay:
                    attrs["depart"] = str(round(float(attrs["depart"]) + sum(times[r] for r in path[:start])))
            if end < len(path):
                attrs.pop("arrivalPos", None)
            v = ET.SubElement(cars[p], "vehicle", attrs)
            ET.SubElement(v, "route", edges=" ".join(path[start:end]))
    for root in cars.values():
        root[:] = sorted(root, key=lambda v: float(v.get("depart")))
    return cars


def prepare(data, out):
    city, groups = areas(data)
    roots = cuts(city, groups)
    cars = schedule(city.parent / "routes.rou.xml", roots)
    for p, root in roots.items():
        d = out / str(p) / "base"
        d.mkdir(parents=True)
        write(root, d / "net.xml")
        write(cars[p], d / "cars.xml")
        print(p, len(groups[p]), "nodes", len(cars[p]), "visits")


if __name__ == "__main__":
    prepare(*map(Path, sys.argv[1:]))
