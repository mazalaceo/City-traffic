"""Keep trip_ends.py as the single source of the reference weights."""
import sys
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from scipy.spatial import cKDTree

sys.path.append(str(Path(__file__).resolve().parents[1] / "network/streets"))
import trip_ends as old

RULES = {"reference": (0, 4), "footprint": (1, 4), "upper": (2, 4),
         "residential": (3, 4), "places": (0, 5)}
SEEDS = (42, 7, 19, 73, 101)


def sources(data, net):
    pa.set_cpu_count(1)
    pa.set_io_thread_count(1)
    table = pq.ParquetFile(data / "ub_buildings.parquet").read(use_threads=False)
    lon, lat, area, subtype, kind, floors = [
        table[c].to_pylist() for c in ("lon", "lat", "area_m2", "subtype", "class", "num_floors")]
    home = np.array(list(map(old.home_weight, area, subtype, kind, floors)))
    work = np.array(list(map(old.work_weight, area, subtype, floors)))
    size, use, label = map(np.asarray, (area, subtype, kind))
    levels = np.array(floors, dtype=float)
    missing = np.isnan(levels)
    info = {"buildings": len(home), "missing_class": table["class"].null_count,
            "missing_subtype": table["subtype"].null_count,
            "missing_floors": table["num_floors"].null_count,
            "missing_class_and_floors": sum(c is None and f is None for c, f in zip(kind, floors)),
            "home": int(np.sum(home > 0)), "work": int(np.sum(work > 0))}
    small = np.isin(label, ["ger", "house", "hut", "cabin", "detached"])
    blocks = label == "apartments"
    other = ~(small | blocks)
    upper = home.copy()
    groups = {"house_or_ger": small, "apartments": blocks, "other_small": other & (size < 300),
              "other_large": other & (size >= 300)}
    for key, group in groups.items():
        active = (home > 0) & group
        known = levels[active & ~missing]
        q75 = int(np.percentile(known, 75, method="higher"))
        change = active & missing
        upper[change] = size[change] * q75
        info[key] = dict(recorded=len(known), missing=int(change.sum()), q75=q75)
    residential = home * ((use == "residential") | blocks | small | (label == "residential"))
    footprint = size * (home > 0)
    places = np.array(old.read_places(data / "places.json"))
    info.update(places=len(places), residential=int(np.sum(residential > 0)))
    weights = np.zeros((len(home) + len(places), 6))
    weights[:len(home), :5] = np.column_stack([home, footprint, upper, residential, work])
    weights[len(home):, 4] = places[:, 2]
    weights[len(home):, 5] = 1
    xy = np.vstack([net.xy(lon, lat), net.xy(places[:, 0], places[:, 1])])
    return xy, weights, info


def spread(xy, values, doors, metres):
    """Each source divides its own weight by the eligible length in reach."""
    tree = cKDTree(doors)
    pairs = cKDTree(xy).sparse_distance_matrix(tree, 150, output_type="coo_matrix")
    pairs.data[:] = metres[pairs.col]
    total = np.asarray(pairs.sum(axis=1)).ravel()
    pairs.data /= total[pairs.row]
    result = pairs.T @ values
    far = np.flatnonzero(total == 0)
    dist, nearest = tree.query(xy[far])
    snap = dist <= 200
    np.add.at(result, nearest[snap], values[far[snap]])
    return result, values[far[~snap]].sum(axis=0)


def prepare(centres, doors, metres, xy, values, zones):
    tree = cKDTree(centres)
    home_zone = tree.query(xy)[1]
    door_zone = tree.query(doors)[1]
    missed = np.zeros(values.shape[1])
    tables, empty = [], []
    for zone, centre in enumerate(centres):
        ids = np.flatnonzero(door_zone == zone)
        if not len(ids):
            raise ValueError(f"no eligible street in zone {zone}")
        mask = home_zone == zone
        weights, lost = spread(xy[mask], values[mask], doors[ids], metres[ids])
        missed += lost
        fallback = np.argmin(np.sum((doors[ids] - centre)**2, axis=1))
        for col in np.flatnonzero(weights.sum(axis=0) == 0):
            weights[fallback, col] = 1
            trips = int(np.sum(zones[:, int(col >= 4)] == zone))
            empty.append((zone, int(col), trips))
        cumulative = weights.cumsum(axis=0)
        tables.append((ids, (cumulative / cumulative[-1]).T.copy()))
    return tables, {"lost_fraction": (missed / values.sum(axis=0)).round(6).tolist(),
                    "fallback_zone_column_trips": empty}


def draw(tables, zones, rule, seed):
    # Pair random numbers by car and side, even if some zones need fallback.
    dice = np.random.default_rng(seed).random(zones.shape)
    chosen = np.empty(zones.shape, np.int32)
    for zone, (ids, cumulative) in enumerate(tables):
        for side, column in enumerate(RULES[rule]):
            rows = np.flatnonzero(zones[:, side] == zone)
            k = np.searchsorted(cumulative[column], dice[rows, side], side="right")
            chosen[rows, side] = ids[k]
    return chosen
