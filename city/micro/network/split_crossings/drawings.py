"""Step 2 of PLAN.md: draw a cut crossing as one junction, with room in the middle, or closed.  SOFTWARE TEST.

python3 drawings.py --net NET --pairs pairs.csv --osm working.osm.xml --kind same|joined|room|closed \
    --out FOLDER [--cars cars.xml] [--only A:B ...]

Writes FOLDER/net.xml (and cars.xml).  Only pairs without a light are drawn.  Every drawing is compared
with `same` (the map sent through netconvert with nothing changed): anything that differs away from the
crossing stops the run.
"""
import argparse
import csv
import json
import math
import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "junction_repair"))
import geometry as g                                   # this folder
from cuts import items, read, require, write           # junction_repair (also finds the shared tools)
import median                                          # junction_repair: rebuild and shorten
import plans

SUMO = plans.runfiles.sumo_binary


def pieces_of(pairs):
    return {p for row in pairs for p in row["pieces"].split()}


def rebuild(net, out, more=()):
    """median.rebuild's netconvert command, with extra options."""
    done = subprocess.run([SUMO("netconvert"), "-s", str(net), "--offset.disable-normalization", "-o", str(out),
                           *more], capture_output=True, text=True, timeout=1800)
    require(done.returncode == 0, "netconvert failed: " + " ".join(
        l for l in done.stderr.splitlines() if "Error" in l)[:600])


def clusters(pairs):
    """The junctions to make one: pairs that share a junction go into the same join."""
    out = []
    for row in pairs:
        group = {row["junction_a"], row["junction_b"]}
        for other in [c for c in out if c & group]:
            group |= other
            out.remove(other)
        out.append(group)
    return [sorted(c) for c in out]


def wanted_shapes(net, pairs, ways):
    """For `room`: {junction: outline} no wider than its own roadway, so the piece keeps the free length."""
    import pairs as listing
    out, longest = {}, {}
    for row in pairs:
        a, b = row["junction_a"], row["junction_b"]
        A, B = net.getNode(a), net.getNode(b)
        axis = g.direction(A.getCoord(), B.getCoord())
        crossing = sum(net.getEdge(p).getLaneNumber() for p in row["pieces"].split()) * g.LANE_WIDTH
        for node, other in ((A, B), (B, A)):
            roads = listing.main_roads(node, other.getID())
            if row["piece_is_main_road"] == "yes":
                roads = [r for r in roads if g.apart(r[1], axis, line=True) >= listing.ALONG]
            coming, leaving, heading = listing.roadway(roads)
            half_width = max(coming.getLaneNumber(), leaving.getLaneNumber()) * g.LANE_WIDTH / 2
            angle = math.radians(max(g.apart(heading, axis, line=True), 20))
            half_length = (crossing / 2 + half_width * abs(math.cos(angle))) / math.sin(angle)
            t = (math.cos(math.radians(heading)), math.sin(math.radians(heading)))
            if half_length < longest.get(node.getID(), 0):      # a junction in two pairs: the larger outline
                continue
            longest[node.getID()] = half_length
            x, y = node.getCoord()[:2]
            out[node.getID()] = [(x + t[0] * i * half_length - t[1] * k * half_width,
                                  y + t[1] * i * half_length + t[0] * k * half_width)
                                 for i, k in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    return out


def draw(source, out, pairs, kind, ways=None, net=None):
    """Write OUT, the drawing `kind` of the map `source`, at all the listed pairs."""
    with tempfile.TemporaryDirectory() as tmp:
        if kind == "same":
            median.rebuild(str(source), str(out))
        elif kind == "joined" and len(pairs) == 1:       # one pair: the command already used on the cuts
            median.rebuild(str(source), str(out), (pairs[0]["junction_a"], pairs[0]["junction_b"]))
        elif kind == "closed":
            rebuild(source, out, ["--remove-edges.explicit", ",".join(sorted(pieces_of(pairs)))])
        else:
            nodes = ET.Element("nodes")
            if kind == "joined":
                for k, group in enumerate(clusters(pairs)):
                    ET.SubElement(nodes, "join", id=f"{median.NEW}_{k}", type="priority", nodes=" ".join(group))
            else:
                for name, shape in wanted_shapes(net, pairs, ways).items():
                    ET.SubElement(nodes, "node", id=name, shape=" ".join(f"{x:.2f},{y:.2f}" for x, y in shape))
            write(nodes, Path(tmp) / "nodes.xml")
            rebuild(source, out, ["-n", str(Path(tmp) / "nodes.xml")])


def facts(path):
    """Everything about a map that a drawing may not change away from the crossing."""
    roads, turns, junctions, lights = {}, {}, {}, {}
    for el in items(str(path)):
        if el.tag == "edge" and el.get("function") is None:
            roads[el.get("id")] = (el.get("from"), el.get("to"), tuple(
                (l.get("speed"), l.get("length"), l.get("shape"), l.get("allow"), l.get("disallow"))
                for l in el.findall("lane")))
        elif el.tag == "connection" and not el.get("from").startswith(":"):
            turns[el.get("from"), el.get("to"), el.get("fromLane"), el.get("toLane")] = el.get("state")
        elif el.tag == "junction" and not el.get("id").startswith(":"):
            junctions[el.get("id")] = (el.get("type"), el.get("shape"))
        elif el.tag == "tlLogic":
            lights[el.get("id")] = [(p.get("duration"), p.get("state")) for p in el.findall("phase")]
    return roads, turns, junctions, lights


def elsewhere(same, drawing, pairs, kind):
    """What differs away from the crossings (an empty list is what is required)."""
    here = {row[k] for row in pairs for k in ("junction_a", "junction_b")}
    removed = pieces_of(pairs) if kind in ("joined", "closed") else set()
    r0, t0, j0, l0 = facts(same)
    r1, t1, j1, l1 = facts(drawing)
    joined = set(j1) - set(j0)
    out = []
    if set(r0) - set(r1) != removed or set(r1) - set(r0):
        out.append(f"roads removed {sorted(set(r0) - set(r1) - removed)[:5]} added {sorted(set(r1) - set(r0))[:5]}")
    for name in set(r0) & set(r1):
        a, b, lanes = r0[name]
        if not {a, b} & here and r1[name] != r0[name]:
            out.append(f"road {name} changed")
        elif [l[0] for l in lanes] != [l[0] for l in r1[name][2]]:
            out.append(f"road {name}: other lanes or speed")
    for j in (set(j0) | set(j1)) - here - joined:
        if j0.get(j) != j1.get(j):
            out.append(f"junction {j} changed")
    at = lambda turns, roads, j: {k: v for k, v in turns.items() if roads[k[0]][1] not in j}
    if at(t0, r0, here) != at(t1, r1, here | joined):
        a, b = at(t0, r0, here), at(t1, r1, here | joined)
        out.append(f"turns elsewhere differ: {sorted(set(a.items()) ^ set(b.items()))[:4]}")
    pairs_of = lambda turns: {(k[0], k[1]) for k in turns}
    if kind in ("room", "closed"):               # at the crossing too: no road-to-road turn gained or lost
        gone = {p for p in pairs_of(t0) - pairs_of(t1) if not set(p) & removed}
        if gone or pairs_of(t1) - pairs_of(t0):
            out.append(f"turns at the crossing lost {sorted(gone)[:4]} gained {sorted(pairs_of(t1) - pairs_of(t0))[:4]}")
    if l0 != l1:
        out.append("light plans differ")
    return out


def lengths(path, names):
    """Length of the named roads."""
    return {e.get("id"): float(e.find("lane").get("length")) for e in items(str(path))
            if e.tag == "edge" and e.get("id") in names}


def measure(source, net, pairs):
    """{(a, b): [length netconvert draws for each piece]} with every outline no wider than its roadway."""
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "net.xml.gz"
        draw(source, out, pairs, "room", net=net)
        got = lengths(out, pieces_of(pairs))
    return {(r["junction_a"], r["junction_b"]): [got[p] for p in r["pieces"].split()] for r in pairs}


def new_cars(cars, net, pairs, kind, out):
    """The same cars on the drawing.  No trip may be lost."""
    pieces = pieces_of(pairs)
    if kind in ("same", "room"):
        root = read(cars)
    elif kind == "joined":
        root = median.shorten(Path(cars), pieces)
    else:
        root = read(cars)
        again = {}
        for car in root.findall("vehicle"):
            edges = car.find("route").get("edges").split()
            if set(edges) & pieces:
                require(edges[0] not in pieces and edges[-1] not in pieces,
                        f"trip lost: {car.get('id')} begins or ends on a closed piece")
                again[car.get("id")] = (car, edges)
        with tempfile.TemporaryDirectory() as tmp:
            trips = ET.Element("routes")
            for car, edges in again.values():
                ET.SubElement(trips, "trip", dict(car.attrib, **{"from": edges[0], "to": edges[-1]}))
            write(trips, Path(tmp) / "trips.xml")
            subprocess.run([SUMO("duarouter"), "-n", str(net), "-r", str(Path(tmp) / "trips.xml"), "-o",
                            str(Path(tmp) / "out.rou.xml"), "--alternatives-output", os.devnull, "--ignore-errors",
                            "--no-step-log", "--no-warnings"], check=True, capture_output=True, timeout=1800)
            found = {v.get("id"): v.find("route").get("edges")
                     for v in read(Path(tmp) / "out.rou.xml").findall("vehicle")} if again else {}
        lost = sorted(set(again) - set(found))
        require(not lost, f"trips lost: {len(lost)} of {len(again)} have no way round, e.g. {lost[:5]}")
        for name, (car, _) in again.items():
            car.find("route").set("edges", found[name])
    # every route must be drivable on the drawing
    linked = {(c.get("from"), c.get("to")) for c in items(str(net)) if c.tag == "connection"}
    for car in root.findall("vehicle"):
        edges = car.find("route").get("edges").split()
        broken = [(a, b) for a, b in zip(edges, edges[1:]) if (a, b) not in linked]
        require(not broken, f"{car.get('id')}: no turn {broken[:1]} on the drawing")
    write(root, out)


def chosen(path, only=()):
    """The pairs without a light; `only` (A:B) picks some of them."""
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if only:
        wanted = [frozenset(x.split(":")) for x in only]
        rows = [r for r in rows if frozenset((r["junction_a"], r["junction_b"])) in wanted]
        require(len(rows) == len(wanted), "a pair is not in the list")
        require(all(r["has_light"] == "no" for r in rows), "a pair with a light is left alone")
    return [r for r in rows if r["has_light"] == "no"]


def main(argv=None):
    ap = argparse.ArgumentParser()
    for name in ("--net", "--pairs", "--out"):
        ap.add_argument(name, required=True)
    ap.add_argument("--kind", required=True, choices=("same", "joined", "room", "closed"))
    ap.add_argument("--cars")
    ap.add_argument("--only", nargs="+", default=())
    ap.add_argument("--osm", help="the converter's input, needed for room")
    args = ap.parse_args(argv)
    import sumolib
    pairs, out = chosen(args.pairs, args.only), Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    report = {}
    if args.kind == "room":
        report["pairs with no room, not drawn"] = [f"{r['junction_a']}:{r['junction_b']}" for r in pairs
                                                   if r["room"] != "room"]
        pairs = [r for r in pairs if r["room"] == "room"]
        require(pairs, f"no room at any of these pairs: {report['pairs with no room, not drawn']}")
    require(pairs, "no pair to draw")
    net = sumolib.net.readNet(args.net) if args.kind == "room" else None
    ways = None
    drawing = out / "net.xml"
    draw(args.net, drawing, pairs, args.kind, ways, net)
    if args.kind == "same":
        report["pairs"] = len(pairs)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            same = Path(tmp) / "same.net.xml"
            draw(args.net, same, pairs, "same")
            report["differences away from the crossings"] = elsewhere(same, drawing, pairs, args.kind)
        report["pairs drawn"] = len(pairs)
        if args.kind == "room":
            got = lengths(drawing, pieces_of(pairs))
            report["piece length, m: (drawn, straight free distance)"] = {
                p: (got[p], float(r["straight_free_m"])) for r in pairs for p in r["pieces"].split()}
            require(min(got.values()) >= g.ROOM, "a drawn piece is shorter than the limit")
    with open(out / "drawing.json", "w", encoding="utf-8") as f:
        json.dump(report, f, indent=1, ensure_ascii=False)
    print(json.dumps(report, indent=1, ensure_ascii=False))
    require(not report.get("differences away from the crossings"), "the drawing changed something elsewhere")
    if args.cars:
        new_cars(args.cars, drawing, pairs, args.kind, out / "cars.xml")


if __name__ == "__main__":
    main()
