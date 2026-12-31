"""Local copies, fixed frozen passages and one street cut undone at a time."""
from copy import deepcopy
from itertools import pairwise
from xml.etree import ElementTree as ET

from compare import NORTH, EAST, SOUTH, inside, parent
from routes import OLD, WORK, elements, pieces, sample

CASES = {
    "north": ({NORTH}, "-1528252074#0", "1730663205"),
    "east": ({EAST, "2086224554", "2677043322", "3617523594"}, "386644347#2", "10206859667"),
    "south": ({SOUTH}, "-1528252077#2", "1730662489"),
}


def edges(net):
    return {e.get("id"): e for e in net.findall("edge") if e.get("to")}


def boundary(net, nodes):
    """Follow variants/examples.py. Replace only the outer ends with dead ends."""
    roads = {k: e for k, e in edges(net).items() if {e.get("from"), e.get("to")} & nodes}
    incoming = {k for k, e in roads.items() if e.get("to") in nodes}
    ends = {e.get(key) for e in roads.values() for key in ("from", "to")} - nodes
    out = ET.Element("net", net.attrib)
    for el in net:
        name = el.get("id", "")
        if el.tag == "edge" and name not in roads and inside(name) not in nodes:
            continue
        if el.tag == "junction":
            if name in ends:
                lanes = [l.get("id") for e in roads.values() if e.get("to") == name for l in e.findall("lane")]
                el = ET.Element("junction", id=name, type="dead_end", x=el.get("x"), y=el.get("y"),
                                incLanes=" ".join(lanes), intLanes="")
            elif name not in nodes and inside(name.rsplit("_", 1)[0]) not in nodes:
                continue
        if el.tag == "connection":
            if el.get("from") not in incoming and inside(el.get("from")) not in nodes:
                continue
            assert not el.get("tl"), "extend the cut to include the whole signal"
        if el.tag != "tlLogic":
            out.append(deepcopy(el))
    assert nodes <= {j.get("id") for j in out.findall("junction")}
    return out


def join(net, a, b, source):
    """Replace a, through path, b by one edge. Leave neighbouring junctions alone."""
    assert a.get("to") == b.get("from")
    start, end = a.get("id"), b.get("id")
    assert parent(start) == parent(end) == source.get("id")
    links = [c for c in net.findall("connection") if c.get("from") == start and c.get("to") == end]
    lanes = [e.findall("lane") for e in (a, b, source)]
    assert len(links) == len(lanes[0]) == len(lanes[1]) == len(lanes[2])
    for x, y, old in zip(*lanes):
        i = x.get("index")
        link, = [c for c in links if c.get("fromLane") == c.get("toLane") == i]
        via = net.find(f".//lane[@id='{link.get('via')}']")
        assert via is not None and x.get("speed") == y.get("speed") == old.get("speed") == via.get("speed")
        assert all(x.get(k) == y.get(k) for k in ("allow", "disallow", "width"))
        path = x, via, y
        x.set("length", f"{sum(float(l.get('length')) for l in path):.2f}")
        x.set("shape", " ".join(l.get("shape") for l in path))
    a.set("to", b.get("to"))
    a.attrib.pop("shape", None)
    for c in net.findall("connection"):
        if c.get("from") == end:
            c.set("from", start)
    for j in net.findall("junction"):
        incoming = j.get("incLanes", "").split()
        if any(l.rsplit("_", 1)[0] == end for l in incoming):
            j.set("incLanes", " ".join(start + "_" + l.rsplit("_", 1)[1] if l.rsplit("_", 1)[0] == end
                                       else l for l in incoming))


def restore(base, node, old, target):
    net = deepcopy(base)
    roads = edges(net)
    touched = {k for k, e in roads.items() if node in (e.get("from"), e.get("to"))}
    keep, drop = set(), set()
    for a in sorted(touched):
        if roads[a].get("to") != node or parent(a).lstrip("-") != target.lstrip("-"):
            continue
        b, = [b for b in touched if parent(a) == parent(b) and roads[b].get("from") == node]
        join(net, roads[a], roads[b], old[parent(a)])
        keep.add(a)
        drop.add(b)
    assert target in {parent(e) for e in keep}
    stubs = touched - keep - drop
    assert not {parent(e) for e in stubs} & old.keys()
    for el in list(net):
        name = el.get("id", "")
        if el.tag == "edge" and (name in drop | stubs or inside(name) == node):
            net.remove(el)
        if el.tag == "connection":
            a = el.get("from")
            if a in keep | stubs or inside(a) == node:
                # Outgoing connections of b have already been renamed.
                if inside(el.get("via", "").rsplit("_", 1)[0]) == node or inside(a) == node:
                    net.remove(el)
    live = {e.get(k) for e in edges(net).values() for k in ("from", "to")}
    for j in net.findall("junction"):
        if j.get("type") == "internal":
            if inside(j.get("id").rsplit("_", 1)[0]) == node:
                net.remove(j)
        elif j.get("id") not in live:
            net.remove(j)
    assert node not in live
    return net, drop


def visits(cars, roads, seconds, nodes):
    trips = []
    for car, (t, path) in cars.items():
        time = float(t)
        parts = []
        for i, edge in enumerate(path):
            if edge in roads:
                if not parts:
                    enter = round(time, 3)
                parts.append(edge)
                if roads[edge].get("to") not in nodes or i + 1 == len(path):
                    trips.append((enter, f"{car}_{i}", parts))
                    parts = []
            else:
                assert not parts
            time += seconds[edge]
    return sorted(trips)


def save(out, case, net, trips, expansion, drop):
    links = {(c.get("from"), c.get("to")) for c in net.findall("connection")}
    roads = edges(net)
    routes = ET.Element("routes")
    for t, car, path in trips:
        parts = [p for e in path for p in expansion.get(e, [e]) if p not in drop]
        assert parts and all(p in roads for p in parts)
        assert all(pair in links for pair in pairwise(parts)), (car, parts)
        v = ET.SubElement(routes, "vehicle", id=car, depart=str(t))
        ET.SubElement(v, "route", edges=" ".join(parts))
    assert trips and trips[-1][0] < 5399
    ET.ElementTree(net).write(out / f"{case}.net.xml")
    ET.ElementTree(routes).write(out / f"{case}.rou.xml")


def prepare():
    old, new = [ET.parse(WORK / f"{n}.xml").getroot() for n in ("old", "new")]
    seconds = {e.get("id"): float(e[0].get("length")) / float(e[0].get("speed"))
               for e in elements(OLD) if e.tag == "edge" and e.get("to")}
    cars = sample("control", 42)
    names = pieces()
    for label, (nodes, target, cut) in CASES.items():
        out = WORK / label
        out.mkdir(exist_ok=True)
        frozen = boundary(old, nodes)
        roads = edges(frozen)
        trips = visits(cars, roads, seconds, nodes)
        junctions = set(nodes)
        if EAST in nodes:
            junctions.remove(EAST)
            junctions.add("386644347#8-AddedOffRampNode")
        fresh = edges(new)
        for e in roads:
            junctions.update(fresh[p].get("to") for p in names.get(e, [])[:-1])
        base = boundary(new, junctions)
        restored, drop = restore(base, cut, roads, target)
        save(out, "frozen", frozen, trips, {}, set())
        save(out, "new", base, trips, names, set())
        save(out, "restored", restored, trips, names, drop)
        print(label, len(trips), "visits", len({v.split("_")[0] for _, v, _ in trips}), "cars",
              "joined", sorted(drop))


if __name__ == "__main__":
    prepare()
