"""OSM evidence separate from any route savings."""
from collections import defaultdict
import gzip
import json
import re
import math

import pyproj
from shapely.geometry import Point, LineString


def heading(edge):
    x, y = edge.line.coords[0]
    u, v = edge.line.coords[-1]
    d = math.hypot(u-x, v-y) or 1
    return (u-x)/d, (v-y)/d


def opposite(a, b):
    return sum(x*y for x, y in zip(heading(a), heading(b))) < -0.8


class Evidence:
    def __init__(self, roads, relations, suppress_uturns=False):
        self.suppress_uturns = suppress_uturns
        self.lines = {}
        self.ways = {str(e["id"]): e for e in roads if e["type"] == "way"}
        self.nodes = {str(e["id"]): e for e in roads if e["type"] == "node"}
        self.at = defaultdict(list)
        for way, obj in self.ways.items():
            for i, node in enumerate(obj.get("nodes", [])):
                self.at[str(node)].append((way, i))
        self.rules = defaultdict(list)
        for r in relations:
            if r["tags"].get("type") != "restriction":
                continue
            members = {m["role"]: str(m["ref"]) for m in r["members"]}
            if (len(r["members"]) == 3 and set(members) == {"from", "via", "to"}
                    and any(m["role"] == "via" and m["type"] == "node" for m in r["members"])):
                self.rules[members["via"]].append((members["from"], members["to"],
                                                   r["tags"], str(r["id"])))

    @classmethod
    def read(cls, data, location):
        with gzip.open(data / "v25p/working.net.xml.gz", "rt") as f:
            header = f.read(50000).split("<net ")[0]
        suppress = '<no-turnarounds.except-deadend value="true"' in header
        roads, relations = [json.loads((data / "osm" / name).read_text())["elements"]
                            for name in ("roads.json", "relations.json")]
        source = cls(roads, relations, suppress)
        project = pyproj.Proj(location["projParameter"])
        dx, dy = map(float, location["netOffset"].split(","))
        points = {}
        for key, node in source.nodes.items():
            x, y = project(node["lon"], node["lat"])
            points[key] = x+dx, y+dy
        for way, obj in source.ways.items():
            ids = [str(i) for i in obj["nodes"]]
            if len(ids) >= 2 and all(n in points for n in ids):
                source.lines[way] = LineString([points[n] for n in ids])
        return source

    def source_heading(self, edge, point):
        line = self.lines.get(edge.way)
        if line is None or line.distance(Point(point)) > 35:
            return None
        pos = line.project(Point(point))
        x, y = line.interpolate(max(0, pos-10)).coords[0]
        u, v = line.interpolate(pos+10).coords[0]
        d = math.hypot(u-x, v-y)
        if d:
            sign = -1 if self.tags(edge)["oneway"] == "-1" else 1
            h = sign*(u-x)/d, sign*(v-y)/d
            if sum(a*b for a,b in zip(h, heading(edge))) > 0:
                return h
        return None

    def confirm_pair(self, a, b, near, move):
        if near is None:
            left, right = a, b
        elif a.small:
            left, right = near, b
        else:
            left, right = a, near
        p = left.point(0) if left is near else a.point(a.length-move.skip_a)
        q = right.point(right.length) if right is near else b.point(move.skip_b)
        h, g = self.source_heading(left,p), self.source_heading(right,q)
        return bool(h and g and sum(x*y for x,y in zip(h,g)) < -0.8)

    def tags(self, e):
        return self.ways.get(e.way, {}).get("tags", {})

    def oneway(self, e):
        return self.tags(e).get("oneway") in ("yes", "1", "true", "-1")

    def restriction(self, a, b):
        if a.end != b.start:
            return ""
        for src, dst, tags, key in self.rules.get(a.end, ()):
            rule = tags.get("restriction", "")
            if (src != a.way or "except" in tags or "restriction:conditional" in tags
                    or not rule):
                continue
            if src == dst and not (rule == "no_u_turn" and a.start == b.end):
                continue
            if (rule.startswith("no_") and dst == b.way or
                    rule.startswith("only_") and dst != b.way):
                return key + " " + rule
        return ""

    def paired(self, near, far):
        a, b = self.tags(near), self.tags(far)
        return (near.way != far.way and self.oneway(near) and self.oneway(far)
                and a.get("name") and a.get("name") == b.get("name") and opposite(near, far))

    def point(self, node):
        n = self.nodes[str(node)]
        return n["lon"]*74700, n["lat"]*111200

    def directions(self, node):
        """OSM heading at a shared point, from adjacent original coordinates."""
        for way, i in self.at.get(node, ()):
            obj = self.ways[way]
            tags, nodes = obj["tags"], obj["nodes"]
            if not tags.get("name") or tags.get("oneway") not in ("1","true","yes","-1"):
                continue
            a, b = nodes[max(0,i-1)], nodes[min(i+1,len(nodes)-1)]
            if str(a) not in self.nodes or str(b) not in self.nodes:
                continue
            x, y = self.point(a)
            u, v = self.point(b)
            d = math.hypot(u-x,v-y)
            if d:
                sign = -1 if tags["oneway"] == "-1" else 1
                yield way, tags["name"], (sign*(u-x)/d, sign*(v-y)/d)

    def divided(self, a, b):
        if a == b or a not in self.nodes or b not in self.nodes:
            return ""
        if math.dist(self.point(a), self.point(b)) > 35:
            return ""
        for i, name, h in self.directions(a):
            for j, other, g in self.directions(b):
                if i != j and name == other and sum(x*y for x,y in zip(h,g)) < -0.8:
                    return f"opposing oneway ways {i} and {j} at the two nodes ({name})"
        return ""

    def classify(self, a, b, near=None):
        ban = self.restriction(a, b)
        if ban:
            return "MAPPED", "restriction " + ban
        if (self.suppress_uturns and a.start == b.end and a.end == b.start
                and a.start != a.end and a.way and a.way == b.way
                and not any(node in self.rules for node in re.findall(r"\d+", a.end))):
            return "OUR CHOICE", "exact reversal suppressed except at dead ends (net header)"
        if a.end != b.start and self.paired(a, b):
            return "MAPPED", "return between opposing named oneway ways"
        if near is not None and a.end != b.start:
            far = b if a.small else a
            if self.paired(near, far):
                return "MAPPED", "opposing named oneway ways (crossing rights unknown)"
        if a.end == b.start:
            if a.way in self.ways and b.way in self.ways:
                return "UNKNOWN", "turn absent in net, no matched ban, permission unknown"
            return "UNKNOWN", "turn absent in net, incomplete source ways"
        if self.divided(a.end, b.start):
            return "UNKNOWN", "opposing ways nearby, no direct match to the tested pair"
        return "UNKNOWN", "different junctions, no proof of through access"

    def describe(self, e):
        tags = self.tags(e)
        if not tags:
            return "outside roads extract"
        return " ".join(f"{k}={tags[k]}" for k in (
            "highway", "name", "oneway", "junction", "bridge", "layer", "tunnel",
            "access", "motor_vehicle", "turn:lanes") if k in tags)
