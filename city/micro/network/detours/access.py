"""Screen for ambiguous access, with no claim to identify a car's building."""
from collections import Counter
import csv
import math
from pathlib import Path
import pickle
import resource
import sys

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import pyproj
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
import shapely as geo

from check import read_paths
from network import Router
from prepare import records

sys.path.append(str(Path(__file__).resolve().parents[1] / "streets"))
from trip_ends import home_weight, work_weight


def buildings(data, location):
    pa.set_cpu_count(1)
    pa.set_io_thread_count(1)
    table = pq.ParquetFile(data / "ub_buildings.parquet").read(use_threads=False)
    lon, lat, area, subtype, kind, floors = [
        table[c].to_pylist() for c in ("lon", "lat", "area_m2", "subtype", "class", "num_floors")]
    proj = pyproj.Proj(location["projParameter"])
    offset = np.fromstring(location["netOffset"], sep=",")
    xy = np.column_stack(proj(lon, lat)) + offset
    zones = np.loadtxt("../../../data/zones.csv", delimiter=",", skiprows=1, usecols=(1,2))
    centres = cKDTree(np.column_stack(proj(zones[:,1], zones[:,0])) + offset)
    eligible = [np.array(list(map(home_weight, area, subtype, kind, floors))) > 0,
                np.array(list(map(work_weight, area, subtype, floors))) > 0]
    return xy, centres, eligible


def distance_time(net, trip):
    path, x, y = trip
    a, b = net.edges[path[0]], net.edges[path[-1]]
    return (net.length(path)-x-b.length+y, net.cost(path)/1e6-x/a.speed+y/b.speed)


def moved(router, trip, side, road, pos):
    path, x, y = trip
    a, b = (road, path[-1]) if side == 0 else (path[0], road)
    x, y = (pos, y) if side == 0 else (x, pos)
    if a == b and y < x:
        return None
    route = router.path(a,b,optional=True)
    if route:
        before = distance_time(router.net, trip)
        after = distance_time(router.net, (route, x, y))
        return before[0]-after[0], before[1]-after[1]
    return None


def same_piece(a, b):
    # A way can extend for kilometres across many separate pieces.
    return bool(a.way and a.way == b.way and {a.start, a.end} == {b.start, b.end})


def reversed_end(router, trip, side, point):
    path, x, y = trip
    edges = router.net.edges
    e = edges[path[0 if side == 0 else -1]]
    for b in path:
        f = edges[b]
        if same_piece(e, f) and f.start == e.end and e.start != e.end:
            pos = f.position(point)
            if (side == 0 and b == path[-1] and pos > y or
                    side == 1 and b == path[0] and pos < x):
                continue
            saved = moved(router, trip, side, b, pos)
            if saved and min(saved) > 0:
                return b, pos, saved
    return None


def opposite_roads(net, local, tree, centres, e, xy, zone):
    """Sort street points on the far side of the building by distance."""
    point = geo.Point(xy)
    v = np.array(e.point(e.position(xy))) - xy
    length = np.linalg.norm(v)
    if length < 1:
        return []
    ids = local[tree.query(point, predicate="dwithin", distance=150)]
    lines = np.array([net.edges[i].line for i in ids])
    if not len(lines):
        return []
    points = geo.get_coordinates(geo.line_interpolate_point(lines, geo.line_locate_point(lines, point)))
    delta = points-xy
    d = np.linalg.norm(delta, axis=1)
    keep = ((centres.query(points)[1] == zone) & (delta @ v < -0.5*d*length))
    candidates = []
    for k in np.flatnonzero(keep):
        f = net.edges[ids[k]]
        if e.way != f.way and {e.start,e.end}.isdisjoint((f.start,f.end)):
            candidates.append((d[k], int(ids[k]), f.position(xy)))
    return sorted(candidates)


def other_side(router, trip, side, candidates):
    """Test the closest far street only, allowing both its directions."""
    if not candidates:
        return None
    path, x, y = trip
    net = router.net
    closest = net.edges[candidates[0][1]]
    a = path[0 if side == 0 else -1]
    for _, b, pos in candidates:
        if not same_piece(net.edges[b], closest):
            continue
        saved = moved(router, trip, side, b, pos)
        if not saved or saved[0] < 500 or saved[1] <= 0:
            continue
        link = router.path(a, b) if not side else router.path(b, a)
        gap = distance_time(net, (link, x, pos) if not side else (link, pos, y))[0]
        if gap >= 500:
            return b, pos, saved, gap
    return None


def access(data, out):
    net, location = pickle.loads((out / "map.pkl").read_bytes())
    xy, centres, eligible = buildings(data, location)
    zones = {k: (int(t.get("fromTaz")[1:]), int(t.get("toTaz")[1:]))
             for k,t in records(data / "v25p/trips.xml", "trip")}
    router = Router(net, Path("scratch/paths.so"))
    _, label = connected_components(router.graph, connection="strong")
    core = np.bincount(label).argmax()
    local = np.array([i for i, e in enumerate(net.edges) if label[i] == core and e.small and e.length >= 5])
    tree = geo.STRtree([net.edges[i].line for i in local])
    streets = geo.STRtree([e.line for e in net.edges])
    zone = centres.query(xy)[1]
    lookup = {}
    for z in np.unique(zone):
        for side in (0,1):
            ids = np.flatnonzero((zone == z) & eligible[side])
            lookup[z,side] = ids, cKDTree(xy[ids])
    counts = Counter()
    with (out / "access.csv").open("w", newline="") as file:
        w = csv.writer(file, lineterminator="\n")
        w.writerow("id screen side road pos_m alternative pos2_m saved_m saved_s building_row shift_m route_gap_m".split())
        for key, _, _, trip in read_paths(out):
            flags = set()
            ends = zones.pop(key)
            for side in (0,1):
                path, start, end = trip
                e = net.edges[path[0 if side == 0 else -1]]
                pos = end if side else start
                point = e.point(pos)
                z = ends[side]
                ids, search = lookup[z,side]
                dist, i = search.query(point, distance_upper_bound=150)
                checks = [("reverse", reversed_end(router, trip, side, point), "")]
                if np.isfinite(dist):
                    counts["near",side] += 1
                    row = ids[i]
                    b = net.edges[streets.nearest(geo.Point(xy[row]))]
                    if same_piece(e, b):
                        counts["nearest",side] += 1
                        options = opposite_roads(net, local, tree, centres, e, xy[row], z)
                        checks.append(("across", other_side(router, trip, side, options), row))
                for name, result, source in checks:
                    if result:
                        j, p, (dm, dt) = result[:3]
                        shift = math.dist(point, net.edges[j].point(p))
                        gap = round(result[3], 2) if name == "across" else ""
                        if name == "reverse" and shift > 10:
                            counts["reverse shift over 10 m", side] += 1
                        flags.add(name)
                        counts[name,side] += 1
                        w.writerow([key, name, side, e.id, pos, net.edges[j].id, round(p,2),
                                    round(dm,2), round(dt,2), source, round(shift,2), gap])
            counts.update(flags)
            counts["both screens"] += len(flags) == 2
    if zones:
        raise ValueError("unmatched trip IDs")
    router.close()
    print(dict(counts))
    print("peak KiB", resource.getrusage(0).ru_maxrss)


if __name__ == "__main__":
    access(*map(Path, sys.argv[1:]))
