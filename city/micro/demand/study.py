"""Generate the draws, check the trips and count wanted cars. No simulation."""
import argparse
import csv
import json
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import shapely as geo
from scipy.spatial import cKDTree

from audit import check_draw, check_label, connectors
from routing import Router, loads
from streets import Network, outside
from weights import RULES, SEEDS, draw, prepare, sources

ZONES = Path(__file__).resolve().parents[2] / "data/zones.csv"


def trips(data, net):
    frozen = {}
    first, last = set(), set()
    for _, car in ET.iterparse(data / "bench/trips_100.rou.xml"):
        if car.tag == "vehicle":
            key = car.get("id")
            if key in frozen:
                raise ValueError("duplicate frozen id")
            route = car.find("route").get("edges").split()
            frozen[key] = (int(car.get("depart")), route[0], route[-1])
            first.add(route[0])
            last.add(route[-1])
            car.clear()
    times = np.array([v[0] for v in frozen.values()])
    info = dict(starts=len(first), ends=len(last), first_second=int(times.min()),
                last_second=int(times.max()), ten_minutes=np.bincount(times // 600).tolist())
    starts, ends = connectors()
    ambiguous = 0
    pairs, ids, positions = [], [], []
    for _, car in ET.iterparse(data / "v24/trips.xml"):
        if car.tag == "trip":
            depart, origin, destination = frozen.pop(car.get("id"))
            if depart != int(car.get("depart")):
                raise ValueError("different departure")
            pairs.append([int(car.get(t).removeprefix("z")) for t in ("fromTaz", "toTaz")])
            ambiguous += check_label(pairs[-1], starts[origin], ends[destination])
            ids.append([net.index[car.get(t)] for t in ("from", "to")])
            positions.append([float(car.get(t)) for t in ("departPos", "arrivalPos")])
            car.clear()
    if frozen or len(pairs) != 87841:
        raise ValueError("different trips")
    zones = np.array(pairs)
    if np.any(zones < 0) or np.any(zones >= 150):
        raise ValueError("unknown zone")
    info.update(joined=len(pairs), connector_compatible=len(pairs), multiple_connectors=ambiguous)
    info["zone_pairs"] = len(set(map(tuple, pairs)))
    lines = np.array([e.line for e in net.edges])[ids]
    lengths = np.array([e.length for e in net.edges])[ids]
    points = geo.line_interpolate_point(lines, positions / lengths, normalized=True)
    return zones, np.array(ids), geo.get_coordinates(points).reshape(-1, 2, 2), info


def check(zones, actual, ids, eligible):
    if actual.shape != zones.shape or ids.shape != zones.shape:
        raise ValueError("trip count changed")
    if not np.array_equal(zones, actual):
        raise ValueError("zone pair changed")
    if not np.all(eligible[ids]):
        raise ValueError("forbidden street")
    if np.any(ids[:, 0] == ids[:, 1]):
        raise ValueError("same street")


def select(tables, zones, rule, seed, edge, reference=None):
    choice = draw(tables, zones, rule, seed)
    # Keep the paired side fixed even if the reference needed a retry.
    retry = 1
    if rule != "reference":
        retry = 0 if RULES[rule][0] != RULES["reference"][0] else 1
        choice[:, 1-retry] = reference[:, 1-retry]
    rng = np.random.default_rng(seed + 1000)
    for attempt in range(21):
        same = edge[choice[:, 0]] == edge[choice[:, 1]]
        if not np.any(same):
            return choice
        if attempt == 20:
            break
        choice[same, retry] = draw(tables, zones[same], rule, rng)[:, retry]
    raise ValueError("could not separate trip ends")


def run(data, out):
    start = time.monotonic()
    out.mkdir(exist_ok=True)
    net = Network(data / "v24/working.net.xml.gz")
    centres = np.loadtxt(ZONES, delimiter=",", skiprows=1)
    if not np.array_equal(centres[:, 0], np.arange(150)):
        raise ValueError("zone numbering")
    centres = net.xy(centres[:, 2], centres[:, 1])
    zones, supplied, original, info = trips(data, net)
    print("Joined", len(zones), info)
    edge, pos, doors, metres = net.candidates()
    allowed = np.zeros(len(net.edges), bool)
    allowed[edge] = True
    length = np.array([e.length for e in net.edges])
    if (not np.all((pos > 0) & (pos < length[edge])) or not outside(net.shapes, doors).all()
            or not all(net.core[i] and net.edges[i].eligible and net.edges[i].name not in net.crossings
                       for i in np.flatnonzero(allowed))):
        raise ValueError("invalid position")
    info.update(streets=len(net.edges), turns=net.turns.nnz, core=int(net.core.sum()),
                eligible=int(allowed.sum()), doors=len(edge))
    xy, values, details = sources(data, net)
    tables, coverage = prepare(centres, doors, metres, xy, values, zones)
    del xy, values
    info.update(details, **coverage, **net.evidence)
    print("Eligible", info["eligible"], "streets", len(edge), "points")
    print("Sources", details)
    (out / "inputs.json").write_text(json.dumps(info, indent=2) + "\n")
    lon, lat = net.project(*(np.array(list(net.junctions.values())) - net.offset).T, inverse=True)
    np.savez(out / "base.npz", supplied=supplied, original=original, zones=zones,
             street=list(net.index), junction=list(net.junctions), lon=lon, lat=lat)
    router = Router(net.turns)
    tree = cKDTree(centres)
    records = []
    references = {}
    for rule in RULES:
        for seed in SEEDS:
            args = (tables, zones, rule, seed, edge, references.get(seed))
            choice = select(*args)
            if not np.array_equal(choice, select(*args)):
                raise ValueError("draw changed on repeat")
            if rule == "reference":
                references[seed] = choice
            ids = edge[choice]
            points = doors[choice]
            actual = tree.query(points)[1]
            check(zones, actual, ids, allowed)
            record = dict(rule=rule, seed=seed, repeated_trips=len(choice), screened_ends=ids.size)
            paired = None if rule == "reference" else np.load(out / f"reference-{seed}.npz")
            record.update(check_draw(zones, actual, ids, pos[choice], points, RULES[rule],
                                     paired, coverage["fallback_zone_column_trips"]))
            if paired is not None:
                paired.close()
            counts = loads(router, net.nodes, ids[:, 0].copy(), ids[:, 1].copy(), record)
            records.append(record)
            np.savez(out / f"{rule}-{seed}.npz", ids=ids, points=points,
                     pos=pos[choice], counts=counts)
            print(rule, seed, "checked", len(ids), "routes", round(time.monotonic()-start), "s elapsed")
    router.close()
    with (out / "checks.csv").open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=records[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("data", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    run(args.data, args.out)
