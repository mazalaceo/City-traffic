"""Read a SUMO network file (.net.xml or .net.xml.gz) into plain Python objects.

Words used here:
- edge: one direction of a road.  lane: one lane of an edge.
- internal lane: a short lane INSIDE a junction (its name starts with ':').
- link: one permitted way through a junction, from one lane to another.
- request index: the link's number in the junction's own "who gives way" table.
- linkIndex: the link's number in the traffic light's state string.  These two numbers differ when one
  light controls several junctions.
"""
import gzip
import math
import xml.etree.ElementTree as ET

HALF_WIDTHS = 1.8   # metres; two cars closer than this are in each other's way (ASSUMED, two half widths)


def open_text(path):
    """Open a plain or gzip file as text."""
    path = str(path)
    return gzip.open(path, "rt", encoding="utf-8") if path.endswith(".gz") else open(path, encoding="utf-8")


def junction_of_lane(lane_id):
    """':J1_3_0' -> 'J1'.  Only for internal lanes."""
    return lane_id[1:].rsplit("_", 2)[0]


def along(shape, step=0.5):
    """Points every `step` metres along a line of (x, y) points: list of (distance from start, x, y)."""
    out, s0 = [], 0.0
    for a, b in zip(shape, shape[1:]):
        length = math.dist(a, b)
        n = int(length / step) + 1
        for i in range(n):
            f = i / n
            out.append((s0 + f * length, a[0] + f * (b[0] - a[0]), a[1] + f * (b[1] - a[1])))
        s0 += length
    out.append((s0, shape[-1][0], shape[-1][1]))
    return out


class Net:
    def __init__(self, path):
        with open_text(path) as f:
            root = ET.parse(f).getroot()

        # lanes and edges
        self.lanes, self.edges = {}, {}
        for e in root.findall("edge"):
            self.edges[e.get("id")] = dict(frm=e.get("from"), to=e.get("to"), function=e.get("function", ""))
            for l in e.findall("lane"):
                shape = [tuple(float(v) for v in p.split(",")[:2]) for p in l.get("shape").split()]
                self.lanes[l.get("id")] = dict(edge=e.get("id"), index=int(l.get("index")),
                                               length=float(l.get("length")), shape=shape,
                                               speed=float(l.get("speed", 13.89)))

        # junctions and their "foes" (paths that touch) and "response" (who must give way) tables
        self.junctions = {}
        for j in root.findall("junction"):
            if j.get("type") == "internal":
                continue
            requests = {}
            for r in j.findall("request"):
                # the strings are read from the RIGHT: last character = request index 0
                requests[int(r.get("index"))] = (
                    {i for i, c in enumerate(r.get("foes")[::-1]) if c == "1"},
                    {i for i, c in enumerate(r.get("response")[::-1]) if c == "1"})
            self.junctions[j.get("id")] = dict(type=j.get("type"), requests=requests,
                                               int_lanes=(j.get("intLanes") or "").split())

        connections = root.findall("connection")
        # second part of a split (two-step) path through a junction: internal lane -> next internal lane
        next_part = {}
        for c in connections:
            if c.get("from").startswith(":") and c.get("via"):
                next_part[f'{c.get("from")}_{c.get("fromLane")}'] = c.get("via")

        # the links themselves
        self.links = []
        for c in connections:
            frm, to = c.get("from"), c.get("to")
            crossing = self.edges.get(to, {}).get("function") == "crossing"
            if frm.startswith(":") and not crossing:
                continue                                  # the inside part of a link we already have
            chain, via = [], c.get("via")
            while via:
                chain.append(via)
                via = next_part.get(via)
            to_lane = f'{to}_{c.get("toLane")}'
            if crossing:
                junction = junction_of_lane(to_lane)
            elif chain:
                junction = junction_of_lane(chain[0])
            else:
                junction = self.edges[frm]["to"]
            table = self.junctions.get(junction, {}).get("int_lanes", [])
            places = chain + ([to_lane] if crossing else [])
            request = next((table.index(x) for x in places if x in table), None)
            self.links.append(dict(
                frm=frm, to=to, from_lane=f'{frm}_{c.get("fromLane")}', to_lane=to_lane, chain=chain,
                junction=junction, request=request, crossing=crossing, dir=c.get("dir"),
                tl=c.get("tl"), li=int(c.get("linkIndex", -1)), li2=int(c.get("linkIndex2", -1))))

        # traffic light programs
        self.programs = []
        for t in root.findall("tlLogic"):
            phases = [dict(duration=float(p.get("duration")), state=p.get("state"),
                           next=[int(x) for x in p.get("next", "").split()]) for p in t.findall("phase")]
            self.programs.append(dict(tl=t.get("id"), program=t.get("programID"), phases=phases))

    def links_of(self, tl):
        return [k for k in self.links if k["tl"] == tl]

    def foes(self, a, b):
        """Do the paths of links a and b cross or merge?  (Only known inside one junction.)"""
        if a["junction"] != b["junction"] or a["request"] is None or b["request"] is None:
            return False
        reqs = self.junctions[a["junction"]]["requests"]
        return b["request"] in reqs[a["request"]][0] or a["request"] in reqs[b["request"]][0]

    def paths_touch(self, a, b):
        """Do the drawn paths of two links inside the junction come within a car's width of each other?"""
        def points(k):
            lanes = k["chain"] or ([k["to_lane"]] if k["crossing"] else [])
            return [(x, y) for l in lanes for _, x, y in along(self.lanes[l]["shape"])]
        pa, pb = points(a), points(b)
        if not pa or not pb:
            return True                      # no drawing to look at: assume they touch
        return any(math.dist(p, q) < HALF_WIDTHS for p in pa for q in pb)

    def yields(self, a, b):
        """Do the junction rules say link a must give way to link b?"""
        if a["junction"] != b["junction"] or a["request"] is None or b["request"] is None:
            return False
        return b["request"] in self.junctions[a["junction"]]["requests"][a["request"]][1]
