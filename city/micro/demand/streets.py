"""Read the passenger turn graph, junction footprints and candidate street points."""
import gzip
import xml.etree.ElementTree as ET
from dataclasses import dataclass

import numpy as np
import pyproj
import shapely as geo
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components


def passenger(a):
    if "allow" in a:
        return bool({"passenger", "all"} & set(a["allow"].split()))
    return not {"passenger", "all"} & set(a.get("disallow", "").split())


def coords(shape):
    return [tuple(map(float, p.split(",")[:2])) for p in shape.split()]


def bridge_field(tags):
    return any("bridge" in key.casefold() for key in tags)


def street_ok(tags, lanes, speed):
    """ASSUMED conservative access screen on the converted map."""
    if tags.get("type") not in {"highway.residential", "highway.living_street",
                                "highway.service", "highway.unclassified", "highway.road"}:
        return False
    label = " ".join(tags.values()).casefold()
    return (not tags.get("function") and not tags["id"].startswith(":")
            and lanes == 1 and speed <= 8.34
            and not any(s in label for s in ("гүүр", "bridge", "ramp", "flyover", "overpass",
                                             "motorway", "trunk", "_link", "tunnel"))
            and not bridge_field(tags)
            and not {"tunnel", "ramp", "is_tunnel", "is_ramp", "expressway"} & tags.keys())


@dataclass
class Street:
    name: str
    source: str
    target: str
    length: float
    speed: float
    line: object
    eligible: bool


class Network:
    def __init__(self, path):
        self.edges = []
        self.index = {}
        self.junctions = {}
        shapes = []
        roads, endpoints, lane_shapes = [], [], []
        bridge_fields = missing_shapes = 0
        lanes, links, via_next = {}, [], {}
        with gzip.open(path) as file:
            for _, item in ET.iterparse(file):
                a = item.attrib
                if item.tag == "location":
                    self.project = pyproj.Proj(a["projParameter"])
                    self.offset = np.fromstring(a["netOffset"], sep=",")
                elif item.tag == "edge":
                    group = item.findall("lane")
                    allowed = [lane.attrib for lane in group if passenger(lane.attrib)]
                    for lane in allowed:
                        lanes[lane["id"]] = float(lane["length"]) / float(lane["speed"])
                    if not a.get("function"):
                        for lane in group:
                            roads.append(a["id"])
                            endpoints.append((a["from"], a["to"]))
                            lane_shapes.append(geo.LineString(coords(lane.get("shape"))))
                    if not a.get("function") and allowed:
                        lane = allowed[0]
                        speed = max(float(x["speed"]) for x in allowed)
                        tags = dict(a)
                        tags.update({p.get("key"): p.get("value") for p in item.iter("param")})
                        bridge_fields += bridge_field(tags)
                        self.index[a["id"]] = len(self.edges)
                        self.edges.append(Street(a["id"], a["from"], a["to"], float(lane["length"]),
                                                 speed, geo.LineString(coords(lane["shape"])),
                                                 street_ok(tags, len(group), speed)))
                    item.clear()
                elif item.tag == "junction" and a["type"] != "internal":
                    self.junctions[a["id"]] = (float(a["x"]), float(a["y"]))
                    xy = coords(a.get("shape", ""))
                    if len(xy) >= 3:
                        shapes.append(geo.Polygon(xy))
                    elif xy:
                        shapes.append(geo.MultiPoint(xy).convex_hull)
                    else:
                        missing_shapes += 1
                        shapes.append(geo.Point(self.junctions[a["id"]]))
                    item.clear()
                elif item.tag == "connection":
                    if passenger(a):
                        first = a["from"] + "_" + a["fromLane"]
                        last = a["to"] + "_" + a["toLane"]
                        if first in lanes and last in lanes:
                            if a["from"].startswith(":"):
                                via_next[first, last] = a.get("via")
                            else:
                                links.append((a["from"], a["to"], last, a.get("via")))
                    item.clear()
        self.crossings = crossing_streets(roads, endpoints, lane_shapes)
        self.evidence = dict(external_lanes=len(roads), passenger_streets_with_bridge_field=bridge_fields,
                             junctions=len(shapes), missing_junction_shapes=missing_shapes,
                             streets_at_unconnected_crossings=len(self.crossings))
        self.shapes = geo.STRtree(geo.make_valid(shapes))
        self.turns = self.turn_graph(links, lanes, via_next)
        _, label = connected_components(self.turns, connection="strong")
        self.core = label == np.bincount(label).argmax()
        nodes = {key: i for i, key in enumerate(self.junctions)}
        self.nodes = np.array([nodes[e.target] for e in self.edges], np.int32)

    def turn_graph(self, links, lanes, via_next):
        cost = {}
        for source, target, last, via in links:
            i, j = self.index[source], self.index[target]
            street = self.edges[i]
            if street.target != self.edges[j].source:
                raise ValueError("disconnected turn")
            seconds = street.length / street.speed
            seen = set()
            while via:
                if via in seen:
                    raise ValueError("loop in internal lane chain")
                seen.add(via)
                if (via, last) not in via_next:
                    break
                seconds += lanes[via]
                via = via_next[via, last]
            else:
                time = round(seconds * 1e6)
                cost[i, j] = min(cost.get((i, j), time), time)
        n = len(self.edges)
        i, j = zip(*cost)
        return csr_matrix((list(cost.values()), (i, j)), shape=(n, n), dtype=np.int64)

    def xy(self, lon, lat):
        return np.column_stack(self.project(lon, lat)) + self.offset

    def candidates(self):
        lines = [e.line for e in self.edges]
        keep = self.core & np.array([e.eligible and e.length >= 10 for e in self.edges])
        crossings = np.array([e.name in self.crossings for e in self.edges])
        self.evidence["crossing_exclusions"] = int(np.sum(keep & crossings))
        keep &= ~crossings
        ids = np.flatnonzero(keep)
        length = np.array([self.edges[i].length for i in ids])
        pieces = np.ceil(length / 10).astype(int)
        edge = np.repeat(ids, pieces).astype(np.int32)
        step = np.repeat(length / pieces, pieces)
        local = np.arange(len(edge)) - np.repeat(pieces.cumsum() - pieces, pieces)
        pos = (local + .5) * step
        fraction = pos / np.repeat(length, pieces)
        xy = geo.get_coordinates(geo.line_interpolate_point(np.array(lines)[edge], fraction,
                                                             normalized=True))
        safe = outside(self.shapes, xy)
        self.evidence["points_near_junctions_removed"] = int((~safe).sum())
        return edge[safe], pos[safe], xy[safe], step[safe]


def crossing_streets(roads, endpoints, lines):
    """A crossing with no shared junction can indicate a bridge on either street."""
    excluded = set()
    a, b = geo.STRtree(lines).query(lines, predicate="crosses")
    for i, j in zip(a, b):
        if i < j and set(endpoints[i]).isdisjoint(endpoints[j]):
            excluded.update((roads[i], roads[j]))
    return excluded


def outside(shapes, xy):
    """ASSUMED 2 m clearance, including unrelated junctions."""
    safe = np.ones(len(xy), bool)
    hits, _ = shapes.query(geo.points(xy), predicate="dwithin", distance=2)
    safe[hits] = False
    return safe
