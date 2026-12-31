"""Diagnostic join, with the existing signal sequence, never installed on the city."""
import sys
from pathlib import Path
import xml.etree.ElementTree as ET

from cuts import PLACES, read, write, require
from alternatives import remove_turn, assign
import journeys
import plans

CENTRE = "joined"
NODES = set(PLACES[4]) | {"8995093054", "14002450296"}
EAST = "1528135709"
UTURN = [EAST, "1057498219#2"]
LEFT = [EAST, "-1057540305#0~1"]


def join(source):
    patch = ET.Element("nodes")
    ET.SubElement(patch, "join", id=CENTRE, nodes=" ".join(sorted(NODES)), type="traffic_light")
    # Keep turnarounds in the join until the permission cases diverge.
    import subprocess
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        nodes, out = Path(tmp) / "nodes.xml", Path(tmp) / "joined.xml"
        write(patch, nodes)
        subprocess.run([plans.runfiles.sumo_binary("netconvert"), "-s", source, "-n", nodes,
                        "--offset.disable-normalization", "-o", out], check=True, capture_output=True, timeout=1200)
        return read(out)


def splice(source, temp):
    root, new = read(source), join(source)
    inside = {e.get("id") for e in root.findall("edge") if e.get("to") in NODES and e.get("from") in NODES}
    incoming = {e.get("id") for e in root.findall("edge") if e.get("to") in NODES}
    light = next(l for l in root.findall("tlLogic") if l.get("id").startswith("joinedS_14002450296_"))
    # Map joined turns to the stop line on the original two-stage route.
    colors = {}
    for c in root.findall("connection"):
        if c.get("tl") == light.get("id"):
            a, b = c.get("from"), c.get("to")
            a = {"1537180297": "1057540305#0", "1537180296#0": "1057540305#0"}.get(a, a)
            b = {"-1057540305#0": LEFT[1], "1057498219#0": UTURN[1]}.get(b, b)
            colors[a, b] = [p.get("state")[int(c.get("linkIndex"))] for p in light]
    colors[tuple(UTURN)] = colors[tuple(LEFT)]
    moves = sorted(plans.connections(new, CENTRE), key=lambda c: int(c.get("linkIndex")))
    for i, phase in enumerate(light):
        phase.set("state", "".join(colors[c.get("from"), c.get("to")][i] for c in moves))
    light.set("id", CENTRE)
    # Replace only the centre and the touching sections of its arms.
    edges = {e.get("id"): e for e in new.findall("edge")}
    for e in root.findall("edge"):
        if e.get("id") in inside:
            root.remove(e)
        elif e.get("from") in NODES or e.get("to") in NODES:
            other = edges[e.get("id")]
            for key in ["from", "to", "shape"]:
                if key in other.attrib:
                    e.set(key, other.get(key))
            for old, lane in zip(e.findall("lane"), other.findall("lane"), strict=True):
                require(old.get("id") == lane.get("id"), "lane mismatch")
                far = 0 if e.get("to") == CENTRE else -1
                line = lane.get("shape").split()
                line[far] = old.get("shape").split()[far]
                old.set("shape", " ".join(line))
                old.set("length", lane.get("length"))

    def local(el, nodes, arms):
        key = el.get("from") if el.tag == "connection" else el.get("id")
        if key.startswith(":"):
            parts = 2 if el.tag == "junction" else 1
            return key[1:].rsplit("_", parts)[0] in nodes
        return (el.tag == "connection" and key in arms) or (el.tag == "junction" and key in nodes)

    for tag in ["edge", "junction", "connection"]:
        old = [e for e in root.findall(tag) if local(e, NODES, incoming)]
        at = list(root).index(old[0])
        for e in old:
            root.remove(e)
        root[at:at] = [e for e in new.findall(tag) if local(e, {CENTRE}, incoming - inside)]
    write(root, temp)
    return inside


def prepare(d):
    source = d / "base"
    allowed, banned = d / "allow", d / "ban"
    allowed.mkdir(exist_ok=True)
    banned.mkdir(exist_ok=True)
    temp = d / "stage.xml"
    inside = splice(source / "net.xml", temp)
    before = read(source / "cars.xml")
    manifest = journeys.manifest(before)
    for v in before:
        v[0].set("edges", " ".join(e for e in journeys.path(v) if e not in inside))
    require(journeys.manifest(before) == manifest, "lost endpoint")
    shortened = d / "short.xml"
    write(before, shortened)
    remove_turn(temp, allowed / "net.xml", CENTRE, LEFT)
    assign(shortened, allowed, dict(kind="prohibited", turn=LEFT))
    remove_turn(allowed / "net.xml", banned / "net.xml", CENTRE, UTURN)
    assign(allowed / "cars.xml", banned, dict(kind="prohibited", turn=UTURN))


if __name__ == "__main__":
    prepare(Path(sys.argv[1]) / "4")
