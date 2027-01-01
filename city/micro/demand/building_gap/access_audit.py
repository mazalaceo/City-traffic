"""Distinguish minor approaches from main-road yielding turns."""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from common import HERE, ROOT, VERSION, Network, digest, elements, events, require
from common import routes, same_cars, save, settings, trips
from study import totals, write_csv


def minor_movements(net, priority):
    highest = {}
    for name, edge in net.edges.items():
        if edge["usable"]:
            highest[edge["b"]] = max(highest.get(edge["b"], -1000), priority[name])
    result = set()
    for (a, b), conns in net.connections.items():
        node = net.edges[a]["b"]
        if (net.nodes.get(node) in ("priority", "priority_stop") and
                priority[a] < highest[node] and not any(c[2] for c in conns)):
            result.add((a, b))
    return result


def audit(data, net, minor, crossing, seed, day):
    folder = HERE / "evidence/access"
    families = [f"{arm}_s{seed}" for arm in ("N", "D")]
    paths = [data / "learned" / family / f"day_{day:03}/routes.rou.xml" for family in families]
    inputs = {str(p.relative_to(data)): digest(p) for p in paths}
    for family in families:
        for offset in (0, 1000, 2000):
            run = f"day_{day:03}" if not offset else f"chance{offset}_{day}"
            for name in ("tripinfo.xml", "sumo.log"):
                p = data / "learned" / family / run / name
                inputs[str(p.relative_to(data))] = digest(p)
    inputs.update(map=digest(data / "v25p/working.net.xml.gz"), code=digest(Path(__file__)),
                  common=digest(HERE / "common.py"), study=digest(HERE / "study.py"),
                  plan=digest(HERE / "ACCESS_PLAN.md"),
                  crossings=digest(ROOT / "city/micro/network/split_crossings/pairs.csv"))
    target = folder / f"access_s{seed}_{day}.json"
    if target.exists():
        result = json.loads(target.read_text())
        require(result["inputs"] == inputs, "access resume inputs changed")
        print(f"resume access s{seed} day {day}", flush=True)
        return result
    cars = {arm: routes(path, net) for arm, path in zip(("N", "D"), paths)}
    same_cars(cars["N"], cars["D"])
    used = {arm: {edge for c in values.values() for edge in c["edges"]} for arm, values in cars.items()}
    n_only_short = {edge for edge in used["N"] - used["D"] if net.edges[edge]["length"] < 5}
    counts = {arm: {name: sum(pair in minor for pair in zip(car["edges"], car["edges"][1:]))
                    for name, car in values.items()} for arm, values in cars.items()}
    paired = {"N>D:minor_approach": [name for name in cars["N"] if counts["N"][name] > counts["D"][name]],
              "N_only_short": [name for name, car in cars["N"].items() if n_only_short.intersection(car["edges"])],
              "N_crossing": [name for name, car in cars["N"].items() if crossing.intersection(car["edges"])],
              "N_initial_uturn": [name for name, car in cars["N"].items() if len(car["edges"]) > 1 and
                                  net.moves[tuple(car["edges"][:2])][0] == "t"]}
    loads = {arm: Counter() for arm in ("N", "D")}
    for arm, values in cars.items():
        for car in values.values():
            loads[arm].update({net.edges[e]["b"] for e in car["edges"][:-1]} & net.main_nodes)
    nodes = set(loads["N"]) | set(loads["D"])
    busiest = sorted(nodes, key=lambda node: (-(loads["N"][node] + loads["D"][node]), node))[:20]
    increases = sorted((node for node in nodes if loads["D"][node] >= 100),
                       key=lambda node: (-(loads["N"][node] - loads["D"][node]), node))[:20]
    result = dict(status="VERIFIED SOFTWARE TEST", version=VERSION, inputs=inputs, seed_family=seed, day=day,
                  N_only_short_edges=len(n_only_short), used_N_edges=len(used["N"]), used_D_edges=len(used["D"]),
                  minor_summary={arm: {"mean": sum(values.values()) / len(values),
                                      "positive": sum(v > 0 for v in values.values())} for arm, values in counts.items()},
                  junctions=[dict(node=node, N=loads["N"][node], D=loads["D"][node], busiest=node in busiest,
                                  largest_increase=node in increases) for node in sorted(set(busiest + increases))], arms={})
    for arm, family in zip(("N", "D"), families):
        bins = {"minor=0": [name for name, v in counts[arm].items() if not v],
                "minor=1-4": [name for name, v in counts[arm].items() if 1 <= v < 5],
                "minor>=5": [name for name, v in counts[arm].items() if v >= 5], **paired}
        bins["all"] = list(cars[arm])
        results = []
        for offset in (0, 1000, 2000):
            run = f"day_{day:03}" if not offset else f"chance{offset}_{day}"
            base = data / "learned" / family / run
            config = settings(base / "tripinfo.xml")
            lifts = events(base / "sumo.log", config["end"])
            trip = trips(base / "tripinfo.xml", cars[arm], config["end"], lifts)
            lift_counts = Counter(e["car"] for e in lifts)
            results.append(dict(offset=offset, groups={key: totals(names, trip, lift_counts) for key, names in bins.items()}))
        result["arms"][arm] = results
    save(target, result)
    print(f"saved access s{seed} day {day}: minor means=" + str(result["minor_summary"]), flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    args = parser.parse_args()
    net_path = args.data / "v25p/working.net.xml.gz"
    net = Network(net_path)
    priority = {item.attrib["id"]: int(item.get("priority", "-1")) for item in elements(net_path, "edge")
                if not item.attrib["id"].startswith(":")}
    minor = minor_movements(net, priority)
    crossing = set()
    with (ROOT / "city/micro/network/split_crossings/pairs.csv").open() as stream:
        for row in csv.DictReader(stream):
            crossing.update(row["pieces"].split())
    results = [audit(args.data, net, minor, crossing, seed, day) for seed in (42, 7) for day in range(16, 21)]
    rows = []
    for result in results:
        for arm, runs in result["arms"].items():
            for run in runs:
                for group, values in run["groups"].items():
                    rows.append(dict(family=f"{arm}_s{result['seed_family']}", day=result["day"],
                                     offset=run["offset"], group=group, **values))
    write_csv(HERE / "evidence/access/groups.csv", rows)
    print(f"complete: {len(results)} access audits; {len(rows)} outcome group rows", flush=True)


if __name__ == "__main__":
    main()
