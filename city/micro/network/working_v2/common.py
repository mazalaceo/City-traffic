"""Shared pieces: finding the other folders, reading files, and "is this road already on our map?"."""
import json
import os
import sys

import numpy as np
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
STREETS = os.path.join(HERE, "..", "streets")
CITY = os.path.join(HERE, "..", "..", "..")
for folder in (STREETS, os.path.join(CITY, "micro", "checks")):
    sys.path.append(folder)
SUMO_HOME = os.environ.get("SUMO_HOME", "/usr/local/lib/python3.13/site-packages/sumo")
sys.path.append(SUMO_HOME + "/tools")
sys.path.append(os.environ.get("EXTRA_PYTHON_LIBS", ""))     # optional folder holding pyarrow and shapely

from street_rules import KX, KY   # noqa: E402

MAIN_CLASSES = ("motorway", "trunk", "primary", "secondary", "tertiary")
BOX = (106.505, 47.789, 107.456, 48.057)     # the study area (longitude, latitude)
SAME_PLACE = 15.0      # metres: a road point this close to our map is already on it (ASSUMED)
ALREADY = 0.8          # a road piece with this share of points on our map is not missing (ASSUMED)


def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)["elements"]


def dense(xy, step):
    """The same line with a point at least every `step` metres. xy: array of (longitude, latitude)."""
    out = [xy[:1]]
    for a, b in zip(xy[:-1], xy[1:]):
        n = max(1, int(np.hypot((b - a)[0] * KX, (b - a)[1] * KY) // step))
        out.append(a + (b - a) * (np.arange(1, n + 1) / n)[:, None])
    return np.vstack(out)


def length_km(xy):
    d = np.diff(xy, axis=0) * [KX, KY]
    return float(np.hypot(d[:, 0], d[:, 1]).sum()) / 1000


class OurMainRoads:
    """The main roads in the frozen download, for "how much of this line do we already have?"."""

    def __init__(self, elements):
        pos = {e["id"]: (e["lon"], e["lat"]) for e in elements if e["type"] == "node"}
        ways = [e for e in elements if e["type"] == "way"]
        self.ids = {w["id"] for w in ways}
        points = np.vstack([dense(np.array([pos[n] for n in w["nodes"]]), 5) for w in ways])
        self.tree = cKDTree(points * [KX, KY])

    def covered(self, xy):
        """Share of the line's points that lie within SAME_PLACE of one of our roads."""
        return float((self.tree.query(xy * [KX, KY])[0] <= SAME_PLACE).mean())


def main_segments(folder, ours):
    """Every Overture main-road segment inside the box, with how much of it our download already has."""
    import pyarrow.parquet as pq          # needs:  pip install pyarrow shapely
    import shapely
    out = []
    for n, r in enumerate(pq.read_table(os.path.join(folder, "segment.parquet")).to_pylist()):
        if r["subtype"] != "road" or r["class"] not in MAIN_CLASSES:
            continue
        xy = dense(shapely.get_coordinates(shapely.from_wkb(r["geometry"])), 20)
        inside = xy[(xy[:, 0] > BOX[0]) & (xy[:, 0] < BOX[2]) & (xy[:, 1] > BOX[1]) & (xy[:, 1] < BOX[3])]
        if len(inside) < 2:
            continue
        source = (r.get("sources") or [{}])[0]
        record = source.get("record_id") or ""
        out.append({"segment": n, "class": r["class"], "subclass": r["subclass"],
                    "name": (r.get("names") or {}).get("primary") or "",
                    "way": int(record[1:].split("@")[0]) if record.startswith("w") else 0, "record": record,
                    "edited": str(source.get("update_time") or "")[:10], "km": length_km(inside),
                    "covered": ours.covered(inside), "middle": inside[len(inside) // 2]})
    return out


def is_missing(seg, ours):
    return seg["way"] not in ours.ids and seg["covered"] < ALREADY
