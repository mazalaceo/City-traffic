"""Compare the supplied paths and replay the directly translatable frozen ones."""
import csv
import gzip
import heapq
import json
import os
import subprocess
import sys
from collections import Counter, defaultdict
from itertools import groupby, pairwise
from pathlib import Path
from xml.etree import ElementTree as ET

DATA = Path(os.environ.get("DATA", "."))
OLD = DATA / "bench60/net.xml.gz"
NEW = DATA / "v25p/working.net.xml.gz"
WORK = Path("work")
SEEDS = (42, 7)


def write(name, rows):
    with open(name, "w", newline="") as f:
        writer = csv.DictWriter(f, rows[0])
        writer.writeheader()
        writer.writerows(rows)


def folder(case, seed):
    base = WORK if case == "translated" else DATA / "load60"
    return base / f"{case}_s{seed}"


def cars(path):
    result = {}
    for car in ET.parse(path).getroot():
        assert car.tag == "vehicle" and set(car.keys()) == {"id", "depart"}
        vid = car.get("id")
        assert vid not in result and len(car) == 1 and car[0].tag == "route"
        result[vid] = car.get("depart"), car[0].get("edges").split()
    return result


def sample(case, seed):
    result = cars(folder(case, seed) / "routes.rou.xml")
    assert len(result) == 26352 and all(0 <= float(t) < 7199 for t, _ in result.values())
    return result


def elements(path):
    with gzip.open(path) as file:
        parser = ET.iterparse(file, events=("start", "end"))
        _, root = next(parser)
        depth = 0
        for event, child in parser:
            depth += 1 if event == "start" else -1
            if depth == 0:
                yield child
                root.clear()


def allows(el):
    return ("passenger" in el.get("allow", "passenger").split()
            and "passenger" not in el.get("disallow", "").split())


def turns():
    lanes, links, lengths = set(), set(), {}
    for el in elements(NEW):
        if el.tag == "edge" and "from" in el.attrib:
            lengths[el.get("id")] = float(el.find("lane").get("length"))
            lanes.update(l.get("id") for l in el.findall("lane") if allows(l))
        if el.tag == "connection" and allows(el):
            a, b = el.get("from"), el.get("to")
            if a + "_" + el.get("fromLane") in lanes and b + "_" + el.get("toLane") in lanes:
                links.add((a, b))
    return links, lengths


def pieces():
    # old_to_new lists the names BEFORE the stable_ids rename.
    found = json.loads((DATA / "v25p/old_to_new.json").read_text())
    return {e: [e] + [f"{e}~{i}" for i in range(1, len(parts))]
            for e, parts in found.items() if parts}


def ramps(names, roads):
    """Ramp pieces of the old map that the new map lacks: the exit ramp's is the last piece of its road,
    the entry ramp's the first.  Without this, trips that end there counted as "missing end"."""
    for e in set(roads) - set(names):
        for mark, which in (("-AddedOffRampEdge", -1), ("-AddedOnRampEdge", 0)):
            if e.endswith(mark) and e[:-len(mark)] in names:
                names[e] = [names[e[:-len(mark)]][which]]


def bridges(links, lengths, names):
    # Only cross short new connectors. Never skip a mapped piece.
    known = {p for parts in names.values() for p in parts}
    successors = defaultdict(list)
    for a, b in links:
        successors[a].append(b)

    def connect(a, b):
        todo, seen = [(0, a, [])], set()
        while todo:
            distance, edge, path = heapq.heappop(todo)
            if edge in seen:
                continue
            seen.add(edge)
            if (edge, b) in links:
                return path
            for next_edge in successors[edge]:
                d = distance + lengths[next_edge]
                if next_edge not in known and d <= 60:
                    heapq.heappush(todo, (d, next_edge, path + [next_edge]))
        return None
    return connect


def translate(old, new, names, links, bridge):
    path = [p for p, _ in groupby(p for e in old for p in names.get(e, ()))]      # a ramp piece repeats its road's
    if old[0] not in names or old[-1] not in names:
        return None, "missing end", old[0] + " " + old[-1]
    if (path[0], path[-1]) != (new[0], new[-1]):
        return None, "different ends", f"{path[0]} {path[-1]} vs {new[0]} {new[-1]}"
    out, extra = [path[0]], []
    for a, b in pairwise(path):
        if (a, b) not in links:
            via = bridge(a, b)
            if via is None:
                return None, "broken link", a + " " + b
            out.extend(via)
            extra.extend(via)
        out.append(b)
    absent = [e for e in old if e not in names]
    if extra:
        return out, "connector", " ".join(extra)
    return out, "absorbed" if absent else "exact", " ".join(absent)


def prepare():
    names = pieces()
    links, lengths = turns()
    for el in elements(OLD):
        edge = el.get("id")
        if el.tag == "edge" and edge in lengths and edge not in names:
            names[edge] = [edge]
    ramps(names, [e for seed in SEEDS for _, route in sample("control", seed).values() for e in route])
    bridge = bridges(links, lengths, names)
    exceptions = []
    for seed in SEEDS:
        old, new = sample("control", seed), sample("map", seed)
        assert list(old) == list(new)
        counts = Counter()
        root = ET.Element("routes")
        for vid, (t, route) in old.items():
            assert new[vid][0] == t
            planned = new[vid][1]
            assert all(pair in links for pair in pairwise(planned))
            path, why, detail = translate(route, planned, names, links, bridge)
            counts[why] += 1
            if why != "exact":
                exceptions.append(dict(seed=seed, car=vid, reason=why, detail=detail,
                                       fallback=int(path is None)))
            if path and path != planned:
                counts["changed"] += 1
            car = ET.SubElement(root, "vehicle", id=vid, depart=t)
            ET.SubElement(car, "route", edges=" ".join(path or planned))
        out = folder("translated", seed)
        out.mkdir(parents=True, exist_ok=True)
        ET.ElementTree(root).write(out / "routes.rou.xml")
        print(seed, counts)
    grouped = Counter((x["seed"], x["reason"], x["detail"], x["fallback"]) for x in exceptions)
    write("translation.csv", [dict(seed=s, reason=r, detail=d, fallback=f, cars=n)
                              for (s, r, d, f), n in grouped.most_common()])
    write(WORK / "exceptions.csv", exceptions)


def run(seed):
    out = folder("translated", seed)
    assert [(v, t) for v, (t, _) in sample("translated", seed).items()] == [
        (v, t) for v, (t, _) in sample("map", seed).items()]
    subprocess.run(["sumo", "-n", NEW, "-r", out / "routes.rou.xml", "--threads", "1",
                    "--seed", str(seed), "--time-to-teleport", "300", "-e", "7200",
                    "--statistic-output", out / "stats.xml", "--log", out / "sumo.log",
                    "--duration-log.statistics", "--no-step-log"], timeout=1190, check=True)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        prepare()
    else:
        run(int(sys.argv[1]))
