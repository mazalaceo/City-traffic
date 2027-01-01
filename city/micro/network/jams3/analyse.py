"""Turn raw evidence into review tables. No simulations or map edits."""

import argparse
from collections import Counter, defaultdict
import csv
import gzip
import itertools
import json
import math
from pathlib import Path

from diagnose import HERE, lane_node, write_csv, write_json

OUT = HERE / "evidence"


def maximum_green(phases, indices):
    """Optimistic fraction: extend green phases and shorten the others."""
    if not phases:
        return 1.0
    green = other = 0.0
    for phase in phases:
        serves = any(phase["state"][i] in "Gg" for i in indices)
        duration = float(phase.get("maxDur" if serves else "minDur", phase["duration"]))
        if serves:
            green += duration
        else:
            other += duration
    return green / (green + other)


def request_index(connection):
    """Internal edge suffix is the first request; lane index adds to it."""
    _, first, offset = connection["via"].rsplit("_", 2)
    return int(first) + int(offset)


def responding_movements(f, connection):
    node = f["edges"][connection["from"]]["to"]
    requests = {int(r["index"]): r for r in f["nodes"][node]["requests"]}
    response = requests[request_index(connection)]["response"][::-1]
    return {(c["from"], c["to"]) for c in f["connections"] if not c["from"].startswith(":")
            and f["edges"][c["from"]].get("to") == node and response[request_index(c)] == "1"}


def gap_capacity(hourly_conflict, critical, followup):
    if hourly_conflict == 0:
        return 3600 / followup
    q = hourly_conflict/3600
    return 3600*q*math.exp(-q*critical)/(-math.expm1(-q*followup))


def capacity(facts):
    demand = list(csv.DictReader((OUT / "demand.csv").open()))
    rows, lane_rows, gaps = [], [], []
    for place, f in facts["places"].items():
        movements = defaultdict(list)
        for c in f["connections"]:
            if not c["from"].startswith(":"):
                movements[c["from"], c["to"]].append(c)
        for family, day in sorted({(r["family"], r["day"]) for r in demand}):
            ds = {(r["incoming"], r["outgoing"]): int(r["planned"]) for r in demand
                  if (r["place"], r["family"], r["day"]) == (place, family, day)}
            for (a, b), cs in movements.items():
                lanes = {c["fromLane"] for c in cs}
                light = cs[0].get("tl")
                phases = f["lights"][light]["phases"] if light else []
                fraction = maximum_green(phases, {int(c["linkIndex"]) for c in cs} if light else set())
                cap = 1800 * len(lanes) * fraction
                if light:
                    green_types = {p["state"][int(c["linkIndex"])] for p in phases for c in cs} & set("Gg")
                    service = "+".join(sorted(green_types)) or "no green"
                else:
                    service = "yield" if any(c["state"] == "m" for c in cs) else "priority"
                rows.append(dict(place=place, family=family, day=day, incoming=a, outgoing=b,
                                 planned=ds[a, b], lanes="|".join(sorted(lanes)),
                                 control="light" if light else "yield" if any(c["state"] == "m" for c in cs) else "priority",
                                 service=service,
                                 optimistic_green_fraction=round(fraction, 4), optimistic_vehicles_per_hour=round(cap, 2),
                                 workload_ratio_1h=round(ds[a, b]/cap, 4) if cap else "UNKNOWN",
                                 workload_ratio_5399s=round(ds[a, b]/(cap*5399/3600), 4) if cap else "UNKNOWN",
                                 status="ASSUMED 1800 veh/h/lane; optimistic, conflicts and startup losses ignored"))
                if not light and any(c["state"] == "m" for c in cs):
                    conflicts = set.union(*(responding_movements(f, c) for c in cs))
                    conflicting = sum(ds[p] for p in conflicts)
                    first = gap_capacity(conflicting, 4, 2.5) * len(lanes)
                    second = gap_capacity(conflicting, 5, 3.2) * len(lanes)
                    gaps.append(dict(place=place, family=family, day=day, incoming=a, outgoing=b,
                                     planned=ds[a,b], conflicting_planned=conflicting,
                                     conflicting_movements=json.dumps(sorted(conflicts)),
                                     assumed_capacity_4_2p5=round(first,2), assumed_capacity_5_3p2=round(second,2),
                                     status="ASSUMED Poisson arrivals, hourly releases as arrivals, independent lanes; not SUMO capacity"))
            for incoming in sorted({a for a, _ in movements}):
                pairs = {pair: {c["fromLane"] for c in cs} for pair, cs in movements.items() if pair[0] == incoming}
                lanes = sorted(set.union(*pairs.values()))
                lane_cap = {}
                for lane in lanes:
                    cs = [c for pair in pairs for c in movements[pair] if c["fromLane"] == lane]
                    light = cs[0].get("tl")
                    phases = f["lights"][light]["phases"] if light else []
                    lane_cap[lane] = 1800 * maximum_green(phases, {int(c["linkIndex"]) for c in cs} if light else set())
                for size in range(1, len(lanes)+1):
                    for subset in itertools.combinations(lanes, size):
                        required = sum(ds[pair] for pair, allowed in pairs.items() if allowed <= set(subset))
                        cap = sum(lane_cap[lane] for lane in subset)
                        lane_rows.append(dict(place=place, family=family, day=day, incoming=incoming,
                                              lanes="|".join(subset), mandatory_demand=required,
                                              optimistic_vehicles_per_hour=round(cap, 2),
                                              workload_ratio_1h=round(required/cap, 4) if cap else "UNKNOWN",
                                              workload_ratio_5399s=round(required/(cap*5399/3600), 4) if cap else "UNKNOWN"))
    write_csv(OUT / "capacity.csv", rows)
    write_csv(OUT / "shared_lanes.csv", lane_rows)
    write_csv(OUT / "gap_screen.csv", gaps)
    text = ["# Demand and service screens", "", "VERIFIED counts: all 15 learned route files; each has 26,352 cars.",
            "Counts below are min–max across five days in each family. They are planned",
            "visits, not actual arrivals or hourly traffic counts. Every number is a SOFTWARE TEST.",
            "All capacities are ASSUMED screening values, not measured maximum discharge.",
            "The optimistic bound ignores conflicting cars, startup loss and blocked exits;",
            "it maximises green within the actuated limits. Different lane maxima need not",
            "be attainable together. Passing this screen does not prove adequate capacity.",
            "G is priority green; g is permissive green (must yield). Their service rows",
            "are labelled separately; the optimistic g bound assumes no conflicting cars.",
            "The whole-morning ratio also allows 5,399 s of service, although cars arrive later.", ""]
    for place in facts["places"]:
        text += ["## " + place, "", "| Incoming → outgoing | N_s42 visits | N_s7 visits | D_s42 visits | Service | Optimistic veh/h |", "|---|---:|---:|---:|---|---:|"]
        pairs = sorted({(r["incoming"],r["outgoing"]) for r in rows if r["place"] == place})
        for a,b in pairs:
            selected = [r for r in rows if (r["place"],r["incoming"],r["outgoing"]) == (place,a,b)]
            counts = []
            for family in ("N_s42","N_s7","D_s42"):
                values = [r["planned"] for r in selected if r["family"] == family]
                counts.append(f"{min(values)}–{max(values)}")
            text.append(f"| {a} → {b} | {' | '.join(counts)} | {selected[0]['service']} | {selected[0]['optimistic_vehicles_per_hour']} |")
        text += ["", "Yield-turn sensitivity (ASSUMED gaps in seconds: 4/2.5 and 5/3.2):", "",
                 "| Incoming → outgoing | Conflicting visits, range | Capacity 4/2.5, veh/h | Capacity 5/3.2, veh/h |",
                 "|---|---:|---:|---:|"]
        for a,b in sorted({(r["incoming"],r["outgoing"]) for r in gaps if r["place"] == place}):
            selected = [r for r in gaps if (r["place"],r["incoming"],r["outgoing"]) == (place,a,b)]
            ranges = [f"{min(r[k] for r in selected)}–{max(r[k] for r in selected)}" for k in (
                "conflicting_planned","assumed_capacity_4_2p5","assumed_capacity_5_3p2")]
            text.append(f"| {a} → {b} | {' | '.join(ranges)} |")
        text += [""]
    text += ["The gap screen sums distinct conflicting route turns from the response bits.",
             "It assumes independent Poisson arrivals, releases equal arrivals and independent",
             "lane service, all uncalibrated. Multi-lane conflicts and platoons break these assumptions.",
             "Actual sustainable yield capacity is UNKNOWN. See the window discharge, link queries",
             "and blocking chains before attributing a jam to demand alone.", ""]
    (HERE / "DEMAND.md").write_text("\n".join(text))
    print("capacity screen:", len(rows), "movement rows;", len(lane_rows), "lane-subset rows")
    for place in facts["places"]:
        rs = [r for r in rows if r["place"] == place]
        print(place, "maximum optimistic workload ratios", max(r["workload_ratio_1h"] for r in rs),
              max(r["workload_ratio_5399s"] for r in rs))


def map_tables(facts, data):
    old = json.loads((OUT / "bench60.json").read_text())
    osm = json.loads((data / "osm/roads.json").read_text())
    osm_nodes = {str(e["id"]): e for e in osm["elements"] if e["type"] == "node"}
    lines = ["# Map inventory", "", "VERIFIED from v25p and bench60 network XML. MAPPED tags are quoted from",
             "the supplied OpenStreetMap source dated " + facts["osm_date"] + ".",
             "Generated controls, turn paths and exact lane lengths are ASSUMED / OUR CHOICE.",
             "Actual street timings, painted turns and priority are UNKNOWN unless quoted below.", ""]
    storage = []
    for place, f in facts["places"].items():
        lines += ["## " + place, "", "### MAPPED (OpenStreetMap): source tags", ""]
        for way, value in f["osm_ways"].items():
            lines.append(f"- Way {way}: `{json.dumps(value['tags'], ensure_ascii=False, sort_keys=True)}`")
        lines += ["", "MAPPED node tags (only named members of a merged junction are identifiable):", ""]
        ids = {part for n in f["nodes"] for part in n.replace("cluster_", "").split("_") if part.isdigit()}
        for node in sorted(ids):
            lines.append(f"- Node {node}: `{json.dumps(osm_nodes.get(node, {}).get('tags', {}), ensure_ascii=False)}`"
                         + ("; source node absent, tags UNKNOWN" if node not in osm_nodes else ""))
        lines += ["", "### VERIFIED network lanes; geometry OUR CHOICE", "",
                  "| Edge | From → to | Lanes | Lengths, m | bench60 same edge: lanes / lengths |",
                  "|---|---|---:|---|---|"]
        for edge, e in f["edges"].items():
            if edge.startswith(":"):
                continue
            previous = old["edges"].get(edge)
            old_text = (f"{len(previous['lanes'])} / " + ", ".join(l["length"] for l in previous["lanes"])) if previous else "absent"
            lengths = ", ".join(l["length"] for l in e["lanes"])
            lines.append(f"| {edge} | {e['from']} → {e['to']} | {len(e['lanes'])} | {lengths} | {old_text} |")
            if e["from"] in f["nodes"] and e["to"] in f["nodes"]:
                for lane in e["lanes"]:
                    length = float(lane["length"])
                    storage.append(dict(place=place, lane=lane["id"], length_m=length,
                                        fits_5m_car=length >= 5, assumed_standing_spaces=int((length+2.5)//7.5),
                                        status="VERIFIED lane length; ASSUMED 5m car and 2.5m gap; internal storage excluded"))
        lines += ["", "### OUR CHOICE: every lane turn and priority", "",
                  "M = priority; m = yields; O/o = major/minor when the controller is off.",
                  "Lane numbers are zero based. Via identifies the internal lane. For signals the",
                  "link index selects one character of the programme below.", "",
                  "| Incoming lane | Outgoing lane | Direction | Network state | Signal link | Via |",
                  "|---|---|---|---|---|---|"]
        for c in f["connections"]:
            if not c["from"].startswith(":"):
                lines.append(f"| {c['from']}_{c['fromLane']} | {c['to']}_{c['toLane']} | {c['dir']} | {c['state']} | {c.get('linkIndex', 'none')} | {c.get('via', '')} |")
        lines += ["", "Full request/foe bitsets and internal connections: `evidence/facts.json`.",
                  "Bits are read from the right (index zero). Response means the path yields to that path.", ""]
        if not f["lights"]:
            lines += ["No light in this model. Whether street control matches is UNKNOWN.", ""]
        for light, logic in f["lights"].items():
            lines += [f"### OUR CHOICE: {light}, {logic['type']}, programme {logic['programID']}", "",
                      "| Phase | Nominal s | Min s | Max s | State |", "|---:|---:|---:|---:|---|"]
            for i, p in enumerate(logic["phases"]):
                lines.append(f"| {i} | {p['duration']} | {p.get('minDur',p['duration'])} | {p.get('maxDur',p['duration'])} | `{p['state']}` |")
            lines += ["", "These are actuated settings, not a fixed measured cycle. Physical signals are",
                      "MAPPED only where the node tags above explicitly say `traffic_signals`.", ""]
        lines += ["### VERIFIED internal path lengths (m); boundaries OUR CHOICE", ""]
        for eid, edge in f["edges"].items():
            if eid.startswith(":"):
                lines.append(f"- {eid}: " + ", ".join(l["id"] + " = " + l["length"] for l in edge["lanes"]))
        lines += [""]
    (HERE / "MAP.md").write_text("\n".join(lines) + "\n")
    write_csv(OUT / "storage.csv", storage)


def lane_paths(facts):
    paths = json.loads((OUT / "isolation_paths.json").read_text())
    rows = []
    for place, records in paths.items():
        f = facts["places"][place]
        for record in records:
            route = record["edges"]
            transitions = [[c for c in f["connections"] if (c["from"],c["to"]) == pair]
                           for pair in zip(route,route[1:])]
            for lane in sorted({c["fromLane"] for c in transitions[0]}):
                available, failure = {lane}, None
                for index, cs in enumerate(transitions):
                    reachable = {c["toLane"] for c in cs if c["fromLane"] in available}
                    if not reachable:
                        failure = dict(edge=route[index], incoming_lanes=sorted(available),
                                       required_lanes=sorted({c["fromLane"] for c in cs}),
                                       lengths=[l["length"] for l in f["edges"][route[index]]["lanes"]])
                        break
                    available = reachable
                rows.append(dict(place=place, edges=route, entry_lane=lane, needs_lane_change=failure is not None,
                                 first_mismatch=failure, visits=record["visits"],
                                 status="VERIFIED network reachability; a mismatch is not proof a lane change is impossible"))
    write_json(OUT / "lane_paths.json", rows)
    print("lane paths:",len(rows),"entry-lane variants;",sum(r["needs_lane_change"] for r in rows),"require a lane change")


def frames(path):
    with gzip.open(path, "rt") as stream:
        for line in stream:
            yield json.loads(line)


def chain(cars, root, routes):
    """Candidates with their evidence, without declaring all foes blockers."""
    result, todo, seen = [], [root], set()
    while todo and len(seen) < 12:
        v = todo.pop(0)
        if v in seen:
            continue
        seen.add(v)
        car = cars.get(v)
        if car is None:
            result.append(dict(vehicle=v, status="outside recorded area"))
            continue
        r = dict(vehicle=v, **car)
        route = routes.get(v, {}).get("edges", [])
        r["next_edges"] = route[max(0,car["route_index"]):car["route_index"]+4]
        r["route_context"] = route[max(0,car["route_index"]-2):car["route_index"]+4]
        candidates = []
        leader = car.get("leader")
        if leader and leader[0] and leader[1] < 10:
            candidates.append(dict(vehicle=leader[0], kind="near leader", gap=leader[1]))
        for foe in car.get("foes", []):
            other = cars.get(foe[0], {})
            occupies_crossing = foe[2] <= 0 <= foe[4]
            if foe[0] != v and foe[4] >= 0 and (foe[7] or occupies_crossing) and other.get("speed", 99) < .1:
                candidates.append(dict(vehicle=foe[0], kind="stationary response foe" if foe[7] else "stationary crossing occupant",
                                       ego_dist=foe[1], foe_dist=foe[2], foe_exit_dist=foe[4],
                                       ego_response=foe[7], foe_response=foe[8]))
        # A neighbouring car can report the same conflict from the other side.
        named = {c["vehicle"] for c in candidates}
        for other, state in cars.items():
            if other == v or other in named or state["speed"] >= .1:
                continue
            for foe in state.get("foes", []):
                if foe[0] == v and foe[8] and abs(foe[1]) < 10 and foe[3] >= 0:
                    candidates.append(dict(vehicle=other, kind="reverse query: this car yields to neighbour",
                                           ego_dist=foe[2], foe_dist=foe[1], neighbour_exit_dist=foe[3]))
                    break
        r["candidate_dependencies"] = candidates
        result.append(r)
        todo.extend(c["vehicle"] for c in candidates if c["vehicle"] not in seen)
    return result


def summarize_replay(folder, windows, facts):
    validation = json.loads((folder / "validation.json").read_text())
    if not validation["passed"]:
        raise ValueError("Unvalidated replay")
    routes, snapshots = {}, []
    for frame in frames(folder / "trace.jsonl.gz"):
        if frame.get("kind") == "route":
            routes[frame["vehicle"]] = frame
        else:
            snapshots.append(frame)
    summaries = []
    for w in windows:
        place = w["place"]
        f = facts["places"][place]
        group = set(f["nodes"])
        selected = [s for s in snapshots if place in s["places"] and w["start"] <= s["time"] <= w["stop"]]
        persistent, discharge, previous, phase_seconds = {}, Counter(), {}, Counter()
        episodes = {}
        maximum_queue = 0
        for snap in selected:
            t = snap["time"]
            local = {v: c for v, c in snap["cars"].items() if lane_node(c["lane"], f["edges"]) in group}
            maximum_queue = max(maximum_queue, sum(c["wait"] >= 20 for c in local.values()))
            for v, c in local.items():
                if c["wait"] >= 20 and v not in persistent:
                    persistent[v] = dict(vehicle=v, onset=t-c["wait"], observed=t, lane=c["lane"],
                                         left_censored=t-c["wait"] < w["start"])
                if c["wait"] >= 20:
                    key = v, t-c["wait"]
                    if key not in episodes:
                        episodes[key] = dict(vehicle=v, onset=key[1], max_wait=c["wait"], lane=c["lane"],
                                             left_censored=key[1] < w["start"])
                    episodes[key]["max_wait"] = max(episodes[key]["max_wait"],c["wait"])
            for light, state in snap["lights"].items():
                if light in f["lights"]:
                    phase_seconds[light, state] += 1
            lifted = {e["vehicle"] for e in validation["actual_events"] if t-1 <= e["time"] < t}
            for v, c in snap["cars"].items():
                old = previous.get(v)
                if old and v not in lifted and c["route_index"] > old["route_index"]:
                    route = routes[v]["edges"]
                    for i in range(old["route_index"], c["route_index"]):
                        pair = route[i], route[i+1]
                        if f["edges"].get(pair[0], {}).get("to") in group:
                            discharge[pair] += 1
            previous = snap["cars"]
        # Root is the first actual lift at a named junction, not a nearby symptom.
        lifts = [e for e in validation["actual_events"] if lane_node(e["lane"], f["edges"]) in group
                 and w["start"] <= e["time"] < w["stop"]]
        root = lifts[0] if lifts else None
        long_stops = sorted((e for e in episodes.values() if e["max_wait"] >= 100), key=lambda e: (e["onset"],e["vehicle"]))
        first = sorted(persistent.values(), key=lambda c: (c["onset"], c["vehicle"]))
        samples = []
        link_counts, conflicting_seen = Counter(), Counter()
        if root:
            for episode in long_stops[:2]:
                v = episode["vehicle"]
                possible = [s for s in selected if v in s["cars"] and "foes" in s["cars"][v]
                            and abs(s["time"]-s["cars"][v]["wait"]-episode["onset"]) < .01]
                if possible:
                    snap = possible[0]
                    samples.append(dict(time=snap["time"], first_long_stop=True, lights=snap["lights"],
                                        chain=chain(snap["cars"],v,routes)))
            for snap in selected:
                c = snap["cars"].get(root["vehicle"])
                if c is None or c["wait"] < 20:
                    continue
                route = routes[root["vehicle"]]["edges"]
                i = c["route_index"]
                if i+1 >= len(route):
                    continue
                pair = route[i], route[i+1]
                cs = [conn for conn in f["connections"] if (conn["from"],conn["to"]) == pair
                      and c["lane"] == conn["from"]+"_"+conn["fromLane"]]
                for link in snap["links"].get(c["lane"], []):
                    if any(link[0] == conn["to"]+"_"+conn["toLane"] for conn in cs):
                        link_counts[str((link[1],link[2],link[3],link[5]))] += 1
                conflicts = set.union(*(responding_movements(f, conn) for conn in cs)) if cs else set()
                for other, state in snap["cars"].items():
                    r = routes[other]["edges"]
                    index = state["route_index"]
                    if index+1 < len(r) and (r[index], r[index+1]) in conflicts:
                        conflicting_seen[other] += 1
            for offset in (290, 250, 200, 100, 5):
                target = root["time"]-offset
                candidates = [s for s in selected if abs(s["time"]-target) <= 3 and root["vehicle"] in s["cars"]
                              and "foes" in s["cars"][root["vehicle"]]]
                if candidates:
                    snap = min(candidates, key=lambda s: abs(s["time"]-target))
                    samples.append(dict(time=snap["time"], lights=snap["lights"],
                                        chain=chain(snap["cars"], root["vehicle"], routes)))
        # Also inspect the earliest persistent stop before a lift is known.
        if first:
            v = first[0]["vehicle"]
            candidates = [s for s in selected if v in s["cars"] and "foes" in s["cars"][v]]
            if candidates:
                snap = candidates[0]
                samples.insert(0,dict(time=snap["time"], first_persistent=True, lights=snap["lights"],
                                      chain=chain(snap["cars"], v, routes)))
        summaries.append(dict(**w, first_lift=root, persistent_stops=first[:12], max_waiting20=maximum_queue,
                              long_stops=long_stops[:12],
                              discharge=[dict(incoming=a, outgoing=b, passed=n) for (a,b), n in sorted(discharge.items())],
                              light_seconds=[dict(light=l, state=s, seconds=n) for (l,s),n in sorted(phase_seconds.items())],
                              requested_link_samples=dict(link_counts),
                              distinct_cars_on_conflicting_route_segments=len(conflicting_seen),
                              samples=samples, validation=dict(events=validation["actual"], passed=True, empty_prefix=validation["empty_prefix"])))
    return summaries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--static-only", action="store_true")
    args = parser.parse_args()
    facts = json.loads((OUT / "facts.json").read_text())
    map_tables(facts, args.data)
    capacity(facts)
    lane_paths(facts)
    if args.static_only:
        return
    cases = json.loads((OUT / "cases.json").read_text())
    summaries = []
    for rid in sorted({c["id"] for c in cases}):
        folder = OUT / "replays" / rid.replace("/", "_")
        summaries.extend(summarize_replay(folder, [c for c in cases if c["id"] == rid], facts))
    write_json(OUT / "window_summary.json", summaries)
    lines = ["# Recorded windows", "", "VERIFIED SOFTWARE TEST observations from validated unchanged-map prefixes.",
             "Each place has three bad and three zero-lift source mornings. Good means zero",
             "lifts over the full supplied morning, not zero delay in this short recording.",
             "Continuous stops of 20 s are recorded; 100 s is an ASSUMED extra summary filter.",
             "An onset marked censored was already in progress when recording began.",
             "Dependency arrows are candidates from SUMO queries (ASSUMED interpretation),",
             "not a claim that every conflicting car actually prevents motion.",
             "Times can differ from stop onset by one simulation step (1 s).", ""]
    for place in facts["places"]:
        lines += ["## " + place, "", "| Role / morning | Window, s | First lift in named group | First 100 s stop: car / onset | Max cars waiting 20 s |",
                  "|---|---|---|---|---:|"]
        for w in sorted((w for w in summaries if w["place"] == place),key=lambda w:(w["role"],w["id"])):
            lift = w["first_lift"]
            first = w["long_stops"][:1]
            lift_text = f"{lift['vehicle']} / {lift['time']} / {lift['reason']}" if lift else "none"
            first_text = f"{first[0]['vehicle']} / {first[0]['onset']}" + (" (censored)" if first[0]['left_censored'] else "") if first else "none"
            lines.append(f"| {w['role']} {w['id']} | {w['start']}–{w['stop']} | {lift_text} | {first_text} | {w['max_waiting20']} |")
        for w in sorted((w for w in summaries if w["place"] == place),key=lambda w:(w["role"],w["id"])):
            lines += ["",f"### {w['role']} {w['id']}","",f"Paired with {w['paired']}. Full route demand matches: {w.get('same_demand','bad reference')}.",
                      f"Replay validation: {w['validation']['events']} equal city-wide lift events; empty prefix = {w['validation']['empty_prefix']}."]
            if w["persistent_stops"]:
                first = w["persistent_stops"][0]
                lines += [f"First observed 20 s stop: {first['vehicle']}, onset {first['onset']}, lane {first['lane']}, censored = {first['left_censored']}."]
            lines += ["", "Actual completed movement observations in this window (boundary arrivals can be missed):", ""]
            for r in w["discharge"]:
                lines.append(f"- {r['incoming']} → {r['outgoing']}: {r['passed']}")
            lines += ["", "Requested-link query counts, `(priority, open at limit speed, foe present, state)`:",
                      "`"+json.dumps(w["requested_link_samples"])+"`", ""]
            for s in w["samples"]:
                lines += [f"At {s['time']} s" + (" (first persistent stop)" if s.get("first_persistent") else "") + ":", ""]
                for c in s["chain"][:8]:
                    if "lane" not in c:
                        lines.append(f"- {c['vehicle']}: outside recorded area; further dependency UNKNOWN.")
                        continue
                    deps = "; ".join(f"{d['kind']} → {d['vehicle']}" for d in c["candidate_dependencies"][:4]) or "no candidate from these queries"
                    light = c.get("tls", [])[:1]
                    lines.append(f"- {c['vehicle']}: {c['lane']}, position {c['pos']:.2f} m, wait {c['wait']} s; {deps}; next light {light}.")
                lines += [""]
            if not w["samples"]:
                lines += ["No waiting-car query sample in this window.", ""]
    (HERE / "WINDOWS.md").write_text("\n".join(lines)+"\n")
    print("validated windows summarized:", len(summaries))


if __name__ == "__main__":
    main()
