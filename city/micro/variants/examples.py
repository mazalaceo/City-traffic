"""Reproducible cut-outs. Only the local nets are simulated."""
import argparse
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from shared import MICRO, read, write, require

HERE = Path(__file__).resolve().parent
PILOT = MICRO / "pilot/enebish"
sys.path.insert(0, str(PILOT))
import run as pilot
import journeys
from engine import experiment


def benchmark_trips(bench):
    """Check the pilot's numeric IDs and the driver settings we use at the boundary."""
    seen = set()
    for car in read(bench / "trips_100.rou.xml"):
        name = car.get("id", "")
        require(car.tag == "vehicle" and name.startswith("v") and name[1:].isdigit()
                and name not in seen and name == "v" + str(int(name[1:])), "unexpected benchmark ID")
        seen.add(name)
        require(car.attrib == dict(id=name, depart=car.get("depart"), departLane="best", departSpeed="max")
                and len(car) == 1 and car[0].tag == "route", "unexpected benchmark driver or route")
        yield int(name[1:]), float(car.get("depart")), journeys.path(car)


def corridor(bench, out, seconds):
    net, lights = pilot.build.build(str(out / "pilot"))
    root = read(net)
    plans = {p.get("id"): p for p in read(lights["base"])}
    for tl in root.findall("tlLogic"):
        root[list(root).index(tl)] = plans[tl.get("id")]
    base = out / "corridor.xml"
    write(root, base)
    roads = {e.get("id") for e in read(PILOT / "edges.edg.xml").findall("edge")}
    links = {(c.get("from"), c.get("to")) for c in read(PILOT / "connections.con.xml").findall("connection")}
    trips = benchmark_trips(bench)
    demand = pilot.demand.cut(trips, seconds, roads, lambda a, b: (a, b) in links)
    cars, _ = pilot.repair_routes(demand, pilot.loops.RoadNet(str(bench / "net.xml.gz")))
    pilot.check_routes(str(base), cars)
    for pct in (25, 50):
        sample = pilot.take_share(cars, pct / 100)
        for car in sample:
            car["enter"] = round(car["enter"])
        end = max(5400, max(c["enter"] for c in sample) + 1)
        routes = out / f"cars{pct}.xml"
        pilot.write_routes(sample, routes, end)
        require(len(read(routes).findall("vehicle")) == len(sample), "missing corridor cars")
        print(pct, len(sample), end, flush=True)
        cases = json.loads((HERE / "merges.json").read_text())
        experiment(base, routes, pilot.C.MERGE_NODE, cases, out / str(pct), end)


def cut_net(city, nodes):
    """Keep all roads touching either centre. Terminate them at their far ends."""
    def inside(edge):
        return edge.startswith(":") and edge[1:].rsplit("_", 1)[0] in nodes

    edges = [e for e in city.findall("edge") if e.get("from") in nodes or e.get("to") in nodes]
    incoming = {e.get("id") for e in edges if e.get("to") in nodes}
    ends = {e.get(key) for e in edges for key in ("from", "to")} - nodes
    root = ET.Element("net", city.attrib)
    for item in city:
        name = item.get("id", "")
        if item.tag == "edge":
            if item not in edges and not inside(name):
                continue
        elif item.tag == "junction":
            if name in ends:
                lanes = [l.get("id") for e in edges if e.get("to") == name for l in e.findall("lane")]
                item = ET.Element("junction", id=name, type="dead_end", x=item.get("x"), y=item.get("y"),
                                  incLanes=" ".join(lanes), intLanes="")
            elif name not in nodes and not inside(name.rsplit("_", 1)[0]):
                continue
        elif item.tag == "connection":
            if item.get("from") not in incoming and not inside(item.get("from")):
                continue
        elif item.tag == "tlLogic":
            if name not in nodes:
                continue
        elif item.tag not in ("type", "location"):
            continue
        root.append(item)
    return root, {e.get("id") for e in edges}


def place(bench, out, seconds):
    node = "cluster_6582117909_8838466512_8838466513"
    south = "cluster_13276245896_13276245897_14131069069_5541811327"
    full = bench / "net.xml.gz"
    net, roads = cut_net(read(full), {node, south})
    links = {(c.get("from"), c.get("to")) for c in net.findall("connection")}
    trips = benchmark_trips(bench)
    cars = pilot.demand.cut(trips, seconds, roads, lambda a, b: (a, b) in links)
    routes = ET.Element("routes")
    for car in sorted(cars, key=lambda c: (round(c["enter"]), c["id"])):
        v = ET.SubElement(routes, "vehicle", id=car["id"], depart=str(round(car["enter"])),
                          departLane="best", departSpeed="max")
        ET.SubElement(v, "route", edges=" ".join(car["roads"]))
    write(net, out / "cut.xml")
    write(routes, out / "trips.xml")
    cases = json.loads((HERE / "place.json").read_text())
    print(len(roads), "roads", len(cars), "trips", flush=True)
    turn = next(c["turn"] for c in cases if c["kind"] == "prohibited")
    city_detours(bench, turn, roads, out)
    experiment(out / "cut.xml", out / "trips.xml", node, cases, out / "study", 5400, full)


def city_detours(bench, turn, roads, out):
    """Also route from the original city endpoints. No city simulation."""
    graph = journeys.without_turn(bench / "net.xml.gz", turn)
    before = ET.Element("routes")
    after = ET.Element("routes")
    missing = ET.Element("routes")
    bypass = 0
    for car in read(bench / "trips_100.rou.xml").findall("vehicle"):
        path = journeys.path(car)
        if tuple(turn) not in zip(path, path[1:]):
            continue
        before.append(car)
        detour = journeys.fastest(graph, path[0], path[-1], "passenger")
        if detour:
            require(tuple(turn) not in zip(detour, detour[1:]), "used banned turn")
            bypass += roads.isdisjoint(detour)
            copy = ET.SubElement(after, "vehicle", car.attrib)
            ET.SubElement(copy, "route", edges=" ".join(detour))
        else:
            missing.append(car)
    write(before, out / "original.xml")
    write(after, out / "rerouted.xml")
    write(missing, out / "no-route.xml")
    require(journeys.manifest(before) == journeys.manifest(after, missing), "city trips do not match")
    print("City endpoints", len(before), "affected,", len(missing), "no route,", bypass, "bypass the cut")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("example", choices=("place", "corridor"))
    p.add_argument("bench", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    args.out.mkdir(parents=True)
    city = args.bench / "net.xml.gz"
    times = {e.get("id"): float(e[0].get("length")) / float(e[0].get("speed"))
             for e in read(city).findall("edge") if e.get("from")}
    if args.example == "corridor":
        corridor(args.bench, args.out, times)
    else:
        place(args.bench, args.out, times)
