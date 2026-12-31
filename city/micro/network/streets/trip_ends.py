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
SPREAD = 150.0           # a building's trips are spread over all street within this distance, by length,
                         # so a big building does not send every car to one short piece (ASSUMED)
MIN_LENGTH = 5.0         # shortest street piece a car can start on, metres (ASSUMED)
NO_DOORS = ("motorway", "trunk", "_link")          # no building opens straight onto these (ASSUMED)
LOCAL_STREETS = ("residential", "living_street", "unclassified", "service", "road")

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
        """Places a building may open onto: a point every 10 m of street.
        Returns (street id of each point, metres along the street, the points as a search tree,
        the metres of street each point stands for)."""
        ids, where, points, stands = [], [], [], []
        for e in self.edges:
            kind = e.getType()
            if e.getID() not in self.core or e.getLength() < MIN_LENGTH or any(k in kind for k in NO_DOORS):
                continue
            shape = e.getShape()
            drawn = sum(np.hypot(x2 - x1, y2 - y1) for (x1, y1), (x2, y2) in zip(shape, shape[1:])) or 1.0
            done = 0.0
            for (x1, y1), (x2, y2) in zip(shape, shape[1:]):
                piece = np.hypot(x2 - x1, y2 - y1)
                steps = max(1, int(piece // 10))
                for k in range(steps + 1):
                    ids.append(e.getID())
                    along = (done + piece * k / steps) * e.getLength() / drawn
                    where.append(round(float(min(max(along, 0.1), e.getLength() - 0.1)), 1))
                    points.append((x1 + (x2 - x1) * k / steps, y1 + (y2 - y1) * k / steps))
                    stands.append(piece / (steps + 1))
                done += piece
        return ids, where, cKDTree(points), np.array(stands)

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


def weights_by_zone(zone_xy, points_xy, values, tree, stands):
    """{zone: {door point: weight}}.  Each building belongs to its nearest zone centre.  Its weight is
    shared over every street point within SPREAD that lies in the SAME zone, in proportion to the street
    length the point stands for.  With no street that close, the nearest one within SNAP takes it all.
    So no trip end changes zone, and each zone keeps exactly the weight of its buildings."""
    centres = cKDTree(zone_xy)
    door_zone = centres.query(tree.data)[1]
    total = np.zeros(tree.n)
    lost = 0.0
    if len(points_xy):
        zone = centres.query(points_xy)[1]
        around = tree.query_ball_point(points_xy, SPREAD)
        for z, point, doors, v in zip(zone, points_xy, around, values):
            doors = np.array(doors, dtype=int)
            doors = doors[door_zone[doors] == z]
            if len(doors) and stands[doors].sum() > 0:
                total[doors] += v * stands[doors] / stands[doors].sum()
                continue
            dist, at = tree.query(point, k=min(40, tree.n), distance_upper_bound=SNAP)
            for d, i in zip(np.atleast_1d(dist), np.atleast_1d(at)):
                if d <= SNAP and door_zone[i] == z:
                    total[i] += v
                    break
            else:
                lost += v
    table = collections.defaultdict(dict)
    for i in np.nonzero(total)[0]:
        table[int(door_zone[i])][int(i)] = float(total[i])
    return table, lost / max(sum(values), 1e-9)


def spare_doors(zone_xy, tree):
    """For a zone with no weights: the street point in that zone nearest its centre (or nearest at all)."""
    door_zone = cKDTree(zone_xy).query(tree.data)[1]
    out = []
    for z, centre in enumerate(zone_xy):
        inside = np.nonzero(door_zone == z)[0]
        if len(inside):
            out.append(int(inside[np.argmin(((tree.data[inside] - centre) ** 2).sum(1))]))
        else:
            out.append(int(tree.query(centre)[1]))
    return out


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


def speed_at_start(street_type):
    """A car pulling out of a small street starts from standstill (ASSUMED); on a main road as before."""
    return "0" if street_type.split(".")[-1] in LOCAL_STREETS else "max"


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
    door_street, door_pos, tree, stands = streets.doors()

    lon, lat, area, subtype, cls, floors = read_buildings(args.buildings)
    xy = streets.xy(lon, lat)
    home = [home_weight(a, s, c, n) for a, s, c, n in zip(area, subtype, cls, floors)]
    work = [work_weight(a, s, n) for a, s, n in zip(area, subtype, floors)]
    places = read_places(args.places)
    use_h = [i for i, w in enumerate(home) if w > 0]
    use_w = [i for i, w in enumerate(work) if w > 0]
    homes, lost_h = weights_by_zone(zone_xy, xy[use_h], [home[i] for i in use_h], tree, stands)
    place_xy = streets.xy([p[0] for p in places], [p[1] for p in places])
    works, lost_w = weights_by_zone(zone_xy, np.vstack([xy[use_w], place_xy]),
                                    [work[i] for i in use_w] + [p[2] for p in places], tree, stands)
    print(f"homes: {len(use_h)} buildings, {100 * lost_h:.1f} % of floor area has no street point in reach")
    print(f"destinations: {len(use_w)} buildings + {len(places)} places, {100 * lost_w:.1f} % of weight has none")

    spare = spare_doors(zone_xy, tree)
    rng = np.random.default_rng(SEED + 1)
    start, empty_o = draw(origin, homes, [spare[z] for z in origin], rng)
    end, empty_d = draw(dest, works, [spare[z] for z in dest], rng)
    for i in range(len(cars)):                 # a trip may not start and end on the same street piece
        tries = 0
        while door_street[start[i]] == door_street[end[i]] and tries < 20:
            end[i] = draw([dest[i]], works, [spare[dest[i]]], rng)[0][0]
            tries += 1
    start_st, end_st = [door_street[i] for i in start], [door_street[i] for i in end]
    same = sum(a == b for a, b in zip(start_st, end_st))

    with open(os.path.join(args.out, "trips.xml"), "w", encoding="utf-8") as f:
        f.write("<routes>\n")
        for k, ((vid, depart, _, _), o, d) in enumerate(zip(cars, origin, dest)):
            a, b = start_st[k], end_st[k]
            f.write(f'<trip id="{vid}" depart="{depart}" from="{a}" to="{b}" fromTaz="z{o}" toTaz="z{d}" '
                    f'departPos="{door_pos[start[k]]}" arrivalPos="{door_pos[end[k]]}" departLane="best" '
                    f'departSpeed="{speed_at_start(streets.net.getEdge(a).getType())}"/>\n')
        f.write("</routes>\n")

    # ---- proof that the totals did not change ----
    check = collections.Counter()
    with open(os.path.join(args.out, "trips.xml"), encoding="utf-8") as f:
        for m in re.finditer(r'fromTaz="z(\d+)" toTaz="z(\d+)"', f.read()):
            check[int(m.group(1)), int(m.group(2))] += 1
    before = collections.Counter(zip(origin.tolist(), dest.tolist()))
    pairs_differ = len(set(before.items()) ^ set(check.items()))
    print(f"sum check: {sum(check.values())} trips written, {len(cars)} frozen; {len(before)} zone pairs; "
          f"pairs that differ: {pairs_differ}")

    # ---- geography check: how far did each end move, and is it still in its own zone? ----
    bench = sumolib.net.readNet(args.bench_net)

    def old_point(edge_id):
        shape = bench.getEdge(edge_id).getShape()
        return streets.net.convertLonLat2XY(*bench.convertXY2LonLat(*shape[len(shape) // 2]))

    old = {e: old_point(e) for e in {c[2] for c in cars} | {c[3] for c in cars}}
    centres = cKDTree(zone_xy)
    geography = {}
    for label, chosen, column, zones in (("start", start, 2, origin), ("end", end, 3, dest)):
        new_xy = tree.data[chosen]
        old_xy = np.array([old[c[column]] for c in cars])
        moved = np.hypot(*(new_xy - old_xy).T)
        geography[label] = {"moved median m": round(float(np.median(moved))),
                            "moved 95 % under m": round(float(np.percentile(moved, 95))),
                            "new point outside its zone": int((centres.query(new_xy)[1] != zones).sum()),
                            "old point outside its zone": int((centres.query(old_xy)[1] != zones).sum())}

    bench_len = {e.getID(): e.getLength() for e in bench.getEdges()}
    total_m = sum(v for k, v in streets.length.items() if not k.startswith(":"))
    report = {"trips": len(cars), "zone pairs that differ": pairs_differ,
              "zones with no home weight": len(empty_o), "zones with no destination weight": len(empty_d),
              "trips starting and ending on the same piece": same, "street km in the new map": round(total_m / 1000),
              "geography": geography}
    for label, used, length in (("starts before", [c[2] for c in cars], bench_len), ("starts after", start_st, streets.length),
                                ("ends before", [c[3] for c in cars], bench_len), ("ends after", end_st, streets.length)):
        per_m, share, n = concentration(used, length, total_m)
        report[label] = {"different street pieces used": n, "cars per metre, busiest 1 % of metres": round(per_m, 2),
                         "share of all trips there": f"{100 * share:.0f} %"}
    speeds = collections.Counter(speed_at_start(streets.net.getEdge(a).getType()) for a in start_st)
    report["starts from standstill (small streets) / at speed (main)"] = [speeds["0"], speeds["max"]]
    print(json.dumps(report, indent=1))
    for label, used in (("busiest street pieces for starts", start_st), ("busiest street pieces for ends", end_st)):
        report[label] = [[street, n, round(streets.length[street])] for street, n in
                         collections.Counter(used).most_common(10)]
    with open(os.path.join(args.out, "trip_ends.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
