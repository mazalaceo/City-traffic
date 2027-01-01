"""Audit supplied mornings and write small, resumable diagnostic tables."""
import argparse
import csv
import json
import time
from collections import Counter, defaultdict
from pathlib import Path

from common import HERE, ROOT, LOCAL, MAIN, VERSION, Network, digest, elements
from common import events, require, routes, same_cars, save, settings, trips


def source_files(data, family, day):
    base = data / "learned" / family
    paths = [base / f"day_{day:03}" / "routes.rou.xml"]
    for offset in (0, 1000, 2000):
        folder = base / (f"day_{day:03}" if not offset else f"chance{offset}_{day}")
        paths.extend(folder / name for name in ("sumo.log", "tripinfo.xml"))
    paths.extend(base / f"day_{day:03}" / name for name in ("edges.xml", "vehroute.xml"))
    return paths


def signature(paths, data):
    return {str(p.relative_to(data)) if p.is_relative_to(data) else str(p.relative_to(ROOT)): digest(p)
            for p in paths}


def endpoint(car, net, side):
    edge = net.edges[car["edges"][0 if side == "start" else -1]]
    key = "departPos" if side == "start" else "arrivalPos"
    # SUMO default car length 5 m plus 0.1 m clearance; checked against tripinfo.
    default = min(5.1, edge["length"]) if side == "start" else edge["length"]
    return float(car["attrs"].get(key, default))


def route_features(cars, net, crossing_edges):
    starts = Counter(car["edges"][0] for car in cars.values())
    ends = Counter(car["edges"][-1] for car in cars.values())
    result, junctions = {}, Counter()
    for name, car in cars.items():
        path = car["edges"]
        lengths = [net.edges[e]["length"] for e in path]
        start, end = endpoint(car, net, "start"), endpoint(car, net, "end")
        lengths[0] -= start
        lengths[-1] -= net.edges[path[-1]]["length"] - end
        require(min(lengths) >= -0.01, "negative partial edge distance")
        moves = [net.moves[p] for p in zip(path, path[1:])]
        nodes = {net.edges[e]["b"] for e in path[:-1]}
        junctions.update(nodes & net.main_nodes)
        first, last = net.edges[path[0]], net.edges[path[-1]]
        result[name] = dict(
            external_m=sum(lengths), turns=sum(m[0] != "s" for m in moves),
            local_m=sum(length for e, length in zip(path, lengths) if net.edges[e]["kind"] in LOCAL),
            minor=sum(m[1] for m in moves), minor_possible=sum(m[2] for m in moves),
            short=sum(net.edges[e]["length"] < 5 for e in path),
            crossing=sum(e in crossing_edges for e in path),
            initial_uturn=int(bool(moves) and moves[0][0] == "t"),
            near_start=int(min(start, first["length"] - start) < 7.5),
            near_end=int(min(end, last["length"] - end) < 7.5),
            short_start=int(first["length"] < 50), short_end=int(last["length"] < 50),
            dense_start=int(starts[path[0]] / first["length"] >= 1),
            dense_end=int(ends[path[-1]] / last["length"] >= 1),
            local_start=int(first["kind"] in LOCAL), local_end=int(last["kind"] in LOCAL),
            main_nodes=nodes & net.main_nodes,
        )
    return result, junctions


def groups(feature, delta, departure):
    labels = ["all", f"depart_{int(departure // 600)}"]
    limits = {"external_m": (5000, 10000), "turns": (5, 15),
              "local_m": (500, 2000), "minor": (1, 5), "busy_main": (1, 5)}
    for key, (lo, hi) in limits.items():
        value = feature[key]
        labels.append(f"{key}:" + (f"<{lo}" if value < lo else f"{lo}-{hi}" if value < hi else f">={hi}"))
        if delta[key] > 1e-6:
            labels.append(f"N>D:{key}")
    for key in ("short", "crossing", "initial_uturn", "near_start", "near_end", "short_start",
                "short_end", "dense_start", "dense_end", "local_start", "local_end"):
        if feature[key] > 0:
            labels.append(key)
    return labels


def totals(names, trip, lift_counts):
    out = dict(cars=len(names), lifts=sum(lift_counts[k] for k in names),
               lifted_cars=sum(lift_counts[k] > 0 for k in names))
    for result, key in (("waiting_s", "waitingTime"), ("delay_lower_s", "lower"),
                        ("delay_upper_s", "upper"), ("unfinished", "unfinished"),
                        ("never_entered", "never"), ("insertion_s", "departDelay")):
        out[result] = round(sum(max(0, trip[k][key]) for k in names), 3)
    out["travel_s"] = round(sum(max(0, trip[k]["duration"]) for k in names), 3)
    out["desired_drive_s"] = round(sum(trip[k]["duration"] - trip[k]["timeLoss"]
                                       for k in names if not trip[k]["never"]), 3)
    out["driven_m"] = round(sum(max(0, trip[k]["routeLength"]) for k in names), 3)
    return out


def event_node(event, net):
    lane = event["lane"]
    require(lane in net.lanes, "unknown logged lane")
    edge = net.lanes[lane][0]
    return lane[1:].rsplit("_", 2)[0] if edge.startswith(":") else net.edges[edge]["b"]


def lift_locations(lifts, net, crossing_edges):
    cross_nodes = {net.edges[e][key] for e in crossing_edges for key in ("a", "b")}
    counts = Counter()
    for event in lifts:
        node = event_node(event, net)
        reason = event["why"]
        counts["reason:" + reason] += 1
        counts[f'time:{int(event["time"] // 600)}'] += 1
        # An external lane is associated with its downstream junction, not an exact position.
        group = ("crossing_node" if node in cross_nodes else "other_short_node" if node in net.short_nodes
                 else "other_main_node" if node in net.main_nodes else "other_node")
        counts[group] += 1
    return dict(counts)


def edge_wait(path, net, top):
    result = Counter()
    for item in elements(path, "interval"):
        begin = float(item.attrib["begin"])
        for edge in item:
            name = edge.attrib["id"]
            wait = float(edge.get("waitingTime", "0"))
            if name.startswith(":"):
                kind = "internal"
                node = name[1:].rsplit("_", 1)[0]
            else:
                require(name in net.edges, "unknown edge waiting record")
                kind = "local" if net.edges[name]["kind"] in LOCAL else "main" if net.edges[name]["kind"] in MAIN else "other"
                node = net.edges[name]["b"]
            result[kind] += wait
            result[f"time:{int(begin // 600)}"] += wait
            if node in top:
                result["junction:" + node] += wait
        item.clear()
    return {k: round(v, 3) for k, v in result.items()}


def first_residence(path, cars):
    values, rows = [], set()
    for item in elements(path, "vehicle"):
        name = item.attrib["id"]
        require(name in cars and name not in rows, "invalid vehroute car")
        rows.add(name)
        depart = float(item.get("depart", "-1"))
        route = item.find("route")
        require(route is not None, "missing output route")
        exits = route.get("exitTimes", "").split()
        if depart >= 0 and exits and float(exits[0]) >= depart:
            values.append(float(exits[0]) - depart)
        item.clear()
    require(rows == set(cars), "missing vehroute cars")
    ordered = sorted(values)
    return dict(recorded=len(values), mean_s=round(sum(values) / max(1, len(values)), 3),
                p95_s=ordered[min(len(ordered) - 1, int(.95 * len(ordered)))] if ordered else None,
                at_least_300_s=sum(v >= 300 for v in values))


def analyze_day(data, net, seed, day, evidence):
    families = [f"{arm}_s{seed}" for arm in ("N", "D")]
    files = [p for f in families for p in source_files(data, f, day)]
    files += [data / "v25p/working.net.xml.gz", ROOT / "city/micro/network/split_crossings/pairs.csv"]
    files += [Path(__file__), HERE / "common.py", HERE / "PLAN.md"]
    fingerprints = signature(files, data)
    target = evidence / f"morning_s{seed}_{day}.json"
    if target.exists():
        old = json.loads(target.read_text())
        require(old["inputs"] == fingerprints and old["version"] == VERSION, "resume inputs changed")
        print(f"resume s{seed} day {day}", flush=True)
        return old
    crossing_edges = set()
    with (ROOT / "city/micro/network/split_crossings/pairs.csv").open() as stream:
        for row in csv.DictReader(stream):
            crossing_edges.update(row["pieces"].split())
    require(crossing_edges <= set(net.edges), "unknown crossing edge")
    cars = {f: routes(data / "learned" / f / f"day_{day:03}/routes.rou.xml", net) for f in families}
    same_cars(cars[families[0]], cars[families[1]])
    features, junctions = {}, {}
    for f in families:
        features[f], junctions[f] = route_features(cars[f], net, crossing_edges)
    both = junctions[families[0]] + junctions[families[1]]
    top = [node for node, _ in sorted(both.items(), key=lambda p: (-p[1], p[0]))[:20]]
    for f in families:
        for feat in features[f].values():
            feat["busy_main"] = len(feat["main_nodes"] & set(top))
    delta_keys = ("external_m", "turns", "local_m", "minor", "busy_main")
    deltas = {name: {k: features[families[0]][name][k] - features[families[1]][name][k] for k in delta_keys}
              for name in cars[families[0]]}
    result = dict(version=VERSION, status="VERIFIED SOFTWARE TEST", inputs=fingerprints,
                  seed_family=seed, day=day, arms={}, junctions=[], comparisons={})
    for key in delta_keys:
        vals = sorted(row[key] for row in deltas.values())
        result["comparisons"][key] = dict(mean_delta=sum(vals) / len(vals), median_delta=vals[len(vals) // 2],
                                              more=sum(v > 1e-6 for v in vals), less=sum(v < -1e-6 for v in vals))
    for node in top:
        result["junctions"].append(dict(node=node, N=junctions[families[0]][node], D=junctions[families[1]][node]))
    for f in families:
        by_group = defaultdict(list)
        for name, car in cars[f].items():
            for group in groups(features[f][name], deltas[name], float(car["attrs"]["depart"])):
                by_group[group].append(name)
        means = {}
        for key in (*delta_keys, "minor_possible", "short", "crossing", "initial_uturn", "near_start", "near_end",
                    "short_start", "short_end", "dense_start", "dense_end", "local_start", "local_end"):
            vals = sorted(feat[key] for feat in features[f].values())
            means[key] = dict(mean=sum(vals) / len(vals), median=vals[len(vals) // 2],
                              p95=vals[min(len(vals) - 1, int(.95 * len(vals)))], positive=sum(v > 0 for v in vals))
        route_path = data / "learned" / f / f"day_{day:03}/routes.rou.xml"
        arm = dict(features=means, unique_start_edges=len({c["edges"][0] for c in cars[f].values()}),
                   unique_end_edges=len({c["edges"][-1] for c in cars[f].values()}), runs=[])
        for offset in (0, 1000, 2000):
            folder = data / "learned" / f / (f"day_{day:03}" if offset == 0 else f"chance{offset}_{day}")
            config = settings(folder / "tripinfo.xml")
            require(config["end"] == 5399 and config["time-to-teleport"] == 300, "unexpected source settings")
            require(config["seed"] == seed * 1000 + day + offset, "unexpected SUMO seed")
            lifts = events(folder / "sumo.log", config["end"])
            trip = trips(folder / "tripinfo.xml", cars[f], config["end"], lifts)
            # A default endpoint distance must agree with actual insertion instructions.
            require(all(row["never"] or abs(row["departPos"] - endpoint(cars[f][name], net, "start")) < .02
                        for name, row in trip.items()), "default/start positions differ from tripinfo")
            lift_counts = Counter(e["car"] for e in lifts)
            row = dict(offset=offset, settings=config,
                       totals=totals(list(cars[f]), trip, lift_counts),
                       groups={g: totals(names, trip, lift_counts) for g, names in sorted(by_group.items())},
                       locations=lift_locations(lifts, net, crossing_edges))
            arm["runs"].append(row)
        arm["edge_wait"] = edge_wait(route_path.parent / "edges.xml", net, set(top))
        arm["first_edge"] = first_residence(route_path.parent / "vehroute.xml", cars[f])
        result["arms"][f[0]] = arm
    save(target, result)
    print(f"saved s{seed} day {day}: " + "; ".join(
        arm + " lifts=" + str([r["totals"]["lifts"] for r in result["arms"][arm]["runs"]]) for arm in ("N", "D")), flush=True)
    return result


def write_csv(path, rows):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, default=HERE / "evidence")
    args = parser.parse_args()
    started = time.monotonic()
    net = Network(args.data / "v25p/working.net.xml.gz")
    print(f"network: {len(net.edges)} external edges; {len(net.moves)} passenger movements", flush=True)
    records = []
    for seed in (42, 7):
        for day in range(16, 21):
            records.append(analyze_day(args.data, net, seed, day, args.evidence))
    rows = []
    for record in records:
        for arm, info in record["arms"].items():
            for run in info["runs"]:
                rows.append(dict(arm=arm, seed_family=record["seed_family"], day=record["day"],
                                 sumo_seed=run["settings"]["seed"], **run["totals"]))
    write_csv(args.evidence / "runs.csv", rows)
    print(f"complete: {len(rows)} source SOFTWARE TEST runs; wall_s={time.monotonic() - started:.2f}", flush=True)


if __name__ == "__main__":
    main()
