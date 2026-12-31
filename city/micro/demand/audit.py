"""Check the supplied labels and keep a record of each completed draw."""
import csv
from collections import defaultdict
from pathlib import Path

import numpy as np

CITY = Path(__file__).resolve().parents[2] / "data"


def connectors():
    """Repeat only the connector geometry in city/scripts/model.py build_graph."""
    with (CITY / "links.csv").open() as file:
        links = list(csv.DictReader(file))
    centres = np.loadtxt(CITY / "zones.csv", delimiter=",", skiprows=1)
    for side in ("1", "2"):
        lat = np.array([float(r["lat" + side]) for r in links])
        lon = np.array([float(r["lon" + side]) for r in links])
        zones = defaultdict(set)
        for row in centres:
            distance = np.hypot((lat - row[1]) * 111.2, (lon - row[2]) * 74.7)
            for i in np.argsort(distance)[:8]:
                zones[links[i]["id"]].add(int(row[0]))
        yield zones


def check_label(pair, starts, ends):
    if pair[0] not in starts or pair[1] not in ends:
        raise ValueError("zone label incompatible with frozen street")
    return len(starts) > 1 or len(ends) > 1


def check_draw(zones, actual, ids, pos, points, columns, reference, fallback):
    """Count all ordered pairs including zeros and check the unchanged side exactly."""
    def totals(pairs):
        return np.bincount(150 * pairs[:, 0] + pairs[:, 1], minlength=150**2)

    counts = totals(actual)
    if not np.array_equal(counts, totals(zones)):
        raise ValueError("zone pair totals differ")
    fixed = 0
    if reference is not None:
        side = 0 if columns[0] == 0 else 1
        for key, values in (("ids", ids), ("pos", pos), ("points", points)):
            if not np.array_equal(values[:, side], reference[key][:, side]):
                raise ValueError("paired side changed")
        fixed = len(ids)

    fallback_trips = [0, 0]
    for zone, column, expected in fallback:
        if column in columns:
            side = columns.index(column)
            rows = zones[:, side] == zone
            if rows.sum() != expected or (expected and len(np.unique(points[rows, side], axis=0)) != 1):
                raise ValueError("fallback count or location changed")
            fallback_trips[side] += expected
    return dict(nonempty_pairs=np.count_nonzero(counts), unchanged_ends=fixed,
                fallback_starts=fallback_trips[0], fallback_ends=fallback_trips[1])
