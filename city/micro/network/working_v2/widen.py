"""Give listed ways more lanes on a finished map, and change nothing else (v25b).

    python3 widen.py --net IN.net.xml.gz --lanes reported_lanes.csv --old-to-new old_to_new.json \
        --osm working.osm.xml --out OUT.net.xml.gz

netconvert first writes the map out as plain files, then builds it twice from them: as it is, and with the
new lane counts.  Only what DIFFERS between the two builds is copied into the original: the widened roads and
the junctions they touch.  A new lane needs links to the next road: the roads at those junctions keep the
same turns, and netconvert shares out the lanes again.  OUT.net.xml.gz.json lists every change.
"""
import argparse
import csv
import gzip
import json
import math
import os
import subprocess
import xml.etree.ElementTree as ET

from common import SUMO_HOME  # noqa: F401  (puts the SUMO tools on the path)
from speed_patch import blocks, converter, junction_of, read
import speeds
import sumolib


def reported(path):
    """{way: (lanes, node where it stops or None)} for the rows that give a number."""
    with open(path, encoding="utf-8") as f:
        return {r["way"]: (int(r["lanes"]), r["up_to_node"] or None) for r in csv.DictReader(f) if r["lanes"]}


def way_lines(osm, wanted):
    """{way: [(node id, x, y)]} in degrees, for the wanted ways."""
    nodes, out = {}, {}
    for _, e in ET.iterparse(osm):
        if e.tag == "node":
            nodes[e.get("id")] = (float(e.get("lon")), float(e.get("lat")))
            e.clear()
        elif e.tag == "way":
            if e.get("id") in wanted:
                out[e.get("id")] = [(n.get("ref"), *nodes[n.get("ref")]) for n in e.findall("nd")]
            e.clear()
    return out


def distance_along(point, line):
    """How far along a line the place nearest to a point is (both in map metres)."""
    best, done = (1e18, 0.0), 0.0
    for a, b in zip(line, line[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy)
        t = max(0.0, min(1.0, ((point[0] - a[0]) * dx + (point[1] - a[1]) * dy) / length ** 2)) if length else 0.0
        off = math.hypot(point[0] - a[0] - t * dx, point[1] - a[1] - t * dy)
        best = min(best, (off, done + t * length))
        done += length
    return best[1]


def pieces_to_widen(net, table, found, lines):
    """{road of the map: (lanes now, lanes wanted)} and the listed ways with no road here."""
    out, seen = {}, set()
    for e in net.getEdges():
        way = speeds.way_of(found.get(e.getID(), e.getID()))
        if e.getFunction() or way not in table or not e.allows("passenger"):
            continue
        seen.add(way)
        lanes, stop = table[way]
        if stop:                                                   # only the pieces before the stop point
            line = [net.convertLonLat2XY(x, y) for _, x, y in lines[way]]
            at = [n for n, _, _ in lines[way]].index(stop)
            shape = e.getShape()
            middle = sumolib.geomhelper.positionAtShapeOffset(shape, sumolib.geomhelper.polyLength(shape) / 2)
            if distance_along(middle[:2], line) > distance_along(line[at], line):
                continue
        if e.getLaneNumber() < lanes:
            out[e.getID()] = (e.getLaneNumber(), lanes)
    return out, sorted(set(table) - seen)


def plain(e):
    return e.tag, tuple(sorted(e.attrib.items())), tuple(plain(c) for c in e)


def rebuild(plain, edges, links, out):
    """netconvert: a map from the plain files."""
    kinds = plain + ".typ.xml"           # written only if the map defines its road types
    kinds = ["-t", kinds] if os.path.exists(kinds) else ["--ignore-errors.edge-type"]
    with open(out + ".log", "w", encoding="utf-8") as log:
        subprocess.run([SUMO_HOME + "/bin/netconvert", "-n", plain + ".nod.xml", "-e", edges, "-x", links,
                        "-i", plain + ".tll.xml", "-o", out, *kinds], check=True, stdout=log, stderr=log, env=dict(os.environ, SUMO_HOME=SUMO_HOME))


def widen_plain(plain, pieces, work):
    """Write the changed plain files: more lanes, and road-to-road turns (no lane numbers) where they meet."""
    tree = ET.parse(plain + ".edg.xml")
    for e in tree.getroot().findall("edge"):
        if e.get("id") in pieces:
            now, wanted = pieces[e.get("id")]
            e.set("numLanes", str(wanted))
            own = e.findall("lane")                  # settings of single lanes: new ones copy the last
            if own:
                for k in range(now, wanted):
                    e.append(ET.Element("lane", dict(own[-1].attrib, index=str(k))))
    edges = os.path.join(work, "new.edg.xml")
    tree.write(edges, encoding="utf-8", xml_declaration=True)

    tree = ET.parse(plain + ".con.xml")
    root = tree.getroot()
    sources = set(pieces) | {c.get("from") for c in root.findall("connection") if c.get("to") in pieces}
    lit = {c.get("from") for c in ET.parse(plain + ".tll.xml").getroot().findall("connection")}
    if sources & lit:
        raise SystemExit(f"a traffic light stands where lanes are added, not handled: {sorted(sources & lit)[:8]}")
    pairs, dropped = [], set()
    for c in root.findall("connection"):
        if c.get("from") in sources and c.get("to"):
            dropped |= set(c.attrib) - {"from", "to", "fromLane", "toLane"}
            if (c.get("from"), c.get("to")) not in pairs:
                pairs.append((c.get("from"), c.get("to")))
            root.remove(c)
    for a, b in pairs:
        ET.SubElement(root, "connection", {"from": a, "to": b})
    links = os.path.join(work, "new.con.xml")
    tree.write(links, encoding="utf-8", xml_declaration=True)
    return edges, links, {"roads whose lane links were shared out again": len(sources),
                          "settings of single links that were dropped": sorted(dropped)}


def lanes_without_link(root, roads):
    """Lanes of these roads that lead nowhere although the road itself leads on."""
    used = {}
    for c in root.findall("connection"):
        used.setdefault(c.get("from"), set()).add(int(c.get("fromLane")))
    return [e.get("id") + f"_{k}" for e in root.findall("edge") if e.get("id") in roads
            for k in range(len(e.findall("lane"))) if used.get(e.get("id")) and k not in used[e.get("id")]]


def transplant(root, same, new):
    """Copy into `root` every road, junction inside and light plan that differs between `same` and `new`."""
    roads = lambda r: {e.get("id"): e for e in r.findall("edge") if not e.get("function")}
    plans = lambda r: {(t.get("id"), t.get("programID")): t for t in r.findall("tlLogic")}
    old_roads, old_plans = roads(same), plans(same)
    edges = {i for i, e in roads(new).items() if plain(e) != plain(old_roads[i])}
    b_same, b_new = blocks(same), blocks(new)
    junctions = {j for j in set(b_same) | set(b_new) if b_same.get(j) != b_new.get(j)}
    lights = {k for k, t in plans(new).items() if k not in old_plans or plain(t) != plain(old_plans[k])}
    original = blocks(root)
    by_hand = sorted(j for j in junctions if original.get(j) != b_same.get(j))
    fresh = {}                                                 # (sort, junction): elements of the new map
    for e in new:
        key = junction_of(e)
        if key and key[1] in junctions:
            fresh.setdefault(key, []).append(e)
    new_roads, new_plans = roads(new), plans(new)
    out, placed = [], set()
    for e in root:
        key = junction_of(e)
        if e.tag == "edge" and not e.get("function") and e.get("id") in edges:
            out.append(new_roads[e.get("id")])
        elif e.tag == "tlLogic" and (e.get("id"), e.get("programID")) in lights:
            out.append(new_plans[(e.get("id"), e.get("programID"))])
        elif key and key[1] in junctions:
            if key not in placed:                              # the new set goes where the old one began
                out += fresh.get(key, [])
                placed.add(key)
        else:
            out.append(e)
    for key, elements in fresh.items():                        # a sort the junction did not have before
        if key not in placed:
            last = max(i for i, e in enumerate(out) if (junction_of(e) or ("",))[0] == key[0])
            out[last + 1:last + 1] = elements
    root[:] = out
    return edges, junctions, sorted(lights), by_hand


def summary_of(root):
    """What is compared before and after."""
    roads = {e.get("id"): len(e.findall("lane")) for e in root.findall("edge") if not e.get("function")}
    links = {}
    for c in root.findall("connection"):
        if not c.get("from").startswith(":"):
            links.setdefault((c.get("from"), c.get("to")), set()).add((c.get("fromLane"), c.get("toLane")))
    plans = {t.get("id"): [(p.get("duration"), p.get("state")) for p in t.findall("phase")]
             for t in root.findall("tlLogic")}
    return roads, links, plans


def compare(before, after):
    (r0, c0, t0), (r1, c1, t1) = before, after
    text = lambda pairs: sorted(f"{a}>{b}" for a, b in pairs)
    return {"roads gone or new": len(set(r0) ^ set(r1)),
            "roads with another lane count": {i: f"{r0[i]} -> {r1[i]}" for i in sorted(r0) if r0[i] != r1.get(i)},
            "turns lost (road to road)": [f"{a} -> {b}" for a, b in sorted(set(c0) - set(c1))],
            "turns gained (road to road)": [f"{a} -> {b}" for a, b in sorted(set(c1) - set(c0))],
            "turns with other lanes": {f"{a} -> {b}": f"{text(c0[a, b])} -> {text(c1[a, b])}"
                                       for a, b in sorted(set(c0) & set(c1)) if c0[a, b] != c1[a, b]},
            "light plans changed": {i: {"before": [float(d) for d, _ in t0[i]], "after": [float(d) for d, _ in t1[i]],
                                        "links": f"{len(t0[i][0][1])} -> {len(t1[i][0][1])}"}
                                    for i in sorted(t0) if t0[i] != t1.get(i)}}


def widen(net_path, lanes_csv, found, osm, out):
    work = out + ".work"
    os.makedirs(work, exist_ok=True)
    table = reported(lanes_csv)
    pieces, missing = pieces_to_widen(sumolib.net.readNet(net_path), table, found,
                                      way_lines(osm, {w for w, (_, stop) in table.items() if stop}))
    plain = os.path.join(work, "plain")
    converter(net_path, os.path.join(work, "dump.net.xml.gz"), "--plain-output-prefix", plain)
    edges, links, how = widen_plain(plain, pieces, work)
    same, new = os.path.join(work, "same.net.xml.gz"), os.path.join(work, "new.net.xml.gz")
    rebuild(plain, plain + ".edg.xml", plain + ".con.xml", same)
    rebuild(plain, edges, links, new)
    header, root = read(net_path)
    before = summary_of(root)
    changed_edges, junctions, lights, by_hand = transplant(root, read(same)[1], read(new)[1])
    with gzip.open(out, "wt", encoding="utf-8") as f:
        f.write(header + ET.tostring(root, encoding="unicode") + "\n")
    return {"map": os.path.abspath(out), "from": os.path.abspath(net_path), **how,
            "lanes of the widened roads that lead nowhere": lanes_without_link(root, set(pieces)),
            "road pieces given more lanes": len(pieces), "listed ways with no road on this map": missing,
            "roads changed (lanes or lane ends)": len(changed_edges), "junctions changed": sorted(junctions),
            "of which rebuilding alone already draws differently (now as netconvert draws them)": by_hand,
            "light plans copied": [i for i, _ in lights], **compare(before, summary_of(root))}


def main(argv=None):
    ap = argparse.ArgumentParser()
    for name in ("--net", "--lanes", "--old-to-new", "--osm", "--out"):
        ap.add_argument(name, required=True)
    args = ap.parse_args(argv)
    with open(args.old_to_new, encoding="utf-8") as f:
        found = speeds.raw_names(json.load(f))       # {name on the map: converter's own name}
    report = widen(args.net, args.lanes, found, args.osm, args.out)
    with open(args.out + ".json", "w", encoding="utf-8") as f:
        json.dump(report, f, indent=1, ensure_ascii=False)
    print(json.dumps({k: (len(v) if isinstance(v, (list, dict)) else v) for k, v in report.items()}, indent=1))


if __name__ == "__main__":
    main()
