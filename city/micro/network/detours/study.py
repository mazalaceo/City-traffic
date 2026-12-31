"""Attribute the largest independent saving per trip. All comparisons are SOFTWARE TESTS."""
from collections import Counter, defaultdict
import csv
import math
from pathlib import Path
import pickle
import re
import resource
import sys

import pyproj
from scipy.spatial import cKDTree

from check import read_paths
from evidence import Evidence
from moves import Candidates, reroute, connector, observed
from network import Router
from split import split, PARTS

CAUSES = ("MAPPED", "OUR CHOICE", "UNKNOWN")


def site(net, evidence, move):
    a, b = net.edges[move.a], net.edges[move.b]
    near = net.edges[move.near] if move.near >= 0 else None
    cause, reason = evidence.classify(a, b, near)
    if cause == "MAPPED" and not reason.startswith("restriction "):
        if not evidence.confirm_pair(a, b, near, move):
            cause, reason = "UNKNOWN", "oneway tags but original way geometry not confirmed"
    nodes = re.findall(r"\d+", a.end+" "+b.start)
    rules = {key for node in nodes for _, _, _, key in evidence.rules.get(node, ())}
    return dict(kind=move.kind, cause=cause, reason=reason,
                nearby_layout=evidence.divided(a.end, b.start),
                relations_at_nodes=" ".join(sorted(rules)),
                incoming=a.id, outgoing=b.id, near=near.id if near else "",
                node_in=a.end, node_out=b.start,
                way_in=a.way if a.way in evidence.ways else "",
                way_out=b.way if b.way in evidence.ways else "",
                way_near=near.way if near and near.way in evidence.ways else "",
                tags_in=evidence.describe(a), tags_out=evidence.describe(b),
                tags_near=evidence.describe(near) if near else "",
                unused_tail_m=move.skip_a, unused_head_m=move.skip_b,
                connector_m=round(connector(net, move), 2))


def best_move(router, candidates, trip, counts, supplied=None):
    best = None
    for move in candidates.find(trip[0]):
        counts[move.kind] += 1
        result = reroute(router, trip, move)
        if result is not None:
            counts["positive"] += 1
            if supplied and supplied[0] != trip[0] and not observed(router.net, supplied[0], move):
                counts["not on supplied route"] += 1
                continue
            if best is None or result[0] > best[1][0]:
                best = move, result
    return best


def grouped(rows, info):
    """The same physical connection can be approached in different ways."""
    groups = defaultdict(list)
    for m in rows:
        groups[m.a, m.b, m.skip_a, m.skip_b].append(m)
    combined = []
    for moves in groups.values():
        m = moves[0]
        details = dict(info[m])
        for field in ("kind", "cause", "reason", "near", "way_near", "tags_near"):
            details[field] = " | ".join(sorted({info[t][field] for t in moves if info[t][field]}))
        amounts = Counter()
        for t in moves:
            amounts[info[t]["cause"]] += rows[t][0]
        for c in CAUSES:
            details[c + "_km"] = round(amounts[c]/1000, 6)
        count = sum(rows[t][1] for t in moves)
        seconds = sum(rows[t][2] for t in moves)
        combined.append((sum(amounts.values()), m, count, seconds, rows[m][3], details))
    return sorted(combined, key=lambda x: -x[0])


def places(out, net, location, info, rows, evidence):
    proj = pyproj.Proj(location["projParameter"])
    dx, dy = map(float, location["netOffset"].split(","))
    nodes = list(evidence.nodes)
    xs, ys = proj([evidence.nodes[n]["lon"] for n in nodes],
                  [evidence.nodes[n]["lat"] for n in nodes])
    tree = cKDTree(list(zip(xs, ys)))
    with (out / "places.csv").open("w", newline="") as file:
        ranked = grouped(rows, info)
        print("distinct connections", len(ranked))
        for rank, (total, m, count, seconds, sample, details) in enumerate(ranked, 1):
            a = net.edges[m.a]
            x, y = a.point(a.length-m.skip_a)
            lon, lat = proj(x-dx, y-dy, inverse=True)
            dist, i = tree.query((x-dx, y-dy))
            row = dict(rank=rank, extra_car_km=round(total/1000, 6), trips=count,
                       example=sample, lat=round(lat, 6), lon=round(lon, 6),
                       closest_osm_node=nodes[i], node_distance_m=round(dist, 2),
                       seconds_saved=round(seconds, 3), **details)
            if rank == 1:
                writer = csv.DictWriter(file, fieldnames=row, lineterminator="\n")
                writer.writeheader()
            writer.writerow(row)


def study(data, out):
    net, location = pickle.loads((out / "map.pkl").read_bytes())
    router = Router(net, Path("scratch/paths.so"))
    evidence = Evidence.read(data, location)
    print("ways nodes rule nodes", len(evidence.ways), len(evidence.nodes), len(evidence.rules))
    candidates = Candidates(net)
    if not evidence.suppress_uturns:
        raise ValueError("U-turn setting changed")
    info, rows = {}, {}
    totals, counts = [Counter(), Counter()], [Counter(), Counter()]
    error = 0
    with (out / "trips.csv").open("w", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["id", "ends", "driven_m", "chord_m", *PARTS, *CAUSES, "placed_m", "from", "to", "near",
                         "kind", "unused_tail_m", "unused_head_m", "seconds_saved"])
        for n, (key, main, supplied, fast) in enumerate(read_paths(out)):
            delta = []
            for side, (route, quickest) in enumerate(((main, main), (supplied, fast))):
                best = best_move(router, candidates, quickest, counts[side], route)
                driven, chord, parts, credit, err = split(net, route, quickest, best)
                error = max(error, err)
                cause = "UNKNOWN"
                ids = [""]*7
                if best and credit > 0:
                    m, result = best
                    if m not in info:
                        info[m] = site(net, evidence, m)
                    cause = info[m]["cause"]
                    ids = [info[m][k] for k in ("incoming", "outgoing", "near")]
                    ids.extend([m.kind, m.skip_a, m.skip_b, result[1]])
                    counts[side]["credited"] += 1
                    if side:
                        total, count, seconds, sample = rows.get(m, (0, 0, 0, key))
                        rows[m] = total+credit, count+1, seconds+result[1], sample
                causes = Counter({cause: credit})
                causes["UNKNOWN"] += driven-chord-credit
                if abs(sum(causes.values()) + chord - driven) > 1e-5:
                    raise ValueError("evidence sum")
                values = [driven, chord, *parts, *(causes[c] for c in CAUSES)]
                writer.writerow([key, ("main", "building")[side], *values, credit, *ids])
                totals[side].update(dict(zip(("driven", "chord", *PARTS, *CAUSES), values)))
                totals[side]["placed"] += credit
                delta.append(values)
            diff = [b-a for a, b in zip(*delta)]
            if abs(diff[0]-sum(diff[1:7])) > 1e-5:
                raise ValueError("paired sum")
            if (n+1) % 20000 == 0:
                print(n+1, "pairs", resource.getrusage(0).ru_maxrss, "KiB")
    router.close()
    for side in (0, 1):
        print(("main", "building")[side], dict(counts[side]))
        print("km", {k: round(v/1000, 3) for k, v in totals[side].items()})
    if abs(math.fsum(v[0] for v in rows.values()) - totals[1]["placed"]) > 1e-5:
        raise ValueError("places sum")
    print("movement rows", len(rows), "max error m", error, "peak KiB", resource.getrusage(0).ru_maxrss)
    places(out, net, location, info, rows, evidence)


if __name__ == "__main__":
    study(*map(Path, sys.argv[1:]))
