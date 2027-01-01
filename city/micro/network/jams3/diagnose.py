"""Read-only map, log and route inventory. All outcomes are SOFTWARE TESTS."""

import argparse
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
PREFIXES = {
    "chingelt": ("cluster_13131463703_13830563348",),
    "sambuu": ("1653176512", "200778676"),
    "zaluu": ("cluster_1054352853_200778875_2351898127_2351898128",
              "8708814705", "8708814706"),
}
LIFT = re.compile(r"Teleporting vehicle '([^']+)'; waited too long \(([^)]+)\), lane='([^']+)', time=([\d.]+)")
COLLISION_LIFT = re.compile(r"Teleporting vehicle '([^']+)'; (junction collision|collision) with vehicle '([^']+)', lane='([^']+)'.*?time=([\d.]+)")


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(value, ensure_ascii=False, indent=2) + "\n"
    if not path.exists() or path.read_text() != text:
        path.write_text(text)


def write_csv(path, rows):
    rows = list(rows)
    if not rows:
        return
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, rows[0])
        writer.writeheader()
        writer.writerows(rows)


def checksum(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def place_of_node(node):
    for place, prefixes in PREFIXES.items():
        if any(node == p or node.startswith(p) for p in prefixes):
            return place
    return None


def read_net(path, centres=None):
    edges, nodes, lights, connections = {}, {}, {}, []
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rb") as stream:
        for _, item in ET.iterparse(stream):
            if item.tag == "edge":
                edges[item.get("id")] = dict(item.attrib, lanes=[dict(l.attrib) for l in item.findall("lane")])
                item.clear()
            elif item.tag == "junction":
                node = dict(item.attrib)
                node["requests"] = [dict(r.attrib) for r in item.findall("request")]
                nodes[node["id"]] = node
                item.clear()
            elif item.tag == "tlLogic":
                lights[item.get("id")] = dict(item.attrib, phases=[dict(p.attrib) for p in item.findall("phase")],
                                               params=[dict(p.attrib) for p in item.findall("param")])
                item.clear()
            elif item.tag == "connection":
                node_id = edges.get(item.get("from"), {}).get("to", "")
                keep = place_of_node(node_id)
                if centres and node_id in nodes:
                    n = nodes[node_id]
                    keep = keep or any((float(n["x"]) - x)**2 + (float(n["y"]) - y)**2 < 100**2
                                       for x, y in centres.values())
                if keep or item.get("from", "").startswith(tuple(":" + p for ps in PREFIXES.values() for p in ps)):
                    connections.append(dict(item.attrib))
                item.clear()
    return edges, nodes, lights, connections


def lane_node(lane, edges):
    if lane.startswith(":"):
        return lane[1:].rsplit("_", 2)[0]
    return edges.get(lane.rsplit("_", 1)[0], {}).get("to")


def events(path):
    result = []
    for line in path.read_text().splitlines():
        if "Teleporting vehicle '" not in line:
            continue
        waiting = LIFT.search(line)
        collision = COLLISION_LIFT.search(line)
        if waiting:
            v, r, l, t = waiting.groups()
            result.append(dict(vehicle=v,reason=r,lane=l,time=float(t.rstrip("."))))
        elif collision:
            v, r, other, l, t = collision.groups()
            result.append(dict(vehicle=v,reason=r,lane=l,time=float(t.rstrip(".")),other_vehicle=other))
        else:
            raise ValueError("Unparsed lift event in " + path.name)
    return result


def settings(path):
    with path.open() as stream:
        head = stream.read(10000)
    match = re.search(r"<sumoConfiguration\b.*?</sumoConfiguration>", head, re.S)
    if not match:
        raise ValueError("Missing source SUMO configuration")
    root = ET.fromstring(match.group())
    return {e.tag: e.get("value") for group in root for e in group}


def vehicles(path):
    for _, item in ET.iterparse(path):
        if item.tag in ("flow", "trip"):
            raise ValueError("Expected individual routed vehicles, not " + item.tag)
        if item.tag == "vehicle":
            route = item.find("route")
            if route is None:
                distribution = item.find("routeDistribution")
                if distribution is None or len(distribution) != 1:
                    raise ValueError("Ambiguous route distribution")
                route = distribution[0]
            yield dict(item.attrib), route.get("edges").split(), route.get("exitTimes")
            item.clear()


def pick_cases(rows):
    cases = []
    for place in PREFIXES:
        candidates = [r for r in rows if r["place"] == place]
        bad = sorted((r for r in candidates if r["class"] == "bad"), key=lambda r: (r["first_time"], r["id"]))
        selected, days = [], set()
        for row in bad:
            day_key = row["family"], row["day"]
            if day_key not in days:
                selected.append(row)
                days.add(day_key)
            if len(selected) == 3:
                break
        good = sorted((r for r in candidates if r["class"] == "good"), key=lambda r: r["id"])
        used_good = set()
        for b in selected:
            start, stop = max(0, b["first_time"] - 420), b["first_time"] + 20
            cases.append(dict(place=place, role="bad", id=b["id"], start=start, stop=stop, paired=b["id"]))
            available = [g for g in good if (g["family"], g["day"]) not in used_good]
            if available:
                g = min(available, key=lambda r: (r["family"] != b["family"] or r["day"] != b["day"],
                                                  r["family"] != b["family"], r["id"]))
                used_good.add((g["family"], g["day"]))
                cases.append(dict(place=place, role="good", id=g["id"], start=start, stop=stop,
                                  paired=b["id"], same_demand=(g["family"], g["day"]) == (b["family"], b["day"])))
    return cases


def inventory(data, out):
    edges, nodes, lights, connections = read_net(data / "v25p/working.net.xml.gz")
    groups = {p: sorted(n for n in nodes if place_of_node(n) == p and not n.startswith(":")) for p in PREFIXES}
    centres = {p: (float(nodes[ns[0]]["x"]), float(nodes[ns[0]]["y"])) for p, ns in groups.items()}
    # Use the named central light as the centre, not its nearby priority junction.
    centres["zaluu"] = tuple(float(nodes[PREFIXES["zaluu"][0]][a]) for a in ("x", "y"))
    centres["sambuu"] = tuple(float(nodes["1653176512"][a]) for a in ("x", "y"))
    osm = json.loads((data / "osm/roads.json").read_text())
    ways = {str(e["id"]): e for e in osm["elements"] if e["type"] == "way"}
    facts = dict(status="VERIFIED network files; MAPPED only explicitly quoted OSM tags; other control OUR CHOICE",
                 osm_date=osm.get("osm3s", {}).get("timestamp_osm_base"), groups=groups, places={})
    for place, group in groups.items():
        local_edges = {i: e for i, e in edges.items() if e.get("from") in group or e.get("to") in group
                       or any(i.startswith(":" + n + "_") for n in group)}
        local_connections = [c for c in connections if c["from"] in local_edges]
        tls = {c["tl"] for c in local_connections if c.get("tl")}
        way_ids = {re.split(r"[#~]", i.lstrip("-"))[0].split("-Added")[0] for i in local_edges if not i.startswith(":")}
        facts["places"][place] = dict(nodes={n: nodes[n] for n in group}, edges=local_edges,
                                      connections=local_connections, lights={t: lights[t] for t in tls},
                                      osm_ways={w: ways[w] for w in sorted(way_ids) if w in ways},
                                      unknown="Street priority, painted lane turns and actual light timings are UNKNOWN.")
    write_json(out / "facts.json", facts)
    rows, manifests, area_events = [], {}, {}
    for family in ("N_s42", "N_s7", "D_s42"):
        for day in range(16, 21):
            route = data / f"learned/{family}/day_{day:03}/routes.rou.xml"
            for chance in (0, 1000, 2000):
                folder = route.parent if chance == 0 else data / f"learned/{family}/chance{chance}_{day}"
                rid = f"{family}/" + folder.name
                ev = events(folder / "sumo.log")
                opts = settings(folder / "tripinfo.xml")
                manifests[rid] = dict(seed=opts["seed"], options={k: v for k, v in opts.items() if not any(
                    word in k for word in ("file", "output", "log"))},
                    devices=dict(measure="additional-files" in opts, vehroute="vehroute-output" in opts,
                                 tripinfo="tripinfo-output" in opts),
                    header_keys=sorted(opts), route=str(route.relative_to(data)), source=str(folder.relative_to(data)),
                    log_sha256=checksum(folder / "sumo.log"))
                for place, group in groups.items():
                    x, y = centres[place]
                    exact, near = [], []
                    for event in ev:
                        node_id = lane_node(event["lane"], edges)
                        node = nodes.get(node_id)
                        if node_id in group:
                            exact.append(event)
                        if node and (float(node["x"]) - x)**2 + (float(node["y"]) - y)**2 < (30 if place == "chingelt" else 450)**2:
                            near.append(event)
                    area = exact if place == "chingelt" else near
                    area_events[rid + ":" + place] = dict(exact=exact, area=area)
                    threshold = 1 if place == "chingelt" else 5
                    first = area[0] if area else {}
                    rows.append(dict(id=rid, family=family, day=day, chance=chance, place=place,
                                     exact_lifts=len(exact), area_lifts=len(area), city_lifts=len(ev),
                                     **{"class": "bad" if len(area) >= threshold else "good" if not area else "intermediate"},
                                     first_time=first.get("time", ""), first_vehicle=first.get("vehicle", ""),
                                     first_lane=first.get("lane", ""), first_reason=first.get("reason", "")))
    write_csv(out / "mornings.csv", rows)
    write_json(out / "sources.json", manifests)
    write_json(out / "area_events.json", area_events)
    write_json(out / "input_checksums.json", {str(p.relative_to(data)):checksum(p) for p in (
        data / "v25p/working.net.xml.gz", data / "bench60/net.xml.gz", data / "osm/roads.json")})
    cases = pick_cases(rows)
    write_json(out / "cases.json", cases)
    # The smaller control network is read separately to keep peak memory modest.
    old_e, old_n, old_l, old_c = read_net(data / "bench60/net.xml.gz", centres)
    old_ids = {n for n, node in old_n.items() if not n.startswith(":") and any(
        (float(node["x"]) - x)**2 + (float(node["y"]) - y)**2 < 100**2 for x, y in centres.values())}
    # Coordinates may have different offsets: match named junctions and edge endpoints too.
    old_ids |= {n for n in old_n if place_of_node(n)}
    old_focus = {i: e for i, e in old_e.items() if e.get("from") in old_ids or e.get("to") in old_ids}
    write_json(out / "bench60.json", dict(nodes={n: old_n[n] for n in old_ids}, edges=old_focus,
               connections=[c for c in old_c if c["from"] in old_focus], lights={t: l for t, l in old_l.items()
                   if any(c.get("tl") == t for c in old_c)}))
    print("SOFTWARE TEST inventory: 45 mornings,", len(cases), "area windows,", len({c['id'] for c in cases}), "unique replays")
    for place in PREFIXES:
        print(place, dict(Counter(r["class"] for r in rows if r["place"] == place)),
              "exact lifts", sum(r["exact_lifts"] for r in rows if r["place"] == place))
    return edges, connections, groups


def demand(data, out, edges, connections, groups):
    wanted_pairs = {(c["from"], c["to"]) for c in connections if not c["from"].startswith(":")}
    pair_place = {(a, b): place_of_node(edges[a]["to"]) for a, b in wanted_pairs}
    rows, paths, meta = [], defaultdict(Counter), {}
    for family in ("N_s42", "N_s7", "D_s42"):
        for day in range(16, 21):
            path = data / f"learned/{family}/day_{day:03}/routes.rou.xml"
            counts, bins, n = Counter(), defaultdict(Counter), 0
            for vehicle, route, _ in vehicles(path):
                n += 1
                depart = float(vehicle["depart"])
                for a, b in zip(route, route[1:]):
                    if (a, b) in wanted_pairs:
                        counts[a, b] += 1
                        bins[a, b][int(depart // 900)] += 1
                for place, group in groups.items():
                    inside = {e for e in route if edges[e].get("from") in group and edges[e].get("to") in group}
                    for i, edge in enumerate(route[:-1]):
                        if edges[edge].get("to") in group and edge not in inside:
                            j = i + 1
                            while j < len(route) and route[j] in inside:
                                j += 1
                            if j < len(route):
                                paths[place][tuple(route[i:j+1])] += 1
            if n > 26352:
                raise ValueError("More than 30 percent of the 87841-trip scenario")
            meta[f"{family}/day_{day:03}"] = dict(vehicles=n, sha256=checksum(path))
            for pair in sorted(wanted_pairs):
                cs = [c for c in connections if (c["from"], c["to"]) == pair]
                rows.append(dict(family=family, day=day, place=pair_place[pair], incoming=pair[0], outgoing=pair[1],
                                 turns="|".join(sorted({c.get("dir", "") for c in cs})),
                                 from_lanes="|".join(sorted({c["fromLane"] for c in cs})),
                                 planned=counts[pair], departure_bins=json.dumps([bins[pair][i] for i in range(4)])))
            print("routes", family, day, n, flush=True)
    write_csv(out / "demand.csv", rows)
    write_json(out / "route_checks.json", meta)
    write_json(out / "isolation_paths.json", {p: [dict(edges=list(path), visits=count) for path, count in sorted(c.items())]
                                             for p, c in paths.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--inventory-only", action="store_true")
    args = parser.parse_args()
    out = HERE / "evidence"
    out.mkdir(exist_ok=True)
    edges, connections, groups = inventory(args.data, out)
    if not args.inventory_only:
        demand(args.data, out, edges, connections, groups)


if __name__ == "__main__":
    main()
