"""Spread the start and end of every trip over real streets near buildings.

The frozen scenario says how many cars go from neighbourhood (zone) A to zone B.  That stays EXACTLY
the same; only the street where each car starts and ends changes:
  start: a home   (residential building, weighted by floor area x number of floors)
  end:   a place people go in the morning (shops, offices, schools, hospitals, markets, work buildings)
Every weight below is ASSUMED.

Usage:
  python3 trip_ends.py --net streets.net.xml.gz --bench-net net.xml.gz --trips trips_100.rou.xml \
          --buildings ub_buildings.parquet --places places.json --out DIR
It reads the city model in city/scripts (read only) to recover each car's zone pair.
"""
import argparse
import collections
import json
import os
import re
import sys

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

from street_rules import KX, KY

SUMO_HOME = os.environ.get("SUMO_HOME", "/usr/local/lib/python3.13/site-packages/sumo")
sys.path.append(SUMO_HOME + "/tools")
import sumolib   # noqa: E402

SCRIPTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "scripts")
SEED = 20260101          # the seed the frozen trips were drawn with
SNAP = 200.0             # a building uses a street at most this far away, metres (ASSUMED)
MIN_LENGTH = 5.0         # shortest street piece a car can start on, metres (ASSUMED)
NO_DOORS = ("motorway", "trunk", "_link")          # no building opens straight onto these (ASSUMED)

# --- homes: floors if the map does not say (ASSUMED) ---
NOT_HOMES = ("garage", "garages", "industrial", "commercial", "retail", "school", "kindergarten", "hospital",
             "university", "greenhouse", "barn", "roof", "shed", "warehouse", "office", "kiosk")
MIN_HOME = 15.0          # smaller outlines are sheds or toilets (ASSUMED)
HOUSE_MAX = 300.0        # unlabelled and under this area: a house or ger, 1 floor (ASSUMED)
BLOCK_FLOORS = 5         # unlabelled and larger: an apartment block of 5 floors (ASSUMED)
APARTMENT_FLOORS = 9     # (ASSUMED)

# --- destinations: how strongly each kind draws morning trips, as square metres of floor (ASSUMED) ---
WORK_BUILDINGS = {"commercial": 1.0, "retail": 1.0, "education": 1.0, "medical": 1.0, "civic": 1.0,
                  "industrial": 0.3, "entertainment": 0.3, "religious": 0.1, "transportation": 0.3}
PLACE_DRAW = {("amenity", "university"): 5000, ("amenity", "college"): 3000, ("amenity", "school"): 2000,
              ("amenity", "kindergarten"): 600, ("amenity", "hospital"): 3000, ("amenity", "clinic"): 600,
              ("amenity", "marketplace"): 5000, ("amenity", "bank"): 300, ("amenity", "townhall"): 1000,
              ("shop", "mall"): 5000, ("shop", "supermarket"): 800, ("shop", None): 100,
              ("office", None): 500}


# ---- 1. which zone does each frozen car go from and to? -----------------------------
def zone_pairs():
    """Draw the zone pairs exactly as the frozen trips were drawn (same model, same seed)."""
    sys.path.append(SCRIPTS)
    from model import City, load, make_od
    city = City()
    n, nz = len(city.length), len(city.zone)
    with open(os.path.join(SCRIPTS, "..", "data", "settings.json"), encoding="utf-8") as f:
        p = json.load(f)[5]
    city.prepare(p)
    od = make_od(city, p, load(np.zeros((nz, nz)), city.ptr, city.to, city.extra, city.t0, n)[1])
    total = int(round(od.sum()))
    rng = np.random.default_rng(SEED)
    flat = np.where(od > 0, od, 0).ravel()
    pair = rng.choice(len(flat), size=total, p=flat / flat.sum())
    with open(os.path.join(SCRIPTS, "..", "data", "links.csv"), encoding="utf-8") as f:
        ids = [line.split(",")[0] for line in f.read().splitlines()[1:]]
    # which road pieces does each zone's connector lead to (start) or come from (end)?
    starts = [{ids[e] for e in city.to[city.ptr[n + z]:city.ptr[n + z + 1]]} for z in range(nz)]
    ends = [set() for _ in range(nz)]
    for e in range(n):
        for u in city.to[city.ptr[e]:city.ptr[e + 1]]:
            if u >= n + nz:
                ends[u - n - nz].add(ids[e])
    return pair // nz, pair % nz, starts, ends


def read_frozen(path):
    """[(car id, depart second, first street, last street)] from the frozen route file."""
    pat = re.compile(r'<vehicle id="([^"]+)" depart="([^"]+)".*?<route edges="([^"]+)"')
    cars = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            m = pat.search(line)
            if m:
                edges = m.group(3).split()
                cars.append((m.group(1), m.group(2), edges[0], edges[-1]))
    return cars


# ---- 2. streets a car can start or end on --------------------------------------------
class Streets:
    def __init__(self, path):
        self.net = sumolib.net.readNet(path)
        edges = [e for e in self.net.getEdges() if e.allows("passenger")]
        index = {e.getID(): i for i, e in enumerate(edges)}
        a, b = [], []
        for e in edges:
            for nxt, links in e.getOutgoing().items():
                # a turn counts only if a car may use it and both of its lanes (not bus only)
                usable = any(c.allows("passenger") and c.getFromLane().allows("passenger")
                             and c.getToLane().allows("passenger") for c in links)
                if usable and nxt.getID() in index:
                    a.append(index[e.getID()])
                    b.append(index[nxt.getID()])
        graph = csr_matrix((np.ones(len(a)), (a, b)), shape=(len(edges), len(edges)))
        _, label = connected_components(graph, connection="strong")
        core = np.bincount(label).argmax()          # streets from which you can reach all others
        self.edges = edges
        self.length = {e.getID(): e.getLength() for e in edges}
        self.core = {e.getID() for i, e in enumerate(edges) if label[i] == core}

    def doors(self):
        """Street pieces a building may open onto: (ids, points every 10 m as a search tree)."""
        ids, points = [], []
        for e in self.edges:
            kind = e.getType()
            if e.getID() not in self.core or e.getLength() < MIN_LENGTH or any(k in kind for k in NO_DOORS):
                continue
            shape = e.getShape()
            for (x1, y1), (x2, y2) in zip(shape, shape[1:]):
                steps = max(1, int(np.hypot(x2 - x1, y2 - y1) // 10))
                for k in range(steps + 1):
                    ids.append(e.getID())
                    points.append((x1 + (x2 - x1) * k / steps, y1 + (y2 - y1) * k / steps))
        return ids, cKDTree(points)

    def xy(self, lons, lats):
        return np.array([self.net.convertLonLat2XY(lon, lat) for lon, lat in zip(lons, lats)])


# ---- 3. weights ------------------------------------------------------------------------
def home_weight(area, subtype, cls, floors):
    """Square metres of living space (ASSUMED rules)."""
    if area < MIN_HOME or cls in NOT_HOMES or (subtype not in (None, "residential")):
        return 0.0
    if floors is None:
        if cls in ("house", "ger", "detached", "hut", "cabin"):
            floors = 1
        elif cls == "apartments":
            floors = APARTMENT_FLOORS
        else:
            floors = 1 if area < HOUSE_MAX else BLOCK_FLOORS
    return area * floors


def work_weight(area, subtype, floors):
    return area * (floors or 1) * WORK_BUILDINGS.get(subtype, 0.0)


def place_draw(tags):
    for key in ("amenity", "shop", "office"):
        if key in tags:
            return PLACE_DRAW.get((key, tags[key]), PLACE_DRAW.get((key, None), 0))
    return 0


def read_buildings(path):
    sys.path.append(os.environ.get("EXTRA_PYTHON_LIBS", ""))     # optional folder holding pyarrow and shapely
    import pyarrow.parquet as pq          # needs:  pip install pyarrow
    t = pq.read_table(path)
    return [t[c].to_pylist() for c in ("lon", "lat", "area_m2", "subtype", "class", "num_floors")]


def read_places(path):
    out = []
    with open(path, encoding="utf-8") as f:
        for e in json.load(f)["elements"]:
            w = place_draw(e.get("tags", {}))
            where = e if "lat" in e else e.get("center")
            if w and where:
                out.append((where["lon"], where["lat"], w))
    return out


def weights_by_zone(zone_xy, points_xy, values, door_ids, tree):
    """{zone: {street: weight}}: each building goes to its nearest zone centre and nearest street."""
    table = collections.defaultdict(lambda: collections.defaultdict(float))
    lost = 0.0
    if len(points_xy):
        zone = cKDTree(zone_xy).query(points_xy)[1]
        dist, at = tree.query(points_xy)
        for z, d, i, v in zip(zone, dist, at, values):
            if d <= SNAP:
                table[int(z)][door_ids[i]] += v
            else:
                lost += v
    return table, lost / max(sum(values), 1e-9)


# ---- 4. draw ------------------------------------------------------------------------
def draw(zones, table, fallback, rng):
    """One street for every car, by its zone's weights.  A zone with no weights uses `fallback`."""
    out = [None] * len(zones)
    members = collections.defaultdict(list)
    for i, z in enumerate(zones):
        members[int(z)].append(i)
    empty = []
    for z, cars in sorted(members.items()):
        if table.get(z):
            streets = sorted(table[z])
            w = np.array([table[z][s] for s in streets])
            pick = rng.choice(len(streets), size=len(cars), p=w / w.sum())
            for i, k in zip(cars, pick):
                out[i] = streets[k]
        else:
            empty.append(z)
            for i in cars:
                out[i] = fallback[i]
    return out, empty


def concentration(used, length, total_m, share=0.01):
    """Cars per metre on the busiest `share` of all street metres, and the share of cars there."""
    counts = collections.Counter(used)
    rows = sorted(((n / length[e], n, length[e]) for e, n in counts.items()), reverse=True)
    want, metres, cars = share * total_m, 0.0, 0.0
    for density, n, ln in rows:
        take = min(1.0, (want - metres) / ln)
        metres += take * ln
        cars += take * n
        if metres >= want - 1e-9:
            break
    return cars / want, cars / max(len(used), 1), len(counts)


def main(argv=None):
    ap = argparse.ArgumentParser()
    for name in ("--net", "--bench-net", "--trips", "--buildings", "--places", "--out"):
        ap.add_argument(name, required=True)
    args = ap.parse_args(argv)
    os.makedirs(args.out, exist_ok=True)

    cars = read_frozen(args.trips)
    origin, dest, start_sets, end_sets = zone_pairs()
    number = [int(c[0][1:]) for c in cars]                 # car "v123" is draw number 123
    origin, dest = origin[number], dest[number]
    ok = sum(c[2] in start_sets[o] and c[3] in end_sets[d] for c, o, d in zip(cars, origin, dest))
    print(f"frozen cars: {len(cars)}; zone pair matches the car's first and last street for {ok}")
    if ok != len(cars):
        raise SystemExit("cannot recover the zone pairs: the model or the trips changed")

    with open(os.path.join(SCRIPTS, "..", "data", "zones.csv"), encoding="utf-8") as f:
        rows = [line.split(",") for line in f.read().splitlines()[1:]]
    streets = Streets(args.net)
    zone_xy = streets.xy([float(r[2]) for r in rows], [float(r[1]) for r in rows])
    door_ids, tree = streets.doors()

    lon, lat, area, subtype, cls, floors = read_buildings(args.buildings)
    xy = streets.xy(lon, lat)
    home = [home_weight(a, s, c, n) for a, s, c, n in zip(area, subtype, cls, floors)]
    work = [work_weight(a, s, n) for a, s, n in zip(area, subtype, floors)]
    places = read_places(args.places)
    use_h = [i for i, w in enumerate(home) if w > 0]
    use_w = [i for i, w in enumerate(work) if w > 0]
    homes, lost_h = weights_by_zone(zone_xy, xy[use_h], [home[i] for i in use_h], door_ids, tree)
    place_xy = streets.xy([p[0] for p in places], [p[1] for p in places])
    works, lost_w = weights_by_zone(zone_xy, np.vstack([xy[use_w], place_xy]),
                                    [work[i] for i in use_w] + [p[2] for p in places], door_ids, tree)
    print(f"homes: {len(use_h)} buildings, {100 * lost_h:.1f} % of floor area too far from a street")
    print(f"destinations: {len(use_w)} buildings + {len(places)} places, {100 * lost_w:.1f} % of weight too far")

    # fallback for a zone with nothing: the door street nearest the car's frozen start / end
    bench = sumolib.net.readNet(args.bench_net)

    def nearest(edge_id):
        shape = bench.getEdge(edge_id).getShape()
        lonlat = bench.convertXY2LonLat(*shape[len(shape) // 2])
        return door_ids[tree.query(streets.net.convertLonLat2XY(*lonlat))[1]]

    near = {e: nearest(e) for e in {c[2] for c in cars} | {c[3] for c in cars}}
    rng = np.random.default_rng(SEED + 1)
    start, empty_o = draw(origin, homes, [near[c[2]] for c in cars], rng)
    end, empty_d = draw(dest, works, [near[c[3]] for c in cars], rng)
    for i in range(len(cars)):                 # a trip may not start and end on the same street piece
        tries = 0
        while start[i] == end[i] and tries < 20:
            end[i] = draw([dest[i]], works, [near[cars[i][3]]], rng)[0][0]
            tries += 1
    same = sum(a == b for a, b in zip(start, end))

    with open(os.path.join(args.out, "trips.xml"), "w", encoding="utf-8") as f:
        f.write("<routes>\n")
        for (vid, depart, _, _), o, d, a, b in zip(cars, origin, dest, start, end):
            f.write(f'<trip id="{vid}" depart="{depart}" from="{a}" to="{b}" fromTaz="z{o}" toTaz="z{d}" '
                    f'departLane="best" departSpeed="max"/>\n')
        f.write("</routes>\n")

    # ---- proof that the totals did not change ----
    check = collections.Counter()
    with open(os.path.join(args.out, "trips.xml"), encoding="utf-8") as f:
        for m in re.finditer(r'fromTaz="z(\d+)" toTaz="z(\d+)"', f.read()):
            check[int(m.group(1)), int(m.group(2))] += 1
    before = collections.Counter(zip(origin.tolist(), dest.tolist()))
    print(f"sum check: {sum(check.values())} trips written, {len(cars)} frozen; {len(before)} zone pairs; "
          f"pairs that differ: {len(set(before.items()) ^ set(check.items()))}")

    bench_len = {e.getID(): e.getLength() for e in bench.getEdges()}
    total_m = sum(v for k, v in streets.length.items() if not k.startswith(":"))
    report = {"trips": len(cars), "zones with no home weight": len(empty_o), "zones with no destination weight": len(empty_d),
              "trips starting and ending on the same piece": same, "street km in the new map": round(total_m / 1000)}
    for label, used, length in (("starts before", [c[2] for c in cars], bench_len), ("starts after", start, streets.length),
                                ("ends before", [c[3] for c in cars], bench_len), ("ends after", end, streets.length)):
        per_m, share, n = concentration(used, length, total_m)
        report[label] = {"different street pieces used": n, "cars per metre, busiest 1 % of metres": round(per_m, 2),
                         "share of all trips there": f"{100 * share:.0f} %"}
    kinds = collections.Counter("local" if streets.net.getEdge(a).getType().split(".")[-1] in
                                ("residential", "living_street", "unclassified") else "main" for a in start)
    report["starts on local / main streets"] = dict(kinds)
    print(json.dumps(report, indent=1))
    with open(os.path.join(args.out, "trip_ends.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
