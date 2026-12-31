"""Make a small TEST recording by really running SUMO on a made-up junction.

Nothing here is a real place and no number is measured: it only tests the viewer page.
The shape of the junction and the number of cars are ASSUMED.

Run:  python3 make_sample.py OUT.ubtrace.json            (normal traffic)
      python3 make_sample.py OUT.ubtrace.json --busy     (many cars, to test speed)
"""
import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

import sumo  # the pip package that carries the SUMO programs

BIN = os.path.join(sumo.SUMO_HOME, "bin")
STEP = 0.5  # seconds between recorded moments (ASSUMED)
SEED = 1

# Four roads meeting at one signal. Each arm is 180 m long (ASSUMED).
ARMS = {"north": (0, 180), "east": (180, 0), "south": (0, -180), "west": (-180, 0)}
LANES = {"north": 3, "south": 3, "east": 2, "west": 2}  # lanes into the junction (ASSUMED)


def write(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def build_network(folder):
    """Write the road description and let netconvert turn it into a SUMO network."""
    nodes = ['<node id="C" x="0" y="0" type="traffic_light"/>']
    edges = []
    for name, (x, y) in ARMS.items():
        nodes.append(f'<node id="{name}" x="{x}" y="{y}"/>')
        n = LANES[name]
        edges.append(f'<edge id="{name}_in" from="{name}" to="C" numLanes="{n}" speed="13.9" width="3.2" sidewalkWidth="2.5"/>')
        edges.append(f'<edge id="{name}_out" from="C" to="{name}" numLanes="{n}" speed="13.9" width="3.2" sidewalkWidth="2.5"/>')
    write(f"{folder}/n.nod.xml", "<nodes>" + "".join(nodes) + "</nodes>")
    write(f"{folder}/n.edg.xml", "<edges>" + "".join(edges) + "</edges>")
    crossings = "".join(f'<crossing node="C" edges="{a}_in {a}_out" width="4"/>' for a in ARMS)
    write(f"{folder}/n.con.xml", "<connections>" + crossings + "</connections>")
    subprocess.run([f"{BIN}/netconvert", "-n", f"{folder}/n.nod.xml", "-e", f"{folder}/n.edg.xml",
                    "-x", f"{folder}/n.con.xml", "-o", f"{folder}/net.net.xml",
                    "--tls.cycle.time", "90", "--no-turnarounds", "true", "--walkingareas", "true",
                    "--no-warnings", "true"], check=True)


def build_trips(folder, busy):
    """Cars arriving at random. The hourly amounts are ASSUMED."""
    scale = 4.0 if busy else 1.0
    movements = {  # from -> {to: cars per hour}
        "north": {"south": 480, "east": 130, "west": 120},
        "south": {"north": 460, "west": 130, "east": 120},
        "east": {"west": 270, "north": 90, "south": 80},
        "west": {"east": 280, "south": 90, "north": 80},
    }
    lines = ['<routes>',
             '<vType id="car" length="4.5" width="1.8" probability="0.93"/>',
             '<vType id="bus" length="12" width="2.5" vClass="bus" probability="0.07"/>']
    lines.append('<vTypeDistribution id="mix" vTypes="car bus"/>')
    for a, tos in movements.items():
        for b, rate in tos.items():
            lines.append(f'<flow id="{a}-{b}" type="mix" from="{a}_in" to="{b}_out" begin="0" end="{600 if busy else 400}" '
                         f'probability="{rate * scale / 3600:.4f}" departLane="best" departSpeed="max"/>')
    write(f"{folder}/trips.rou.xml", "\n".join(lines) + "</routes>")


def run_sumo(folder, end):
    write(f"{folder}/add.xml",
          f'<additional><timedEvent type="SaveTLSStates" source="C" dest="{folder}/tls.xml"/></additional>')
    subprocess.run([f"{BIN}/sumo", "-n", f"{folder}/net.net.xml", "-r", f"{folder}/trips.rou.xml",
                    "-a", f"{folder}/add.xml", "--step-length", str(STEP), "--end", str(end),
                    "--seed", str(SEED), "--fcd-output", f"{folder}/fcd.xml",
                    "--fcd-output.signals", "true", "--lanechange.duration", "2",
                    "--time-to-teleport", "-1", "--collision.action", "warn",
                    "--tripinfo-output", f"{folder}/trips.out.xml",
                    "--statistic-output", f"{folder}/stats.xml",
                    "--no-step-log", "true", "--no-warnings", "true"], check=True)


def sumo_version():
    text = subprocess.run([f"{BIN}/sumo", "--version"], capture_output=True, text=True, check=True).stdout
    return text.split("\n")[0].split()[-1]


def shape_of(text):
    return [[float(v) for v in p.split(",")[:2]] for p in text.split()]


def read_network(path):
    root = ET.parse(path).getroot()
    lanes, junctions, crossings, links = [], [], [], []
    ends = {}  # lane id -> last point (the stop line)
    for e in root.findall("edge"):
        fn = e.get("function", "")
        for lane in e.findall("lane"):
            shape = shape_of(lane.get("shape"))
            width = float(lane.get("width", 3.2))
            if fn == "crossing":
                crossings.append({"id": lane.get("id"), "width": width, "shape": shape})
            elif fn != "walkingarea" and lane.get("allow") != "pedestrian":  # leave pavements out
                lanes.append({"id": lane.get("id"), "edge": e.get("id"), "index": int(lane.get("index")),
                              "width": width, "internal": fn == "internal", "shape": shape})
                ends[lane.get("id")] = shape[-1]
    for j in root.findall("junction"):
        if j.get("type") != "internal" and j.get("shape"):
            junctions.append({"id": j.get("id"), "shape": shape_of(j.get("shape"))})
    for c in root.findall("connection"):
        a = f'{c.get("from")}_{c.get("fromLane")}'
        if c.get("tl") and a in ends:
            links.append({"i": int(c.get("linkIndex")), "from": a, "to": f'{c.get("to")}_{c.get("toLane")}',
                          "dir": c.get("dir"), "x": ends[a][0], "y": ends[a][1]})
    links.sort(key=lambda k: k["i"])
    return lanes, junctions, crossings, links


def read_vehicles(folder, lane_number):
    """One entry per car, with one number per recorded step (from SUMO's own output)."""
    info = {}
    routes = {}
    for f in ET.parse(f"{folder}/trips.rou.xml").getroot().findall("flow"):
        routes[f.get("id")] = (f.get("from"), f.get("to"))
    sizes = {"car": (4.5, 1.8), "bus": (12.0, 2.5)}
    for _, el in ET.iterparse(f"{folder}/fcd.xml"):
        if el.tag != "timestep":
            continue
        step = round(float(el.get("time")) / STEP)
        for v in el.findall("vehicle"):
            vid = v.get("id")
            if vid not in info:
                frm, to = routes[vid.rsplit(".", 1)[0]]
                kind = v.get("type")
                info[vid] = {"id": vid, "type": kind, "length": sizes[kind][0], "width": sizes[kind][1],
                             "from": frm, "to": to, "start": step,
                             "x": [], "y": [], "a": [], "v": [], "l": [], "s": []}
            car = info[vid]
            car["x"].append(round(float(v.get("x")) * 10))
            car["y"].append(round(float(v.get("y")) * 10))
            car["a"].append(float(v.get("angle")))
            car["v"].append(round(float(v.get("speed")) * 10))
            car["l"].append(lane_number[v.get("lane")])
            car["s"].append(int(v.get("signals", 0)))
        el.clear()
    return list(info.values())


def read_lights(folder):
    """Keep one row each time the lights change."""
    rows, last = [], None
    for el in ET.parse(f"{folder}/tls.xml").getroot().findall("tlsState"):
        state = el.get("state")
        if state != last:
            rows.append([round(float(el.get("time")) / STEP), state])
            last = state
    return rows


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def make(out, busy=False, end=None):
    end = end or (600 if busy else 420)
    with tempfile.TemporaryDirectory() as folder:
        build_network(folder)
        build_trips(folder, busy)
        run_sumo(folder, end)
        lanes, junctions, crossings, links = read_network(f"{folder}/net.net.xml")
        lane_number = {lane["id"]: n for n, lane in enumerate(lanes)}
        vehicles = read_vehicles(folder, lane_number)
        phases = [r for r in read_lights(folder) if r[0] < round(end / STEP)]
        stats = ET.parse(f"{folder}/stats.xml").getroot()
        counts = stats.find("vehicles")
        finished = sum(1 for _ in ET.parse(f"{folder}/trips.out.xml").getroot().findall("tripinfo"))
        trace = {
            "format": "ubtrace", "version": 1,
            "meta": {
                "title": "Test junction (made up)", "place": "Not a real place", "lat": 0, "lon": 0,
                "scenario": "busy test" if busy else "viewer test", "seed": SEED, "step_s": STEP, "t0": 0,
                "n_steps": round(end / STEP), "clock_start": "08:00",
                "sumo_version": sumo_version(),
                "net_sha256": sha(f"{folder}/net.net.xml"), "trips_sha256": sha(f"{folder}/trips.rou.xml"),
                "facts": [
                    {"status": "ASSUMED", "text": "This junction is made up to test the page. It is not a real place.",
                     "source": "viewer/tests/make_sample.py"},
                    {"status": "ASSUMED", "text": "Road shape, lanes, light timing and number of cars are all our choice.",
                     "source": "viewer/tests/make_sample.py"},
                ],
                "result": {
                    "scheduled": int(counts.get("loaded")), "entered": int(counts.get("inserted")),
                    "finished": finished, "waiting_outside": int(counts.get("waiting")),
                    "teleports": int(stats.find("teleports").get("total")),
                    "overlaps": int(stats.find("safety").get("collisions")),
                },
            },
            "lanes": lanes, "junctions": junctions, "crossings": crossings, "links": links,
            "phases": phases, "vehicles": vehicles,
        }
    with open(out, "w", encoding="utf-8") as f:
        json.dump(trace, f, ensure_ascii=False, separators=(",", ":"))
    return trace


if __name__ == "__main__":
    t = make(sys.argv[1], busy="--busy" in sys.argv)
    peak = max(sum(1 for v in t["vehicles"] if v["start"] <= k < v["start"] + len(v["x"]))
               for k in range(t["meta"]["n_steps"]))
    print("cars:", len(t["vehicles"]), "most at once:", peak, "light changes:", len(t["phases"]),
          "result:", t["meta"]["result"])
