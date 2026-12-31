"""Shared by every pilot junction: find SUMO, make random car arrivals, run one simulation."""
import json
import os
import random
import re
import subprocess
import sys

# the shared automatic checks say which output files a run must write
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "checks"))
import runfiles                       # noqa: E402


def _sumo_home():
    if os.environ.get("SUMO_HOME"):
        return os.environ["SUMO_HOME"]
    import sumo                       # the pip package "eclipse-sumo"
    return sumo.SUMO_HOME


SUMO_HOME = _sumo_home()
sys.path.append(os.path.join(SUMO_HOME, "tools"))
import sumolib                        # noqa: E402  (SUMO's Python helper)


def tool(name):
    return os.path.join(SUMO_HOME, "bin", name)


def sumo_version():
    out = subprocess.run([tool("sumo"), "--version"], capture_output=True, text=True).stdout
    found = re.search(r"sumo\s+(?:Version\s+)?(\d+\.\d+\.\d+)", out)   # e.g. "Eclipse SUMO sumo 1.29.0"
    return found.group(1) if found else "unknown"


def arrivals(flows, seed, seconds):
    """Random arrivals: for each turn, the gaps between cars are random with the given average
    (a "Poisson" process). Same seed = same cars. Returns [(time, "from-to"), ...] by time."""
    out = []
    for move in sorted(flows):
        per_second = flows[move] / 3600.0
        if per_second <= 0:
            continue
        dice = random.Random("%s %s" % (seed, move))
        t = dice.expovariate(per_second)
        while t < seconds:
            out.append((round(t, 2), move))
            t += dice.expovariate(per_second)
    return sorted(out)


# How drivers behave. "default" = the vehicle types in junction.py. "textbook" is a sensitivity
# case, OFF unless asked for: a longer following time (tau, seconds) so that a queue empties at
# about one car every 2 seconds per lane, the usual textbook figure. ASSUMED, not measured in UB.
DRIVER_SETS = {"default": {}, "textbook": {"tau": "1.4"}}


def write_routes(J, path, flows, seed, seconds, bus_share=0.0, driver=None):
    """Write one vehicle per arrival. Returns the list of (id, scheduled time, move, type).
    driver = values that replace those of the vehicle types (see DRIVER_SETS)."""
    dice = random.Random("bus %s" % seed)
    cars, count = [], {}
    for t, move in arrivals(flows, seed, seconds):
        count[move] = count.get(move, 0) + 1
        # buses only replace cars going straight along Peace Avenue (ASSUMED share, off by default)
        bus = move in ("W-E", "E-W") and dice.random() < bus_share
        cars.append(("%s.%d" % (move, count[move]), t, move, "bus" if bus else "car"))
    with open(path, "w") as f:
        f.write("<routes>\n")
        for v in (J.CAR, J.BUS):
            f.write("  <vType %s/>\n" % " ".join('%s="%s"' % kv for kv in dict(v, **(driver or {})).items()))
        for move in sorted(flows):
            a, b = move.split("-")
            edges = " ".join(J.ARM_EDGES[a]) + " " + J.EXIT_EDGE[b]
            # a junction with slip roads gives the roads of each turn itself
            edges = getattr(J, "ROUTES", {}).get(move, edges)
            f.write('  <route id="%s" edges="%s"/>\n' % (move, edges))
        for vid, t, move, kind in cars:
            f.write('  <vehicle id="%s" type="%s" route="%s" depart="%.2f" departLane="best" '
                    'departSpeed="max"/>\n' % (vid, kind, move, t))
        f.write("</routes>\n")
    return cars


def run(J, net, lights, routes, out, seed, begin_record, end, lane_change_seconds=None):
    """Run SUMO once. Teleport is OFF, so a stuck car stays visible. Overlaps only warn."""
    options = runfiles.sumo_options(out, net, [routes], seed, end, teleport=-1)
    # lights=None means: use the program already inside the net
    if lights:
        a = options.index("-a") + 1
        options[a] = os.path.abspath(lights) + "," + options[a]
    # add the car signals (brake, indicators) to what the checks already record
    f = options.index("--fcd-output.attributes") + 1
    options[f] += ",signals"
    stats = os.path.join(out, "stats.xml")
    if lane_change_seconds is None:
        lane_change_seconds = J.LANE_CHANGE_SECONDS
    cmd = [tool("sumo")] + options + [
        "--step-length", str(J.STEP), "--lanechange.duration", str(lane_change_seconds),
        "--device.fcd.begin", str(begin_record), "--statistic-output", stats]
    subprocess.run(cmd, check=True, capture_output=True)
    names = dict(fcd="fcd.xml.gz", trips="tripinfo.xml", collisions="collisions.xml",
                 tls="tls_states.xml", log="sumo.log")
    return dict({k: os.path.join(out, v) for k, v in names.items()}, stats=stats)


def load_flows(folder):
    with open(os.path.join(folder, "flows.json")) as f:
        return json.load(f)["per_hour"]
