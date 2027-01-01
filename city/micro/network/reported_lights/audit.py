"""REPORTED names matched conservatively to supplied OpenStreetMap data."""

import csv
import gzip
import json
import math
from pathlib import Path
import re

from common import DATA, HERE, NET, TARGET, attrs, checksum, write_json

MAIN = {"motorway", "trunk", "primary", "secondary", "tertiary"}

# ASSUMED search keys. IDs identify mapped landmarks, never a reported light.
# Empty landmark lists mean no defensible mapped landmark was identified.
# A second street is a search alias; it does not prove the reported place.
LOCATORS = [
    ("Их тойруу", [3901469947], None),
    ("Ж.Самбуугийн гудамж", [678764043], "Их тойруу"),
    ("Энх тайваны өргөн чөлөө", [3931596658], None),
    ("Ж.Самбуугийн гудамж", [386177910, 1323226373], None),
    ("Сөүлийн гудамж", [6282287385], None),
    ("Их тойруу", [], "Сансарын Тойрог"),
    ("Бага тойруу", [4029414089], None),
    ("Их тойруу", [], "Дарь эхийн гудамж"),
    ("Энх тайваны өргөн чөлөө", [], None),
    ("Энх тайваны өргөн чөлөө", [], None),
    ("Олимпийн гудамж", [], "П.Гэндэнгийн гудамж"),
    ("Энгельсийн гудамж", [], None),
    ("Б.Доржийн гудамж", [], None),
    ("Б.Доржийн гудамж", [], None),
    ("Их тойруу", [], None),
    ("Энх тайваны өргөн чөлөө", [2321950628], None),
    ("Их тойруу", [11635238281], None),
    ("Энх тайваны өргөн чөлөө", [], None),
    ("Бага тойруу", [], "Ж.Самбуугийн гудамж"),
    ("Ж.Самбуугийн гудамж", [], None),
    ("Токиогийн гудамж", [], None),
    ("Энх тайваны өргөн чөлөө", [8333302052, 8689926206], None),
    ("Энх тайваны өргөн чөлөө", [3846205058], None),
    ("Энх тайваны өргөн чөлөө", [154431812], None),
    ("Энх тайваны өргөн чөлөө", [154431812], None),
    ("Их тойруу", [3897537224], None),
    ("Олимпийн гудамж", [], None),
    ("Зайсангийн гудамж", [4316553792, 5093492121], None),
    ("Зайсангийн гудамж", [], None),
    ("Энгельсийн гудамж", [], None),
    ("Ажилчны гудамж", [], None),
    ("Чингисийн өргөн чөлөө", [], None),
    ("Чингисийн өргөн чөлөө", [], None),
    ("Дунд голын гудамж", [669477938], None),
    ("Товчооны зам", [], None),
    ("Сонсголонгийн зам", [583896343], None),
    ("Л.Энэбишийн өргөн чөлөө", [], "Эх нялхасын гудамж"),
    ("Хасбаатарын гудамж", [387761021], None),
    ("Ард Аюушийн өргөн чөлөө", [], "Энх тайваны өргөн чөлөө"),
    ("Ард Аюушийн өргөн чөлөө", [3901498601], None),
    ("Ард Аюушийн өргөн чөлөө", [], "Өнөр хорооллын гудамж"),
    ("Чингэлтэйн өргөн чөлөө", [13131426197], None),
    ("Чингэлтэйн өргөн чөлөө", [1430331996], None),
    ("Москвагийн гудамж", [8304971473, 4731580021], None),
    ("Чингисийн өргөн чөлөө", [], None),
    ("Нарны зам", [2492506227], None),
    ("Нарны зам", [4750883934], None),
    ("Л.Энэбишийн өргөн чөлөө", [950346793], "Хувьсгалын зам"),
    ("Үндсэн хуулийн гудамж", [1245746539], None),
    ("Б.Доржийн гудамж", [], None),
    ("Их Монгол улсын гудамж", [], "Нийслэл хүрээ өргөн чөлөө"),
    ("Наадамчдын зам", [894732836], None),
]


def norm(s):
    s = re.sub(r"[^\w]", "", s.casefold())
    return (s.replace("энхтайвны", "энхтайваны").replace("хороололын", "хорооллын")
            .replace("нийслэлхүрээн", "нийслэлхүрээ"))


def distance(a, b):
    return math.hypot((a[0] - b[0]) * 111200, (a[1] - b[1]) * 111200 * math.cos(math.radians(a[0])))


def pair_confidence(name, second):
    # A landmark alias is not an explicitly reported second street.
    key = re.sub(r"^\w\.", "", second)
    for suffix in ("гудамж", "өргөн чөлөө", "зам"):
        key = key.replace(suffix, "")
    return "sure" if norm(key) in norm(name) else "likely"


def net_index(path):
    """Only normal major-road edges and their nodes; no demand is read."""
    nodes, edges, controllers, cycles = {}, {}, {}, {}
    import pyproj
    projection, offset, light = None, None, None
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt") as stream:
        for line in stream:
            if line.startswith("    <location "):
                a = attrs(line)
                projection = pyproj.Proj(a["projParameter"])
                offset = [float(v) for v in a["netOffset"].split(",")]
            elif line.startswith("    <tlLogic "):
                a = attrs(line)
                light = a["id"]
                cycles[light] = dict(type=a["type"], nominal_cycle_s=0, yellow_durations=[])
            elif line.startswith("        <phase ") and light:
                a = attrs(line)
                cycles[light]["nominal_cycle_s"] += float(a["duration"])
                if "y" in a["state"]:
                    cycles[light]["yellow_durations"].append(float(a["duration"]))
            elif line.startswith("    </tlLogic>"):
                light = None
            elif line.startswith("    <edge "):
                a = attrs(line)
                road_type = a.get("type", "").removeprefix("highway.").removesuffix("_link")
                if "function" not in a and road_type in MAIN:
                    edges[a["id"]] = {k: a.get(k, "") for k in ("from", "to", "name", "type")}
            elif line.startswith("    <junction "):
                a = attrs(line)
                if a["id"].startswith(":"):
                    continue
                if projection is None:
                    raise ValueError("Missing map projection")
                lon, lat = projection(float(a["x"]) - offset[0], float(a["y"]) - offset[1], inverse=True)
                nodes[a["id"]] = dict(lat=lat, lon=lon, type=a["type"], streets=[], neighbours=[])
            elif line.startswith("    <connection "):
                a = attrs(line)
                if a.get("tl") and a["from"] in edges:
                    node = edges[a["from"]]["to"]
                    controllers.setdefault(a["tl"], set()).add(node)
    for e in edges.values():
        for at, other in ((e["from"], e["to"]), (e["to"], e["from"])):
            if at in nodes:
                if e["name"]:
                    nodes[at]["streets"].append(e["name"])
                nodes[at]["neighbours"].append(other)
    for n in nodes.values():
        n["streets"] = sorted(set(n["streets"]))
        n["neighbours"] = sorted(set(n["neighbours"]))
    return nodes, {k: sorted(v) for k, v in controllers.items()}, cycles


def groups(candidates):
    """ASSUMED: junction parts within 65 m belong to one possible crossing."""
    result = []
    for node, n in candidates:
        group = next((g for g in result if all(distance((n["lat"], n["lon"]), (v["lat"], v["lon"])) <= 65 for _, v in g)), None)
        if group is None:
            result.append([(node, n)])
        else:
            group.append((node, n))
    return result


def main():
    reports = []
    report_path = HERE.parent.parent / "evidence/reported_lights.txt"
    for line in report_path.read_text().splitlines():
        if line and not line.startswith("#"):
            source, name = line.split(" | ", 1)
            reports.append((source, name))
    if len(reports) != len(LOCATORS):
        raise ValueError("Search key table does not cover the report")
    places = json.loads((DATA / "places.json").read_text())["elements"]
    osm = json.loads((DATA / "osm/roads.json").read_text())["elements"]
    pool = places + [x for x in osm if x["type"] == "node"]
    mapped = {str(x["id"]): x for x in osm if x["type"] == "node" and
              "traffic_signals" in (x.get("tags", {}).get("highway"), x.get("tags", {}).get("crossing"))}
    by_id = {x["id"]: x for x in pool}
    new, controllers, cycles = net_index(DATA / NET)
    old, _, _ = net_index(DATA / "bench60/net.xml.gz")
    nearby = []
    for controller, parts in controllers.items():
        reach = min(distance((new[p]["lat"], new[p]["lon"]), (new[TARGET]["lat"], new[TARGET]["lon"])) for p in parts)
        nearby.append(dict(controller=controller, distance_m=round(reach, 1), **cycles[controller]))
    write_json(HERE / "evidence/neighbours.json", dict(status="VERIFIED supplied v25p programmes; real cycles UNKNOWN",
               nearest_controllers=sorted(nearby, key=lambda r: r["distance_m"])[:5]))
    rows, details, reported_nodes = [], {}, set()
    for i, ((source, name), (street, landmark_ids, second)) in enumerate(zip(reports, LOCATORS)):
        key = f"R{i + 1:02}"
        candidate_nodes = [(j, n) for j, n in new.items() if any(norm(s) == norm(street) for s in n["streets"])
                           and len(n["neighbours"]) >= 3]
        if second:
            candidate_nodes = [(j, n) for j, n in candidate_nodes if any(norm(s) == norm(second) for s in n["streets"])]
        candidate_groups = groups(candidate_nodes)
        landmarks = [by_id[j] for j in landmark_ids if j in by_id]
        ranked = []
        for group in candidate_groups:
            if landmarks:
                point = landmarks[0] if "lat" in landmarks[0] else landmarks[0]["center"]
                checks = []
                if "баруун урд" in name:
                    checks = [lambda n: n["lat"] < point["lat"] and n["lon"] < point["lon"]]
                elif "зүүн урд" in name:
                    checks = [lambda n: n["lat"] < point["lat"] and n["lon"] > point["lon"]]
                elif "баруун хойд" in name:
                    checks = [lambda n: n["lat"] > point["lat"] and n["lon"] < point["lon"]]
                elif "зүүн хойд" in name:
                    checks = [lambda n: n["lat"] > point["lat"] and n["lon"] > point["lon"]]
                if checks:
                    group = [(j, n) for j, n in group if checks[0](n)]
                    if not group:
                        continue
            score = 0 if second else min((distance((n["lat"], n["lon"]),
                              ((p if "lat" in p else p["center"])["lat"],
                               (p if "lon" in p else p["center"])["lon"])) for _, n in group for p in landmarks), default=math.inf)
            if i == 50:
                # Supplied pilot README gives this coordinate, not the public report.
                score = min(distance((n["lat"], n["lon"]), (47.89984, 106.93080)) for _, n in group)
            ranked.append((score, group))
        ranked.sort(key=lambda v: (v[0], v[1][0][0]))
        selected = None
        confidence, method = "not found", "No unique named landmark/street match in supplied data"
        if second and len(ranked) == 1:
            selected = ranked[0][1]
            confidence = pair_confidence(name, second)
            method = "MAPPED unique intersection of street search keys; ASSUMED landmark aliases stay likely"
        elif landmarks and ranked and ranked[0][0] <= 400:
            selected = ranked[0][1]
            gap = ranked[1][0] - ranked[0][0] if len(ranked) > 1 else math.inf
            confidence = "sure" if ranked[0][0] <= 80 and gap >= 100 and len(landmark_ids) == 1 else "likely"
            method = f"MAPPED named landmark next to named street; nearest crossing {ranked[0][0]:.1f} m; ASSUMED proximity match"
        if i == 50 and ranked and ranked[0][0] <= 100:
            selected, confidence = ranked[0][1], "likely"
        # Preserve the explicitly inferred target; a station 2 km away is no coordinate proof.
        if "Хайлаастын" in name:
            selected = [(TARGET, new[TARGET])]
            confidence, method = "likely", "REPORTED junction_facts.csv: inferred unnamed way 198680844 leading towards Хайлааст station; local confirmation needed"
        if i in (23, 24) and selected:
            # One landmark names two distinct crossings: do not collapse east and west.
            p = landmarks[0] if "lat" in landmarks[0] else landmarks[0]["center"]
            direction = 1 if i == 23 else -1
            choices = [(d, g) for d, g in ranked if d <= 400 and
                       any((n["lon"] - p["lon"]) * direction > 0 for _, n in g)]
            selected = choices[0][1] if choices else None
            confidence = "likely" if selected else "not found"
            method = "MAPPED central post landmark; ASSUMED separate east/west crossing; local confirmation needed"
        if i in (4, 5, 16, 21, 27, 35, 36, 37, 43, 45, 46, 47, 50):
            # English aliases, nearby shops, large sites and traditional names stay tentative.
            if selected:
                confidence = "likely"
        if i == 50 and selected:
            method = "VERIFIED supplied pilot/ikh_mongol/README.md names this street corner; MAPPED street intersection; ASSUMED reported shorthand matches pilot name"
        if i == 51 and ranked and ranked[0][0] > 180:
            selected, confidence = None, "not found"
            method = "MAPPED mall found; nearest road junction is over 180 m away; removed crossing itself UNKNOWN"
        if selected:
            j, n = selected[0]
            lat, lon = n["lat"], n["lon"]
            light_new = "yes" if any(v["type"].startswith("traffic_light") for _, v in selected) else "no"
            old_near = [(k, v) for k, v in old.items() if any(k == j or
                        distance((a["lat"], a["lon"]), (v["lat"], v["lon"])) <= 65 for j, a in selected)]
            light_old = "yes" if any(v["type"].startswith("traffic_light") for _, v in old_near) else "no" if old_near else "unknown"
            reported_nodes.update(k for k, _ in selected)
        else:
            lat = lon = ""
            light_new = light_old = "unknown"
        ids = ";".join(f"{p['type']}/{p['id']}" for p in landmarks)
        dates = {"A": "2022", "B": "2023", "C": "2023", "D": "2025-09"}
        references = {"A": "TCC 2022 pp40,42", "B": "TCC 2023 p4", "C": "TCC 2023 pp33-35",
                      "D": "TCC 2025-09 release; ikon.mn/n/3hiu"}
        source_dates = ";".join(sorted({dates[s] for s in source.split() if s in dates}))
        source_reference = ";".join(references[s] for s in source.split() if s in references)
        if source.startswith("GONE"):
            source_dates, source_reference = "2023-09-12 (reported removal)", "TCC 2023 p58; supplied junction_facts.csv"
        row = dict(id=key, name=name, sources=source, status="REPORTED light; MAPPED candidate; ASSUMED match",
                   source_dates=source_dates, source_reference=source_reference,
                   lat=round(lat, 7) if lat != "" else "", lon=round(lon, 7) if lon != "" else "",
                   how_found=method, confidence=confidence, v25p_light=light_new, bench60_light=light_old,
                   junctions=";".join(k for k, _ in selected) if selected else "", landmark_sources=ids,
                   location_sources="supplied pilot/ikh_mongol/README.md; v25p street names" if i == 50 else "places.json; osm/roads.json; v25p street names",
                   report_state="GONE since 2023-09-12" if source.startswith("GONE") else "reported present (2022–2025; current unknown)")
        rows.append(row)
        # Retain alternatives without turning them into a coordinate claim.
        name_terms = [t for t in re.split(r"[ ,;/()]+", name) if len(t) >= 5 and "уулзвар" not in t and "гудамж" not in t and "өргөн" not in t and "чөлөө" not in t]
        hits = []
        for p in pool:
            names = " | ".join(v for k, v in p.get("tags", {}).items() if k.startswith("name"))
            if names and any(norm(t) in norm(names) for t in name_terms):
                hits.append(dict(source=f"{p['type']}/{p['id']}", name=names[:120]))
        details[key] = dict(street=street, second_street=second, landmark_ids=landmark_ids,
                            named_candidate_groups=len(candidate_groups), name_hits=hits[:20],
                            alternatives=[dict(distance_m=round(d, 1) if math.isfinite(d) else None,
                             junctions=[j for j, _ in g]) for d, g in ranked[:4]])
    write_csv(HERE / "evidence/audit.csv", rows)
    write_json(HERE / "evidence/searches.json", details)
    unproven, provenance = [], []
    for controller, nodes in sorted(controllers.items()):
        found = set()
        for node in nodes:
            for ident, p in mapped.items():
                if ident in node.split("_") or distance((new[node]["lat"], new[node]["lon"]), (p["lat"], p["lon"])) <= 65:
                    found.add(ident)
        reported = bool(set(nodes) & reported_nodes)
        inherited = any(v["type"].startswith("traffic_light") and any(j == n or
                        distance((new[n]["lat"], new[n]["lon"]), (v["lat"], v["lon"])) <= 65 for n in nodes)
                        for j, v in old.items())
        row = dict(controller=controller, junctions=";".join(nodes), lat=round(new[nodes[0]]["lat"], 7),
                   lon=round(new[nodes[0]]["lon"], 7), mapped_nodes=";".join(sorted(found)),
                   streets=";".join(sorted({s for n in nodes for s in new[n]["streets"]})),
                   reported_candidate="yes" if reported else "no", status="VERIFIED network; MAPPED source screen",
                   bench60_near_light="yes" if inherited else "no",
                   origin="MAPPED nearby/member source candidate" if found else "REPORTED candidate" if reported else
                   "VERIFIED inherited nearby bench60 light; original source UNKNOWN" if inherited else "UNKNOWN; inspect build rules")
        provenance.append(row)
        if not found and not reported:
            unproven.append(row)
    write_csv(HERE / "evidence/controllers.csv", provenance)
    write_csv(HERE / "evidence/unattributed.csv", unproven, fields=list(provenance[0]))
    inputs = {p: checksum(DATA / p) for p in (NET, "bench60/net.xml.gz", "places.json", "osm/roads.json")}
    inputs["reported_lights.txt"] = checksum(report_path)
    inputs["junction_facts.csv"] = checksum(HERE.parent.parent / "evidence/junction_facts.csv")
    inputs["pilot/ikh_mongol/README.md"] = checksum(HERE.parent.parent / "pilot/ikh_mongol/README.md")
    inputs["working_v2/lights.py"] = checksum(HERE.parent / "working_v2/lights.py")
    write_json(HERE / "evidence/audit_inputs.json", inputs)
    sure_missing = [r for r in rows if r["confidence"] == "sure" and r["v25p_light"] == "no" and not r["report_state"].startswith("GONE")]
    text = "# Questions for a local person\n\nREPORTED lights; MAPPED candidate locations; matching rules are ASSUMED.\nCurrent street conditions are UNKNOWN. No counts or exam data were opened.\n\n"
    text += "## Reported, sure, missing in v25p\n\n"
    text += "\n".join(f"- {r['id']}: {r['name']} at {r['lat']}, {r['lon']} (REPORTED light, MAPPED location)." for r in sure_missing) or "None established by the conservative matching rule."
    text += "\n\n## Local confirmation needed\n\n"
    text += "- Is Хайлаастын уулзвар the crossing at 47.94922, 106.91398? Which west-side right turn gives way without waiting? What are the phases and current rules?\n"
    text += "- Are the light reports from 2022–2025 still current? Was the Хүннү молл light removed permanently, and exactly which crossing was meant?\n"
    text += "- Is the reported Монос crossing the Сонсголонгийн зам / Товчооны зам crossing? A MAPPED Монос Сонсголон pharmacy (node 2389089556) is nearby, but a pharmacy alone does not identify the report.\n"
    text += "\n".join(f"- {r['id']} ({r['confidence']}): identify {r['name']}; confirm the candidate and controlled junction parts." for r in rows if r["confidence"] != "sure")
    text += "\n\n## Source limits\n\nVERIFIED: controllers.csv screens all main-road controllers. A source signal within\n65 m is only a MAPPED candidate, not proof of build provenance. A reported\nlikely location is also only a candidate. Unattributed entries are in\nunattributed.csv; absence of a match is not evidence that the street has no light.\n"
    text += "\n## Map lights still needing a source\n\n"
    text += "\n".join(f"- {r['lat']}, {r['lon']} ({r['streets'] or 'unnamed main road'}): is there a light and which parts does it control? Build origin UNKNOWN." for r in unproven)
    text += "\n"
    (HERE / "QUESTIONS.md").write_text(text)
    print("reports", len(rows), dict(__import__("collections").Counter(r["confidence"] for r in rows)),
          "sure_missing", len(sure_missing), "main_controllers", len(provenance), "unattributed", len(unproven), flush=True)


def write_csv(path, rows, fields=None):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields or list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
