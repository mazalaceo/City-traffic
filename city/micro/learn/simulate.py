"""One simulated morning: write every driver's route, run SUMO, read back what happened."""
import gzip
import os
import re
import subprocess
import time
import xml.etree.ElementTree as ET
from xml.parsers import expat
from pathlib import Path

import numpy as np


def sumo_binary():
    """Where the SUMO program lives (installed with `pip install eclipse-sumo`)."""
    import sumo
    return str(Path(sumo.SUMO_HOME) / "bin" / "sumo")


def read_trips(path):
    """Read a SUMO demand file: <trip from= to=> or <vehicle> with a route. Returns (vType elements, drivers).

    Drivers come out sorted by departure time, which SUMO requires."""
    opener = gzip.open if str(path).endswith(".gz") else open
    vtypes, routes_by_id, drivers = [], {}, []
    with opener(path, "rb") as f:
        for _, el in ET.iterparse(f):
            if el.tag == "vType":
                vtypes.append(ET.tostring(el, encoding="unicode").strip())
            elif el.tag == "route" and el.get("id"):
                routes_by_id[el.get("id")] = el.get("edges").split()
            elif el.tag in ("vehicle", "trip"):
                inner = el.find("route")
                if inner is not None:
                    edges = inner.get("edges").split()
                elif el.get("route"):
                    edges = routes_by_id[el.get("route")]
                else:
                    edges = None
                keep = {k: v for k, v in el.attrib.items() if k not in ("id", "depart", "from", "to", "route")}
                drivers.append(dict(id=el.get("id"), depart=float(el.get("depart")), attrs=keep, edges=edges,
                                    origin=edges[0] if edges else el.get("from"),
                                    dest=edges[-1] if edges else el.get("to")))
                el.clear()
    drivers.sort(key=lambda d: d["depart"])                     # stable: equal times keep file order
    return vtypes, drivers


def write_routes(path, vtypes, drivers, routes, edge_ids):
    """Write this morning's demand: every driver, same departure as always, with today's chosen route."""
    if len(drivers) != len(routes):
        raise ValueError("need one route per driver")
    with open(path, "w") as f:
        f.write("<routes>\n")
        for v in vtypes:
            f.write("  " + v + "\n")
        for d, r in zip(drivers, routes):
            extra = "".join(f' {k}="{v}"' for k, v in d["attrs"].items())
            edges = " ".join(edge_ids[e] for e in r)
            # Preserve the existing file format when two decimals are enough.
            depart = f'{d["depart"]:.2f}'
            if float(depart) != d["depart"]:
                depart = str(d["depart"])
            f.write(f'  <vehicle id="{d["id"]}" depart="{depart}"{extra}><route edges="{edges}"/></vehicle>\n')
        f.write("</routes>\n")


def sumo_command(net, route_file, day_dir, begin, end, slice_s, seed, teleport_s):
    """The SUMO command line for one morning. All outputs go into day_dir."""
    day_dir = Path(day_dir)
    add = day_dir / "measure.add.xml"
    add.write_text(f'<additional><edgeData id="e" period="{slice_s}" file="edges.xml" withInternal="true" '
                   'excludeEmpty="true" writeAttributes="sampledSeconds speed left arrived waitingTime"/></additional>\n')
    return [sumo_binary(), "-n", str(net), "-r", str(route_file), "-a", str(add),
            "--begin", str(begin), "--end", str(end), "--seed", str(seed), "--no-step-log", "true",
            "--time-to-teleport", str(teleport_s),
            "--tripinfo-output", str(day_dir / "tripinfo.xml"),
            "--tripinfo-output.write-unfinished", "true", "--tripinfo-output.write-undeparted", "true",
            "--vehroute-output", str(day_dir / "vehroute.xml"), "--vehroute-output.exit-times", "true",
            "--vehroute-output.write-unfinished", "true", "--log", str(day_dir / "sumo.log")]


def run_sumo(cmd, day_dir):
    """Run one morning (no in-trip route changes). Returns seconds of computing time."""
    t = time.time()
    env = dict(os.environ, SUMO_HOME=str(Path(sumo_binary()).parent.parent))
    with open(Path(day_dir) / "console.txt", "w") as out:
        rc = subprocess.call(cmd, stdout=out, stderr=out, env=env)
    if rc != 0:
        raise RuntimeError(f"SUMO failed (code {rc}): see {day_dir}/console.txt and sumo.log")
    return time.time() - t


def read_tripinfo(path):
    """id -> (entry time or None, seconds waiting outside, seconds driving, finished?)."""
    out = {}
    for _, el in ET.iterparse(path):
        if el.tag == "tripinfo":
            depart = float(el.get("depart"))
            entered = depart >= 0
            finished = entered and float(el.get("arrival")) >= 0 and not el.get("vaporized")
            out[el.get("id")] = (depart if entered else None, float(el.get("departDelay")),
                                 float(el.get("duration")) if entered else 0.0, finished)
            el.clear()
    return out


def read_vehroutes(path, index):
    """id -> (route actually driven as road numbers, how many of its roads were fully passed)."""
    out = {}
    for _, el in ET.iterparse(path):
        if el.tag == "vehicle":
            # if the route changed during the trip, SUMO lists every version; the last one is what was driven
            route = el.findall(".//route")[-1]
            edges = np.array([index[e] for e in route.get("edges").split()], np.int64)
            times = route.get("exitTimes", "").split()
            passed = sum(1 for t in times if float(t) >= 0)
            out[el.get("id")] = (edges, passed)
            el.clear()
    return out


def read_edge_times(path, graph, begin, slice_s, n_slices, min_speed):
    """Table [slice, road] of seconds needed by a car that drives onto the road in that slice.

    Normally: road length / average speed of EVERY car that was on it in the slice, also cars that never got
    off it, so a jammed road looks slow and never fast. A road with no cars gets the empty-road time.
    Blocked: if not one car got through and the standing time added up to more than one whole slice, a car
    driving on then cannot finish before the slice ends: its time is one slice plus the time of the next slice."""
    table = np.tile(graph.free_time, (n_slices, 1))
    blocked = np.zeros(table.shape, bool)
    s = -1

    def measure(tag, attrs):
        nonlocal s
        if tag == "interval":
            s = int(round((float(attrs["begin"]) - begin) / slice_s))
        elif tag == "edge" and 0 <= s < n_slices:
            i = graph.index.get(attrs.get("id"))
            seconds = float(attrs.get("sampledSeconds", 0))
            if i is None or seconds <= 0 or "speed" not in attrs:
                return
            table[s, i] = graph.length[i] / max(float(attrs["speed"]), min_speed)
            nobody_out = float(attrs.get("left", 0)) + float(attrs.get("arrived", 0)) == 0
            blocked[s, i] = nobody_out and float(attrs.get("waitingTime", 0)) > slice_s

    # Each measurement goes straight into its cell, even in a long interval.
    parser = expat.ParserCreate()
    parser.StartElementHandler = measure
    with open(path, "rb") as f:
        parser.ParseFile(f)
    # work backwards, so a road blocked for many slices adds up
    later = np.zeros(table.shape[1])
    for s in range(n_slices - 1, -1, -1):
        table[s] = np.where(blocked[s], np.maximum(table[s], slice_s + later), table[s])
        later = table[s]
    return table


def count_teleports(log_path):
    """How many times SUMO lifted a stuck car off the road (a sign of gridlock)."""
    with open(log_path, errors="replace") as f:
        return len(re.findall(r"Teleporting vehicle", f.read()))
