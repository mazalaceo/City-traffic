"""Read the files a SUMO run leaves behind, and make the SUMO options that write them.

One run folder holds: summary.xml, tripinfo.xml, vehroutes.xml, collisions.xml, fcd.xml.gz (where every car is,
every second), tls_states.xml (what every light shows, every second) and sumo.log.
"""
import gzip
import html
import os
import re
import subprocess
import xml.etree.ElementTree as ET

from netfile import Net, open_text


class Missing(Exception):
    """A file a check needs is not there, so the check cannot say yes or no."""


def find(run_dir, name):
    for path in (os.path.join(run_dir, name), os.path.join(run_dir, name + ".gz")):
        if os.path.exists(path):
            return path
    raise Missing(f"{name} is not in {run_dir}")


def rows(path, tag):
    """All <tag ...> elements, one at a time, without loading the whole file into memory."""
    try:
        with open_text(path) as f:
            context = ET.iterparse(f, events=("start", "end"))
            _, root = next(context)
            for event, el in context:
                if event == "end" and el.tag == tag:
                    yield el
                    root.clear()
    except ET.ParseError:
        raise Missing(f"{path} is incomplete (was the run stopped half way?)")


def options_used(path):
    """SUMO writes the options of the run into a comment at the top of its output files."""
    with open_text(path) as f:
        head = f.read(20000)
    head = head.split("-->")[0] if "<!--" in head else ""
    return dict(re.findall(r'<([\w.\-]+) value="([^"]*)"', head))


def summary(run_dir):
    out = [{k: float(v) for k, v in el.attrib.items()} for el in rows(find(run_dir, "summary.xml"), "step")]
    if not out:
        raise Missing("summary.xml has no steps")
    return out


def per_run(route_files, n):
    """One list of route files for each of n runs.

    route_files is either files shared by all runs ["r.xml"], or one list per run [["a.xml"], ["b.xml"]]."""
    if isinstance(route_files, str):
        route_files = [route_files]
    if route_files and not isinstance(route_files[0], str):
        if len(route_files) == 1:
            return [route_files[0]] * n
        if len(route_files) != n:
            raise Missing(f"{len(route_files)} groups of route files for {n} runs: give one for all, or one per run")
        return [list(g) for g in route_files]
    return [list(route_files)] * n


def routes(paths):
    """{car id: (departure second, list of roads or None)} from one or more route / trip files."""
    cars = {}
    for path in [paths] if isinstance(paths, str) else paths:
        with open_text(path) as f:
            root = ET.parse(f).getroot()
        named = {r.get("id"): r.get("edges").split() for r in root.findall("route")}
        if root.find("flow") is not None:
            raise Missing("the route file uses <flow>; the checks need one <vehicle> or <trip> per car")
        for el in root:
            if el.tag not in ("vehicle", "trip"):
                continue
            inner = el.find("route")
            edges = inner.get("edges").split() if inner is not None else named.get(el.get("route"))
            cars[el.get("id")] = (float(el.get("depart")), edges)
    if not cars:
        raise Missing("the route file has no cars")
    return cars


def driven_routes(run_dir):
    """{car id: roads actually driven (the last route, if the car changed its mind)}."""
    out = {}
    for el in rows(find(run_dir, "vehroutes.xml"), "vehicle"):
        found = el.findall("route") or el.findall("routeDistribution/route")
        if found:
            out[el.get("id")] = found[-1].get("edges").split()
    return out


KEEP_BYTES = 80e6      # position files up to this size (packed) are kept in memory after one reading
_kept = {}             # the last one read: (file, size, time changed) -> [(second, cars)]


def positions(run_dir, every=None, need_pos=True):
    """Yield (second, {car id: (x, y, angle, speed, lane, pos)}) from the position file.

    SUMO writes one car per line, so the lines are cut at the quote marks. This is several times faster than a
    general XML reader, and the steps we do not want (every=10: keep one in 10 s) are not even taken apart."""
    path = find(run_dir, "fcd.xml")
    stat = os.stat(path)
    key = (os.path.abspath(path), stat.st_size, stat.st_mtime_ns)
    if key in _kept:
        for t, cars in _kept[key]:
            if every is None or abs(t / every - round(t / every)) <= 1e-6:
                if need_pos and cars and next(iter(cars.values()))[5] is None:
                    raise Missing("the position file needs --fcd-output.attributes x,y,angle,speed,pos,lane")
                yield t, cars
        return
    # several checks read the same file one after the other: keep the whole of it, unless it is very big
    keep = [] if every is None and stat.st_size <= KEEP_BYTES else None
    needed = ["id", "x", "y", "angle", "speed", "lane"] + (["pos"] if need_pos else [])
    order, t, cars, closed = None, None, None, False
    try:
        with open_text(path) as f:
            for line in f:
                if cars is not None and "<vehicle " in line:
                    part = line.split('"')
                    if order is None or len(part) != order[0]:       # learn which attribute is where
                        names = [p.split()[-1].rstrip("=") for p in part[:-1:2]]
                        at = {name: 2 * i + 1 for i, name in enumerate(names)}
                        if any(n not in at for n in needed):
                            raise Missing("the position file needs --fcd-output.attributes x,y,angle,speed,pos,lane")
                        order = (len(part), at["id"], at["x"], at["y"], at["angle"], at["speed"], at["lane"],
                                 at.get("pos"))
                    _, i, x, y, a, s, l, p = order
                    if "&" in line:
                        part = [html.unescape(q) for q in part]
                    cars[part[i]] = (float(part[x]), float(part[y]), float(part[a]), float(part[s]), part[l],
                                     None if p is None else float(part[p]))
                elif "<timestep " in line:
                    t = float(line.split('"')[1])
                    wanted = every is None or abs(t / every - round(t / every)) <= 1e-6
                    cars = {} if wanted else None
                    if wanted and line.rstrip().endswith("/>"):       # an empty step
                        if keep is not None:
                            keep.append((t, cars))
                        yield t, cars
                        cars = None
                elif "</timestep>" in line:
                    if cars is not None:
                        if keep is not None:
                            keep.append((t, cars))
                        yield t, cars
                    cars = None
                elif "</fcd-export>" in line:
                    closed = True
    except (EOFError, gzip.BadGzipFile):
        closed = False
    if not closed:
        raise Missing(f"{path} is incomplete (was the run stopped half way?)")
    if keep is not None:
        _kept.clear()                                # one file at a time
        _kept[key] = keep


def frames(run_dir, every=1):
    """Yield (second, {car id: where it is}) from the position file, one look every `every` seconds.

    Runs with shorter steps (say 0.5 s) work too: the in-between steps are skipped."""
    for t, cars in positions(run_dir, every):
        yield t, {v: {"lane": c[4], "pos": c[5], "speed": c[3], "x": c[0], "y": c[1], "angle": c[2]}
                  for v, c in cars.items()}


def light_states(run_dir):
    """{second: {light id: state letters}}."""
    out = {}
    for el in rows(find(run_dir, "tls_states.xml"), "tlsState"):
        out.setdefault(float(el.get("time")), {})[el.get("id")] = el.get("state")
    return out


def sumo_options(run_dir, net, route_files, seed, end, teleport=-1):
    """SUMO options that write everything the checks need into run_dir (also writes the small add-on file).

    teleport=-1 means SUMO never lifts a stuck car off the road, so faults stay visible.
    """
    os.makedirs(run_dir, exist_ok=True)
    lights = sorted({p["tl"] for p in Net(net).programs})
    add = os.path.join(run_dir, "record.add.xml")
    with open(add, "w") as f:
        f.write("<additional>\n" + "".join(
            f'    <timedEvent type="SaveTLSStates" source="{tl}" dest="tls_states.xml"/>\n' for tl in lights)
            + "</additional>\n")

    def out(name):
        return os.path.abspath(os.path.join(run_dir, name))

    return ["-n", os.path.abspath(net), "-r", ",".join(os.path.abspath(r) for r in route_files),
            "-a", os.path.abspath(add), "--seed", str(seed), "--end", str(end),
            "--time-to-teleport", str(teleport), "--no-step-log", "true",
            "--summary-output", out("summary.xml"),
            "--tripinfo-output", out("tripinfo.xml"), "--tripinfo-output.write-unfinished", "true",
            "--vehroute-output", out("vehroutes.xml"), "--vehroute-output.write-unfinished", "true",
            "--collision-output", out("collisions.xml"), "--collision.check-junctions", "true",
            "--collision.action", "warn",          # only report overlaps; never remove or move cars
            "--fcd-output", out("fcd.xml.gz"), "--fcd-output.attributes", "x,y,angle,speed,pos,lane",
            "--log", out("sumo.log")]


def sumo_binary(name="sumo"):
    try:
        import sumo
        return os.path.join(sumo.SUMO_HOME, "bin", name)
    except ImportError:
        return os.path.join(os.environ["SUMO_HOME"], "bin", name) if "SUMO_HOME" in os.environ else name


def simulate(run_dir, net, route_files, seed, end, teleport=-1):
    cmd = [sumo_binary()] + sumo_options(run_dir, net, route_files, seed, end, teleport)
    done = subprocess.run(cmd, capture_output=True, text=True)
    if done.returncode:
        raise Missing("SUMO stopped with an error: " + done.stderr[-1500:])


def result(check, status, lines, data=None):
    """One check's answer.  status is PASS, FAIL or INCONCLUSIVE."""
    return dict(check=check, status=status, lines=lines, data=data or {})
