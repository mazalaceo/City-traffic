"""Write the map facts of the place to evidence/map.md. Reads the map and OSM only."""
import gzip
import json
import math
import xml.etree.ElementTree as ET

from common import DATA, HERE, LIGHT, NET, OTHER_NODES, PLACE

OSM_WAYS = ("1527901566", "1537180318", "1537180295", "111314589", "1326469952", "430348648",
            "111527413", "108195270", "1057499911", "1537180312")
OSM_NODES = ("1270396026", "2513512815", "1241686844", "1245746484", "8420678184")


def load():
    net = ET.parse(gzip.open(NET)).getroot()
    return ({e.get("id"): e for e in net.findall("edge")}, {j.get("id"): j for j in net.findall("junction")},
            net.findall("connection"), {t.get("id"): t for t in net.findall("tlLogic")})


def green_phases(states, link):
    return [i for i, s in enumerate(states) if s[link] in "Gg"]


def main():
    edges, junctions, connections, lights = load()
    states = [p.get("state") for p in lights[LIGHT].findall("phase")]
    out = ["# Map facts of the fourth place", "", "SOFTWARE TEST. Lanes are numbered from the right (lane 0).",
           "Lane numbers, turns, lengths and the light come from our generated SUMO map (tool output,",
           "our choice). OpenStreetMap tags are quoted at the bottom.", "", "## Roads", "",
           "| Road | From -> to | Lanes | Length, m | Name |", "|---|---|---:|---:|---|"]
    short = lambda n: n.replace("cluster_1270396026_2513512815", "BIG").replace("1241686844", "SMALL")
    for eid, e in edges.items():
        if not eid.startswith(":") and (e.get("from") in PLACE or e.get("to") in PLACE):
            lanes = e.findall("lane")
            out.append(f"| {eid} | {short(e.get('from'))} -> {short(e.get('to'))} | {len(lanes)} | "
                       f"{lanes[0].get('length')} | {e.get('name', '')} |")
    out += ["", "BIG = cluster_1270396026_2513512815, SMALL = 1241686844.", "", "## Turns", "",
            "`control`: light link number and the phases that give it green, or the priority rule", "",
            "| Junction | From lane | To lane | Turn | Control |", "|---|---|---|---|---|"]
    for c in connections:
        source = c.get("from")
        if source.startswith(":") or edges[source].get("to") not in PLACE + OTHER_NODES:
            continue
        if c.get("tl"):
            control = f"light {c.get('linkIndex')}, green in phase {green_phases(states, int(c.get('linkIndex')))}"
        else:
            control = {"M": "no light, has priority", "m": "no light, must give way"}[c.get("state")]
        out.append(f"| {short(edges[source].get('to'))} | {source}_{c.get('fromLane')} | {c.get('to')}_{c.get('toLane')} "
                   f"| {c.get('dir')} | {control} |")
    out += ["", "## Light programme (actuated: it can stretch each green between min and max)", "",
            "| Phase | Nominal s | Min s | Max s | State (one letter per link) |", "|---:|---:|---:|---:|---|"]
    for i, p in enumerate(lights[LIGHT].findall("phase")):
        out.append(f"| {i} | {p.get('duration')} | {p.get('minDur', p.get('duration'))} | "
                   f"{p.get('maxDur', p.get('duration'))} | {p.get('state')} |")
    has_g = any("g" in s for s in states)
    out += ["", f"Any small 'g' (green while giving way) in the programme: {'yes' if has_g else 'no'}.", "",
            "## Two-step paths over a road under 12 m", "",
            "Can a car that got green at the first junction also go on at the second?", "",
            "| Middle road | Length, m | First turn from | Then to | First green phases | Second green phases |",
            "|---|---:|---|---|---|---|"]
    for eid, e in edges.items():
        if eid.startswith(":") or float(e.find("lane").get("length")) >= 12:
            continue
        if e.get("from") not in PLACE + OTHER_NODES or e.get("to") not in PLACE + OTHER_NODES:
            continue
        seen = set()
        for a in connections:
            if a.get("to") != eid or a.get("from").startswith(":"):
                continue
            for b in connections:
                if b.get("from") == eid and b.get("fromLane") == a.get("toLane"):
                    first = green_phases(states, int(a.get("linkIndex"))) if a.get("tl") else "no light"
                    second = green_phases(states, int(b.get("linkIndex"))) if b.get("tl") else "no light"
                    key = (a.get("from"), b.get("to"))
                    if key not in seen:
                        seen.add(key)
                        out.append(f"| {eid} | {e.find('lane').get('length')} | {key[0]} | {key[1]} | {first} | {second} |")
    out += ["", "## Priority at the junction without a light (SMALL)", ""]
    small = [c for c in connections if not c.get("from").startswith(":") and edges[c.get("from")].get("to") == PLACE[1]]
    by_index = {int(c.get("via").rsplit("_", 2)[1]) + int(c.get("via").rsplit("_", 1)[1]): c for c in small}
    requests = junctions[PLACE[1]].findall("request")
    for r in requests:
        i = int(r.get("index"))
        waits_for = [j for j, bit in enumerate(r.get("response")[::-1]) if bit == "1"]
        if waits_for:
            name = lambda c: f"{c.get('from')}_{c.get('fromLane')} -> {c.get('to')}_{c.get('toLane')}"
            out.append(f"- {name(by_index[i])} gives way to: " + "; ".join(name(by_index[j]) for j in waits_for))
    osm = json.loads((DATA / "osm/roads.json").read_text())
    items = {(e["type"], str(e["id"])): e for e in osm["elements"]}
    out += ["", "## OpenStreetMap (MAPPED, not checked on the street)", ""]
    for n in OSM_NODES:
        out.append(f"- node {n}: {json.dumps(items['node', n].get('tags', {}), ensure_ascii=False)}")
    for w in OSM_WAYS:
        tags = items["way", w]["tags"]
        keep = {k: v for k, v in tags.items() if k in ("highway", "lanes", "lanes:forward", "lanes:backward", "oneway")
                or k.startswith("turn:")}
        out.append(f"- way {w}: {json.dumps(keep, ensure_ascii=False)}")
    a, b = items["node", "1270396026"], items["node", "1241686844"]
    metres = math.hypot((a["lat"] - b["lat"]) * 111200, (a["lon"] - b["lon"]) * 111200 * math.cos(math.radians(a["lat"])))
    big, small_j = junctions[PLACE[0]], junctions[PLACE[1]]
    centre = math.dist((float(big.get("x")), float(big.get("y"))), (float(small_j.get("x")), float(small_j.get("y"))))
    out += ["", f"OSM node 1270396026 to node 1241686844: {metres:.1f} m. Map junction centres: {centre:.1f} m. "
            "Road left between the two junctions in our map: 1.30 m."]
    (HERE / "evidence/map.md").write_text("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()
