"""Draws the marked maps for filming the pilot junctions.

Run:      python make_maps.py                     (uses osm_extract.json next to this file)
Refresh:  python make_maps.py --refresh <folder>  (rebuilds the extract from roads.json,
                                                   places.json, stops.json and ub.net.xml)
Map data (c) OpenStreetMap contributors, licence ODbL.

All positions are in metres from the junction centre: x = east, y = north.
MAPPED  = from OpenStreetMap, not checked on the street.
ASSUMED = our own choice (road width, stop line place, camera spots, phone lens).
"""
import json
import math
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Polygon, Rectangle, Wedge

HERE = Path(__file__).parent
OUT = HERE / "maps"
EXTRACT = HERE / "osm_extract.json"

LANE_M = 3.25        # ASSUMED width of one lane, metres
LENS_DEG = 65        # ASSUMED side-to-side view of a phone held sideways at 1x zoom
QUEUE_M = 40         # ASSUMED length of queue we want in the picture behind the stop line
STOP_BACK_M = 3      # ASSUMED: stop line is 3 m before the mapped pedestrian crossing

# ---------------------------------------------------------------- what to draw
# Each junction: centre, half-size of the map, approaches, camera spots, names to show.
# An approach: (OSM way the cars arrive on, "crossing" node id or "net" point or None)
JUNCTIONS = {
    "p1_tuv_shuudan": {
        "title": "P1  Төв шуудангийн уулзвар",
        "sub": "Энх тайваны өргөн чөлөө × Сүхбаатар / Чингис",
        "lat": 47.91677, "lon": 106.91625, "half": 108,
        "lights": "Lights: MAPPED in OpenStreetMap",
        # number: (name, way ids in driving order, crossing node at the stop line)
        "approaches": {
            1: ("Д.Сүхбаатарын гудамж (from north)", [111314589], 8420542535),
            2: ("Энх тайваны өргөн чөлөө (from east)", [1537180316, 1537180317, 1537180318], 8420520244),
            3: ("Чингисийн өргөн чөлөө (from south)", [-430348648], 8420678188),
            4: ("Энх тайваны өргөн чөлөө (from west)", [1057541827, 1537180319, 1527901566], 8420678184),
        },
        # letter: (x, y, approaches it is meant for, "high" or "ground", short note)
        "cameras": {
            "A": (-45, 50, [1], "high", "Төв шуудан building (4 floors MAPPED): an upper window"),
            "B": (25, 41, [2], "ground", "pavement, north-east corner"),
            "C": (-37, -33, [4], "ground", "pavement, south-west corner"),
            "D": (28, -43, [3], "ground", "pavement, south-east corner"),
        },
        # name to show: (x, y of the place, text x, text y)
        "places": {
            "Төв шуудан (post office)": (-54, 59, -72, 74),
            "Голомт банк": (-39, 39, -74, 31),
            "Сүхбаатарын талбай\n(bus stop)": (102, 35, 78, 50),
            "Ардчилсан нам": (-36, -53, -70, -58),
            "City ресторан": (6, -76, 38, -74),
            "Говь Кашмери": (5, -119, 40, -92),
        },
        "streets": [("Энх тайваны өргөн чөлөө", -74, -15, 3), ("Энх тайваны өргөн чөлөө", 70, 2, 8),
                    ("Сүхбаатарын гудамж", 9, 70, 85), ("Чингисийн ө.ч.", -22, -68, 79)],
    },
    "p2_ikh_mongol": {
        "title": "P2  Их Монгол уулзвар (candidate)",
        "sub": "Их Монгол улсын гудамж × Нийслэл хүрээ өргөн чөлөө",
        "lat": 47.89984, "lon": 106.93080, "half": 92,
        "lights": "Lights: MAPPED in OpenStreetMap",
        "approaches": {
            1: ("Их Монгол улсын гудамж (from north-west)", [680831207], 9679271396),
            2: ("Нийслэл хүрээ (from north-east)", [289029091], 1827538605),
            3: ("Их Монгол улсын гудамж (from south-east)", [-60272146], 9932898296),
            4: ("Нийслэл хүрээ (from west)", [188106439, 1011942248], 2357441872),
        },
        "cameras": {
            "A": (-12, -40, [4, 3], "ground", "pavement, south-west corner (turn the phone)"),
            "B": (18, 44, [1, 2], "ground", "pavement, north corner (turn the phone)"),
        },
        "places": {
            "← Emart Хан-Уул\n(about 160 m)": (None, None, -68, 34),
        },
        "streets": [("Нийслэл хүрээ өргөн чөлөө", -62, -20, 3), ("Нийслэл хүрээ өргөн чөлөө", 56, 36, 30),
                    ("Их Монгол гудамж", 0, 60, -58), ("Их Монгол гудамж", 40, -60, -61)],
    },
    "p3_ekh_nyalkhas": {
        "title": "Эх нялхасын уулзвар",
        "sub": "Л.Энэбишийн өргөн чөлөө × Амарсанаа / Эх нялхасын гудамж",
        "lat": 47.92338, "lon": 106.88974, "half": 100,
        "lights": "Lights: in traffic-police and JICA reports, NOT in OpenStreetMap",
        "approaches": {
            1: ("Эх нялхасын гудамж (from north)", [587347976], "net:587347976#1"),
            2: ("Л.Энэбишийн өргөн чөлөө (from north-east)", [386643952], "net:386643952#5"),
            3: ("С.Амарсанаагийн гудамж (from south)", [441135502], "net:441135502#0"),
            4: ("Л.Энэбишийн өргөн чөлөө (from west)", [441122070, 1528252078], "net:1528252078"),
        },
        "cameras": {
            "A": (-57, 19, [4], "high", "Билэг их дэлгүүр building (floors unknown)"),
            "B": (-4, -46, [4], "ground", "pavement south of the right-turn lane"),
            "C": (5, 45, [2], "ground", "pavement north of the right-turn lane"),
            "D": (70, -5, [3], "ground", "pavement, east side"),
        },
        "places": {
            "ШТС (fuel)": (-4, 61, 6, 78),
            "Билиг их дэлгүүр": (-85, 63, -68, 80),
            "Бургер Кинг": (-95, 12, -76, 44),
            "Минж плаза": (-80, -70, -66, -54),
            "Wendy Bakery": (-21, -52, -28, -68),
            "MJS ресторан": (34, -54, 14, -84),
            "Монос (pharmacy)": (64, 92, 58, 66),
        },
        "streets": [("Л.Энэбишийн өргөн чөлөө", -68, -23, 13), ("Л.Энэбишийн өргөн чөлөө", 68, 30, 24),
                    ("Эх нялхасын гудамж", -52, 55, -55), ("С.Амарсанаагийн гудамж", 45, -68, -80)],
    },
}


# ---------------------------------------------------------------- small geometry
def to_xy(lat, lon, lat0, lon0):
    """Latitude/longitude to metres east and north of (lat0, lon0)."""
    return ((lon - lon0) * 111320 * math.cos(math.radians(lat0)), (lat - lat0) * 111320)


def add(p, q, k=1.0):
    return (p[0] + k * q[0], p[1] + k * q[1])


def unit(p, q):
    """Direction of length 1 from p to q."""
    d = math.dist(p, q)
    return ((q[0] - p[0]) / d, (q[1] - p[1]) / d)


def closest_on_line(pt, line):
    """Nearest point of a broken line to pt: (distance, point, segment number)."""
    best = None
    for i, (a, b) in enumerate(zip(line, line[1:])):
        ab = (b[0] - a[0], b[1] - a[1])
        length2 = ab[0] ** 2 + ab[1] ** 2
        if length2 == 0:
            continue
        t = max(0, min(1, ((pt[0] - a[0]) * ab[0] + (pt[1] - a[1]) * ab[1]) / length2))
        p = add(a, ab, t)
        d = math.dist(pt, p)
        if best is None or d < best[0]:
            best = (d, p, i)
    return best


def walk(line, distance):
    """Point that is `distance` metres along a broken line."""
    for a, b in zip(line, line[1:]):
        seg = math.dist(a, b)
        if distance <= seg:
            return add(a, unit(a, b), distance)
        distance -= seg
    return add(line[-1], unit(line[-2], line[-1]), distance)


def bearing(p, q):
    """Compass direction from p to q: 0 = north, clockwise."""
    return math.degrees(math.atan2(q[0] - p[0], q[1] - p[1])) % 360


def between(a, b):
    """Signed smallest turn from compass direction a to b."""
    return (b - a + 180) % 360 - 180


# ---------------------------------------------------------------- map data
def refresh(folder):
    """Cut the few pieces of OpenStreetMap we need out of the big downloaded files."""
    folder = Path(folder)
    load = lambda n: json.loads((folder / n).read_text())["elements"]
    roads, places, stops = load("roads.json"), load("places.json"), load("stops.json")
    nodes = {e["id"]: e for e in roads if e["type"] == "node"}
    # boxes: (south, north, west, east)
    boxes = [(c["lat"] - .003, c["lat"] + .003, c["lon"] - .004, c["lon"] + .004) for c in JUNCTIONS.values()]
    boxes.append((47.919, 47.934, 106.883, 106.912))  # the corridor

    def inside(n):
        return any(s <= n["lat"] <= nn and w <= n["lon"] <= e for s, nn, w, e in boxes)

    ways = [w for w in roads if w["type"] == "way" and any(inside(nodes[i]) for i in w["nodes"] if i in nodes)]
    keep = {i for w in ways for i in w["nodes"]} | {i for i, n in nodes.items() if "tags" in n and inside(n)}
    out = {
        "source": "OpenStreetMap contributors, ODbL, downloaded 2026-12-30",
        "ways": [{"id": w["id"], "nodes": w["nodes"], "tags": w["tags"]} for w in ways],
        "nodes": {str(i): [nodes[i]["lat"], nodes[i]["lon"], nodes[i].get("tags", {})] for i in sorted(keep) if i in nodes},
    }
    # stop points where no crossing is mapped: end of the lane in the simulator's network (ASSUMED)
    sys.path.append("/usr/local/lib/python3.13/site-packages/sumo/tools")
    import sumolib
    net = sumolib.net.readNet(str(folder / "ub.net.xml"))
    out["net_stop"] = {}
    for c in JUNCTIONS.values():
        for _, _, at in c["approaches"].values():
            if isinstance(at, str):
                lanes = net.getEdge(at[4:]).getLanes()
                ends = [net.convertXY2LonLat(*l.getShape()[-1]) for l in lanes]
                out["net_stop"][at] = [sum(e[1] for e in ends) / len(ends), sum(e[0] for e in ends) / len(ends)]
    EXTRACT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
    print("wrote", EXTRACT)


class Area:
    """The map data moved into metres around one centre point."""

    def __init__(self, data, lat, lon):
        self.data, self.lat, self.lon = data, lat, lon
        self.node = {int(i): to_xy(v[0], v[1], lat, lon) for i, v in data["nodes"].items()}
        self.tags = {int(i): v[2] for i, v in data["nodes"].items()}
        self.ways = {w["id"]: w for w in data["ways"]}

    def line(self, way_id):
        return [self.node[i] for i in self.ways[abs(way_id)]["nodes"] if i in self.node]

    def width(self, way_id):
        tags = self.ways[abs(way_id)]["tags"]
        return int(tags.get("lanes", 2)) * LANE_M


def approach_geometry(area, spec):
    """Stop line point, upstream line, the queue point and the bar to draw."""
    _, way_ids, at = spec
    path = []
    for w in way_ids:  # join the pieces in driving order (a minus sign means "drive it backwards")
        piece = area.line(w)[::-1] if w < 0 else area.line(w)
        path += piece if not path else piece[1:]
    up = path[::-1]  # from the junction end, walking against the traffic
    if isinstance(at, str):
        lat, lon = area.data["net_stop"][at]
        target, back = to_xy(lat, lon, area.lat, area.lon), 0
    else:
        target, back = area.node[at], STOP_BACK_M
    _, hit, i = closest_on_line(target, up)
    upstream = [hit] + up[i + 1:]
    stop = walk(upstream, back)
    queue = walk(upstream, back + QUEUE_M)
    along = unit(walk(upstream, back + 1), stop)  # direction the cars drive
    right = (along[1], -along[0])
    width = area.width(way_ids[-1])
    two_way = area.ways[abs(way_ids[-1])]["tags"].get("oneway") != "yes"
    ends = (stop, add(stop, right, width / 2)) if two_way else (add(stop, right, -width / 2), add(stop, right, width / 2))
    seen = add(stop, right, width / 4) if two_way else stop
    return {"stop": seen, "queue": walk(upstream, back + QUEUE_M), "bar": ends,
            "upstream": upstream, "back": back, "width": width, "two_way": two_way}


def camera_view(cam, approach):
    """Where to point the phone, and whether stop line + queue both fit in the picture."""
    a, b = bearing(cam, approach["stop"]), bearing(cam, approach["queue"])
    spread = between(a, b)
    return {"aim": (a + spread / 2) % 360, "spread": abs(spread),
            "fits": abs(spread) <= LENS_DEG, "distance": math.dist(cam, approach["stop"])}


def road_clearance(area, pt):
    """Metres from a point to the nearest kerb (negative = standing on the road)."""
    best = 999
    for w in area.ways:
        line = area.line(w)
        if len(line) > 1:
            best = min(best, closest_on_line(pt, line)[0] - area.width(w) / 2)
    return best


# ---------------------------------------------------------------- drawing
COLORS = {"A": "#7b2cbf", "B": "#d9480f", "C": "#087f5b", "D": "#1864ab"}


def draw_roads(ax, area, points_per_m):
    for colour, extra, z in (("#7d7d7d", 1.6, 1), ("#d9d9d9", 0, 2)):
        for w in area.ways:
            line = area.line(w)
            if len(line) > 1:
                ax.plot(*zip(*line), color=colour, lw=(area.width(w) + extra) * points_per_m,
                        solid_capstyle="round", solid_joinstyle="round", zorder=z)


def draw_crossing(ax, area, node):
    """Striped pedestrian crossing across the road that holds this node."""
    # if several roads share the point, use the widest one
    for w, way in sorted(area.ways.items(), key=lambda kv: -area.width(kv[0])):
        if node in way["nodes"]:
            line = area.line(w)
            i = [n for n in way["nodes"] if n in area.node].index(node)
            d = unit(line[max(i - 1, 0)], line[min(i + 1, len(line) - 1)])
            side = (-d[1], d[0])
            half = area.width(w) / 2
            k = -half + .5
            while k < half:
                c = add(area.node[node], side, k)
                ax.plot(*zip(add(c, d, -2), add(c, d, 2)), color="#333333", lw=1.6, zorder=3,
                        solid_capstyle="butt")
                k += 1.6
            return


def label(ax, x, y, text, size=12, angle=0, **kw):
    box = dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=.85)
    ax.text(x, y, text, fontsize=size, rotation=angle, rotation_mode="anchor", ha="center",
            va="center", bbox=box, zorder=kw.pop("zorder", 7), **kw)


def scale_and_north(ax, x0, y0, length, north_x, north_y, size):
    ax.add_patch(Rectangle((x0 - 4, y0 - 4), length + 8, size * .14, fc="white", ec="none", alpha=.9, zorder=8))
    ax.plot([x0, x0 + length], [y0, y0], color="black", lw=5, solid_capstyle="butt", zorder=9)
    ax.text(x0 + length / 2, y0 + size * .03, f"{length} m", ha="center", va="bottom", fontsize=13, zorder=9)
    ax.annotate("N", xy=(north_x, north_y), xytext=(north_x, north_y - size * .14), ha="center", va="center",
                fontsize=18, fontweight="bold", zorder=9,
                arrowprops=dict(arrowstyle="-|>", lw=2.5, color="black"))


def draw_junction(data, key, cfg):
    area = Area(data, cfg["lat"], cfg["lon"])
    half = cfg["half"]
    fig = plt.figure(figsize=(9, 13.5), dpi=140)
    fig.text(.03, .975, cfg["title"], fontsize=21, fontweight="bold")
    fig.text(.03, .953, cfg["sub"], fontsize=14)
    fig.text(.03, .933, cfg["lights"], fontsize=13, color="#a61e4d")
    ax = fig.add_axes([.02, .33, .96, .59])
    ax.set_xlim(-half, half)
    ax.set_ylim(-half * .95, half * .95)
    ax.set_aspect("equal", adjustable="datalim")
    ax.set_xticks([]), ax.set_yticks([])
    ax.set_facecolor("#f4f1ea")
    points_per_m = 9 * .96 * 72 / (2 * half)
    draw_roads(ax, area, points_per_m)

    for n, tags in area.tags.items():
        if tags.get("highway") == "crossing" and max(map(abs, area.node[n])) < half:
            draw_crossing(ax, area, n)
    lights = [area.node[n] for n, t in area.tags.items()
              if t.get("highway") == "traffic_signals" and math.hypot(*area.node[n]) < 45]
    for p in lights or [(0, 0)]:
        ax.add_patch(Circle(p, half * .022, fc="#ffd43b", ec="black", lw=1.5, zorder=5))

    geo = {k: approach_geometry(area, v) for k, v in cfg["approaches"].items()}
    for num, g in geo.items():
        ax.plot(*zip(*g["bar"]), color="#e03131", lw=5, zorder=4, solid_capstyle="butt")
        # number badge a bit up the road, with an arrow pointing the way cars drive
        back = min(half * .68, 66)
        while max(map(abs, walk(g["upstream"], back))) > half * .86:
            back -= 2
        far = walk(g["upstream"], back)
        near = walk(g["upstream"], back - 16)
        if g["two_way"]:
            d = unit(far, near)
            shift = (d[1] * g["width"] / 4, -d[0] * g["width"] / 4)
            far, near = add(far, shift), add(near, shift)
        ax.annotate("", xy=near, xytext=far, zorder=6,
                    arrowprops=dict(arrowstyle="-|>,head_width=.5,head_length=.8", lw=3, color="black"))
        ax.text(*far, str(num), fontsize=17, fontweight="bold", color="white", ha="center", va="center",
                zorder=7, bbox=dict(boxstyle="circle,pad=0.25", fc="black", ec="white"))

    for name, x, y, angle in cfg["streets"]:
        label(ax, x, y, name, 12, angle, color="#222222")
    for name, (px, py, tx, ty) in cfg["places"].items():
        if px is not None:  # None = the place is outside the picture
            ax.plot([px, tx], [py, ty], color="#5c5c5c", lw=.8, zorder=5)
            ax.plot(px, py, "s", color="#5c5c5c", ms=6, zorder=5)
        label(ax, tx, ty, name, 11.5, color="#3d3d3d", zorder=7)

    rows = []
    for letter, (x, y, targets, kind, note) in cfg["cameras"].items():
        colour = COLORS[letter]
        views = {t: camera_view((x, y), geo[t]) for t in targets}
        for t, v in views.items():  # one cone for each approach this spot can film
            reach = max(math.dist((x, y), geo[t]["queue"]), v["distance"])
            # matplotlib angles start at east and go anticlockwise
            ax.add_patch(Wedge((x, y), min(reach, half * .6), 90 - v["aim"] - LENS_DEG / 2,
                               90 - v["aim"] + LENS_DEG / 2, fc=colour, alpha=.15, ec=colour, lw=1.5, zorder=3.5))
        ax.text(x, y, letter, fontsize=17, fontweight="bold", color="white", ha="center", va="center", zorder=8,
                bbox=dict(boxstyle="square,pad=0.3", fc=colour, ec="white", lw=2,
                          linestyle="--" if kind == "high" else "-"))
        sees = ", ".join(f"stop line {t}: {v['distance']:.0f} m, point {v['aim']:.0f}°" for t, v in views.items())
        rows.append((letter, colour, f"{'HIGH' if kind == 'high' else 'GROUND'}: {note}", sees))

    scale_and_north(ax, -half * .93, -half * .88, 50 if half > 95 else 40, half * .87, half * .88, half)

    # key below the map
    y = .312
    fig.text(.03, y, "Approaches (black numbers = the way cars drive in)", fontsize=13, fontweight="bold")
    for num, spec in cfg["approaches"].items():
        y -= .018
        fig.text(.03, y, f"{num}  {spec[0]}", fontsize=12.5)
    y -= .026
    fig.text(.03, y, "Where to film (compass: 0° north, 90° east)", fontsize=13, fontweight="bold")
    for letter, colour, note, sees in rows:
        y -= .020
        fig.text(.03, y, f"{letter}  {note}", fontsize=12, color=colour, fontweight="bold")
        y -= .016
        fig.text(.065, y, sees, fontsize=11.5)
    fig.text(.03, .012, "Red bar = stop line (ASSUMED place). Yellow dot = traffic light. Camera spots are ASSUMED:\n"
             "not visited. Check you may stand or film there. Footpaths and buildings are not on this map.\n"
             "Map data © OpenStreetMap contributors.", fontsize=10.5, color="#444444")
    fig.savefig(OUT / f"{key}.png")
    plt.close(fig)


# ---------------------------------------------------------------- corridor overview
CORRIDOR_LIGHTS = [  # number, lat, lon, text for the key
    (1, 47.923377, 106.889744, "Эх нялхасын уулзвар: junction lights (traffic-police reports 2021-2023, JICA 2022)"),
    (2, 47.925290, 106.895930, "Pedestrian crossing with lights on Энэбиш (MAPPED, OpenStreetMap)"),
    (3, 47.928000, 106.905000, "Баянбүрдийн тойрог: signal programme changed (2023 report); which arms: unknown"),
    (4, 47.926870, 106.887290, "Эх нялхас / Хасбаатар junction, off the corridor (2023 report)"),
]


def draw_corridor(data):
    lat0, lon0 = 47.9262, 106.8970
    area = Area(data, lat0, lon0)
    fig = plt.figure(figsize=(10, 9.5), dpi=140)
    fig.text(.03, .965, "Баянбүрд – Л.Энэбишийн өргөн чөлөө – Эх нялхас", fontsize=19, fontweight="bold")
    fig.text(.03, .937, "All traffic lights we know of on this stretch", fontsize=13)
    ax = fig.add_axes([.02, .2, .96, .72])
    ax.set_xlim(-800, 760), ax.set_ylim(-430, 430)
    ax.set_aspect("equal", adjustable="datalim")
    ax.set_xticks([]), ax.set_yticks([])
    ax.set_facecolor("#f4f1ea")
    ppm = 10 * .96 * 72 / 1560
    draw_roads(ax, area, ppm * 1.3)
    for n, tags in area.tags.items():
        if tags.get("highway") == "crossing" and tags.get("crossing") != "traffic_signals":
            p = area.node[n]
            if -800 < p[0] < 760 and -430 < p[1] < 430 and any(n in w["nodes"] and w["tags"].get("name", "").startswith("Л.Энэ")
                                                                for w in area.ways.values()):
                ax.plot(*p, "s", color="#333333", ms=6, zorder=4)
    for num, lat, lon, _ in CORRIDOR_LIGHTS:
        ax.text(*to_xy(lat, lon, lat0, lon0), str(num), fontsize=15, fontweight="bold", ha="center", va="center",
                zorder=8, bbox=dict(boxstyle="circle,pad=0.3", fc="#ffd43b", ec="black", lw=1.5))
    for name, x, y, angle in [("Л.Энэбишийн өргөн чөлөө", -240, -138, 25), ("Л.Энэбишийн өргөн чөлөө", 260, 98, 25),
                              ("С.Амарсанаагийн гудамж", -420, -415, 0), ("Эх нялхасын гудамж", -545, -50, 0),
                              ("Их тойруу", 420, -240, 55), ("Их тойруу", 690, 125, 0),
                              ("Э.Галданбошготын гудамж", 580, 385, 0), ("Чингэлтэйн тойрог", 445, 265, 0)]:
        label(ax, x, y, name, 11.5, angle)
    scale_and_north(ax, -120, -495, 250, -720, 390, 800)
    main = [to_xy(a, b, lat0, lon0) for _, a, b, _ in CORRIDOR_LIGHTS[:3]]
    legs = [math.dist(main[0], main[1]), math.dist(main[1], main[2])]
    y = .165
    for num, _, _, text in CORRIDOR_LIGHTS:
        fig.text(.03, y, f"{num}  {text}", fontsize=11.5)
        y -= .023
    fig.text(.03, y - .004, f"Straight-line distance 1→2 about {legs[0]:.0f} m, 2→3 about {legs[1]:.0f} m.  "
             "■ = crossing without lights on Энэбиш.", fontsize=11.5)
    fig.text(.03, .018, "OpenStreetMap shows no light at the junctions 1, 3 and 4: the list may be incomplete.\n"
             "Map data © OpenStreetMap contributors.", fontsize=10.5, color="#444444")
    fig.savefig(OUT / "corridor.png")
    plt.close(fig)
    return legs


# ---------------------------------------------------------------- framing examples
def draw_framing():
    """A drawn (not photographed) example of a good and a bad picture."""
    fig = plt.figure(figsize=(8, 11), dpi=140)

    def screen(box, title, colour):
        ax = fig.add_axes(box)
        ax.set_xlim(0, 160), ax.set_ylim(0, 90)
        ax.set_xticks([]), ax.set_yticks([])
        for side in ax.spines.values():
            side.set_color(colour), side.set_linewidth(5)
        ax.set_title(title, fontsize=17, color=colour, fontweight="bold", loc="left")
        ax.set_facecolor("#cfe3f5")
        return ax

    def car(ax, x, y, w, colour="#1971c2"):
        ax.add_patch(Rectangle((x, y), w, w * .55, fc=colour, ec="black", zorder=4))
        ax.add_patch(Rectangle((x + w * .2, y + w * .55), w * .6, w * .28, fc="#e7f5ff", ec="black", zorder=4))

    def tag(ax, text, xy, xytext):
        ax.annotate(text, xy=xy, xytext=xytext, fontsize=11.5, ha="center", zorder=9,
                    bbox=dict(boxstyle="round", fc="white", ec="black"), arrowprops=dict(arrowstyle="->", lw=1.8))

    ax = screen([.04, .56, .92, .36], "USEFUL: stand still, phone sideways", "#2b8a3e")
    ax.add_patch(Rectangle((0, 0), 160, 66, fc="#e9ecef"))
    ax.add_patch(Polygon([(18, 0), (150, 0), (150, 14), (60, 62), (42, 62)], fc="#adb5bd", zorder=2))
    for x0, x1 in [(62, 48), (106, 54)]:  # lane lines running into the distance
        ax.plot([x0, x1], [0, 62], color="white", lw=2, ls=(0, (6, 4)), zorder=3)
    ax.plot([30, 138], [17, 20], color="white", lw=7, zorder=3)
    for x, y, w in [(46, 24, 20), (76, 24, 21), (48, 40, 13), (66, 40, 14), (47, 51, 9), (58, 51, 9), (45, 58, 6)]:
        car(ax, x, y, w)
    ax.add_patch(Rectangle((140, 30), 3, 40, fc="#343a40", zorder=5))
    for y, c in [(66, "#e03131"), (61, "#495057"), (56, "#495057")]:
        ax.add_patch(Circle((141.5, y), 2.3, fc=c, zorder=6))
    tag(ax, "stop line: all lanes", (32, 17), (25, 5))
    tag(ax, "whole queue, far end too", (50, 60), (90, 82))
    tag(ax, "a traffic light, if\none is in view", (141, 62), (123, 42))
    tag(ax, "lanes apart from\neach other", (100, 22), (115, 6))

    ax = screen([.04, .09, .92, .36], "NOT USEFUL", "#c92a2a")
    ax.add_patch(Rectangle((0, 0), 160, 28, fc="#adb5bd"))
    car(ax, 4, 6, 30, "#868e96")
    ax.add_patch(Rectangle((38, 8), 92, 48, fc="#f08c00", ec="black", zorder=5))
    for x in range(44, 120, 15):
        ax.add_patch(Rectangle((x, 36), 11, 14, fc="#e7f5ff", ec="black", zorder=6))
    car(ax, 134, 10, 34, "#868e96")
    tag(ax, "filmed from kerb height:\na bus hides everything", (84, 56), (84, 74))
    tag(ax, "stop line not visible", (20, 3), (44, 3))
    tag(ax, "cars cut off\nat the edge", (150, 30), (142, 66))
    fig.text(.04, .965, "How the picture should look (drawing, not a photo)", fontsize=15)
    fig.text(.04, .035, "Also not useful: walking or panning, zooming in and out, upright phone,\n"
             "filming through a dirty or reflecting window, stopping in the middle of a light cycle.",
             fontsize=12)
    fig.savefig(OUT / "framing.png")
    plt.close(fig)


def report(data):
    """Print the facts about every camera spot (for the written guide)."""
    for key, cfg in JUNCTIONS.items():
        area = Area(data, cfg["lat"], cfg["lon"])
        geo = {k: approach_geometry(area, v) for k, v in cfg["approaches"].items()}
        print("==", key)
        for num, g in geo.items():
            print(f"  stop line {num}: x={g['stop'][0]:.0f} y={g['stop'][1]:.0f}")
        for letter, (x, y, targets, kind, _) in cfg["cameras"].items():
            lat = cfg["lat"] + y / 111320
            lon = cfg["lon"] + x / (111320 * math.cos(math.radians(cfg["lat"])))
            print(f"  {letter} {kind:6} {lat:.5f},{lon:.5f} kerb clearance {road_clearance(area, (x, y)):.0f} m")
            for num, g in geo.items():
                v = camera_view((x, y), g)
                print(f"      to stop line {num}: {v['distance']:3.0f} m, aim {v['aim']:3.0f}, "
                      f"spread {v['spread']:3.0f}{' *' if num in targets else ''}{'' if v['fits'] else ' (too wide)'}")


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--refresh":
        refresh(sys.argv[2])
    data = json.loads(EXTRACT.read_text())
    OUT.mkdir(exist_ok=True)
    for key, cfg in JUNCTIONS.items():
        draw_junction(data, key, cfg)
    legs = draw_corridor(data)
    draw_framing()
    report(data)
    print(f"corridor legs: {legs[0]:.0f} m, {legs[1]:.0f} m")
