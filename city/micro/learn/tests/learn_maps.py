r"""Tiny road maps with known answers, built with SUMO's netconvert, plus helpers for the tests.

The basic map (all one lane, 13.9 m/s):

              n (long way round, "l1" + "l2", about 940 m)
            /   \
   a --in--b     c --out-- d
            \   /
              m  (short way "s1" + "s2", 500 m, with a light at m that is green 20 s of every 60 s)
"""
import json
import re
import subprocess
import sys
from pathlib import Path

LEARN = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LEARN))

import simulate                                  # noqa: E402
from learning import Learner, load_config        # noqa: E402

NODES = {"a": (0, 0), "b": (200, 0), "m": (600, 0), "c": (700, 0), "d": (900, 0), "n": (450, 400)}
SHORT = [("s1", "b", "m", {}), ("s2", "m", "c", {})]
LONG = [("l1", "b", "n", {}), ("l2", "n", "c", {})]
ENDS = [("in", "a", "b", {}), ("out", "c", "d", {})]


def build(folder, name, edges, nodes=NODES, lights=None, turnarounds=False):
    """Make name.net.xml. lights = {node: (green seconds, rest of the cycle)}; 3 s of the rest is yellow."""
    folder = Path(folder)
    used = {n for e in edges for n in e[1:3]}
    lights = {n: v for n, v in (lights or {}).items() if n in used}
    (folder / f"{name}.nod.xml").write_text("<nodes>" + "".join(
        f'<node id="{n}" x="{x}" y="{y}"' + (' type="traffic_light"' if n in lights else "") + "/>"
        for n, (x, y) in nodes.items() if n in used) + "</nodes>")
    rows = []
    for eid, frm, to, extra in edges:
        attrs = dict(numLanes=1, speed=13.9)
        attrs.update(extra)
        rows.append(f'<edge id="{eid}" from="{frm}" to="{to}" ' +
                    " ".join(f'{k}="{v}"' for k, v in attrs.items()) + "/>")
    (folder / f"{name}.edg.xml").write_text("<edges>" + "".join(rows) + "</edges>")
    net = folder / f"{name}.net.xml"
    cmd = [str(Path(simulate.sumo_binary()).parent / "netconvert"), "-n", str(folder / f"{name}.nod.xml"),
           "-e", str(folder / f"{name}.edg.xml"), "-o", str(net), "--xml-validation", "never"]
    if not turnarounds:
        cmd += ["--no-turnarounds", "true"]
    subprocess.run(cmd, check=True, capture_output=True)
    text = net.read_text()
    for node, (green, red) in lights.items():
        logic = re.search(rf'<tlLogic id="{node}".*?</tlLogic>', text, re.S).group(0)
        links = len(re.search(r'state="([^"]*)"', logic).group(1))
        new = f'<tlLogic id="{node}" type="static" programID="0" offset="0">' + \
              (f'<phase duration="{green}" state="{"G" * links}"/>'
               f'<phase duration="3" state="{"y" * links}"/>' if green else "") + \
              f'<phase duration="{red - 3 if green else red}" state="{"r" * links}"/></tlLogic>'
        text = text.replace(logic, new)
    net.write_text(text)
    return str(net)


def demand(folder, per_hour=900, seconds=900, origin="in", dest="out", name="trips.xml"):
    """One trip every 3600/per_hour seconds."""
    n = int(per_hour * seconds / 3600)
    path = Path(folder) / name
    path.write_text("<routes>" + "".join(
        f'<trip id="v{i}" depart="{i * 3600 / per_hour:.1f}" from="{origin}" to="{dest}" '
        f'departLane="best" departSpeed="max"/>' for i in range(n)) + "</routes>")
    return str(path)


def learn(folder, out, net, trips, days, warm_start=None, **settings):
    """Run the daily loop for `days` mornings and return the Learner (all memory is inside)."""
    cfg = dict(net=net, trips=trips, days=days, min_days=days + 1, gap_sample=400, end_s=1500, slice_s=120)
    cfg.update(settings)
    learner = Learner(load_config(cfg), Path(folder) / out, warm_start=warm_start)
    learner.run(log=lambda *_: None)
    return learner


def uses(learner, road):
    """For each driver: does the route planned for tomorrow use this road?"""
    i = learner.graph.index[road]
    return [i in learner.routes[d][learner.chosen[d]] for d in range(learner.n)]


def share(learner, road):
    values = uses(learner, road)
    return sum(values) / len(values)


def day_lines(folder):
    return [json.loads(x) for x in (Path(folder) / "days.jsonl").read_text().splitlines()]


def run_fixed(folder, net, trips, routes_by_driver, seed=1, end=1500):
    """One morning with routes we choose ourselves. Returns (total seconds per driver, waiting included)."""
    day = Path(folder) / "fixed"
    day.mkdir(exist_ok=True)
    vtypes, drivers = simulate.read_trips(trips)
    from roadgraph import RoadGraph
    graph = RoadGraph(net)
    routes = [[graph.index[e] for e in r.split()] for r in routes_by_driver]
    simulate.write_routes(day / "r.rou.xml", vtypes, drivers, routes, graph.ids)
    simulate.run_sumo(simulate.sumo_command(net, day / "r.rou.xml", day, 0, end, 120, seed, 300), day)
    info = simulate.read_tripinfo(day / "tripinfo.xml")
    return [info[d["id"]][1] + info[d["id"]][2] for d in drivers]
