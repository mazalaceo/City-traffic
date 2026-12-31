"""Traffic lights: compare the lights in the map with the evidence, and add the confirmed missing ones.

Evidence comes from a folder given to build.py with --evidence:
    signals37_v2.csv               one row per junction with a verdict (CONFIRMED / LIKELY / UNKNOWN ...)
    signals_missing_citywide.csv   places named in city traffic reports (read only to list them)
No count tables are read.  Nothing is ever removed because evidence is lacking: it goes on the
owner's question list instead.  Every added light has a timing plan made by the converter (ASSUMED).
"""
import collections
import csv
import gzip
import math
import os
import re

from common import KX, KY       # also makes SUMO's own Python tools importable
import sumolib

SAME_LIGHT = 30.0        # metres: a light this close to a benchmark light is the same light (ASSUMED)
MATCH = 60.0             # metres: evidence and map junction this close are the same place (ASSUMED)
OSM_NEAR = 50.0          # metres: a mapped signal this close supports a light (ASSUMED)
REMOVED_NEAR = 200.0     # metres around a place where a report says the light was taken down (ASSUMED)

# one physical junction listed twice plus an already lit third node: one controller for all of them
# (the evidence file says "merge, not a second signal")
ONE_JUNCTION = {"joint_120myangat": {"ids": ("cluster_9002746246", "cluster_14462691068"),
                                     "lit_near": (47.89970, 106.90920)}}
# confirmed lights found in the reports but not in the signals37 list
EXTRA = [{"id": "", "lat": "47.92687", "lon": "106.88729", "verdict": "CONFIRMED signal",
          "common_name_mn": "Хасбаатар / Эх нялхас (баруун хойд)", "streets": "Хасбаатарын гудамж",
          "source_date": "2023", "evidence": "TCC 2023 p.4 No.17 and p.5 No.30"}]
# lights given a simple plan of our own, because the converter's shared plan had 14 phases
BASE_PLAN_LIGHTS = ("joint_120myangat",)        # until this junction gets a studied plan
GREEN, YELLOW = 30, 3                           # seconds (ASSUMED)
# position: the mall of that name in the map data (MAPPED)
REMOVED = [("Наадамчдын зам / Хүннү молл", 47.87862, 106.85120,
            "city traffic report 2023 p58: signal taken down 2023-09-12 when the underpass opened")]


def metres(lat1, lon1, lat2, lon2):
    return (((lon1 - lon2) * KX) ** 2 + ((lat1 - lat2) * KY) ** 2) ** 0.5


def read_rows(folder, name="signals37_v2.csv"):
    path = os.path.join(folder, name) if folder else ""
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def evidence_rows(folder):
    """The evidence list plus EXTRA (nothing at all without an evidence folder)."""
    rows = read_rows(folder)
    return rows + EXTRA if rows else rows


def base_plan(path, names=BASE_PLAN_LIGHTS):
    """Replace a light's plan in the finished map: one green stage for each compass direction cars come
    from, fixed times (ASSUMED).  Short roads inside the junction itself stay on "go if clear", so no car
    is held in the middle.  Returns {light: number of green stages}."""
    net = sumolib.net.readNet(path)
    with gzip.open(path, "rt", encoding="utf-8") as f:
        text = f.read()
    done = {}
    for tl in net.getTrafficLights():
        if tl.getID() not in names:
            continue
        links = tl.getConnections()                       # (lane in, lane out, position in the plan)
        lit = {lane.getEdge().getToNode().getID() for lane, _, _ in links}
        stage_of, size = {}, 1 + max(i for _, _, i in links)
        for lane, _, i in links:
            edge = lane.getEdge()
            if edge.getFromNode().getID() in lit:         # a road inside the junction
                continue
            (x1, y1), (x2, y2) = [p[:2] for p in edge.getShape()[-2:]]
            stage_of[i] = round(math.degrees(math.atan2(y2 - y1, x2 - x1)) / 90) % 4
        phases = ""
        for stage in sorted(set(stage_of.values())):
            for letter, seconds in (("G", GREEN), ("y", YELLOW)):
                state = "".join("g" if i not in stage_of else letter if stage_of[i] == stage else "r"
                                for i in range(size))
                phases += f'        <phase duration="{seconds}" state="{state}"/>\n'
        block = (f'<tlLogic id="{tl.getID()}" type="static" programID="0" offset="0">\n{phases}    </tlLogic>')
        text, n = re.subn(rf'<tlLogic id="{re.escape(tl.getID())}".*?</tlLogic>', lambda _: block, text, flags=re.S)
        if n:
            done[tl.getID()] = len(set(stage_of.values()))
    if done:
        with gzip.open(path, "wt", encoding="utf-8") as f:
            f.write(text)
    return done


def light_places(net):
    """{light id: [(junction id, lon, lat)]} from the junctions each light controls."""
    out = collections.defaultdict(dict)
    for tl in net.getTrafficLights():
        for in_lane, _, _ in tl.getConnections():
            node = in_lane.getEdge().getToNode()
            out[tl.getID()][node.getID()] = net.convertXY2LonLat(*node.getCoord()[:2])
    return {k: [(j, p[0], p[1]) for j, p in sorted(v.items())] for k, v in out.items()}


def lit_junctions(net):
    """{junction id: (lat, lon, light id)}"""
    return {j: (lat, lon, tl) for tl, v in light_places(net).items() for j, lon, lat in v}


def nearest(lit, lat, lon, reach):
    """The closest lit junction within `reach` metres, or None."""
    best = min(lit, key=lambda j: metres(lat, lon, lit[j][0], lit[j][1]), default=None)
    return best if best and metres(lat, lon, lit[best][0], lit[best][1]) <= reach else None


def junction_for(net, row):
    """The map junction an evidence row talks about: same id, else the nearest one within MATCH."""
    if net.hasNode(row["id"]):
        return net.getNode(row["id"])
    x, y = net.convertLonLat2XY(float(row["lon"]), float(row["lat"]))
    near = min(net.getNodes(), key=lambda n: (n.getCoord()[0] - x) ** 2 + (n.getCoord()[1] - y) ** 2)
    return near if (near.getCoord()[0] - x) ** 2 + (near.getCoord()[1] - y) ** 2 <= MATCH ** 2 else None


def plan(bench, folder):
    """Lights to add: {junction id: controller name or None}.  Only CONFIRMED rows without a light."""
    lit, add = lit_junctions(bench), {}
    for row in evidence_rows(folder):
        if row["verdict"] != "CONFIRMED signal":
            continue
        node = junction_for(bench, row)
        if node is None or node.getID() in lit:
            continue
        controller = next((name for name, rule in ONE_JUNCTION.items()
                           if node.getID().startswith(rule["ids"])), None)
        add[node.getID()] = controller
        if controller:
            north = nearest(lit, *ONE_JUNCTION[controller]["lit_near"], MATCH)
            if north:
                add[north] = controller
    return add


def compare_lights(bench, net, planned=()):
    """(new lights with no benchmark light near and not planned, benchmark lights that are gone)."""
    old, new = light_places(bench), light_places(net)
    old_all = [j for v in old.values() for j in v]
    new_all = [j for v in new.values() for j in v]

    def close_to(a, places):
        return any(metres(a[2], a[1], y, x) <= SAME_LIGHT for _, x, y in places)

    added = {k: v for k, v in new.items()
             if not any(close_to(j, old_all) or j[0] in planned for j in v)}
    gone = {k: v for k, v in old.items() if not any(close_to(j, new_all) for j in v)}
    return added, gone


def audit(net, bench, folder, signals_mapped, crossings_mapped, findings, planned):
    """One row per light (and per evidence place without a light).  signals_mapped / crossings_mapped =
    [(lat, lon)] of traffic signals and signalled pedestrian crossings in the map data; findings = the
    light checker's results on the final map; planned = the lights we added."""
    lit, before = lit_junctions(net), lit_junctions(bench)
    errors = {f["tl"] for f in findings if f["severity"] == "error"}
    rows, explained = [], set()

    def row(group, lat, lon, junction="", place="", source="", new=False):
        light = lit.get(junction, ("", "", ""))[2]
        rows.append({"group": group, "lat": round(float(lat), 6), "lon": round(float(lon), 6), "junction": junction,
                     "light": light, "place": place, "source": source[:300],
                     "plan": "" if not new else "ASSUMED (fixed stages, one per direction)"
                     if light in BASE_PLAN_LIGHTS else "ASSUMED (converter's actuated plan)",
                     "light check": ("FAIL" if light in errors else "no errors") if light else ""})

    evidence = evidence_rows(folder)
    for r in evidence:
        name = r.get("common_name_mn") or r["streets"]
        source = f"{'report' if r in EXTRA else 'signals37_v2.csv'} ({r['source_date']}): {r['evidence']}"
        node = junction_for(net, r)
        junction = node.getID() if node is not None else ""
        if junction not in lit:
            junction = nearest(lit, float(r["lat"]), float(r["lon"]), MATCH) or junction
        if r["verdict"] == "CONFIRMED signal":
            explained.add(junction)
            if junction not in lit:
                row("confirmed, missing, could not be added", r["lat"], r["lon"], junction, name, source)
            elif junction in planned or junction not in before:
                row("confirmed, was missing, added", r["lat"], r["lon"], junction, name, source, new=True)
            else:
                row("confirmed, already in the map", r["lat"], r["lon"], junction, name, source)
        elif r["verdict"] == "LIKELY signal":
            explained.add(junction)
            group = "likely signal, in the map" if junction in lit else "likely signal, not in the map: not added"
            row(group, r["lat"], r["lon"], junction, name, source)
    for r in read_rows(folder, "signals_missing_citywide.csv"):
        if r["position"] == "CLEAR" and r["kind"] == "junction" and not nearest(lit, float(r["lat"]), float(r["lon"]),
                                                                                 MATCH):
            if not any(metres(float(r["lat"]), float(r["lon"]), x["lat"], x["lon"]) <= MATCH for x in rows):
                row("named in a report, not in the list used, not in the map: not added", r["lat"], r["lon"], "",
                    r["name_mn"], f"signals_missing_citywide.csv: {r['signal_evidence']}, {r['report_pages']}")
    for junction, (lat, lon, _) in sorted(lit.items()):
        for place, rlat, rlon, why in REMOVED:
            if metres(lat, lon, rlat, rlon) <= REMOVED_NEAR:
                row("in the map, a report says it was removed", lat, lon, junction, place, why)
                explained.add(junction)
        if junction in explained:
            continue
        if junction in planned:
            row("already in the map, now on one controller with the added nodes", lat, lon, junction,
                "part of the same junction", "signals37_v2.csv: merge, not a second signal", new=True)
        elif any(metres(lat, lon, plat, plon) <= OSM_NEAR for plat, plon in signals_mapped):
            row("in the map, no document: OpenStreetMap marks a signal there (MAPPED)", lat, lon, junction)
        elif any(metres(lat, lon, plat, plon) <= OSM_NEAR for plat, plon in crossings_mapped):
            row("in the map, no evidence of a car signal: only a signalled pedestrian crossing is mapped",
                lat, lon, junction)
        else:
            row("in the map, no evidence", lat, lon, junction)
    return rows
