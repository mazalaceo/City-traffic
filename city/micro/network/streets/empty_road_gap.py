"""Where does a lone car's time go in SUMO, and how big is each possible cause of the empty-road gap?

One car at a time drives each route (no other traffic).  The same cars are run again with one thing
switched off at a time; the difference is that thing's share:
  signals          all lights always green
  turn slow-down   speed limits inside junctions raised to the road's speed
  start/stop/give way   what is left above "cruise at the speed limit the whole way"
It reads NO measured times.  The gap itself is taken from our earlier diagnosis: the published median ratio
(SUMO time / map service's empty-road estimate, 0.60), so shares of the gap are rough.

Usage:
  python3 empty_road_gap.py --net AC_fixed.net.xml --bench-net net.xml.gz --routes lone_cars.rou.xml \
          --osm roads.json --out DIR [--ratio 0.60]
"""
import argparse
import collections
import gzip
import json
import os
import re
import statistics
import subprocess
import sys
import xml.etree.ElementTree as ET

SUMO_HOME = os.environ.get("SUMO_HOME", "/usr/local/lib/python3.13/site-packages/sumo")
sys.path.append(SUMO_HOME + "/tools")
import sumolib   # noqa: E402

from street_rules import KX, KY   # noqa: E402

SUMO = SUMO_HOME + "/bin/sumo"
NEAR_SIGNAL = 60.0          # metres: an OpenStreetMap signal this close "maps" a SUMO light (ASSUMED)
CAR = '<vType id="lone" speedDev="0"/>'      # every car drives exactly at the limit (no random factor)


def text_of(path):
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8") as f:
        return f.read()


def all_green(net_text, only=None):
    """Make lights show green all the time (all of them, or just the ids in `only`)."""
    def fix(block):
        if only is not None and block.group(1) not in only:
            return block.group(0)
        return re.sub(r'state="[^"]*"', lambda m: 'state="' + "G" * (len(m.group(0)) - 8) + '"', block.group(0))
    return re.sub(r'<tlLogic id="([^"]+)".*?</tlLogic>', fix, net_text, flags=re.S)


def fast_junctions(net_text):
    """Raise every speed limit inside a junction to 100 km/h: turning no longer slows a car down.
    (The car is still held to the speed of the road it is on, or enters.)"""
    return re.sub(r'(<lane id=":[^"]*"[^>]*? speed=")[0-9.]+(")', r"\g<1>27.78\2", net_text)


def with_car(route_text):
    """Give every car in the route file the steady-speed car type."""
    route_text = route_text.replace("<routes>", "<routes>\n" + CAR, 1)
    return route_text.replace('<vehicle id=', '<vehicle type="lone" id=')


def run(net, routes, out):
    """Drive the cars; return {route number: (mean seconds, mean seconds standing)}."""
    subprocess.run([SUMO, "-n", net, "-r", routes, "--seed", "42", "--no-step-log", "true", "--no-warnings", "true",
                    "--time-to-teleport", "-1", "--tripinfo-output", out], check=True, capture_output=True)
    time, wait = collections.defaultdict(list), collections.defaultdict(list)
    for el in ET.parse(out).getroot():
        i = int(el.get("id")[1:].split("_")[0])
        time[i].append(float(el.get("duration")) - float(el.get("stopTime", 0)))
        wait[i].append(float(el.get("waitingTime")))
    return {i: (statistics.mean(time[i]), statistics.mean(wait[i])) for i in time}


def read_routes(path):
    """{route number: [edge ids]}"""
    routes = {}
    for v in ET.parse(path).getroot().iter("vehicle"):
        routes[int(v.get("id")[1:].split("_")[0])] = v.find("route").get("edges").split()
    return routes


def cruise(net, edges):
    """Seconds and metres if the car did the speed limit everywhere and never slowed."""
    seconds = metres = 0.0
    for k, e in enumerate(edges):
        edge = net.getEdge(e)
        seconds += edge.getLength() / edge.getSpeed()
        metres += edge.getLength()
        if k + 1 < len(edges):
            nxt = net.getEdge(edges[k + 1])
            via = edge.getOutgoing().get(nxt)
            if via and via[0].getViaLaneID():
                length = net.getLane(via[0].getViaLaneID()).getLength()
                seconds += length / min(edge.getSpeed(), nxt.getSpeed())
                metres += length
    return seconds, metres


def signal_kinds(net, bench, roads_path, routes):
    """Which lights on the routes does OpenStreetMap show?  Returns ({light id: kind}, metres of route)."""
    with open(roads_path, encoding="utf-8") as f:
        nodes = [e for e in json.load(f)["elements"] if e["type"] == "node" and e.get("tags")]
    road = [(n["lon"] * KX, n["lat"] * KY) for n in nodes if n["tags"].get("highway") == "traffic_signals"]
    walk = [(n["lon"] * KX, n["lat"] * KY) for n in nodes if n["tags"].get("crossing") == "traffic_signals"]
    bench_lights = {t.getID() for t in bench.getTrafficLights()}
    kinds = {}
    for edges in routes.values():
        for a, b in zip(edges, edges[1:]):
            links = net.getEdge(a).getOutgoing().get(net.getEdge(b), [])
            for c in links:
                light = c.getTLSID()
                if not light or light in kinds:
                    continue
                lon, lat = net.convertXY2LonLat(*net.getEdge(a).getToNode().getCoord()[:2])
                near = lambda spots: any((lon * KX - x) ** 2 + (lat * KY - y) ** 2 <= NEAR_SIGNAL ** 2 for x, y in spots)
                if near(road):
                    kinds[light] = "mapped"
                elif light not in bench_lights:
                    kinds[light] = "added from our list of missing lights"
                elif near(walk):
                    kinds[light] = "only a pedestrian crossing light on the map"
                else:
                    kinds[light] = "put there by the converter or not matched"
    return kinds


def cycle_lengths(net_text, lights):
    out = []
    for block in re.finditer(r'<tlLogic id="([^"]+)".*?</tlLogic>', net_text, flags=re.S):
        if block.group(1) in lights:
            out.append(sum(float(d) for d in re.findall(r'duration="([0-9.]+)"', block.group(0))))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    for name in ("--net", "--bench-net", "--routes", "--osm", "--out"):
        ap.add_argument(name, required=True)
    ap.add_argument("--ratio", type=float, default=0.60, help="published median SUMO time / estimate")
    args = ap.parse_args(argv)
    os.makedirs(args.out, exist_ok=True)
    net = sumolib.net.readNet(args.net, withInternal=True)
    bench = sumolib.net.readNet(args.bench_net)
    routes = read_routes(args.routes)
    net_text = text_of(args.net)
    kinds = signal_kinds(net, bench, args.osm, routes)
    unmapped = {k for k, v in kinds.items() if v != "mapped"}

    car_file = os.path.join(args.out, "lone.rou.xml")
    with open(car_file, "w", encoding="utf-8") as f:
        f.write(with_car(text_of(args.routes)))
    variants = {"as is": net_text, "unmapped lights off": all_green(net_text, unmapped),
                "all lights off": all_green(net_text), "lights off, no turn limits": fast_junctions(all_green(net_text))}
    result = {}
    for name, text in variants.items():
        path = os.path.join(args.out, name.replace(" ", "_").replace(",", "") + ".net.xml")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        result[name] = run(path, car_file, path + ".tripinfo.xml")

    ids = sorted(routes)
    base = {i: result["as is"][i][0] for i in ids}
    ideal = {i: cruise(net, routes[i]) for i in ids}
    parts = {
        "cruising at the speed limit": {i: ideal[i][0] for i in ids},
        "lights (all of them)": {i: base[i] - result["all lights off"][i][0] for i in ids},
        "  of which lights OpenStreetMap does not show": {i: base[i] - result["unmapped lights off"][i][0] for i in ids},
        "slowing for turns inside junctions": {i: result["all lights off"][i][0] - result["lights off, no turn limits"][i][0]
                                               for i in ids},
        "starting, stopping, give way, other": {i: result["lights off, no turn limits"][i][0] - ideal[i][0]
                                                for i in ids},
    }
    total = sum(base.values())
    missing = total * (1 / args.ratio - 1)          # seconds the estimate has and SUMO does not
    print(f"routes: {len(ids)}; lone-car time, all routes together: {total / 60:.1f} min; "
          f"the estimate is about {100 * (1 / args.ratio - 1):.0f} % longer")
    print(f"{'part of the SUMO time':48s} {'share of SUMO time':>18s} {'compared with the gap':>22s}")
    for name, values in parts.items():
        s = sum(values.values())
        versus = "" if name.startswith("cruising") else f"{100 * s / missing:.0f}%"
        print(f"{name:48s} {100 * s / total:17.1f}% {versus:>22s}")
    km = sum(ideal[i][1] for i in ids) / 1000
    print(f"route length {km:.1f} km; lights per 10 km {10 * sum(len({c.getTLSID() for a, b in zip(e, e[1:]) for c in net.getEdge(a).getOutgoing().get(net.getEdge(b), []) if c.getTLSID()}) for e in routes.values()) / km:.1f}")
    count = collections.Counter(kinds.values())
    print("different lights met:", len(kinds), dict(count))
    cycles = cycle_lengths(net_text, set(kinds))
    if cycles:
        print(f"light cycle on these routes: median {statistics.median(cycles):.0f} s, range {min(cycles):.0f}-{max(cycles):.0f} s")
    print(f"standing time per route: {statistics.mean(result['as is'][i][1] for i in ids):.0f} s on average")

    # What would ONE cause have to be to close the whole gap by itself?
    cr = sum(parts["cruising at the speed limit"].values())
    print(f"to close the gap alone: cruise at {100 * cr / (cr + missing):.0f} % of the speed limit, "
          f"or stand {missing / len(ids):.0f} s more per route")
    return 0


if __name__ == "__main__":
    sys.exit(main())
