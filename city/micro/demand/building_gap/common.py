"""Small readers shared by the diagnostic and its controlled mixtures."""
import gzip
import hashlib
import json
import math
import re
from pathlib import Path
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
LOCAL = {"residential", "living_street", "unclassified", "service", "road"}
MAIN = {"tertiary", "secondary", "primary", "trunk", "motorway"}
VERSION = 1


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    with open(path, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def save(path, value):
    """Replace a completed record atomically; never reuse an unfinished write."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(path.suffix + ".part")
    with part.open("w") as stream:
        json.dump(value, stream, sort_keys=True, separators=(",", ":"), allow_nan=False)
        stream.write("\n")
        stream.flush()
        import os
        os.fsync(stream.fileno())
    part.replace(path)
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def elements(path, tag, route_input=False):
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rb") as stream:
        context = ET.iterparse(stream, events=("start", "end"))
        _, root = next(context)
        if route_input:
            require(root.tag == "routes", "unsupported demand root")
        stack = [root.tag]
        for event, item in context:
            if event == "start":
                stack.append(item.tag)
                if route_input:
                    require(tuple(stack) in (("routes", "vehicle"), ("routes", "vehicle", "route")),
                            f"unsupported demand element: {item.tag}")
            if event == "end" and item.tag == tag:
                yield item
                root.clear()
            if event == "end":
                stack.pop()


def permits(lane):
    allow = lane.get("allow", "all").split()
    deny = lane.get("disallow", "").split()
    return ("all" in allow or "passenger" in allow) and not ({"all", "passenger"} & set(deny))


class Network:
    def __init__(self, path):
        self.edges, self.lanes, self.connections, self.nodes = {}, {}, {}, {}
        opener = gzip.open if str(path).endswith(".gz") else open
        with opener(path, "rb") as stream:
            context = ET.iterparse(stream, events=("start", "end"))
            _, root = next(context)
            for event, item in context:
                if event != "end":
                    continue
                if item.tag == "edge":
                    name = item.attrib["id"]
                    lanes = item.findall("lane")
                    for lane in lanes:
                        self.lanes[lane.attrib["id"]] = (name, permits(lane))
                    if not name.startswith(":"):
                        usable = [lane for lane in lanes if permits(lane)]
                        self.edges[name] = dict(
                            length=float(lanes[0].attrib["length"]),
                            speed=max((float(lane.attrib["speed"]) for lane in usable), default=0),
                            kind=item.get("type", "").split(".")[-1],
                            a=item.get("from"), b=item.get("to"), usable=bool(usable))
                    root.clear()
                elif item.tag == "junction":
                    self.nodes[item.attrib["id"]] = item.get("type", "")
                    root.clear()
                elif item.tag == "connection":
                    a, b = item.attrib["from"], item.attrib["to"]
                    if not a.startswith(":") and not b.startswith(":"):
                        left = self.lanes[f'{a}_{item.attrib["fromLane"]}'][1]
                        right = self.lanes[f'{b}_{item.attrib["toLane"]}'][1]
                        via = item.get("via")
                        if left and right and (not via or self.lanes[via][1]):
                            self.connections.setdefault((a, b), []).append(
                                (item.get("dir", ""), item.get("state", ""), bool(item.get("tl"))))
                    root.clear()
                elif item.tag in ("type", "tlLogic"):
                    root.clear()
        self.moves = {}
        for pair, conns in self.connections.items():
            dirs = {c[0] for c in conns}
            require(len(dirs) == 1, f"ambiguous turn direction {pair}")
            yields = [c[1] == "m" and not c[2] for c in conns]
            self.moves[pair] = (next(iter(dirs)), int(all(yields)), int(any(yields)))
        self.main_nodes = {e["b"] for e in self.edges.values() if e["kind"] in MAIN}
        self.short_nodes = {e[k] for e in self.edges.values() if e["length"] < 5 for k in ("a", "b")}


def routes(path, net):
    out = {}
    for item in elements(path, "vehicle", route_input=True):
        attrs = dict(item.attrib)
        name = attrs.pop("id")
        require(name not in out, "duplicate route car")
        route = item.find("route")
        require(route is not None, "vehicle without explicit route")
        require(len(item) == 1 and set(route.attrib) == {"edges"}, "unsupported route content")
        edges = route.attrib["edges"].split()
        require(bool(edges) and all(e in net.edges and net.edges[e]["usable"] for e in edges),
                "unknown or forbidden passenger edge")
        require(all(pair in net.moves for pair in zip(edges, edges[1:])), "invalid passenger route turn")
        require(math.isfinite(float(attrs["depart"])), "invalid departure")
        for key, edge in (("departPos", edges[0]), ("arrivalPos", edges[-1])):
            if key in attrs:
                pos = float(attrs[key])
                require(0 <= pos <= net.edges[edge]["length"] + 0.001, "endpoint outside edge")
        out[name] = {"attrs": attrs, "edges": edges}
        item.clear()
    require(out, "empty routes")
    return out


def same_cars(a, b):
    require(set(a) == set(b), "car IDs differ")
    require(all(float(a[k]["attrs"]["depart"]) == float(b[k]["attrs"]["depart"]) for k in a),
            "car departure times differ")


def settings(path):
    with open(path) as stream:
        head = stream.read(8000).split("-->", 1)[0]
    def pick(key):
        match = re.search(rf'<{key} value="([^"]+)"', head)
        require(match is not None, f"missing source setting {key}")
        return match.group(1)
    return {"seed": int(pick("seed")), "end": float(pick("end")),
            "time-to-teleport": float(pick("time-to-teleport"))}


def events(path, horizon):
    text = Path(path).read_text()
    require("Error:" not in text, "SUMO log has an error")
    end = re.search(r"Simulation ended at time: ([0-9.]+)", text)
    require(end is not None and math.isclose(float(end.group(1).rstrip(".")), horizon), "incomplete source log")
    out = []
    for line in text.splitlines():
        if "Teleporting vehicle '" not in line:
            continue
        match = re.search(r"Teleporting vehicle '([^']+)'; (waited too long \([^)]+\)), lane='([^']+)', time=([0-9.]+)", line)
        if match is None:
            match = re.search(r"Teleporting vehicle '([^']+)'; ((?:junction collision|collision) with vehicle '[^']+'), "
                              r"lane='([^']+)'(?:, gap=[-0-9.]+)?, time=([0-9.]+)", line)
        require(match is not None, "unknown lift log format")
        car, why, lane, time = match.groups()
        t = float(time.rstrip("."))
        require(0 <= t < horizon, "lift outside horizon")
        out.append(dict(car=car, why=why, lane=lane, time=t))
    summary = re.search(r"Teleports: (\d+)", text)
    require(summary is None or int(summary.group(1)) == len(out), "lift total differs from SUMO summary")
    return out


def trips(path, cars, horizon, lifts):
    lifted = {e["car"] for e in lifts}
    require(lifted <= set(cars), "unknown lifted car")
    out = {}
    for item in elements(path, "tripinfo"):
        name = item.attrib["id"]
        require(name in cars and name not in out, "unknown or duplicate tripinfo car")
        keys = ("depart", "arrival", "waitingTime", "timeLoss", "departDelay", "routeLength", "duration", "departPos")
        row = {k: float(item.attrib[k]) for k in keys}
        require(all(math.isfinite(v) for v in row.values()), "nonfinite tripinfo")
        scheduled = float(cars[name]["attrs"]["depart"])
        require(0 <= scheduled < horizon, "scheduled outside horizon")
        require(row["arrival"] < horizon and row["depart"] < horizon, "tripinfo outside horizon")
        require(row["arrival"] < 0 or 0 <= row["depart"] <= row["arrival"], "invalid arrival chronology")
        require(row["depart"] < 0 or row["depart"] >= scheduled, "departed before schedule")
        removed = item.get("vaporized", "") not in ("", "end")
        row["unfinished"] = int(row["arrival"] < 0 or removed)
        row["never"] = int(row["depart"] < 0)
        elapsed = horizon - scheduled
        lower = elapsed if row["never"] else row["timeLoss"] + row["departDelay"]
        require(0 <= lower <= elapsed + 0.01, "invalid delay bound")
        require(row["never"] or min(row["timeLoss"], row["departDelay"], row["waitingTime"]) >= 0,
                "negative entered-car delay")
        row["lower"] = lower
        row["upper"] = elapsed if row["unfinished"] or name in lifted else lower
        out[name] = row
        item.clear()
    require(set(out) == set(cars), "missing tripinfo cars, including undeparted")
    return out
