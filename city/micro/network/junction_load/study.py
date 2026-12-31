"""Read-only study: at which junctions do the planned trips want more than any light plan could pass?

  python study.py --net net.xml.gz --routes trips_100.rou.xml --static static.pkl
                  --noloops routes_without_detours.rou.xml --out FOLDER      (one command)

Reads the frozen city files only. Changes nothing in the city model. No counts are read.
"""
import argparse
import collections
import csv
import json
import math
import pickle
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

import capacity

sys.path.append("/usr/local/lib/python3.13/site-packages/sumo/tools")
import sumolib                                                                  # noqa: E402

LOST_S, CYCLE_S = 4.0, 120.0      # ASSUMED: 4 s lost per phase, 120 s light cycle
SAT = 1800.0                      # ASSUMED textbook: cars per hour of green per lane
GENTLE = dict(gap=4.0, follow=2.5, share_ring=True)      # roundabout, generous: circulating split over ring lanes
STRICT = dict(gap=5.0, follow=3.2, share_ring=False)     # roundabout, strict: all circulating in one stream
WINDOW_S = 3600.0
MAIN_TYPES = {"highway." + t + end for t in ("motorway", "trunk", "primary", "secondary", "tertiary")
              for end in ("", "_link")}            # main roads and their slip roads (ASSUMED meaning of "main")
SAME_PLACE = 80.0                 # ASSUMED: junction pieces this close (metres) are one place


# ------------------------------------------------------------------ reading

def read_routes(path, trips=None):
    """Read the planned paths and optionally collect the identity of each trip."""
    out = []
    if trips is None:
        trips = {}
    for _, el in ET.iterparse(path):
        if el.tag in ("trip", "flow"):
            raise ValueError(f"expected planned vehicles, found {el.tag}")
        if el.tag == "vehicle":
            name = el.get("id")
            if not name or name in trips:
                raise ValueError(f"missing or duplicate trip ID {name!r}")
            depart = float(el.attrib["depart"])
            route = el.find("route")
            edges = route.get("edges", "").split() if route is not None else []
            if not edges or not math.isfinite(depart) or depart < 0:
                raise ValueError(f"missing route or invalid departure for {name}")
            trips[name] = (depart, edges[0], edges[-1])
            out.append((depart, edges))
            el.clear()
    if not out:
        raise ValueError("no planned vehicles")
    return out


def paired_routes(planned, cleaned):
    before, after = {}, {}
    routes = read_routes(planned, before)
    clean = read_routes(cleaned, after)
    if before != after:
        raise ValueError("detour comparison requires identical trip IDs, departures and endpoints")
    return routes, clean


class Map:
    def __init__(self, net_path):
        self.net = sumolib.net.readNet(str(net_path), withInternal=False)
        self.lanes = {e.getID(): e.getLaneNumber() for e in self.net.getEdges()}
        self.name = {e.getID(): e.getName() for e in self.net.getEdges()}
        self.main = {e.getID(): e.getType() in MAIN_TYPES for e in self.net.getEdges()}
        self.heading = {}                                # direction of travel where the road ends
        for e in self.net.getEdges():
            (x1, y1), (x2, y2) = e.getShape()[-2:]
            self.heading[e.getID()] = math.atan2(y2 - y1, x2 - x1)
        self.to_node = {e.getID(): e.getToNode().getID() for e in self.net.getEdges()}
        self.connections = {(e.getID(), b.getID()) for e in self.net.getEdges() for b in e.getOutgoing()}
        self.roundabouts = []
        for _, el in ET.iterparse(__import__("gzip").open(net_path) if str(net_path).endswith(".gz") else net_path):
            if el.tag == "roundabout":
                self.roundabouts.append((el.get("nodes").split(), set(el.get("edges").split())))
                el.clear()
        self.ring_node = {n: k for k, (nodes, _) in enumerate(self.roundabouts) for n in nodes}

    def where(self, node_id):
        lon, lat = self.net.convertXY2LonLat(*self.net.getNode(node_id).getCoord())
        return round(lat, 5), round(lon, 5)

    def streets(self, edges):
        names = [self.name[e] for e in edges if self.name.get(e) and not self.name[e].isdigit()]
        return " / ".join(n for n, _ in collections.Counter(names).most_common(3))

    def turns(self, node_id):
        """(road in, road out) -> (lane numbers drawn for this turn, its conflict numbers in the junction,
        is it a left turn)."""
        node = self.net.getNode(node_id)
        out = {}
        for e in node.getIncoming():
            for to, conns in e.getOutgoing().items():
                lanes = {c.getFromLane().getIndex() for c in conns}
                links = [node.getLinkIndex(c) for c in conns]
                out[(e.getID(), to.getID())] = (lanes, [i for i in links if i >= 0], conns[0].getDirection() == "l")
        return out

    def foes(self, node_id, links_a, links_b):
        node = self.net.getNode(node_id)
        return any(node.areFoes(i, j) or node.areFoes(j, i) for i in links_a for j in links_b)

    def opposite(self, a, b):
        """Do roads a and b arrive from roughly opposite sides (within 45 degrees, ASSUMED)?"""
        return math.cos(self.heading[a] - self.heading[b]) < -math.cos(math.pi / 4)


# ------------------------------------------------------------------ counting cars

def passes(routes, times):
    """node -> list of (arrival second, road in, road out, trip starts here, trip ends here, trip number)."""
    def build(m):
        out = collections.defaultdict(list)
        connections = getattr(m, "connections", None)
        for number, (depart, edges) in enumerate(routes):
            t = depart
            for k, (a, b) in enumerate(zip(edges, edges[1:])):
                if connections is not None and (a, b) not in connections:
                    raise ValueError(f"trip {number} uses a missing turn {a} to {b}")
                t += times[a] if times else 0.0
                out[m.to_node[a]].append((t, a, b, k == 0, k + 2 == len(edges), number))
        return out
    return build


def busiest_window(rows):
    """The start of the 60 minutes in which the most cars arrive."""
    t = np.sort([r[0] for r in rows])
    # Sliding the start to the first arrival never loses a car. First maximum wins ties.
    counts = np.searchsorted(t, t + WINDOW_S) - np.arange(len(t))
    return t[np.argmax(counts)]


def flows_at(rows, peak=False, scale=1.0, drop_local=False):
    """(road in, road out) -> cars per hour."""
    if peak and rows:
        t0 = busiest_window(rows)
        rows = [r for r in rows if t0 <= r[0] < t0 + WINDOW_S]
    if drop_local:                                   # without trips that start or end right at this junction
        rows = [r for r in rows if not (r[3] or r[4])]
    out = collections.Counter((r[1], r[2]) for r in rows)
    return {k: v * scale for k, v in out.items()}


# ------------------------------------------------------------------ one junction

def build_junction(m, node_id, flows, any_lane, share=True, extra_lane=0):
    """Returns (Junction, what kind of conflict, are two conflicting approaches main roads)."""
    turns = m.turns(node_id)
    movements, links, left = [], [], []
    for (a, b), flow in sorted(flows.items()):
        if flow <= 0:
            continue
        if (a, b) not in turns:
            raise ValueError(f"{node_id}: missing turn {a} to {b} for {flow} cars/h")
        lanes, idx, is_left = turns[(a, b)]
        movements.append({"from": a, "to": b, "flow": flow, "lanes": set(lanes)})
        links.append(idx)
        left.append(is_left)
    crossing, kind, main = set(), "", False
    for i in range(len(movements)):
        for j in range(i + 1, len(movements)):
            x, y = movements[i], movements[j]
            if x["from"] != y["from"] and m.foes(node_id, links[i], links[j]):
                if left[i] and left[j] and m.opposite(x["from"], y["from"]):
                    continue                           # generous: opposing left turns pass each other
                main = main or (m.main[x["from"]] and m.main[y["from"]])
                if x["to"] == y["to"]:                 # merging into one road is limited by its lanes instead
                    kind = kind or "merge"
                else:
                    kind = "crossing"
                    if share:
                        crossing.add((i, j))
    lanes_in = {v["from"]: m.lanes[v["from"]] + extra_lane for v in movements}
    lanes_out = {v["to"]: m.lanes[v["to"]] + extra_lane for v in movements}
    if extra_lane and not any_lane:
        for v in movements:                            # the added lane serves every turn
            v["lanes"].add(m.lanes[v["from"]])
    return capacity.Junction(movements, crossing, lanes_in, lanes_out, any_lane), kind, main


def junction_result(m, node_id, flows, sat=SAT, lost=False, any_lane=True, share=True, extra_lane=0):
    j, kind, main = build_junction(m, node_id, flows, any_lane, share, extra_lane)
    if not kind:
        return None
    total = sum(v["flow"] for v in j.mov)
    usable = 1.0 - (capacity.lost_share(j.k, LOST_S, CYCLE_S) if lost else 0.0)
    ratio = j.needed_time(sat) / usable
    excess = total - j.most_served(sat, usable) if ratio > 1 + 1e-9 else 0.0
    return dict(ratio=ratio, excess=excess, total=total, phases=j.k, kind=kind, main=main)


# ------------------------------------------------------------------ roundabouts

def roundabout_results(m, passes_by_node, routes, how, peak=False, scale=1.0, drop_local=False,
                       throttle=True, extra_lane=0, share=True):
    """One result per roundabout: its entries, cars wanting in, cars in front of them, what can get in."""
    results = []
    for k, (nodes, ring) in enumerate(m.roundabouts):
        rows = [r for n in nodes for r in passes_by_node.get(n, [])]
        if not rows:
            results.append(None)
            continue
        if peak:
            t0 = busiest_window(rows)
        # Each node's rows follow route order within a trip, even when arrival times tie.
        sources = collections.defaultdict(collections.deque)
        for trip in {r[5] for r in rows if r[1] in ring and r[2] in ring}:
            entry = None
            edges = routes[trip][1]
            for a, b in zip(edges, edges[1:]):
                if b not in ring:
                    entry = None
                elif a not in ring:
                    entry = (m.to_node[a], a)
                else:
                    sources[trip, m.to_node[a]].append(entry)
        entries, ring_flow = collections.Counter(), collections.defaultdict(collections.Counter)
        for n in nodes:
            for t, a, b, first, last, trip in passes_by_node.get(n, []):
                if a in ring and b in ring:
                    source = sources[trip, n].popleft()
                if peak and not t0 <= t < t0 + WINDOW_S:
                    continue
                if drop_local and (first or last):
                    continue
                if a not in ring and b in ring:
                    entries[(n, a)] += scale
                elif a in ring and b in ring:           # passes in front of whoever wants in at this point
                    ring_flow[n][source] += scale
        served = {e: 1.0 for e in entries}              # part of each entry's cars that gets in
        for _ in range(60):
            out, new = {}, {}
            for (n, a), want in entries.items():
                circ = sum(v * (served.get(src, 1.0) if throttle else 1.0) for src, v in ring_flow[n].items()) \
                    if share else 0.0
                ring_lanes = max(m.lanes[e] for e in ring if m.to_node[e] == n) + extra_lane
                lanes = m.lanes[a] + extra_lane
                c = capacity.entry_capacity(circ / ring_lanes if how["share_ring"] else circ, lanes,
                                            how["gap"], how["follow"])
                out[(n, a)] = dict(want=want, circulating=circ, can=c, lanes=lanes, road=a)
                new[(n, a)] = min(1.0, c / want)
            step = max((abs(new[e] - served[e]) for e in served), default=0.0)
            served = {e: 0.5 * served[e] + 0.5 * new[e] for e in served}
            if step < 1e-4 or not throttle:
                break
        ratio = max((v["want"] / v["can"] for v in out.values()), default=0.0)
        results.append(dict(ratio=ratio, excess=sum(max(0.0, v["want"] - v["can"]) for v in out.values()),
                            total=sum(entries.values()), entries=out, nodes=nodes, kind="roundabout",
                            main=sum(m.main[v["road"]] for v in out.values()) >= 2))
    return results


# ------------------------------------------------------------------ the whole city under one set of assumptions

def city(m, by_node, routes, *, peak=False, scale=1.0, drop_local=False, sat=SAT, lost=False, any_lane=True,
         share=True, extra_lane=0, how=GENTLE, throttle=True):
    """key -> result, for every junction (node id) with crossing or merging roads, and every roundabout
    ("ring0"...). Roundabouts use their own formula (their lost time is in the follow-up gap)."""
    out = {}
    for node_id, rows in by_node.items():
        if node_id in m.ring_node or len({r[1] for r in rows}) < 2:
            continue
        flows = flows_at(rows, peak, scale, drop_local)
        r = junction_result(m, node_id, flows, sat, lost, any_lane, share, extra_lane)
        if r:
            out[node_id] = r
    for k, r in enumerate(roundabout_results(m, by_node, routes, how, peak, scale, drop_local, throttle,
                                             extra_lane, share)):
        if r:
            out[f"ring{k}"] = r
    return out


def position(m, key):
    nodes = m.roundabouts[int(key[4:])][0] if key.startswith("ring") else [key]
    return np.mean([m.net.getNode(n).getCoord() for n in nodes], axis=0)


def places(m, result, keys, extra=()):
    """Join junction pieces that are close together: [[keys], ...], the largest excess first in each."""
    groups = []
    order = sorted(keys, key=lambda k: (-result[k]["excess"], -result[k]["ratio"], k))
    for key in order + sorted(extra):
        xy = position(m, key)
        for g in groups:
            if np.hypot(*(xy - g[0])) <= SAME_PLACE:
                g[1].append(key)
                break
        else:
            groups.append((xy, [key]))
    return [g[1] for g in groups]


def summary(m, everything, routes, groups=None):
    """The headline numbers of one set of assumptions (junctions where main roads conflict)."""
    result = {k: v for k, v in everything.items() if v["main"]}
    if groups is None:
        groups = places(m, result, result)
    membership = collections.Counter(key for group in groups for key in group)
    if any(membership[key] != 1 for key in result):
        raise ValueError("each main junction must belong to exactly one place")
    active = [set(g).intersection(result) for g in groups]
    out = {"junctions": len(result), "places": sum(bool(g) for g in active)}
    for limit in (1.0, 1.2, 1.5):
        over = {k for k, v in result.items() if v["ratio"] > limit + 1e-9}
        nodes = {k for k in over if not k.startswith("ring")}
        rings = [set(m.roundabouts[int(k[4:])][1]) for k in over if k.startswith("ring")]
        trips = sum(1 for _, edges in routes
                    if any(m.to_node[a] in nodes for a in edges[:-1])
                    or any(b in ring and a not in ring for ring in rings for a, b in zip(edges, edges[1:])))
        out[f"over_{limit}"] = len(over)
        out[f"places_{limit}"] = sum(bool(g & over) for g in active)
        out[f"trips_{limit}"] = round(trips / len(routes), 4)
    out["excess"] = round(sum(v["excess"] for v in result.values()))
    out["excess_by_place"] = round(sum(max(result[k]["excess"] for k in g) for g in active if g))
    out["excess_crossing"] = round(sum(v["excess"] for v in result.values() if v["kind"] == "crossing"))
    out["excess_merge"] = round(sum(v["excess"] for v in result.values() if v["kind"] == "merge"))
    out["excess_roundabout"] = round(sum(v["excess"] for v in result.values() if v["kind"] == "roundabout"))
    out["other_junctions_over_1"] = sum(1 for v in everything.values() if not v["main"] and v["ratio"] > 1 + 1e-9)
    return out


def main(argv=None):
    p = argparse.ArgumentParser()
    for name in ("net", "routes", "static", "noloops", "out"):
        p.add_argument("--" + name, required=True)
    a = p.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    m = Map(a.net)
    static = pickle.load(open(a.static, "rb"))           # the frozen static model's own loads and capacities
    times = dict(zip(static["ids"], static["t"]))
    routes, clean = paired_routes(a.routes, a.noloops)
    base_nodes = passes(routes, times)(m)
    clean_nodes = passes(clean, times)(m)

    variants = {                                         # name -> (passes, routes, settings)
        "generous": (base_nodes, routes, {}),
        "4 s lost per phase": (base_nodes, routes, dict(lost=True)),
        "1500 per lane": (base_nodes, routes, dict(sat=1500)),
        "2000 per lane": (base_nodes, routes, dict(sat=2000)),
        "lanes as drawn": (base_nodes, routes, dict(any_lane=False)),
        "strict (drawn lanes, lost time, strict ring)": (base_nodes, routes,
                                                         dict(any_lane=False, lost=True, how=STRICT)),
        "rings at wanted circulating": (base_nodes, routes, dict(throttle=False)),
        "detours removed": (clean_nodes, clean, {}),
        "no sharing between crossing roads": (base_nodes, routes, dict(share=False)),
        "departures over 75 min": (base_nodes, routes, dict(scale=1 / 1.25)),
        "departures over 90 min": (base_nodes, routes, dict(scale=1 / 1.5)),
        "departures over 120 min": (base_nodes, routes, dict(scale=1 / 2)),
        "busiest hour of arrivals": (base_nodes, routes, dict(peak=True)),
        "without trips ending next to it": (base_nodes, routes, dict(drop_local=True)),
        "one more lane everywhere": (base_nodes, routes, dict(extra_lane=1)),
        "detours removed + busiest hour": (clean_nodes, clean, dict(peak=True)),
    }
    results, table = {}, {}
    for name, (by_node, used, settings) in variants.items():
        results[name] = city(m, by_node, used, **settings)
    base = {k: r for k, r in results["generous"].items() if r["main"]}
    all_keys = {k for result in results.values() for k, r in result.items() if r["main"]}
    groups = places(m, base, base, all_keys - base.keys())
    for name, (_, used, _) in variants.items():
        table[name] = summary(m, results[name], used, groups)
        print(f"{name:45s} {table[name]}", flush=True)

    # does the static model itself see a problem at these junctions?
    v, cap = dict(zip(static["ids"], static["v"])), dict(zip(static["ids"], static["cap"]))
    over = [k for k, r in base.items() if r["ratio"] > 1 and not k.startswith("ring")]
    quiet = [k for k in over if all(v[x[1]] <= cap[x[1]] for x in base_nodes[k])]
    planned = collections.Counter(e for _, edges in routes for e in edges)
    ids = static["ids"]
    facts = dict(
        trips=len(routes),
        junctions_over_1_where_model_sees_every_approach_under_capacity=[len(quiet), len(over)],
        roads_over_own_capacity_in_static_model=int(sum(static["v"] > static["cap"])),
        route_counts_vs_static_loads_correlation=round(float(np.corrcoef(
            [planned[e] for e in ids], static["v"])[0, 1]), 4),
        mean_static_trip_seconds=round(float(static["on_road"].mean())),
        road_pieces_over_1900_planned_cars_per_lane=sum(1 for e in ids if planned[e] / m.lanes[e] > 1900),
        most_planned_cars_per_lane_on_a_road_into_a_light=round(max(
            planned[e] / m.lanes[e] for e in ids
            if m.net.getNode(m.to_node[e]).getType().startswith("traffic_light"))))
    ends = collections.Counter()
    for _, edges in routes:
        ends[edges[0]] += 1
        ends[edges[-1]] += 1
    ordered = [n for _, n in ends.most_common()]
    facts["roads_with_any_trip_end"] = len(ordered)
    facts["share_of_trip_ends_on_busiest_5pct_of_those"] = round(sum(ordered[:len(ordered) // 20]) / sum(ordered), 3)
    print(json.dumps(facts, indent=1))

    rows = []
    after = {k: r for k, r in results["detours removed"].items() if r["main"]}
    for key in sorted(set(after) - set(base)):          # conflicts that exist only without the detours
        if after[key]["excess"] > 0:
            print("only without detours:", key, m.where(key), after[key])
    for key, r in base.items():
        if key.startswith("ring"):
            nodes, ring = m.roundabouts[int(key[4:])]
            roads = [e["road"] for e in r["entries"].values()]
            node, control = nodes[0], "roundabout"
        else:
            roads = [x[1] for x in base_nodes[key]] + [x[2] for x in base_nodes[key]]
            node, control = key, m.net.getNode(key).getType().replace("traffic_light", "light")
        lat, lon = m.where(node)
        row = dict(key=key, place=0, control=control, conflict=r["kind"], lat=lat, lon=lon,
                   streets=m.streets(sorted(set(roads))), wanted=round(r["total"]), excess=round(r["excess"]))
        row["excess without detours"] = round(after[key]["excess"]) if key in after else 0
        for name in variants:
            other = results[name].get(key)
            row[name] = round(other["ratio"], 2) if other else ""
        rows.append(row)
    rows.sort(key=lambda x: (-base[x["key"]]["excess"], -base[x["key"]]["ratio"], x["key"]))
    for row in rows:                             # what the static model itself says about the worst road in
        if row["key"].startswith("ring"):
            roads = [e["road"] for e in base[row["key"]]["entries"].values()]
        else:
            roads = [x[1] for x in base_nodes[row["key"]]]
        row["static model worst road"] = round(max(v[e] / cap[e] for e in roads), 2)
    number = {key: n for n, group in enumerate(groups, 1) for key in group}
    for row in rows:
        row["place"] = number[row["key"]]
    with open(out / "junctions.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    top = list({row["place"]: row for row in reversed(rows)}.values())      # the worst piece of each place
    top.sort(key=lambda x: (-x["excess"], -x["generous"]))
    with open(out / "top30.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(top[:30])
    with open(out / "summary.json", "w") as f:
        json.dump(dict(variants=table, facts=facts), f, indent=1)

    rings = {}
    for k, r in enumerate(results["generous"].get(f"ring{i}") for i in range(len(m.roundabouts))):
        if r:
            strict = results["strict (drawn lanes, lost time, strict ring)"][f"ring{k}"]
            rings[k] = dict(where=m.where(r["nodes"][0]), entries=[
                dict(road=e["road"], street=m.name[e["road"]], lanes=e["lanes"], wanted=round(e["want"]),
                     circulating=round(e["circulating"]), can_generous=round(e["can"]),
                     can_strict=round(strict["entries"][key]["can"]))
                for key, e in r["entries"].items()])
    with open(out / "roundabouts.json", "w") as f:
        json.dump(rings, f, indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
