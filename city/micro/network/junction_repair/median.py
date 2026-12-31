"""Test of MEDIAN_PLAN.md: a street crossing of a divided road as two junctions (same) or one (joined). SOFTWARE TEST.

python3 median.py SHARE_FOLDER OUT      SHARE_FOLDER/PLACE/base has net.xml and cars.xml (made by share.py)
"""
import csv
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from xml.etree import ElementTree as ET

from cuts import read, require, write           # first: it makes the shared folder importable
from judge import checks, details, place, recurring
from measure import run
import plans

NEW = "median_joined"
SEEDS = (42, 43, 44, 45, 46)
PAIRS = {2: ("13009663355", "6862263644"), 6: ("9673611411", "9673611410")}


def rebuild(net, out, join=None):
    """The same netconvert command for both copies; `join` is the only difference."""
    with tempfile.TemporaryDirectory() as tmp:
        args = [plans.runfiles.sumo_binary("netconvert"), "-s", net, "--offset.disable-normalization", "-o", out]
        if join:
            nodes = ET.Element("nodes")
            ET.SubElement(nodes, "join", id=NEW, nodes=" ".join(join), type="priority")
            write(nodes, Path(tmp) / "nodes.xml")
            args += ["-n", Path(tmp) / "nodes.xml"]
        subprocess.run(args, check=True, capture_output=True, timeout=1200)


def shorten(cars, pieces):
    """Routes without the vanished pieces. A trip may not begin or end on one."""
    root = read(cars)
    for car in root.findall("vehicle"):
        route = car.find("route")
        edges = route.get("edges").split()
        require(edges[0] not in pieces and edges[-1] not in pieces, f"{car.get('id')} begins or ends on the piece")
        route.set("edges", " ".join(e for e in edges if e not in pieces))
    return root


def prepare(source, out, pair):
    for case in ("same", "joined"):
        (out / case).mkdir(parents=True, exist_ok=True)
        rebuild(source / "net.xml", out / case / "net.xml", pair if case == "joined" else None)
    pieces = {e.get("id") for e in read(source / "net.xml").findall("edge")
              if e.get("from") in pair and e.get("to") in pair}
    require(pieces, "no road between the two junctions")
    write(read(source / "cars.xml"), out / "same/cars.xml")
    write(shorten(source / "cars.xml", pieces), out / "joined/cars.xml")
    ids = lambda case: {e.get("id") for e in read(out / case / "net.xml").findall("edge") if e.get("function") != "internal"}
    require(ids("same") - ids("joined") == pieces, "the join removed more than the piece")


def begins(row, net):
    """Junctions of the earliest stuck car or circle of this run."""
    first = min((g["since"] for g in row["groups"]), default=None)
    out = set()
    for g in row["groups"]:
        if g["since"] == first:
            out.add(place(net, g["lane"]))
    return first, out


def job(args):
    folder, seed = args
    if not (folder / f"{seed}.json.gz").exists():
        run(folder, seed)


if __name__ == "__main__":
    share, out = Path(sys.argv[1]), Path(sys.argv[2])
    for p, pair in PAIRS.items():
        if not (out / str(p)).exists():
            prepare(share / str(p) / "base", out / str(p), pair)
    with ProcessPoolExecutor(2) as pool:
        list(pool.map(job, [(out / str(p) / c, s) for p in PAIRS for c in ("same", "joined") for s in SEEDS]))
    rows = []
    for p, pair in PAIRS.items():
        for case in ("same", "joined"):
            folder = out / str(p) / case
            net = checks.Net(folder / "net.xml")
            data, _ = details(folder, SEEDS)
            here = {NEW} if case == "joined" else set(pair)
            arms = {k["from_lane"] for k in net.links if k["junction"] in here}
            for r in data:
                r["events"] = {k: v for k, v in r["pairs"].items() if any(x.split(">")[0] in arms for x in k.split())}
            again = recurring(data)
            for r in data:
                first, where = begins(r, net)
                rows.append(dict(place=p, case=case, seed=r["seed"], first_stuck_s=first, begins_here=bool(where & here),
                                 begins_at=" ".join(sorted(where)), stuck_groups=len(r["groups"]), locked_junctions=len(r["locks"]),
                                 not_started=r["counts"]["waiting_outside"], through_target=r["through"],
                                 repeated_overlaps_here=sum(v for k, v in r["events"].items() if k in again)))
    with open(out / "median.csv", "w", newline="") as f:
        w = csv.DictWriter(f, rows[0])
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(r)
