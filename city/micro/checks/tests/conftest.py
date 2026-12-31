"""Helpers for the tests: build tiny road networks with netconvert and drive SUMO."""
import os
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import runfiles                     # noqa: E402


def build(folder, nodes, edges, connections=None, name="net"):
    """nodes = {id: (x, y) or (x, y, extra text)}, edges = [(id, from, to, lanes, extra text)],
    connections = [(from, to, from lane, to lane)] or None to let netconvert choose.  Returns the net path."""
    folder = str(folder)
    files = {"nod": "".join(f'<node id="{i}" x="{v[0]}" y="{v[1]}" {v[2] if len(v) > 2 else ""}/>'
                            for i, v in nodes.items()),
             "edg": "".join(f'<edge id="{e[0]}" from="{e[1]}" to="{e[2]}" numLanes="{e[3]}" speed="13.9" '
                            f'{e[4] if len(e) > 4 else ""}/>' for e in edges)}
    if connections:
        files["con"] = "".join(f'<connection from="{a}" to="{b}" fromLane="{i}" toLane="{j}"/>'
                               for a, b, i, j in connections)
    roots = {"nod": "nodes", "edg": "edges", "con": "connections"}
    paths = {}
    for kind, body in files.items():
        paths[kind] = os.path.join(folder, f"{name}.{kind}.xml")
        with open(paths[kind], "w") as f:
            f.write(f"<{roots[kind]}>{body}</{roots[kind]}>")
    out = os.path.join(folder, f"{name}.net.xml")
    cmd = [runfiles.sumo_binary("netconvert"), "-n", paths["nod"], "-e", paths["edg"], "-o", out,
           "--no-turnarounds", "true"]
    if connections:
        cmd += ["-x", paths["con"]]
    done = subprocess.run(cmd, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    return out


def cross_roads(folder, lanes=1, name="net", control='type="traffic_light"'):
    """A four-way junction C with arms w, e, s, n.  Roads are called "w_in", "w_out" and so on."""
    ends = {"w": (-200, 0), "e": (200, 0), "s": (0, -200), "n": (0, 200)}
    nodes = {"C": (0, 0, control), **ends}
    edges = [(f"{k}_in", k, "C", lanes) for k in ends] + [(f"{k}_out", "C", k, lanes) for k in ends]
    return build(folder, nodes, edges, name=name)


def write_routes(path, cars, types=""):
    """cars = [(id, depart, [roads], extra text)]."""
    cars = sorted(cars, key=lambda c: c[1])
    with open(path, "w") as f:
        f.write("<routes>\n" + types + "".join(
            f'<vehicle id="{c[0]}" depart="{c[1]}" {c[3] if len(c) > 3 else ""}><route edges="{" ".join(c[2])}"/>'
            f'{c[4] if len(c) > 4 else ""}</vehicle>\n' for c in cars) + "</routes>\n")
    return str(path)


def flow(prefix, roads, per_hour, seconds):
    """Evenly spaced cars on one path."""
    n = int(per_hour * seconds / 3600)
    return [(f"{prefix}{i}", round(i * 3600 / per_hour), roads) for i in range(n)]


def set_program(net, out, tl, phases):
    """Copy of `net` with light `tl` showing phases = [(seconds, state)]."""
    import re
    text = open(net).read()
    body = "".join(f'<phase duration="{d}" state="{s}"/>' for d, s in phases)
    text, n = re.subn(rf'(<tlLogic id="{tl}"[^>]*>).*?(</tlLogic>)', rf"\g<1>{body}\g<2>", text, flags=re.S)
    assert n == 1
    open(out, "w").write(text)
    return str(out)


def drive(run_dir, net, routes, end, act, seed=1):
    """Run SUMO with all recording options; act(traci, second) may move cars about."""
    import traci
    options = runfiles.sumo_options(run_dir, net, [routes], seed, end)
    traci.start([runfiles.sumo_binary()] + options)
    try:
        for t in range(end):
            traci.simulationStep()
            act(traci, t)
    finally:
        traci.close()


@pytest.fixture
def make(tmp_path):
    return tmp_path
