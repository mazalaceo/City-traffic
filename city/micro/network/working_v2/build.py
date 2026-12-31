"""Build the working map, version 2: the frozen main roads + the main roads our download missed + local streets.

One command does everything.  The benchmark map and the download are only READ.

    python3 build.py --roads roads.json --relations relations.json --bench net.xml.gz \\
        --trips trips_100.rou.xml --overture FOLDER --buildings buildings.parquet --places places.json --out DIR

Steps: 1 streets, 2 SUMO map (same converter settings as the benchmark) plus the traffic lights that the
evidence confirms (--evidence FOLDER), 3 no other new light, 4 traffic-light priorities checked and
repaired, 5 old road names restored and lights audited, 6 trips, 7 routes
(with detour loops taken out), 8 quality gates.

A junction repair can be slotted in after step 2: run it on DIR/raw.net.xml.gz with DIR/working.osm.xml,
then run this command again with --start-from repaired.net.xml.gz (steps 3 is skipped, 4-8 are redone).
Everything a person might doubt is listed in DIR/changes.csv.  Lanes and speeds not on the map are ASSUMED.
"""
import argparse
import collections
import csv
import gzip
import itertools
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

import numpy as np

from common import ALREADY, CITY, KX, KY, SUMO_HOME, OurMainRoads, is_missing, main_segments, read_json
import lights
import cleanup
import gates
import local_streets
import loops
import merge
import signals
import speeds
import stable_ids
import sumolib
from street_rules import blocks_cars, why_not_for_cars

# Where a missing main road has no tag on the map.  All ASSUMED, chosen low so capacity is not invented.
MAIN_LANES = {"motorway": 2}             # lanes per direction; every other class 1
MAIN_SPEED = {"motorway": 80, "trunk": 60, "primary": 60, "secondary": 60, "tertiary": 50}
JOIN_WITHIN = 25.0       # metres along a main road: street ends closer than this are ONE junction (ASSUMED)
CORNER = 1.5             # corner radius where a small street meets a main road, metres (ASSUMED)
SHORTCUTS_LISTED = 20    # side ways put on the question list, the busiest first
SLIDE_POINTS = 30_000_000_000        # numbers for points made when a street end is moved (above the others)


# ---- 1. streets ---------------------------------------------------------------------
def main_tags(tags):
    """Tags of a missing main road: keep what the map says, fill the rest with stated defaults."""
    t = dict(tags)
    kind = t["highway"].split("_link")[0]
    notes = []
    if "oneway" not in t and kind == "motorway":
        t["oneway"] = "yes"
    notes.append("one-way " + t["oneway"] if "oneway" in t else "two-way (no one-way tag)")
    per_direction = MAIN_LANES.get(kind, 1)
    t["lanes"] = str(per_direction if t.get("oneway") else 2 * per_direction)
    notes.append(f"lanes ASSUMED {per_direction} per direction")
    if "maxspeed" in t:
        notes.append(f"speed mapped {t['maxspeed']}")
    else:
        t["maxspeed"] = str(MAIN_SPEED[kind])
        notes.append(f"speed ASSUMED {t['maxspeed']}")
    return t, "; ".join(notes)


def speed_rule(ways, pos, changes, report):
    """Frozen main roads with no speed limit on the map get the ASSUMED 60 (see speeds.py)."""
    changed = speeds.add_assumed(ways)
    for w in changed:
        lon, lat = pos[w["nodes"][0]]
        changes.append({"what": "speed limit written on a frozen main road", "way": w["id"],
                        "name": w["tags"].get("name", ""), "km": "", "lat": round(lat, 5), "lon": round(lon, 5),
                        "source": "rule of the city model (build_inputs.py)",
                        "reason": f"no limit on the map: {speeds.ASSUMED_KMH} km/h ASSUMED"})
    report["speed limits"] = {"frozen ways given the ASSUMED 60": len(changed)}


def reported_lanes(path, ways, pos, changes, report):
    """Lane counts from reports, listed in a file (none without --reported-lanes).  A row with no lane
    count is only a note.  With `up_to_node`, the count holds from the start of the way to that point; the
    rest of the way keeps its tag and becomes a way of its own (our number: 2000000000000 + the old one)."""
    if not path:
        return ways
    with open(path, encoding="utf-8") as f:
        rows = {int(r["way"]): r for r in csv.DictReader(f) if r["lanes"]}
    out, done = [], set()
    for w in ways:
        row = rows.get(w["id"])
        if not row:
            out.append(w)
            continue
        first, rest = w, None
        if row["up_to_node"]:
            cut = w["nodes"].index(int(row["up_to_node"]))
            first, rest = dict(w, nodes=w["nodes"][:cut + 1]), dict(w, id=2000000000000 + w["id"],
                                                                   nodes=w["nodes"][cut:])
        lon, lat = pos[w["nodes"][0]]
        changes.append({"what": "lanes set from a report", "way": w["id"], "name": w["tags"].get("name", ""),
                        "km": "", "lat": round(lat, 5), "lon": round(lon, 5), "source": row["source"],
                        "reason": f"{row['label']}: {w['tags'].get('lanes', 'no tag')} -> {row['lanes']} lanes"})
        first["tags"] = dict(w["tags"], lanes=row["lanes"])
        out += [first, rest] if rest else [first]
        done.add(w["id"])
    if set(rows) - done:
        raise SystemExit(f"reported lanes: ways not in the map: {sorted(set(rows) - done)}")
    report["lanes from reports"] = {"ways changed": len(done), "file": os.path.basename(path)}
    return out


def fix_relations(relations, frozen_ids, extra, pos_nodes):
    """Turn restrictions that name a road we added: point them at the added piece that touches the junction."""
    pieces = collections.defaultdict(list)
    for w in extra:
        if "osm_way" in w:
            pieces[w["osm_way"]].append(w)
    out, applied, lost = [], 0, []
    for r in relations:
        if r.get("tags", {}).get("type") != "restriction":
            out.append(r)
            continue
        via = [m["ref"] for m in r["members"] if m["type"] == "node" and m["role"] == "via"]
        members, changed, ok = [], False, True
        for m in r["members"]:
            if m["type"] == "way" and m["ref"] not in frozen_ids:
                touching = [w for w in pieces.get(m["ref"], []) if via and via[0] in w["nodes"]]
                if touching:
                    m = dict(m, ref=touching[0]["id"])
                    changed = True
                else:
                    ok = False
            members.append(m)
        if ok and changed:
            applied += 1
        if not ok:
            lost.append(r["id"])
        out.append(dict(r, members=members))
    return out, applied, lost


def number(way_id):
    """Pieces of a street cut at a gate are called '123_0'; the converter needs a plain number."""
    return way_id if isinstance(way_id, int) else int(way_id.replace("_", "0"))


def street_step(args, junctions, signalled, changes, report):
    """Write DIR/working.osm.xml: the map the converter reads.  signalled = junction points with a light.
    Returns (the map file, the points where small streets meet main roads)."""
    frozen = read_json(args.roads)
    ours = OurMainRoads(frozen)
    segs = main_segments(args.overture, ours)
    missing = {s["segment"]: s for s in segs if is_missing(s, ours)}
    main_pos = {e["id"]: (e["lon"], e["lat"]) for e in frozen if e["type"] == "node"}
    frozen_ways = [{"id": e["id"], "nodes": e["nodes"], "tags": e.get("tags", {})} for e in frozen if e["type"] == "way"]
    original = {w["id"]: list(w["nodes"]) for w in frozen_ways}
    ids = local_streets.Ids()
    pos, read, barriers, on_main = local_streets.from_overture(args.overture, main_pos, ids, set(missing))
    extra_main = [w for w in read if w["segment"] in missing]
    local = [w for w in read if w["segment"] not in missing]
    for w in extra_main:
        w["tags"], note = main_tags(w["tags"])
        s = missing[w["segment"]]
        changes.append({"what": "main road added", "way": w["id"], "name": s["name"], "km": round(s["km"], 3),
                        "lat": round(float(s["middle"][1]), 5), "lon": round(float(s["middle"][0]), 5),
                        "source": f"Overture map, from OpenStreetMap {s['record']}",
                        "reason": "not in the frozen download; " + note})
    placed, _, aliases = local_streets.insert_into_main(frozen_ways, main_pos, on_main)
    local_streets.use_aliases(local + extra_main, aliases)
    extra_main, doubled = merge.without_doubles(extra_main, frozen_ways, {**pos, **main_pos, **on_main})
    report["added main road that only repeated a road already there, cut out, km"] = round(doubled / 1000, 2)
    pos = {**pos, **main_pos, **on_main}
    main_out, use, streets_report, questions = local_streets.prepare(frozen_ways + extra_main, pos, local, barriers, ids)
    frozen_out, extra_out = main_out[:len(frozen_ways)], main_out[len(frozen_ways):]

    attach = merge_ends(args, main_out + use, pos, barriers, junctions, signalled, changes, report)

    for w in frozen_out:
        added = [n for n in w["nodes"] if n not in set(original[w["id"]])]
        if added:
            lon, lat = pos[added[0]]
            changes.append({"what": "junction point added to a frozen main road", "way": w["id"],
                            "name": w["tags"].get("name", ""), "km": "", "lat": round(lat, 5), "lon": round(lon, 5),
                            "source": "a street in the Overture map joins here", "reason": f"{len(added)} points"})
    closed = {n for n, tags in barriers.items() if blocks_cars(tags)}
    for w in local:
        if why_not_for_cars(w["tags"]):
            continue
        for n in closed.intersection(w["nodes"]):
            lon, lat = pos[n]
            changes.append({"what": "street cut at a gate or bollard", "way": w["id"], "name": w["tags"].get("name", ""),
                            "km": "", "lat": round(lat, 5), "lon": round(lon, 5),
                            "source": "barrier=" + barriers[n].get("barrier", "?"),
                            "reason": "closed to passing cars (ASSUMED)"})
    for w in use:
        lon, lat = pos[w["nodes"][0]]
        changes.append({"what": "local street added", "way": w["id"], "name": w["tags"].get("name", ""), "km": "",
                        "lat": round(lat, 5), "lon": round(lon, 5), "source": f"Overture map, way w{w.get('osm_way', '?')}",
                        "reason": "lanes and speed ASSUMED unless tagged"})

    relations = read_json(args.relations)
    relations, applied, lost = fix_relations(relations, set(original), extra_out + use, main_pos)
    report["streets"] = dict(streets_report, **{"missing main road pieces added": len(extra_main),
                             "missing main road km": round(sum(s["km"] for s in missing.values()), 1),
                             "junction points placed on frozen main roads": f"{placed} of {len(on_main)}",
                             "turn restrictions moved onto added roads": applied,
                             "turn restrictions that still cannot be applied": len(lost)})

    speed_rule(frozen_out, pos, changes, report)
    frozen_out = reported_lanes(args.reported_lanes, frozen_out, pos, changes, report)
    frozen_nodes = {e["id"]: e for e in frozen if e["type"] == "node"}
    ways = frozen_out + [dict(w, id=number(w["id"])) for w in extra_out]
    ways += [dict(w, id=number(w["id"])) for w in map(local_streets.for_netconvert, use)]
    used = dict.fromkeys(n for w in ways for n in w["nodes"])            # in order, no repeats
    nodes = [frozen_nodes.get(n) or {"type": "node", "id": n, "lon": pos[n][0], "lat": pos[n][1]} for n in used]
    with open(os.path.join(args.out, "working.json"), "w", encoding="utf-8") as f:
        json.dump({"elements": nodes + [{"type": "way", "id": w["id"], "nodes": w["nodes"], "tags": w["tags"]}
                                        for w in ways]}, f)
    with open(os.path.join(args.out, "working_relations.json"), "w", encoding="utf-8") as f:
        json.dump({"elements": relations}, f)
    with open(os.path.join(args.out, "street_questions.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["kind", "way", "other_way", "gap_m", "lon", "lat"])
        w.writeheader()
        w.writerows(questions)
    osm = os.path.join(args.out, "working.osm.xml")
    convert(os.path.join(args.out, "working.json"), os.path.join(args.out, "working_relations.json"), osm)
    return osm, [n for n in attach if n in used]


def merge_ends(args, ways, pos, barriers, junctions, signalled, changes, report):
    """Make one junction where streets meet a main road a few metres apart (see merge.py).  Changes the
    streets' point lists in place; returns the points where small streets still meet a main road."""
    merged, alone = junctions
    fixed = {int(n) for group in merged.values() for n in group} | {int(n) for n in alone}
    lit = set(signalled)
    for e in read_json(args.roads):
        tags = e.get("tags", {})
        if e["type"] == "node" and "traffic_signals" in (tags.get("highway"), tags.get("crossing")):
            lit.add(e["id"])
    fixed |= lit | set(barriers)
    fixed |= {m["ref"] for r in read_json(args.relations) for m in r.get("members", []) if m["type"] == "node"}
    moves, attach = merge.merge(ways, pos, fixed, lit, JOIN_WITHIN, itertools.count(SLIDE_POINTS))
    for old, new, far, how in moves:
        lon, lat = pos[new]
        changes.append({"what": "street end moved: " + how, "way": "", "name": "", "km": "", "lat": round(lat, 5),
                        "lon": round(lon, 5), "source": f"rule: within {JOIN_WITHIN:g} m is one junction (ASSUMED)",
                        "reason": f"moved {far:.0f} m"})
    report["street ends moved to make one junction"] = dict(
        collections.Counter(how for *_, how in moves),
        **{"largest move m": round(max((m[2] for m in moves), default=0), 1),
           "median move m": round(float(np.median([m[2] for m in moves])) if moves else 0, 1)})
    return attach


# ---- 2. the SUMO map, with the benchmark's own converter settings ---------------------
def bench_options(bench):
    with gzip.open(bench, "rt", encoding="utf-8") as f:
        head = f.read(20000)
    return ET.fromstring(re.search(r"<netconvertConfiguration.*?</netconvertConfiguration>", head, re.S).group(0))


def convert(roads_json, relations_json, osm):
    subprocess.run([sys.executable, "-B", os.path.join(CITY, "scripts", "osm_json_to_xml.py"), roads_json,
                    relations_json, osm], check=True, stdout=subprocess.DEVNULL)


def run_converter(cfg, out_dir, name):
    path = os.path.join(out_dir, name + ".netccfg")
    ET.ElementTree(cfg).write(path)
    with open(os.path.join(out_dir, name + ".log"), "w", encoding="utf-8") as log:
        subprocess.run([SUMO_HOME + "/bin/netconvert", "-c", path], check=True, stdout=log, stderr=log,
                       env=dict(os.environ, SUMO_HOME=SUMO_HOME))


def bench_junctions(args, bench, report):
    """Which map points did the benchmark merge into one junction?  Ask the converter: build the frozen
    download again the same way and let it write down its merges.  (Junction names are not enough:
    long ones are cut short, '..._#2more'.)
    Returns ({junction or 'join N': map points}, points of the other junctions)."""
    osm = os.path.join(args.out, "frozen.osm.xml")
    convert(args.roads, args.relations, osm)
    cfg = bench_options(args.bench)
    groups = {g.tag: g for g in cfg}
    again = os.path.join(args.out, "frozen.net.xml.gz")
    joined = os.path.join(args.out, "frozen_joins.nod.xml")
    groups["input"].find("osm-files").set("value", os.path.abspath(osm))
    groups["output"].find("output-file").set("value", os.path.abspath(again))
    ET.SubElement(groups["junctions"], "junctions.join-output", value=os.path.abspath(joined))
    run_converter(cfg, args.out, "frozen")
    names = {n.getID() for n in bench.getNodes()}
    report["frozen map rebuilt the same way has the benchmark's junctions"] = \
        names == {n.getID() for n in sumolib.net.readNet(again).getNodes()}
    clusters = {name: set(re.findall(r"(?<![#\d])\d{2,}", name)) for name in names if name.startswith("cluster")}
    merged = {}
    for k, join in enumerate(ET.parse(joined).getroot().iter("join")):
        members = join.get("nodes").split()
        name = next((n for n, some in clusters.items() if some <= set(members)), f"join {k}")
        merged[name] = members
    inside = {m for members in merged.values() for m in members}
    alone = [m for n in names if not n.startswith(("cluster", ":")) and "Added" not in n
             for m in re.findall(r"(?<![#\d])\d{2,}", n)[:1] if m not in inside]
    return merged, sorted(alone)


def joins_file(path, merged, add_lights, attach=(), shapes=None, lit=None):
    """The converter's instruction file: junctions to merge, lights to add, junction shapes to keep.
    add_lights = {junction id: controller name or None}; attach = points given a small corner radius;
    shapes = {junction id: outline}; lit = {junction id: its light in the benchmark}."""
    def light(junction):
        if junction not in add_lights:
            return ""
        name = add_lights[junction]
        return ' type="traffic_light"' + (f' tl="{name}"' if name else "")
    extra = collections.defaultdict(str)
    for n in attach:
        if str(n) not in add_lights:
            extra[str(n)] += f' radius="{CORNER}"'
    for j, outline in (shapes or {}).items():
        extra[j] += f' shape="{outline}"'
    lines = [f'<join nodes="{" ".join(members)}"{light(j)}/>' for j, members in merged.items()]
    lines += [f'<node id="{j}"{light(j)}/>' for j in add_lights if j not in merged and j not in extra]
    for j, more in extra.items():                  # a junction listed again must be told it has a light
        kind = "" if j in merged else light(j)
        if not kind and j in (shapes or {}) and j in (lit or {}):
            kind = f' type="traffic_light" tl="{lit[j]}"'
        lines.append(f'<node id="{j}"{kind}{more}/>')
    with open(path, "w", encoding="utf-8") as f:
        f.write("<nodes>\n" + "\n".join(lines) + "\n</nodes>\n")


def netconvert(args, osm, out, junctions, add_lights, unset=(), attach=(), shapes=None, paths=None, lit=None):
    cfg = bench_options(args.bench)
    groups = {g.tag: g for g in cfg}
    groups["input"].find("osm-files").set("value", os.path.abspath(osm))
    groups["output"].find("output-file").set("value", os.path.abspath(out))
    # keep the benchmark's junctions as they were: same points merged, and no main-road point newly merged
    # (without this, the added streets make the converter pull some old junctions apart)
    merged, alone = junctions
    joins = os.path.join(args.out, "bench_joins.nod.xml")
    joins_file(joins, merged, add_lights, attach, shapes, lit)
    ET.SubElement(groups["input"], "node-files", value=joins)
    if paths:
        lanes = os.path.join(args.out, "lane_paths.con.xml")
        cleanup.write_connections(lanes, paths)
        ET.SubElement(groups["input"], "connection-files", value=lanes)
    ET.SubElement(groups["junctions"], "junctions.join-exclude", value=",".join(alone))
    ET.SubElement(groups["junctions"], "junctions.join-output", value=os.path.join(os.path.abspath(args.out),
                                                                                  "auto_joins.nod.xml"))
    if unset:
        ET.SubElement(groups["tls_building"], "tls.unset", value=",".join(sorted(unset)))
    run_converter(cfg, args.out, "netconvert")


def clean_up(args, bench, osm, raw, junctions, planned, unset, attach, report):
    """The fixes of cleanup.py, converting again after each round.  `raw` is the converted map."""
    before = cleanup.Before(bench, args.bench)
    lit_before = {j: light for j, (_, _, light) in lights.lit_junctions(bench).items()}
    with open(os.path.join(args.out, "working.json"), encoding="utf-8") as f:
        elements = json.load(f)["elements"]
    pos = {str(e["id"]): (e["lon"], e["lat"]) for e in elements if e["type"] == "node"}
    off_ground = {str(e["id"]) for e in elements if e["type"] == "way" and merge.off_ground(e["tags"])}
    merged, alone = dict(junctions[0]), set(junctions[1])
    planned, attach, shapes = dict(planned), list(attach), cleanup.shapes(bench)
    how = {"benchmark junctions that keep their benchmark shape": len(shapes), "junction joins": []}

    def convert_again(paths=None):
        netconvert(args, osm, raw, (merged, sorted(alone)), planned, unset, attach, shapes, paths, lit_before)

    convert_again()
    keep_out = set(unset) | set(planned)                      # lights we are adding or removing: leave alone
    for _ in range(3):                                        # join the ends of new scraps
        net = sumolib.net.readNet(raw)
        groups = list(merged.values()) + [j.get("nodes").split() for j in ET.parse(
            os.path.join(args.out, "auto_joins.nod.xml")).getroot().iter("join")]
        protected = set().union(*[cleanup.members(j, groups) for j in keep_out]) if keep_out else set()
        joins, why_not = cleanup.scrap_joins(net, before, groups, pos, off_ground, protected)
        how["new scraps left as they are, at the last round"] = why_not
        if not joins:
            break
        how["junction joins"].append(len(joins))
        for k, (points, lit) in enumerate(joins):
            name = f"scrap join {len(how['junction joins'])}.{k}"
            for j in [j for j, m in merged.items() if set(m) & points]:   # grows an older join
                points = points | set(merged.pop(j))
                shapes.pop(j, None)
                lit = lit or j in planned
                planned.pop(j, None)
            merged[name] = sorted(points)
            if lit:
                planned[name] = None                          # keep it a junction with a light
            alone -= points
            for p in points:
                shapes.pop(p, None)
            attach = [n for n in attach if str(n) not in points]
        convert_again()
    how["small-street junction joins"] = []
    # off unless asked (--small-joins): fewer small scraps, but no fewer teleports and more missing turns
    for _ in range(3 if args.small_joins else 0):             # the same rule for small-street scraps
        net = sumolib.net.readNet(raw)
        groups = list(merged.values()) + [j.get("nodes").split() for j in ET.parse(
            os.path.join(args.out, "auto_joins.nod.xml")).getroot().iter("join")]
        # also leave alone every junction on a main road: joining there made new scraps on the main road
        kept = list(keep_out) + list(shapes) + sorted({n.getID() for e in gates.car_edges(net) if gates.is_main(e)
                                                       for n in (e.getFromNode(), e.getToNode())})
        protected = set().union(*[cleanup.members(j, groups) for j in kept]) if kept else set()
        joins, why_not = cleanup.scrap_joins(net, before, groups, pos, off_ground, protected,
                                             cleanup.small_scraps(net))
        how["small-street scraps left, at the last round"] = why_not
        if not joins:
            break
        how["small-street junction joins"].append(len(joins))
        for k, (points, lit) in enumerate(joins):
            name = f"small join {len(how['small-street junction joins'])}.{k}"
            for j in [j for j, m in merged.items() if set(m) & points]:   # grows an older join
                points = points | set(merged.pop(j))
                lit = lit or j in planned
                planned.pop(j, None)
            merged[name] = sorted(points)
            if lit:
                planned[name] = None
            alone -= points
            attach = [n for n in attach if str(n) not in points]
        convert_again()
    paths = {}
    # off unless asked (--lane-paths): the added paths gave more teleports on both 30 % test draws
    for k in range(4 if args.lane_paths else 0):              # lane paths for new forced lane changes
        net = sumolib.net.readNet(raw)
        more, found, left = cleanup.lane_paths(raw, net, before)
        how.setdefault("new forced lane changes, each round", []).append(found)
        how["of which on ramp pieces, left as they are"] = left
        if not more:
            break
        for road, turns in more.items():
            paths[road] = paths.get(road, set()) | turns
        convert_again(paths)
    how["roads given an extra lane path"] = len(paths)
    report["short road clean-up"] = how


# ---- 5 to 7 -----------------------------------------------------------------------------
def names_step(args, fixed, out_net, changes, report):
    old = sumolib.net.readNet(args.bench)
    new = sumolib.net.readNet(fixed)
    found = stable_ids.pieces(old, new)
    names = stable_ids.new_names(found, [e.getID() for e in new.getEdges()])
    stable_ids.rename(fixed, out_net, names)
    net = sumolib.net.readNet(out_net)
    rows = stable_ids.change_rows(old, net, found)
    with open(os.path.join(args.out, "old_road_changes.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["old_road", "change", "old_length_m", "new_length_m", "new_pieces"])
        w.writeheader()
        w.writerows(rows)
    with open(os.path.join(args.out, "old_to_new.json"), "w", encoding="utf-8") as f:
        json.dump(found, f)
    total = len(stable_ids.car_edges(old))
    report["old road names"] = dict(collections.Counter(r["change"].split(" pieces")[0].rstrip("0123456789 ")
                                                        for r in rows), **{"old roads": total,
                                    "unchanged": total - len(rows)})
    return net, found


def old_routes(args, net, found, report):
    """Can each frozen route still be followed on the new map through the pieces of the same old roads?"""
    ok = bad = 0
    memo = {}
    with open(args.trips, encoding="utf-8") as f:
        for line in f:
            m = re.search(r'<route edges="([^"]+)"', line)
            if m:
                if stable_ids.translate(net, m.group(1).split(), found, memo=memo):
                    ok += 1
                else:
                    bad += 1
    report["frozen routes that can be followed on the new map"] = {"yes": ok, "no": bad}


def light_audit(args, net, bench, planned, findings, changes, report):
    """Write DIR/light_audit.csv and put the same rows on the change list."""
    nodes = [e for e in read_json(args.roads) if e["type"] == "node"]
    signals_at, crossings_at = ([(e["lat"], e["lon"]) for e in nodes if e.get("tags", {}).get(key) == "traffic_signals"]
                                for key in ("highway", "crossing"))
    rows = lights.audit(net, bench, args.evidence, signals_at, crossings_at, findings, planned)
    with open(os.path.join(args.out, "light_audit.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["group", "lat", "lon", "junction", "light", "place", "source", "plan",
                                          "light check"])
        w.writeheader()
        w.writerows(rows)
    report["light audit"] = dict(collections.Counter(r["group"] for r in rows))
    if any(r["group"].startswith("confirmed,") for r in rows):
        report["light audit"].setdefault("confirmed, missing, could not be added", 0)
    for r in rows:
        changes.append({"what": "light audit: " + r["group"], "way": "", "name": r["place"], "km": "",
                        "lat": r["lat"], "lon": r["lon"], "source": r["source"] or "no document",
                        "reason": r["plan"]})


def save_changes(args, changes):
    """DIR/changes.csv.  With --start-from the earlier rows are kept and the light rows replaced."""
    path = os.path.join(args.out, "changes.csv")
    if args.start_from and os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            changes = [r for r in csv.DictReader(f) if not r["what"].startswith("light audit")] + changes
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["what", "way", "name", "km", "lat", "lon", "source", "reason"])
        w.writeheader()
        w.writerows(changes)


def route_all(args, net_path, trips, report):
    """Give every trip its quickest empty-road route: proves every trip can be driven."""
    log = os.path.join(args.out, "duarouter.log")
    out = os.path.join(args.out, "routes.rou.xml")
    with open(log, "w", encoding="utf-8") as f:
        subprocess.run([SUMO_HOME + "/bin/duarouter", "-n", net_path, "--route-files", trips, "-o", out,
                        "--alternatives-output", os.devnull, "--ignore-errors", "--no-step-log",
                        "--routing-algorithm", "CH", "--seed", "42"], check=True, stdout=f, stderr=f,
                       env=dict(os.environ, SUMO_HOME=SUMO_HOME))
    # take out "leave and come back" detours: same start, same end, same number of trips (see loops.py)
    road_net = loops.RoadNet(net_path)
    changed, detours, shortcuts = loops.clean_file(road_net, out, out)
    with open(os.path.join(args.out, "shortcuts.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)                              # side ways that really are quicker: a question list
        w.writerow(["routes", "lat", "lon", "street"])
        w.writerows([p["count"], round(p["lat"], 5), round(p["lon"], 5), p["street"]]
                    for p in loops.by_place(road_net, shortcuts)[:SHORTCUTS_LISTED])
    report["loops in the routes"] = {"routes cleaned": changed, "detours taken out": sum(detours.values()),
                                     "shortcuts left (quicker even on an empty road)": sum(shortcuts.values())}
    with open(out, encoding="utf-8") as f:
        done = sum(line.count("<vehicle ") for line in f)
    with open(trips, encoding="utf-8") as f:
        wanted = sum(line.count("<trip ") for line in f)
    report["routing"] = {"trips": wanted, "routed": done, "no route": wanted - done}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    for name in ("--roads", "--relations", "--bench", "--trips", "--overture", "--buildings", "--places", "--out"):
        ap.add_argument(name, required=True)
    ap.add_argument("--evidence", help="folder with signals37_v2.csv (traffic-light evidence)")
    ap.add_argument("--start-from", help="a repaired copy of raw.net.xml.gz: skip steps 1-3")
    ap.add_argument("--lane-paths", action="store_true", help="add lane paths against forced lane changes (see README)")
    ap.add_argument("--reported-lanes", help="a file of lane counts from reports (reported_lanes.csv)")
    ap.add_argument("--small-joins", action="store_true", help="also join small-street scraps (see README)")
    args = ap.parse_args(argv)
    os.makedirs(args.out, exist_ok=True)
    if os.path.realpath(args.out) == os.path.realpath(os.path.dirname(os.path.abspath(args.bench))):
        raise SystemExit("--out must not be the benchmark's folder")
    changes, report = [], {}
    raw = os.path.join(args.out, "raw.net.xml.gz")
    bench = sumolib.net.readNet(args.bench)
    planned = lights.plan(bench, args.evidence)

    if args.start_from:
        raw = args.start_from
        # the light check still runs on the repaired net, so that its quality gate means something
        left, gone = lights.compare_lights(bench, sumolib.net.readNet(raw), planned)
        report["lights"] = {"still new": len(left), "benchmark lights lost": len(gone)}
    else:
        print("1 streets", flush=True)
        junctions = bench_junctions(args, bench, report)
        lit_now = set(planned) | set(lights.lit_junctions(bench))
        signalled = {int(n) for j, g in junctions[0].items() if j in lit_now for n in g} | \
            {int(j) for j in lit_now if j.isdigit()}
        osm, attach = street_step(args, junctions, signalled, changes, report)
        print("2 converter", flush=True)
        netconvert(args, osm, raw, junctions, planned, attach=attach)
        print("3 lights", flush=True)
        added, gone = lights.compare_lights(bench, sumolib.net.readNet(raw), planned)
        unset = {j for v in added.values() for j, _, _ in v}
        clean_up(args, bench, osm, raw, junctions, planned, unset, attach, report)
        for places in added.values():
            changes.append({"what": "guessed light removed", "way": "", "name": "", "km": "",
                            "lat": round(places[0][2], 5), "lon": round(places[0][1], 5),
                            "source": "converter guess", "reason": "no benchmark light or map evidence here"})
        left, gone = lights.compare_lights(bench, sumolib.net.readNet(raw), planned)
        report["lights"] = {"in the benchmark": len(lights.light_places(bench)), "guessed lights removed": len(added),
                            "still new": len(left), "benchmark lights lost": len(gone),
                            "junctions given a confirmed light": len(planned)}

    print("4 light priorities", flush=True)
    fixed = os.path.join(args.out, "fixed.net.xml.gz")
    result = signals.fix_network(raw, fixed)
    simple = lights.base_plan(fixed)
    report["lights with our own simple plan (stages)"] = simple
    if simple:                                          # the simple plan needs the same priority repair
        again = os.path.join(args.out, "fixed2.net.xml.gz")
        second = signals.fix_network(fixed, again)
        os.replace(again, fixed)
        result = {"changes": result["changes"] + second["changes"],
                  "refused": dict(result["refused"], **second["refused"])}
    errors = [f for f in signals.find_conflicts(fixed) if f["severity"] == "error"]
    report["light check"] = {"priority letters changed (G to g)": len(result["changes"]),
                             "lights the repair refused": result["refused"],
                             "errors left": [signals.describe(f) for f in errors]}

    print("5 old road names", flush=True)
    working = os.path.join(args.out, "working.net.xml.gz")
    net, found = names_step(args, fixed, working, changes, report)
    old_routes(args, net, found, report)
    light_audit(args, net, bench, planned, signals.find_conflicts(fixed), changes, report)
    save_changes(args, changes)

    print("6 trips", flush=True)
    subprocess.run([sys.executable, "-B", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "streets",
                    "trip_ends.py"), "--net", working, "--bench-net", args.bench, "--trips", args.trips,
                    "--buildings", args.buildings, "--places", args.places, "--out", args.out], check=True,
                   stdout=subprocess.DEVNULL)
    with open(os.path.join(args.out, "trip_ends.json"), encoding="utf-8") as f:
        report["trip ends"] = json.load(f)

    print("7 routes", flush=True)
    route_all(args, working, os.path.join(args.out, "trips.xml"), report)

    with open(os.path.join(args.out, "report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=1, ensure_ascii=False)
    print("8 quality gates", flush=True)
    return gates.main(["--net", working, "--bench", args.bench, "--report", os.path.join(args.out, "report.json"),
                       "--osm", args.roads, args.relations, "--out", args.out])


if __name__ == "__main__":
    sys.exit(main())
