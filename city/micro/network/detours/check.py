"""Independent sample check with SUMO's route planner. No simulation."""
import math
from pathlib import Path
import pickle
import random
import subprocess
import sys
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

from prepare import records


def read_paths(out):
    with (out / "paths.pkl").open("rb") as f:
        for _ in range(87841):
            yield pickle.load(f)
        if f.read(1):
            raise ValueError("extra trips")


def sample(data, out):
    net, _ = pickle.loads((out / "map.pkl").read_bytes())
    times = {k: el.get("depart") for k, el in records(data / "v25p/routes.rou.xml", "vehicle")}
    sample = set(random.Random(42).sample(list(times), 26352))
    root = ET.Element("routes")
    paths = {}
    for k, main, supplied, fast in read_paths(out):
        if k in sample:
            paths[k] = [main[0], supplied[0], fast[0]]
            ET.SubElement(root, "trip", id=k, depart=times[k], **{
                "from": net.edges[main[0][0]].id, "to": net.edges[main[0][-1]].id})
    if set(paths) != sample:
        raise ValueError("missing cars")
    ET.ElementTree(root).write(out / "check.xml", encoding="utf-8")
    return paths, net, times


def compare(data, out):
    paths, net, times = sample(data, out)
    with TemporaryDirectory(dir=out) as tmp:
        # Keep machine-specific input paths out of SUMO's output comment.
        folder = Path(tmp)
        (folder / "net.xml.gz").symlink_to((data / "v25p/working.net.xml.gz").resolve())
        subprocess.run(["duarouter", "-n", "net.xml.gz", "-r", "../check.xml",
                        "-o", "control.xml", "--no-step-log", "--alternatives-output", "/dev/null",
                        "--route-steps", "3601", "--routing-algorithm", "dijkstra",
                        "--bulk-routing", "true"], cwd=folder, check=True)
        read_control(folder / "control.xml", paths, net, times)
    summarize(paths, net)


def read_control(file, paths, net, times):
    remaining = set(paths)
    for k, el in records(file, "vehicle"):
        if k not in remaining or float(el.get("depart")) != float(times[k]):
            raise ValueError("wrong ID or departure")
        remaining.remove(k)
        route = [net.index[s] for s in el.find("route").get("edges").split()]
        net.cost(route)
        if any(route[i] != paths[k][0][i] for i in (0, -1)):
            raise ValueError("wrong endpoints")
        paths[k].append(route)
    if remaining:
        raise ValueError("missing control routes")
    print("control IDs, departures and endpoints checked", len(paths))


def summarize(paths, net):
    totals = []
    for i, label in enumerate(("main", "supplied", "fast building", "SUMO main")):
        street = nodes = tips = average = main = plain = zero = 0
        for group in paths.values():
            edges = [net.edges[j] for j in group[i]]
            a, b = edges[0], edges[-1]
            d = sum(e.length for e in edges)
            straight = math.dist(net.xy[a.start], net.xy[b.end])
            if straight:
                average += d/straight
            else:
                zero += 1
            street += d
            nodes += straight
            tips += math.dist(a.line.coords[0], b.line.coords[-1])
            main += sum(e.length for e in edges if not e.small)
            plain += sum(e.length for e in edges if not e.small and "_link" not in e.kind)
        totals.append((main, plain))
        print(label, "whole/node, whole/tips, mean/node, main km with/without links",
              *(round(x, 6) for x in (street/nodes, street/tips, average/(len(paths)-zero) if zero < len(paths) else math.nan, main/1000, plain/1000)),
              "undefined individual ratios", zero)
    print("whole main km rise % with/without links",
          *(round(100*(b/a-1), 3) for b,a in zip(totals[1], totals[3])))


if __name__ == "__main__":
    compare(*map(Path, sys.argv[1:]))
