"""Add the local streets (residential, living, service ...) to the main roads and build a SUMO map.

Steps, each counted in DIR/report.json:
  1. read local streets and barriers (from the Overture map files, which are made from OpenStreetMap,
     or from an Overpass JSON file of OpenStreetMap itself);
  2. keep only streets a car may use (no private / closed streets, driveways or parking aisles);
  3. cut streets at closed gates, bollards and blocks;
  4. join cut-off pieces ONLY where the drawn streets really touch or cross at the same level;
     near misses and one-way traps are listed as questions in DIR/questions.csv;
  5. build the SUMO map with the same converter settings as the benchmark.

Usage:
  python3 local_streets.py --main roads.json relations.json --overture DIR_WITH_PARQUET --out DIR [--no-net]
  python3 local_streets.py --main roads.json relations.json --osm-local local_osm.json --out DIR
Speeds on local streets are ASSUMED.
"""
import argparse
import collections
import csv
import json
import os
import subprocess
import sys

import numpy as np
from scipy.spatial import cKDTree

from street_rules import (KX, KY, LOCAL, BLOCKING, Segments, blocks_cars, connectivity, join_touching, one_way,
                          point_to_segment, split_at_barriers, why_not_for_cars)

HERE = os.path.dirname(os.path.abspath(__file__))
SUMO_HOME = os.environ.get("SUMO_HOME", "/usr/local/lib/python3.13/site-packages/sumo")
BOX = (106.505, 47.789, 107.456, 48.057)          # the study area (longitude, latitude)
MAIN = ("trunk", "primary", "secondary", "tertiary")
# km/h on local streets: ASSUMED (lower if the map gives a lower sign; dirt at most 15)
SPEED = {"unclassified": 30, "residential": 20, "road": 20, "service": 15, "living_street": 10}
UNPAVED = ("unpaved", "dirt", "ground", "gravel", "earth", "sand", "compacted", "fine_gravel", "mud", "grass")


class Ids:
    """Makes new node numbers that cannot clash with OpenStreetMap's."""

    def __init__(self, start=10**13):
        self.next = start

    def __call__(self, *_):
        self.next += 1
        return self.next


# ---- reading ----------------------------------------------------------------------
def from_osm(path):
    """An Overpass JSON file: nodes and ways exactly as in OpenStreetMap."""
    with open(path, encoding="utf-8") as f:
        elements = json.load(f)["elements"]
    pos = {e["id"]: (e["lon"], e["lat"]) for e in elements if e["type"] == "node"}
    ways = [{"id": e["id"], "nodes": e["nodes"], "tags": e.get("tags", {})} for e in elements if e["type"] == "way"]
    barriers = {e["id"]: e["tags"] for e in elements if e["type"] == "node"
                and (e.get("tags", {}).get("barrier") or e.get("tags", {}).get("noexit") == "yes")}
    return pos, ways, barriers, {}


def overture_tags(r):
    """Turn one Overture road record into OpenStreetMap-style tags."""
    tags = {"highway": r["class"]}
    if r["subclass"] == "link":
        tags["highway"] += "_link"
    if r["subclass"] in ("driveway", "parking_aisle", "parking_access", "alley"):
        tags["service"] = r["subclass"]
    for a in r["access_restrictions"] or []:
        when = a.get("when") or {}
        mode = when.get("mode") or []
        if mode and not {"car", "motor_vehicle", "vehicle"} & set(mode):
            continue
        between = a.get("between")
        if between and between[1] - between[0] < 0.5:              # a rule for less than half the street
            continue
        if when.get("heading"):
            if a["access_type"] == "denied":
                tags["oneway"] = "yes" if when["heading"] == "backward" else "-1"
            continue
        if when.get("recognized"):
            if "as_private" in when["recognized"]:
                tags["access"] = "private"
            continue
        if when.get("using") or when.get("vehicle"):
            continue
        if a["access_type"] == "denied":
            tags["access"] = "no"
    if r["road_surface"]:
        tags["surface"] = r["road_surface"][0]["value"]
    for s in r["speed_limits"] or []:
        v = s.get("max_speed")
        if v and v.get("unit") == "km/h":
            tags["maxspeed"] = str(v["value"])
    flags = {x for f in (r["road_flags"] or []) for x in f["values"]}
    if "is_bridge" in flags:
        tags["bridge"] = "yes"
    if "is_tunnel" in flags:
        tags["tunnel"] = "yes"
    for rule in r["level_rules"] or []:
        if rule.get("value"):
            tags["layer"] = str(rule["value"])
    if r["names"] and r["names"].get("primary"):
        tags["name"] = r["names"]["primary"]
    return tags


def from_overture(folder, main_pos, ids, extra_segments=()):
    """Local streets and barrier points from Overture files.  Streets share a node only where Overture
    has a 'connector' (a real junction); a connector at an OpenStreetMap main-road node uses that node.
    extra_segments: row numbers of main-road segments to read as well (roads missing from our download).
    Every way remembers the OpenStreetMap way it came from ('osm_way')."""
    sys.path.append(os.environ.get("EXTRA_PYTHON_LIBS", ""))     # optional folder holding pyarrow and shapely
    import pyarrow.parquet as pq          # needs:  pip install pyarrow shapely
    import shapely
    segments = pq.read_table(os.path.join(folder, "segment.parquet")).to_pylist()
    connectors = pq.read_table(os.path.join(folder, "connector.parquet"), columns=["id", "geometry"]).to_pylist()
    cxy = {c["id"]: tuple(shapely.get_coordinates(shapely.from_wkb(c["geometry"]))[0]) for c in connectors}
    main_ids = list(main_pos)
    tree = cKDTree([(main_pos[i][0] * KX, main_pos[i][1] * KY) for i in main_ids])
    pos, ways, shared, main_connectors = {}, [], {}, set()
    for r in segments:
        if r["subtype"] == "road" and r["class"] in MAIN:
            main_connectors.update(c["connector_id"] for c in r["connectors"] or [])
    on_main = {}                                        # node -> place, for main junctions not in our file
    for n, r in enumerate(segments):
        if r["subtype"] != "road" or (r["class"] not in LOCAL and n not in extra_segments):
            continue
        g = shapely.from_wkb(r["geometry"])
        xy = shapely.get_coordinates(g)
        if xy[:, 0].max() < BOX[0] or xy[:, 0].min() > BOX[2] or xy[:, 1].max() < BOX[1] or xy[:, 1].min() > BOX[3]:
            continue
        at = {}
        for c in r["connectors"] or []:
            cid = c["connector_id"]
            if cid in cxy:
                d = np.hypot((xy[:, 0] - cxy[cid][0]) * KX, (xy[:, 1] - cxy[cid][1]) * KY)
                if d.min() <= 2.0:
                    at[int(d.argmin())] = cid
        nodes = []
        for j, p in enumerate(xy):
            cid = at.get(j)
            if cid is None:
                node = ids()
            elif cid in shared:
                node = shared[cid]
            else:
                p = cxy[cid]
                dist, k = tree.query((p[0] * KX, p[1] * KY))
                node = main_ids[k] if dist < 0.5 else ids()
                if dist >= 0.5 and cid in main_connectors:
                    on_main[node] = p
                shared[cid] = node
            pos[node] = main_pos.get(node, (float(p[0]), float(p[1])))
            nodes.append(node)
        way = {"id": 10**12 + n, "nodes": nodes, "tags": overture_tags(r), "segment": n}
        record = (r.get("sources") or [{}])[0].get("record_id") or ""
        if record.startswith("w"):
            way["osm_way"] = int(record[1:].split("@")[0])
        ways.append(way)
    barriers, points = {}, []
    infra = pq.read_table(os.path.join(folder, "infrastructure.parquet"),
                          columns=["subtype", "class", "geometry", "source_tags"]).to_pylist()
    for r in infra:
        if r["subtype"] != "barrier" or r["class"] not in BLOCKING:
            continue
        g = shapely.from_wkb(r["geometry"])
        if g.geom_type == "Point":
            tags = dict(r["source_tags"] or [])
            tags.setdefault("barrier", r["class"])
            points.append(((g.x, g.y), tags))
    place_barriers(ways, pos, points, barriers, ids)
    return pos, ways, barriers, on_main


def place_barriers(ways, pos, points, barriers, ids, reach=1.5):
    """Put each barrier point on the street it stands on (within 1.5 m, ASSUMED): at an existing street
    point if one is that close, otherwise as a new point in the middle of the street."""
    grid = Segments(ways, pos)
    add = collections.defaultdict(list)
    for (lon, lat), tags in points:
        p = lon * KX, lat * KY
        best = None
        for k, i in grid.around(*p):
            u, v = ways[k]["nodes"][i], ways[k]["nodes"][i + 1]
            dist, t = point_to_segment(p, grid.xy(u), grid.xy(v))
            if best is None or dist < best[0]:
                best = (dist, k, i, t)
        if not best or best[0] > reach:
            continue
        dist, k, i, t = best
        u, v = ways[k]["nodes"][i], ways[k]["nodes"][i + 1]
        near = min((u, v), key=lambda n: (grid.xy(n)[0] - p[0]) ** 2 + (grid.xy(n)[1] - p[1]) ** 2)
        if ((grid.xy(near)[0] - p[0]) ** 2 + (grid.xy(near)[1] - p[1]) ** 2) ** 0.5 <= reach:
            barriers[near] = tags
        else:
            node = ids()
            pos[node] = (lon, lat)
            barriers[node] = tags
            add[k].append((i, t, node))
    for k, items in add.items():
        for i, t, node in sorted(items, reverse=True):
            ways[k]["nodes"].insert(i + 1, node)


def insert_into_main(main_ways, main_pos, on_main, reach=3.0, same=5.0):
    """A junction on a main road that our older download does not have: put it into the nearest main way.
    If that way already has a point within `same` metres (ASSUMED), that point IS the junction: no new point
    is made (two points a step apart would give a road piece of almost no length and break turns).
    Returns (number placed, ways changed, {new point number: existing point to use instead})."""
    pos = dict(main_pos)
    pos.update(on_main)
    grid = Segments(main_ways, pos)
    add, placed, aliases = collections.defaultdict(list), 0, {}
    for node, p in on_main.items():
        xy = p[0] * KX, p[1] * KY
        best = None
        for k, i in grid.around(*xy):
            u, v = main_ways[k]["nodes"][i], main_ways[k]["nodes"][i + 1]
            dist, t = point_to_segment(xy, grid.xy(u), grid.xy(v))
            if best is None or dist < best[0]:
                best = (dist, k, i, t)
        if not best or best[0] > max(reach, same):
            continue
        u, v = main_ways[best[1]]["nodes"][best[2]], main_ways[best[1]]["nodes"][best[2] + 1]
        gap = {n: ((grid.xy(n)[0] - xy[0]) ** 2 + (grid.xy(n)[1] - xy[1]) ** 2) ** 0.5 for n in (u, v)}
        near = min(gap, key=gap.get)
        if gap[near] <= same:
            aliases[node] = near
            placed += 1
        elif best[0] <= reach:
            add[best[1]].append((best[2], best[3], node))
            placed += 1
    changed = []
    for k, items in add.items():
        nodes = list(main_ways[k]["nodes"])
        for i, _, node in sorted(items, key=lambda x: (x[0], x[1]), reverse=True):
            nodes.insert(i + 1, node)
        changed.append(k)
        main_ways[k] = dict(main_ways[k], nodes=nodes)
    return placed, changed, aliases


def use_aliases(ways, aliases):
    """Make streets use the existing main-road points (changes the ways' node lists)."""
    for w in ways:
        if any(n in aliases for n in w["nodes"]):
            nodes = [aliases.get(n, n) for n in w["nodes"]]
            w["nodes"] = [n for k, n in enumerate(nodes) if k == 0 or n != nodes[k - 1]]


# ---- the pipeline -------------------------------------------------------------------
def prepare(main_ways, pos, local_ways, barriers, ids):
    """Steps 2 to 4.  Returns (local ways to use, report, questions)."""
    km = lambda ws: sum(float(np.hypot((pos[a][0] - pos[b][0]) * KX, (pos[a][1] - pos[b][1]) * KY))
                        for w in ws for a, b in zip(w["nodes"], w["nodes"][1:])) / 1000
    report = {"local streets read, km": round(km(local_ways))}
    dropped = collections.defaultdict(list)
    keep = []
    for w in local_ways:
        why = why_not_for_cars(w["tags"])
        (dropped[why] if why else keep).append(w)
    report["not for cars, km"] = {why: round(km(ws), 1) for why, ws in dropped.items()}
    closed = {n for n, tags in barriers.items() if blocks_cars(tags)}
    copies = set()

    def copy_of(n):
        new = ids()
        pos[new] = pos[n]
        copies.add(new)
        return new

    keep, cuts = split_at_barriers(keep, closed, copy_of)
    report["closed gates / bollards met on a street (cuts)"] = cuts

    def new_node(lon, lat):
        n = ids()
        pos[n] = (lon, lat)
        return n

    # a point tagged noexit=yes is a real dead end: never join there and never ask about it
    copies |= {n for n, tags in barriers.items() if tags.get("noexit") == "yes"}
    all_ways = [dict(w) for w in main_ways] + keep
    before = connectivity(all_ways)
    joined, questions = join_touching(all_ways, pos, copies, new_node)
    state = connectivity(all_ways)
    report["cut-off street points before joining"] = sum(v == "cut off" for v in before.values())
    report["cut-off street points after joining"] = sum(v == "cut off" for v in state.values())
    report["joins made"] = dict(collections.Counter(j[0] for j in joined))
    main_out, local_out = all_ways[:len(main_ways)], all_ways[len(main_ways):]
    use, cut_off, traps = [], [], []
    for w in local_out:
        kinds = {state[n] for n in w["nodes"]}
        if "cut off" in kinds:
            cut_off.append(w)
        else:
            use.append(w)
            if "one-way trap" in kinds and one_way(w["tags"]):
                traps.append(w)
    for w in traps:
        n = w["nodes"][0]
        questions.append({"kind": "one-way street that leads into a trap (cannot get back)", "way": w["id"],
                          "other_way": "", "gap_m": "", "lon": round(pos[n][0], 6), "lat": round(pos[n][1], 6)})
    report["local streets dropped as cut off, km"] = round(km(cut_off), 1)
    report["one-way traps (streets)"] = len(traps)
    report["points in one-way traps"] = sum(v == "one-way trap" for v in state.values())
    report["local streets used, km"] = round(km(use))
    report["questions for the owner"] = len(questions)
    return main_out, use, report, questions


def for_netconvert(w):
    """Set ASSUMED speeds; SUMO bans cars on highway=service by default, so call it residential."""
    t = dict(w["tags"])
    speed = SPEED.get(t["highway"], 20)
    if t.get("surface") in UNPAVED:
        speed = min(speed, 15)
    old = t.get("maxspeed", "")
    if old.isdigit() and int(old) < speed:
        speed = int(old)
    t["maxspeed"] = str(speed)
    if t["highway"] == "service":
        t["highway"] = "residential"
    return dict(w, tags=t)


def build_net(out, main_json, relations, main_changed, local, pos):
    """Write the streets as OpenStreetMap XML and run SUMO's netconvert with the benchmark's settings."""
    used = {n for w in local + main_changed for n in w["nodes"]}
    elements = [{"type": "node", "id": n, "lon": pos[n][0], "lat": pos[n][1]} for n in used]
    with open(main_json, encoding="utf-8") as f:
        original = {e["id"]: e for e in json.load(f)["elements"] if e["type"] == "node"}
    elements = [original.get(e["id"], e) for e in elements]
    elements += [{"type": "way", "id": w["id"] if isinstance(w["id"], int) else int(w["id"].replace("_", "0")),
                  "nodes": w["nodes"], "tags": w["tags"]} for w in [for_netconvert(x) for x in local]]
    elements += [{"type": "way", "id": w["id"], "nodes": w["nodes"], "tags": w["tags"]} for w in main_changed]
    extra = os.path.join(out, "local_for_netconvert.json")
    with open(extra, "w", encoding="utf-8") as f:
        json.dump({"elements": elements}, f)
    xml = os.path.join(out, "streets.osm.xml")
    converter = os.path.join(HERE, "..", "..", "..", "scripts", "osm_json_to_xml.py")
    subprocess.run([sys.executable, "-B", converter, main_json, extra, relations, xml], check=True)
    net = os.path.join(out, "streets.net.xml.gz")
    options = ("--output.street-names true --proj.utm true --geometry.remove true --tls.discard-simple true "
               "--tls.join true --tls.guess-signals true --tls.default-type actuated --ramps.guess true "
               "--keep-edges.by-vclass passenger,bus --keep-edges.components 1 --remove-edges.isolated true "
               "--no-turnarounds.except-deadend true --junctions.join true --osm.turn-lanes true").split()
    with open(os.path.join(out, "netconvert.log"), "w", encoding="utf-8") as log:
        subprocess.run([SUMO_HOME + "/bin/netconvert", "--osm-files", xml, "-o", net] + options, check=True,
                       stdout=log, stderr=log, env=dict(os.environ, SUMO_HOME=SUMO_HOME))
    return net


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--main", nargs=2, required=True, metavar=("ROADS", "RELATIONS"))
    source = ap.add_mutually_exclusive_group(required=True)
    source.add_argument("--overture", help="folder with segment, connector and infrastructure parquet files")
    source.add_argument("--osm-local", help="Overpass JSON file with the local streets")
    ap.add_argument("--out", required=True)
    ap.add_argument("--no-net", action="store_true", help="only check the streets, do not build the SUMO map")
    args = ap.parse_args(argv)
    os.makedirs(args.out, exist_ok=True)

    with open(args.main[0], encoding="utf-8") as f:
        main_elements = json.load(f)["elements"]
    main_pos = {e["id"]: (e["lon"], e["lat"]) for e in main_elements if e["type"] == "node"}
    main_ways = [{"id": e["id"], "nodes": e["nodes"], "tags": e.get("tags", {})}
                 for e in main_elements if e["type"] == "way"]
    ids = Ids()
    if args.overture:
        pos, local, barriers, on_main = from_overture(args.overture, main_pos, ids)
    else:
        pos, local, barriers, on_main = from_osm(args.osm_local)
    original = {w["id"]: w["nodes"] for w in main_ways}
    placed, aliases = 0, {}
    if on_main:
        placed, _, aliases = insert_into_main(main_ways, main_pos, on_main)
        use_aliases(local, aliases)
    pos = {**pos, **main_pos, **on_main}
    main_out, use, report, questions = prepare(main_ways, pos, local, barriers, ids)
    report["main-road junctions added to main ways"] = f"{placed} of {len(on_main)}"
    changed = [w for w in main_out if w["nodes"] != original[w["id"]]]
    print(json.dumps(report, indent=1, ensure_ascii=False))
    with open(os.path.join(args.out, "report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=1, ensure_ascii=False)
    with open(os.path.join(args.out, "questions.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["kind", "way", "other_way", "gap_m", "lon", "lat"])
        w.writeheader()
        w.writerows(questions)
    if not args.no_net:
        print("map written:", build_net(args.out, args.main[0], args.main[1], changed, use, pos))
    return 0


if __name__ == "__main__":
    sys.exit(main())
