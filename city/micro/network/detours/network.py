"""Read directed streets and legal passenger turns. Distances in metres, times in microseconds."""
import ctypes as ct
from dataclasses import dataclass
import gzip
import json
import math
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from shapely.geometry import LineString, Point

sys.path.append(str(Path(__file__).resolve().parents[2] / "demand"))
from streets import passenger, coords

LOCAL = {"residential", "living_street", "service", "road", "unclassified"}


@dataclass(slots=True)
class Edge:
    id: str
    start: str
    end: str
    length: float
    speed: float
    kind: str
    way: str
    name: str
    line: LineString

    @property
    def small(self):
        return self.kind in LOCAL

    def point(self, pos):
        if not 0 <= pos <= self.length:
            raise ValueError((self.id, pos, self.length))
        return self.line.interpolate(pos / self.length, normalized=True).coords[0]

    def position(self, xy):
        return self.length * self.line.project(Point(xy), normalized=True)


def piece(old, k):
    return old if not k else f"{old}~{k}"


def read_map(folder):
    parts = json.loads((folder / "old_to_new.json").read_text())
    raw = {piece(old, k): name for old, seq in parts.items() for k, name in enumerate(seq)}
    edges, index, xy = [], {}, {}
    lanes, via_next, links = {}, {}, []
    with gzip.open(folder / "working.net.xml.gz") as f:
        for _, el in ET.iterparse(f):
            a = el.attrib
            if el.tag == "location":
                location = dict(a)
            elif el.tag == "edge":
                group = [l.attrib for l in el.findall("lane") if passenger(l.attrib)]
                for l in group:
                    lanes[l["id"]] = float(l["length"]), float(l["speed"])
                if not a.get("function") and group:
                    key, lane = a["id"], group[0]
                    way = re.match(r"-?(\d+)", raw.get(key, key))
                    index[key] = len(edges)
                    edges.append(Edge(key, a["from"], a["to"], float(lane["length"]),
                                      max(float(l["speed"]) for l in group),
                                      a["type"].split(".")[-1], way[1] if way else "",
                                      a.get("name", ""), LineString(coords(lane["shape"]))))
                el.clear()
            elif el.tag == "junction":
                if a["type"] != "internal":
                    xy[a["id"]] = float(a["x"]), float(a["y"])
                el.clear()
            elif el.tag == "connection":
                first = a["from"] + "_" + a["fromLane"]
                last = a["to"] + "_" + a["toLane"]
                if passenger(a) and first in lanes and last in lanes:
                    if first.startswith(":"):
                        via_next[first, last] = a.get("via")
                    else:
                        links.append((index[a["from"]], index[a["to"]], last, a.get("via"), a["dir"]))
                el.clear()
    turns = {}
    for i, j, last, via, direction in links:
        if edges[i].end != edges[j].start:
            raise ValueError("disconnected turn")
        length, seconds, seen = 0, edges[i].length / edges[i].speed, set()
        while via:
            if via in seen:
                raise ValueError("internal cycle")
            seen.add(via)
            if (via, last) not in via_next:
                break
            dist, speed = lanes[via]
            length += dist
            seconds += dist / speed
            via = via_next[via, last]
        else:
            value = round(seconds * 1e6), length, direction
            if (i, j) not in turns or value < turns[i, j]:
                turns[i, j] = value
    return Network(edges, turns, xy), location, parts


class Network:
    def __init__(self, edges, turns, xy):
        self.edges, self.turns, self.xy = edges, turns, xy
        self.index = {e.id: i for i, e in enumerate(edges)}

    def cost(self, path):
        """From first street start to final street start."""
        return sum(self.turns[a, b][0] for a, b in zip(path, path[1:]))

    def length(self, path):
        return (sum(self.edges[i].length for i in path)
                + sum(self.turns[a, b][1] for a, b in zip(path, path[1:])))


class Router:
    """Use the existing demand/paths.cpp search with a one-pair interface."""
    def __init__(self, net, library):
        self.net = net
        self.lib = ct.CDLL(str(library.resolve()))
        ptr, num = ct.c_void_p, ct.c_int
        self.lib.build.argtypes = [num, num, ptr, ptr, ptr]
        self.lib.build.restype = ptr
        self.lib.routes.argtypes = [ptr, num, ptr, ptr, ptr, ptr, num]
        self.lib.release.argtypes = [ptr]
        self.lib.release.restype = None
        n = len(net.edges)
        i, j = zip(*net.turns)
        graph = csr_matrix(([v[0] for v in net.turns.values()], (i, j)), shape=(n, n))
        table = graph.tocoo()
        self.graph = graph
        self.handle = self.lib.build(n, table.nnz, table.row.ctypes.data, table.col.ctypes.data,
                                     table.data.ctypes.data)
        self.buffer = (num * n)()
        self.offset = (num * 2)()

    def close(self):
        self.lib.release(self.handle)

    def path(self, a, b, check=False, optional=False):
        ok = self.lib.routes(self.handle, 1, ct.byref(ct.c_int(a)), ct.byref(ct.c_int(b)),
                             self.offset, self.buffer, len(self.buffer))
        if optional and ok == -1:
            return None
        if ok != 1:
            raise ValueError(("unreachable", a, b))
        path = self.buffer[:self.offset[1]]
        if path[0] != a or path[-1] != b:
            raise ValueError("wrong route ends")
        if check and self.net.cost(path) != dijkstra(self.graph, indices=a)[b]:
            raise ValueError("time disagrees with independent search")
        return path


def ramps(data, net, location, parts):
    """Locate the two vanished ramp starts by geometry and downstream junction."""
    offset = np.fromstring(location["netOffset"], sep=",")
    replacements = {}
    with gzip.open(data / "bench60/net.xml.gz") as file:
        for _, el in ET.iterparse(file):
            if el.tag == "location":
                if el.get("projParameter") != location["projParameter"]:
                    raise ValueError("projection differs")
                offset -= np.fromstring(el.get("netOffset"), sep=",")
            if el.tag == "edge" and el.get("id") in (
                    "39886950-AddedOffRampEdge", "81339374#2-AddedOffRampEdge"):
                old = el.get("id")
                base = old.split("-Added")[0]
                target = net.edges[net.index[piece(base, len(parts[base])-1)]]
                start = offset + coords(el.find("lane").get("shape"))[0]
                pos = target.position(start)
                error = math.dist(start, target.point(pos))
                if target.end != el.get("to") or error > 10 or old in net.index:
                    raise ValueError("unmatched ramp")
                print(old, target.id, round(pos, 2), "offset m", round(error, 2))
                replacements[old] = target.id, pos
            if el.tag == "edge":
                el.clear()
    return replacements
