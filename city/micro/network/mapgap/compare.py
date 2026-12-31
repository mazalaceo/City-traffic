"""Read only the neighbourhoods needed for the junction comparisons and local runs."""
import csv
import gzip
import json
from collections import defaultdict
from xml.etree import ElementTree as ET

from routes import OLD, NEW, DATA, WORK, elements, pieces, write

# Whole frozen approaches for the three local experiments.
NORTH = "947444062"
EAST = "386644347#2-AddedOffRampNode"
SOUTH = "1707027285"
CENTRES = {NORTH, EAST, SOUTH, "386644347#2-AddedOnRampNode", "2086224554", "2677043322", "3617523594"}


def parent(edge):
    return edge.split("~")[0]


def inside(name):
    return name[1:].rsplit("_", 1)[0] if name.startswith(":") else None


def extract(path, nodes, out):
    """Keep all arms and the original right of way, including internal links."""
    with gzip.open(path) as f:
        root = ET.Element("net", next(ET.iterparse(f, events=["start"]))[1].attrib)
    ends, incoming = set(), set()
    for el in elements(path):
        name = el.get("id", "")
        if el.tag == "edge":
            a, b = el.get("from"), el.get("to")
            if b in nodes:
                incoming.add(name)
            if a in nodes or b in nodes:
                ends.update((a, b))
            elif inside(name) not in nodes:
                continue
        elif el.tag == "junction":
            if name not in nodes | ends and inside(name.rsplit("_", 1)[0]) not in nodes:
                continue
        elif el.tag == "connection":
            if el.get("from") not in incoming and inside(el.get("from")) not in nodes:
                continue
        elif el.tag not in ("location", "type", "tlLogic"):
            continue
        root.append(el)
    ET.ElementTree(root).write(out)


def lane_node(lane, dest):
    edge = lane.rsplit("_", 1)[0]
    return inside(edge) or dest[edge]


def index(net):
    return {e.get("id"): e.get("to") for e in net.findall("edge") if e.get("to")}


def prepare():
    old = ET.parse(gzip.open(OLD)).getroot()
    old_dest = index(old)
    new_dest = {e.get("id"): e.get("to") for e in elements(NEW) if e.tag == "edge" and e.get("to")}
    names = pieces()
    local = {e.get("id") for e in old.findall("edge")
             if e.get("from") in CENTRES or e.get("to") in CENTRES}
    nodes = set(CENTRES)
    for e in local:
        nodes.update(new_dest[p] for p in names.get(e, [])[:-1])
    with open("lifts.csv") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        dest = new_dest if r["episode"].startswith("map") else old_dest
        r["junction"] = lane_node(r["lane"], dest)
        nodes.update([r["junction"], r["place"]])
    # A renamed ramp end may now be a street junction.
    for edge, node in old_dest.items():
        if node in nodes and edge in names:
            nodes.add(new_dest[names[edge][-1]])
    extract(NEW, nodes, WORK / "new.xml")
    extract(OLD, nodes, WORK / "old.xml")


def tags():
    roads = json.loads((DATA / "osm/roads.json").read_text())
    fields = ("highway", "lanes", "turn:lanes", "maxspeed", "oneway")
    return {str(r["id"]): " ".join(f"{k}={v}" for k, v in r.get("tags", {}).items()
                                   if k.split(":")[0] in fields or k.startswith("turn:lanes"))
            for r in roads["elements"] if r["type"] == "way"}


def reference(name, raw, osm):
    if name not in raw:
        return ""
    way = raw[name].lstrip("-").split("#")[0].split("-")[0]
    return "MAPPED " + way + " " + osm[way] if way in osm else "UNKNOWN"


def describe(net, node, raw, osm):
    """One value per comparable item. Keep SUMO's own numbering for conflicts."""
    j = net.find(f"junction[@id='{node}']")
    if j is None:
        return {}
    result = {("control", "type"): (j.get("type"), "")}
    for e in net.findall("edge"):
        eid = e.get("id")
        for side in ("to", "from"):
            if e.get(side) == node:
                kind = "in" if side == "to" else "out"
                lanes = e.findall("lane")
                lengths = " ".join(l.get("length") for l in lanes)
                speeds = " ".join(l.get("speed") for l in lanes)
                text = f"{eid} priority={e.get('priority')} lanes={len(lanes)} m={lengths} m/s={speeds}"
                result[kind, parent(eid)] = text, reference(eid, raw, osm)
    requests = {int(q.get("index")): q for q in j.findall("request")}
    table = j.get("intLanes").split()
    signals = set()
    lanes = {l.get("id"): l for l in net.iter("lane")}
    parts = {c.get("from") + "_" + c.get("fromLane"): c.get("via")
             for c in net.findall("connection") if c.get("from").startswith(":")}
    for c in net.findall("connection"):
        a, b, via = c.get("from"), c.get("to"), c.get("via")
        if a.startswith(":") or via not in lanes or inside(via.rsplit("_", 1)[0]) != node:
            continue
        key = f"{parent(a)}_{c.get('fromLane')} > {parent(b)}_{c.get('toLane')}"
        chain = []
        while via:
            chain.append(via)
            via = parts.get(via)
        i = next((table.index(p) for p in chain if p in table), None)
        rule = requests.get(i)
        yields = "UNKNOWN"
        if rule is not None:
            yields = " ".join(str(k) for k, bit in enumerate(rule.get("response")[::-1]) if bit == "1") or "-"
        text = f"{c.get('dir')} {c.get('state')} request={i} yields={yields}"
        if c.get("tl"):
            signals.add(c.get("tl"))
            text += f" signal={c.get('tl')} lamp={c.get('linkIndex')}"
        text += " path(m@m/s)=" + " ".join(lanes[p].get("length")+"@"+lanes[p].get("speed") for p in chain)
        assert ("turn", key) not in result
        result["turn", key] = text, ""
    for tl in net.findall("tlLogic"):
        if tl.get("id") in signals:
            result["signal", tl.get("id")] = " ".join(ET.tostring(tl, encoding="unicode").split()), ""
    return result


def cause(kind, before, after, match):
    if before == after:
        return "same"
    if match == "interior":
        return "street cut (ASSUMED)"
    if match == "unknown":
        return "UNKNOWN"
    if kind == "signal":
        return "added light (ASSUMED)" if not before else "light plan (ASSUMED)"
    if kind in ("in", "out"):
        if "~" in after:
            return "street cut (ASSUMED), other changes UNKNOWN"
        if not before:
            return "added arm (ASSUMED)"
    return "UNKNOWN"


def compare():
    old, new = [ET.parse(WORK / f"{n}.xml").getroot() for n in ("old", "new")]
    ends = index(old)
    new_dest = index(new)
    osm, names = tags(), pieces()
    raw = json.loads((DATA / "v25p/old_to_new.json").read_text())
    before_ids = {p: source for e in names for p, source in zip(names[e], raw[e])}
    old_nodes = {j.get("id") for j in old.findall("junction")}
    new_nodes = {j.get("id") for j in new.findall("junction")}
    interior = {new_dest[p]: e for e in names for p in names[e][:-1] if p in new_dest}
    with open("lifts.csv") as f:
        rows = list(csv.DictReader(f))
    control = defaultdict(set)
    sites = set()
    for r in rows:
        is_new = r["episode"].startswith("map")
        r["junction"] = lane_node(r["lane"], new_dest if is_new else ends)
        if is_new:
            sites.update((r["junction"], r["place"]))
        else:
            seed = r["episode"].split("-")[1]
            control[seed, r["junction"]].add(r["car"])
    differences = []
    for site in sorted(sites):
        a = b = site
        match = "same ID"
        if site not in old_nodes:
            match = "interior" if site in interior else "unknown"
            a = ""
        if site not in new_nodes:
            targets = {new_dest[names[e][-1]] for e, n in ends.items()
                       if n == site and e in names and names[e][-1] in new_dest}
            b = targets.pop() if len(targets) == 1 else ""
            match = "approach end (ASSUMED)" if b else "unknown"
        left = describe(old, a, {e: e for e in ends}, osm)
        right = describe(new, b, before_ids, osm)
        for kind, key in sorted(set(left) | set(right)):
            x, src = left.get((kind, key), ("", ""))
            y, tag = right.get((kind, key), ("", ""))
            differences.append(dict(site=site, frozen=a or interior.get(site, "UNKNOWN"),
                                    new=b or "UNKNOWN", match=match,
                                    control42=len(control["42", a]) if a else "NA",
                                    control7=len(control["7", a]) if a else "NA",
                                    kind=kind, item=key, bench60=x, v25p=y,
                                    step=cause(kind, x, y, match), osm_old=src, osm_new=tag))
    write("differences.csv", differences)
    write("locations.csv", [dict(episode=r["episode"], car=r["car"], second=r["second"],
                                 junction=r["junction"]) for r in rows])
    print(len(sites), "sites", len(differences), "comparisons")


if __name__ == "__main__":
    prepare()
    compare()
