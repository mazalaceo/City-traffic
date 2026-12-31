"""Apply the separation and wait rules to finished SUMO lanes, without a city rebuild."""
import json
import math
import sys
import tempfile
from pathlib import Path

import sumolib

import repair
import waiting
from cuts import HERE, read, write, require


def shape(lane):
    return [tuple(map(float, p.split(","))) for p in lane.get("shape").split()]


def draw(lane, points):
    lane.set("shape", " ".join("%.2f,%.2f" % p for p in points))


def blend(line, a, b):
    """Displace the two ends by a and b. Interpolate along the path."""
    size = waiting.length(line)
    result = []
    for i, (x, y) in enumerate(line):
        f = waiting.length(line[:i+1]) / size if size else i / (len(line)-1)
        result.append((x + a[0]*(1-f) + b[0]*f, y + a[1]*(1-f) + b[1]*f))
    return result


def separate(root, moves, nodes):
    lanes = {l.get("id"): l for l in root.iter("lane")}
    offsets = {}
    for edge in root.findall("edge"):
        name = edge.get("id")
        if name not in moves:
            continue
        metres, junction = moves[name]
        arriving = edge.get("to") in nodes
        require(arriving != (edge.get("from") in nodes), "ambiguous shift")
        for lane in edge.findall("lane"):
            line = shape(lane)
            shifted = repair.shifted(line, metres, junction)
            # Short split road. Fade to zero before the next junction.
            if waiting.length(line) < repair.FULL + repair.TAPER:
                old = repair.densify(line)
                length = waiting.length(old)
                for i, (x, y) in enumerate(old):
                    s = waiting.length(old[:i+1])
                    fraction = min(1, (s if arriving else length-s) / min(length, repair.TAPER))
                    dx, dy = shifted[i][0]-x, shifted[i][1]-y
                    shifted[i] = x + dx*fraction, y + dy*fraction
            draw(lane, shifted)
            end = -1 if arriving else 0
            require(shape(lane)[-1-end] == line[-1-end], "shift reached next junction")
            offsets[lane.get("id")] = tuple(x-y for x, y in zip(shape(lane)[end], line[end]))

    nxt = {(c.get("from"), c.get("fromLane")): c.get("via") for c in root.findall("connection")}
    for c in root.findall("connection"):
        if c.get("from").startswith(":") or c.get("via", "")[1:].rsplit("_", 2)[0] not in nodes:
            continue
        a = offsets.get(c.get("from")+"_"+c.get("fromLane"), (0, 0))
        b = offsets.get(c.get("to")+"_"+c.get("toLane"), (0, 0))
        if a == b == (0, 0):
            continue
        parts = [lanes[l] for l in waiting.chain(c.get("via"), nxt)]
        path = blend([p for part in parts for p in shape(part)], a, b)
        for part in parts:
            n = len(shape(part))
            draw(part, path[:n])
            path = path[n:]


def move_wait(first, second, s):
    """Redistribute distance between two parts of one path. Keep total simulated length."""
    line = shape(first)
    point = waiting.point_at(line, s)
    i = next(i for i in range(1, len(line)) if waiting.length(line[:i+1]) >= s)
    total = sum(float(l.get("length")) for l in (first, second))
    at = round(s * float(first.get("length")) / waiting.length(line), 2)
    require(0 < at < total, "bad wait position")
    draw(first, line[:i] + [point])
    draw(second, [point] + line[i:] + shape(second)[1:])
    first.set("length", f"{at:.2f}")
    second.set("length", f"{total-at:.2f}")


def align(root):
    lanes = {l.get("id"): l for l in root.iter("lane")}
    for j in root.findall("junction"):
        if j.get("type") == "internal":
            x, y = shape(lanes[j.get("id")])[0]
            if math.dist((float(j.get("x")), float(j.get("y"))), (x, y)) > .02:
                j.set("x", f"{x:.2f}")
                j.set("y", f"{y:.2f}")


def fix(source, out, spec):
    nodes = spec["nodes"]
    root = read(source)
    moves = {}
    if spec["separate"]:
        moves = repair.separations(sumolib.net.readNet(str(source)), nodes)
        separate(root, moves, nodes)
    patch, skipped = [], []
    if spec["wait"]:
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp) / "stage.xml"
            write(root, stage)
            patch, skipped = repair.spot_patch(stage, nodes, spec["wait"])
            net = waiting.read(stage)
        lanes = {l.get("id"): l for l in root.iter("lane")}
        for entry in patch:
            if entry["contPos"] is None:
                continue
            c = next(c for c in net[1] if all(c.get(k) == v for k, v in entry.items() if k != "contPos"))
            first, second = waiting.chain(c.get("via"), net[2])
            move_wait(lanes[first], lanes[second], float(entry["contPos"]))
    align(root)
    write(root, out)
    print(spec["name"], moves, [e for e in patch if e["contPos"]], skipped)


def prepare(work):
    for spec in json.loads((HERE / "accepted.json").read_text()):
        p = spec["name"].split()[-1]
        d = work / p / "trial"
        d.mkdir()
        base = d.parent / "base"
        fix(base / "net.xml", d / "net.xml", spec)
        (d / "cars.xml").hardlink_to(base / "cars.xml")


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
