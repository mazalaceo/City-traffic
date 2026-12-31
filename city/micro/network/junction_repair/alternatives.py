"""Prepare small diagnostic cases. No hypothetical rule goes into the accepted list."""
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from cuts import PLACES, HERE, read, require, write
from shared import checks
import drawing
import plans
import journeys


def safe(net):
    result = checks.check_signals(checks.Net(net))
    require(result["status"] == "PASS" and not any(
        f["severity"] == "warning" and f["kind"] in {
            "both-priority", "not-checked", "wrong-priority", "no-yellow", "state-length"}
        for f in result["data"]["found"]), result["lines"])


def trial(root, name, case):
    base = root / "base"
    folder = root / name
    folder.mkdir()
    node = PLACES[int(root.name)][0]
    source = base / "net.xml"
    dest = folder / "net.xml"
    if case["kind"] == "timing":
        # v25p has a single program for three nodes. Edit the whole program.
        copy = read(source)
        signal = copy.find("tlLogic[@id='joint_120myangat']")
        old = ET.tostring(signal)
        plans.timing(signal, case)
        write(copy, dest)
        copy[list(copy).index(signal)] = ET.fromstring(old)
        original = read(source)
        require(ET.canonicalize(ET.tostring(copy), strip_text=True) ==
                ET.canonicalize(ET.tostring(original), strip_text=True), "non-timing edit")
    else:
        plans.make(source, node, case, folder)
    safe(dest)
    assign(base / "cars.xml", folder, case)


def assign(schedule, folder, case):
    cars = journeys.prepare(schedule, folder / "net.xml", 3600)
    journeys.assign(cars, folder, case, None)
    journeys.verify(schedule, folder, case)
    require(not len(read(folder / "no-route.xml")), "no local detour")
    after = read(folder / "cars.xml")
    print(folder, len(cars), "rerouted", sum(journeys.path(a) != journeys.path(b)
                                            for a, b in zip(cars, after, strict=True)))


def remove_turn(source, dest, node, turn):
    """Apply the variants prohibition to one node of a shared light."""
    root = read(source)
    links = [k for k in checks.Net(source).links if [k["frm"], k["to"]] == turn]
    require(links and all(k["junction"] == node for k in links), "turn not found")
    light = links[0]["tl"]
    indices = {k["li"] for k in links}
    other = [c for c in root.findall("connection") if c.get("tl") == light
             and c not in plans.connections(root, node)]
    # Temporarily set aside links at other nodes. Their colours must stay identical.
    for c in other:
        i = int(c.get("linkIndex"))
        require(i not in indices, "shared lamp")
        c.set("linkIndex", str(i - sum(j < i for j in indices)))
        del c.attrib["tl"]
    plans.prohibit(root, node, links)
    for c in other:
        c.set("tl", light)
    write(root, dest)
    safe(dest)
    old, new = checks.Net(source), checks.Net(dest)
    def colours(net):
        def key(k):
            return k["from_lane"], k["to_lane"]
        return {key(k): [p["state"][k["li"]] for program in net.programs if program["tl"] == k["tl"]
                         for p in program["phases"]] for k in net.links
                if [k["frm"], k["to"]] != turn}
    require(colours(old) == colours(new), "changed another turn")
    require(not any([k["frm"], k["to"]] == turn for k in new.links), "ban failed")


def open_cases(work):
    for p in [3, 4, 12]:
        root = work / str(p)
        nodes = set(PLACES[p])
        if p == 4:
            nodes.update(["8995093054", "14002450296"])
        net = read(root / "base/net.xml")
        lost = {e.get("id") for e in net.findall("edge") if e.get("from") in nodes and e.get("to") in nodes}
        paths = [journeys.path(v) for v in read(root / "base/cars.xml")]
        print("join", p, "lost ends", sum(path[0] in lost or path[-1] in lost for path in paths))
        if p == 12:
            # The 2022 program has no phase for either return movement.
            returns = {("1537180317", "1326469951"), ("1537180319", "1537180312")}
            shortened = [[e for e in path if e not in lost] for path in paths]
            print("12 no documented green", sum(bool(returns.intersection(zip(r, r[1:]))) for r in shortened))
    d = work / "3/wall"
    d.mkdir()
    drawing.fix(work / "3/base/net.xml", d / "net.xml",
                dict(name="3 Wall", nodes=PLACES[3], separate=False, wait="all"))
    (d / "cars.xml").hardlink_to(work / "3/base/cars.xml")
    safe(d / "net.xml")
    trial(work / "5", "reverse", {"kind": "merge", "yield": "150152947"})
    trial(work / "5", "zipper", {"kind": "merge", "zipper": True})
    for name, greens in [("early", [40, 40, 20, 20]), ("late", [20, 20, 40, 40])]:
        trial(work / "7", name, dict(kind="timing", greens=greens, cycle=132, all_red=0))
    d = work / "12/mapped"
    d.mkdir()
    turn = ["1527901566", "-111314589#1"]
    remove_turn(work / "12/base/net.xml", d / "net.xml", PLACES[12][0], turn)
    assign(work / "12/base/cars.xml", d, dict(kind="prohibited", turn=turn))


if __name__ == "__main__":
    open_cases(Path(sys.argv[1]))
