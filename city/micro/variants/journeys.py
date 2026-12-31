"""Keep one schedule. Only a ban can change an assigned path."""
import copy
from pathlib import Path
import xml.etree.ElementTree as ET

import sumolib

from shared import read, write, require, runfiles


def path(car):
    return car.find("route").get("edges").split()


def fastest(net, start, goal, vehicle):
    edges, _ = net.getFastestPath(net.getEdge(start), net.getEdge(goal), vClass=vehicle)
    return [e.getID() for e in edges or []]


def without_turn(net, turn):
    """Remove all connections for this pair in the in-memory routing graph."""
    graph = sumolib.net.readNet(str(net))
    a, b = map(graph.getEdge, turn)
    del a.getOutgoing()[b]
    return graph


def classes(root):
    return {t.get("id"): t.get("vClass", "passenger") for t in root.findall("vType")}


def prepare(routes, net, end):
    root = read(routes)
    require(all(c.tag in ("vType", "vehicle", "route", "trip") for c in root), "unsupported demand")
    named = {r.get("id"): r.get("edges") for r in root.findall("route")}
    require(len(named) == len(root.findall("route")), "duplicate named route")
    for r in root.findall("route"):
        require(not len(r) and set(r.attrib) == {"id", "edges"}, "need plain named routes")
        root.remove(r)
    graph = sumolib.net.readNet(str(net)) if root.find("trip") is not None else None
    types = classes(root)
    previous = 0
    for car in root:
        if car.tag == "vType":
            continue
        require("via" not in car.attrib and not car.findall("stop"), "need plain trips")
        if car.tag == "trip":
            car.tag = "vehicle"
            roads = fastest(graph, car.attrib.pop("from"), car.attrib.pop("to"),
                            types.get(car.get("type"), "passenger"))
            require(roads, f"no route in input for {car.get('id')}")
            ET.SubElement(car, "route", edges=" ".join(roads))
        elif "route" in car.attrib:
            ET.SubElement(car, "route", edges=named[car.attrib.pop("route")])
        require(len(car) == 1 and car[0].tag == "route" and not len(car[0])
                and set(car[0].attrib) == {"edges"} and path(car),
                "expected a single route without stops")
        due = float(car.get("depart"))
        require(previous <= due < end, "sort departures and cover all with the end time")
        previous = due
    require(root.find("vehicle") is not None, "empty demand")
    manifest(root)
    return root


def assignments(source, folder, case, routing_net):
    cars = copy.deepcopy(source)
    missing = ET.Element("routes")
    local = sumolib.net.readNet(str(folder / "net.xml"))
    allowed = {(a.getID(), b.getID()) for a in local.getEdges() for b in a.getOutgoing()}
    types = classes(cars)
    banned = tuple(case["turn"]) if case["kind"] == "prohibited" else None
    graph = without_turn(routing_net, banned) if banned and routing_net else local
    cache = {}
    for car in cars.findall("vehicle"):
        roads = path(car)
        if banned and banned in zip(roads, roads[1:]):
            key = roads[0], roads[-1], types.get(car.get("type"), "passenger")
            if key not in cache:
                cache[key] = fastest(graph, *key)
            roads = cache[key]
            if not roads:
                cars.remove(car)
                missing.append(car)
                continue
            car[0].set("edges", " ".join(roads))
        require(local.hasEdge(roads[0]) and all(pair in allowed for pair in zip(roads, roads[1:])),
                f"broken route or cut too small for {car.get('id')}: {roads}")
    return cars, missing


def assign(source, folder, case, routing_net):
    cars, missing = assignments(source, folder, case, routing_net)
    write(cars, folder / "cars.xml")
    write(missing, folder / "no-route.xml")


def manifest(*roots):
    result = {}
    for root in roots:
        for car in root.findall("vehicle"):
            name = car.attrib["id"]
            require(name not in result, f"duplicate id {name}")
            roads = path(car)
            result[name] = car.attrib, roads[0], roads[-1]
    return result


def with_draws(folder, seed):
    cars = read(folder / "cars.xml")
    state = read(folder.parent / f"drivers-{seed}.xml")
    factors = {v.attrib["id"]: v.attrib["speedFactor"] for v in state.iter("vehicle")}
    require(factors.keys() == manifest(read(folder.parent / "scheduled.xml")).keys(),
            "incomplete driver snapshot")
    for car in cars.findall("vehicle"):
        car.set("speedFactor", factors[car.get("id")])
    return cars


def verify(schedule, folder, case=None):
    source = read(schedule)
    cars = read(folder / "cars.xml")
    missing = read(folder / "no-route.xml")
    require(manifest(source) == manifest(cars, missing), "changed ids, settings or trip ends")
    if case is not None:
        ban = tuple(case["turn"]) if case["kind"] == "prohibited" else None
        original = {c.get("id"): path(c) for c in source.findall("vehicle")}
        lost = {c.get("id") for c in missing.findall("vehicle")}
        require(list(manifest(cars)) == [k for k in original if k not in lost], "changed driver order")
        local = sumolib.net.readNet(str(folder / "net.xml")) if lost and ban else None
        types = classes(source)
        for car in cars.findall("vehicle") + missing.findall("vehicle"):
            name = car.get("id")
            before = original[name]
            after = path(car)
            affected = ban and ban in zip(before, before[1:])
            if name in lost:
                require(affected and before == after, "unjustified no route")
                vehicle = types.get(car.get("type"), "passenger")
                require(not fastest(local, before[0], before[-1], vehicle), "local detour available")
            else:
                require(affected or before == after, "unrelated reroute")
                require(ban not in zip(after, after[1:]), "used banned turn")
    for root in (source, cars):
        for car in root.findall("vehicle"):
            root.remove(car)
    require(ET.canonicalize(ET.tostring(source), strip_text=True) ==
            ET.canonicalize(ET.tostring(cars), strip_text=True), "changed driver types")


def check_inputs(folder, seed, end):
    d = folder / str(seed)
    route = folder / "cars.xml"
    if read(folder / "no-route.xml").find("vehicle") is not None:
        route = d / "drivers.xml"
        expected = with_draws(folder, seed)
        require(ET.tostring(read(route)) == ET.tostring(expected), "wrong driver draws")
    for file in ("summary.xml", "tripinfo.xml", "vehroutes.xml"):
        used = runfiles.options_used(d / file)
        require({"seed", "end", "time-to-teleport", "threads", "net-file", "route-files",
                 "summary-output"} <= used.keys(), f"missing SUMO options in {file}")
        require(int(used["seed"]) == seed and float(used["end"]) == end
                and used["time-to-teleport"] == "-1" and used["threads"] == "1",
                "wrong simulation options")
        require(Path(used["net-file"]).resolve() == (folder / "net.xml").resolve()
                and Path(used["route-files"]).resolve() == route.resolve()
                and Path(used["summary-output"]).resolve() == (d / "summary.xml").resolve(),
                "wrong simulation inputs")
    return route
