"""
STEP 1 - turn raw map + population into the small tables the model needs.

  data/links.csv  one row per road piece and direction (length, lanes, speed, signal at its end?)
  data/turns.csv  which road piece leads into which (respects one-way streets and turn bans)
  data/zones.csv  150 neighbourhoods: people living there + how strongly they attract trips

Usage: python3 build_inputs.py population.tif places.json
Needs: pip install rasterio scikit-learn pyproj sumolib
"""
import csv
import json
import pathlib
import sys

import numpy as np
import rasterio
import sumolib
from rasterio.windows import from_bounds
from sklearn.cluster import KMeans

DATA = pathlib.Path(__file__).resolve().parent.parent / "data"
net = sumolib.net.readNet(str(DATA / "ub.net.xml.gz"))
edges = [e for e in net.getEdges() if e.allows("passenger")]
index = {e.getID(): i for i, e in enumerate(edges)}


def speed_limit(e):
    """Speed limit in km/h. Where the map has none, SUMO's converter fills in 100 (or 80 on tertiary roads),
    which would make unlabelled side roads faster than Peace Avenue. ASSUMED instead: 60, because nearly
    every road here that does have a limit on the map says 60."""
    kmh, kind = round(e.getSpeed() * 3.6), e.getType().replace("highway.", "").replace("_link", "")
    return 60 if kmh >= 100 or (kind == "tertiary" and kmh == 80) else kmh


with open(DATA / "links.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow("id name type length_m lanes speed_kmh signal from_node to_node lat1 lon1 lat2 lon2 shape".split())
    for e in edges:
        lanes = sum(l.allows("passenger") for l in e.getLanes())       # bus-only lanes do not count for cars
        pts = [net.convertXY2LonLat(*p) for p in e.getShape()]
        (lo1, la1), (lo2, la2) = pts[0], pts[-1]
        w.writerow([e.getID(), e.getName(), e.getType().replace("highway.", ""), round(e.getLength(), 1), lanes,
                    speed_limit(e), int(e.getToNode().getType().startswith("traffic_light")),
                    e.getFromNode().getID(), e.getToNode().getID(),
                    round(la1, 6), round(lo1, 6), round(la2, 6), round(lo2, 6),
                    ";".join(f"{la:.5f} {lo:.5f}" for lo, la in pts)])
with open(DATA / "turns.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["from_link", "to_link"])
    for e in edges:
        for o in e.getOutgoing():
            if o.getID() in index:
                w.writerow([index[e.getID()], index[o.getID()]])

# --- people: WorldPop 2026, one value per ~100 m square ---
box = (106.62, 47.84, 107.20, 48.02)
src = rasterio.open(sys.argv[1])
win = from_bounds(*box, src.transform)
grid = np.maximum(np.nan_to_num(src.read(1, window=win), nan=0), 0)
r, c = np.nonzero(grid)
people = grid[r, c].astype(float)
T = src.window_transform(win)
lon, lat = T.c + (c + .5) * T.a, T.f + (r + .5) * T.e
KX, KY = 74.7, 111.2                       # km per degree of longitude / latitude at Ulaanbaatar
xy = np.c_[lon * KX, lat * KY]
km = KMeans(150, n_init=4, random_state=1).fit(xy, sample_weight=people)
pop = np.bincount(km.labels_, people, 150)

# --- destinations: how much each kind of place attracts morning trips. ASSUMED weights. ---
WEIGHT = {"university": 40, "college": 15, "school": 12, "kindergarten": 5, "hospital": 25, "clinic": 6,
          "marketplace": 30, "bank": 3, "restaurant": 1.5, "cafe": 1, "fast_food": 1, "pharmacy": 1,
          "townhall": 10, "government": 10, "mall": 25, "department_store": 15, "supermarket": 1.5}
attr = np.zeros(150)
for e in json.load(open(sys.argv[2]))["elements"]:
    t = e.get("tags", {})
    la = e.get("lat") or e.get("center", {}).get("lat")
    lo = e.get("lon") or e.get("center", {}).get("lon")
    if la is None:
        continue
    wt = (WEIGHT.get(t.get("amenity"), 0) + (WEIGHT.get(t.get("office"), 6) if "office" in t else 0)
          + (WEIGHT.get(t.get("shop"), 1) if "shop" in t else 0) + (40 if t.get("landuse") == "industrial" else 0))
    if wt:
        d = np.hypot(*(km.cluster_centers_ - [lo * KX, la * KY]).T)
        attr[d.argmin()] += wt
with open(DATA / "zones.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["zone", "lat", "lon", "people", "attraction"])
    for i, (x, y) in enumerate(km.cluster_centers_):
        w.writerow([i, round(y / KY, 6), round(x / KX, 6), round(pop[i]), round(attr[i], 1)])
print(len(edges), "road pieces; people", round(pop.sum()), "; attraction points", round(attr.sum()))
