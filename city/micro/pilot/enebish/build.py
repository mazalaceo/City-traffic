"""Build the corridor map and its light programs from the three plain XML files here.

The extracted files stay as they are; every change we make is made below, in code.
"""
import collections
import os
import subprocess
import sys
import types
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import pilot_build       # noqa: E402  (shared: colours of a phase)
import pilot_sim         # noqa: E402  (finds SUMO)
import corridor as C     # noqa: E402
import bayanburd           # noqa: E402  (version 4: the hand drawing)

sumolib = pilot_sim.sumolib


def position(node):
    return float(node.get("x")), float(node.get("y"))


def shift_road(nodes, edges, road, meeting, metres):
    """Move a road's drawn line to the right near the point where it meets the other one.
    The moving rule (full 30 m, then fading over 30 m) is the junction-repair team's."""
    junction_tools()
    from repair import shifted
    edge = edges.getroot().find("edge[@id='%s']" % road)
    line = [tuple(map(float, p.split(",")[:2])) for p in edge.get("shape").split()]
    junction = position(nodes.getroot().find("node[@id='%s']" % meeting))
    edge.set("shape", " ".join("%.2f,%.2f" % p for p in shifted(line, metres, junction)))


def join_road(nodes, edges, links, road, keep_far_end=False):
    """Take a short road out: its two ends become one point (halfway, or its far end), and the
    turns lead straight across."""
    roads, turns = edges.getroot(), links.getroot()
    short = roads.find("edge[@id='%s']" % road)
    a, b = short.get("from"), short.get("to")
    points = {n.get("id"): n for n in nodes.getroot().findall("node")}
    for e in roads.findall("edge"):                 # keep every drawn line where it was
        if {e.get("from"), e.get("to")} & {a, b} and not e.get("shape"):
            e.set("shape", "%.2f,%.2f %.2f,%.2f" % (position(points[e.get("from")]) + position(points[e.get("to")])))
    for k, name in enumerate(("x", "y")):
        middle = (position(points[a])[k] + position(points[b])[k]) / 2
        points[a].set(name, "%.2f" % (position(points[b])[k] if keep_far_end else middle))
    for e in roads.findall("edge"):
        for end in ("from", "to"):
            if e.get(end) == b:
                e.set(end, a)
    roads.remove(short)
    nodes.getroot().remove(points[b])

    def key(c):
        return c.get("from"), int(c.get("fromLane")), c.get("to"), int(c.get("toLane"))
    into = [key(c) for c in turns.findall("connection") if c.get("to") == road]
    onward = [key(c) for c in turns.findall("connection") if c.get("from") == road]
    across = {(x, i, y, j) for x, i, _, k in into for _, m, y, j in onward if k == m}
    # a way that needed a lane change on the short road still has to exist: take the nearest lanes
    for x in {c[0] for c in into}:
        for y in {c[2] for c in onward}:
            if not any(c[0] == x and c[2] == y for c in across):
                _, i, j = min((abs(k - m), i, j) for x2, i, _, k in into for _, m, y2, j in onward
                              if x2 == x and y2 == y)
                across.add((x, i, y, j))
    for c in turns.findall("connection"):
        if road in (c.get("from"), c.get("to")):
            turns.remove(c)
    for x, i, y, j in sorted(across):
        ET.SubElement(turns, "connection", {"from": x, "to": y, "fromLane": str(i), "toLane": str(j)})


def two_left_lanes(links):
    """Variant: the lane next to the leftmost one turns left too, and no longer goes straight."""
    root = links.getroot()
    for a, left, straight in (("j1_east_in", "j1_north_out", "j1_east_out"),
                              ("j1_west_in", "j1_south_out", "j1_west_out")):
        found = [c for c in root.findall("connection")
                 if c.get("from") == C.ROAD[a] and c.get("to") == C.ROAD[straight] and c.get("fromLane") == "1"]
        assert len(found) == 1, (a, len(found))
        root.remove(found[0])
        ET.SubElement(root, "connection", {"from": C.ROAD[a], "to": C.ROAD[left], "fromLane": "1", "toLane": "0"})


def joined(without=()):
    """The short roads that are taken out. The hand drawing keeps the 9 m piece before the ring."""
    if "join" in without:
        return []
    return [r for r in C.JOINS if "ring" in without or r not in bayanburd.LANES]


def correct_limits(edges):
    """ASSUMED 60 km/h for converter defaults, as in build_inputs.speed_limit."""
    for road in edges.findall("edge"):
        kmh = round(float(road.get("speed")) * 3.6)
        kind = road.get("type", "").replace("highway.", "").replace("_link", "")
        if kmh >= 100 or (kind == "tertiary" and kmh == 80):
            road.set("speed", "16.67")


def edit_files(out, without=(), two_left=False, merge="M1"):
    """Copy the extracted files into `out` with our changes. without = repairs switched off."""
    edges = ET.parse(os.path.join(HERE, "edges.edg.xml"))
    if "limits" not in without:
        correct_limits(edges.getroot())
    nodes = ET.parse(os.path.join(HERE, "nodes.nod.xml"))
    for node in nodes.getroot().findall("node"):
        light = [k for k, v in C.LIGHTS.items() if v == node.get("id")]
        if light:
            node.set("type", "traffic_light")
            node.set("tl", light[0])
            node.set("tlType", "static")
        elif node.get("type", "").startswith("traffic_light"):
            node.set("type", "priority")            # a light outside our two junctions: not modelled
            node.attrib.pop("tl", None)
    links = ET.parse(os.path.join(HERE, "connections.con.xml"))
    root = links.getroot()
    for a, b, lane in C.REMOVE_CONNECTIONS:
        found = [c for c in root.findall("connection") if (c.get("from"), c.get("to"), c.get("fromLane")) ==
                 (C.ROAD[a], C.ROAD[b], str(lane))]
        assert len(found) == 1, (a, b, lane, len(found))
        root.remove(found[0])
    if two_left:
        two_left_lanes(links)
    if "ring" not in without:
        bayanburd.draw_roundabout(nodes, edges, links)
    if "split" not in without:
        bayanburd.draw_split(nodes, edges, links, shift_road)
        bayanburd.draw_merge(nodes, edges)
    if "shift" not in without:
        for road, (meeting, metres) in C.SHIFTS.items():
            shift_road(nodes, edges, road, meeting, metres)
        join_road(nodes, edges, links, C.SHIFT_SLIVER, keep_far_end=True)
    if "join" not in without:
        for road in joined(without):
            join_road(nodes, edges, links, road)
    assert merge in C.MERGES, merge               # who goes first is not known: see corridor.py
    if merge == "M2":
        edges.getroot().find("edge[@id='%s']" % C.M2_LOWER[0]).set("priority", C.M2_LOWER[1])
    if merge == "M3":
        nodes.getroot().find("node[@id='%s']" % C.MERGE_NODE).set("type", "zipper")
    nodes.write(os.path.join(out, "nodes.nod.xml"))
    edges.write(os.path.join(out, "edges.edg.xml"))
    links.write(os.path.join(out, "connections.con.xml"))


def junction_tools():
    """The junction-repair team's code (read only)."""
    folder = os.path.join(HERE, "..", "..", "network", "junction_repair")
    if folder not in sys.path:
        sys.path.append(folder)


def move_waiting_spots(out, net):
    """Move the waiting spots at our lights back, out of the way (the "Wall" rule). The team's code
    finds the spots on the built map; we write them into the connection file and build again."""
    junction_tools()
    from repair import spot_patch
    patch, skipped = spot_patch(net, [C.LIGHTS[k] for k in C.SPOT_LIGHTS], "all")
    assert not skipped, skipped
    spots = {(p["from"], p["fromLane"], p["to"], p["toLane"]): p["contPos"] for p in patch if p["contPos"]}
    path = os.path.join(out, "connections.con.xml")
    links = ET.parse(path)
    for c in links.getroot().findall("connection"):
        key = (c.get("from"), c.get("fromLane"), c.get("to"), c.get("toLane"))
        if key in spots:
            c.set("contPos", spots.pop(key))
    assert not spots, "turns not found in our connection file: %s" % sorted(spots)
    links.write(path)


def netconvert(out):
    net = os.path.join(out, "corridor.net.xml")
    done = subprocess.run([pilot_sim.tool("netconvert"),
                           "--node-files", os.path.join(out, "nodes.nod.xml"),
                           "--edge-files", os.path.join(out, "edges.edg.xml"),
                           "--connection-files", os.path.join(out, "connections.con.xml"),
                           "--offset.disable-normalization", "true",
                           "--no-turnarounds", "true",
                           "--junctions.internal-link-detail", "20",
                           "-o", net], check=True, capture_output=True, text=True)
    with open(os.path.join(out, "netconvert.log"), "w") as f:
        f.write(done.stderr)
    return net


def straighten(out, net):
    """Give the turns in C.STRAIGHT a straight way from the end of one lane to the start of the next.
    Where the lanes end is only known on a built map, so this needs one more build."""
    built = sumolib.net.readNet(net)
    path = os.path.join(out, "connections.con.xml")
    links = ET.parse(path)
    done = set()
    for c in links.getroot().findall("connection"):
        pair = (c.get("from"), c.get("to"))
        if pair in C.STRAIGHT:
            a = built.getEdge(pair[0]).getLanes()[int(c.get("fromLane"))].getShape()[-1]
            b = built.getEdge(pair[1]).getLanes()[int(c.get("toLane"))].getShape()[0]
            c.set("shape", "%.2f,%.2f %.2f,%.2f" % (a[0], a[1], b[0], b[1]))
            done.add(pair)
    assert done == set(C.STRAIGHT), "turns not found: %s" % (set(C.STRAIGHT) - done)
    links.write(path)


def build_net(out, without=(), two_left=False, merge="M1"):
    edit_files(out, without, two_left, merge)
    net = netconvert(out)
    if "spot" not in without:
        move_waiting_spots(out, net)
        net = netconvert(out)
    if "paths" not in without:
        straighten(out, net)
        net = netconvert(out)
    return net


def signal_links(net_path):
    """{light: (node, links)}; each link knows its number, lanes, turn and connection."""
    net = sumolib.net.readNet(net_path, withInternal=True)
    out = {}
    for light, node_id in C.LIGHTS.items():
        links = []
        for i, conns in net.getTLS(light).getLinks().items():
            for lane_in, lane_out, _ in conns:
                conn = [c for c in lane_in.getEdge().getOutgoing()[lane_out.getEdge()]
                        if c.getFromLane() == lane_in and c.getToLane() == lane_out][0]
                a, b = lane_in.getEdge().getID(), lane_out.getEdge().getID()
                links.append(dict(i=i, a=a, b=b, move=a + ">" + b, frm=lane_in.getID(),
                                  to=lane_out.getID(), conn=conn, dir=conn.getDirection()))
        out[light] = (net.getNode(node_id), sorted(links, key=lambda x: x["i"]))
    return out


def phase_moves(light, links):
    """For each phase the set of 'from>to' names with green. Every link must be in some phase."""
    sets = []
    for _, pairs in C.PHASES[light]:
        wanted = [(C.ROAD[a], C.ROAD[b] if b else None) for a, b in pairs]
        sets.append([l["move"] for l in links if any(l["a"] == a and b in (None, l["b"]) for a, b in wanted)])
    missing = {l["move"] for l in links} - {m for s in sets for m in s}
    assert not missing, "no green at %s for %s" % (light, missing)
    return sets


def phase_lanes(light, links):
    """How many stop-line lanes each phase serves (read from the map, so the variants count too)."""
    return [len({l["frm"] for l in links if l["move"] in moves}) for moves in phase_moves(light, links)]


def greens(lanes, cycle):
    """Green seconds of each phase: the cycle minus yellow and red, shared by lanes."""
    free = cycle - len(lanes) * (C.YELLOW + C.ALL_RED)
    out = [round(free * n / sum(lanes)) for n in lanes]
    out[-1] += free - sum(out)          # rounding remainder goes to the last phase
    return out


def lights_file(lights, path, name, cycle, green_of):
    """Write one plan for both lights. green_of(light, links) = the green seconds of its phases."""
    root = ET.Element("additional")
    for light, (node, links) in lights.items():
        table = types.SimpleNamespace(PHASES=phase_moves(light, links))       # for the shared function
        tl = ET.SubElement(root, "tlLogic", id=light, type="static", programID=name, offset=str(C.OFFSET))
        for k, green in enumerate(green_of(light, links)):
            colours = pilot_build.light_states(table, node, links, k)
            for seconds, state, part in zip((green, C.YELLOW, C.ALL_RED), colours, ("", " yellow", " all red")):
                if seconds > 0:                     # no row for an all red of 0 s
                    ET.SubElement(tl, "phase", duration=str(seconds), state=state, name="P%d%s" % (k + 1, part))
    assert cycle == sum(int(p.get("duration")) for p in root[0])
    ET.ElementTree(root).write(path)
    return path


def write_lights(net, out):
    """One file per cycle variant: green shared by the number of lanes. No car numbers are used."""
    lights = signal_links(net)
    return {variant: lights_file(lights, os.path.join(out, "lights_%s.add.xml" % variant), variant, cycle,
                                 lambda light, links: greens(phase_lanes(light, links), cycle))
            for variant, cycle in C.CYCLES.items()}


# ---- L2: a second light plan, ONLY to test the map (version 4.1) -------------------------------
def critical_flows(light, links, cars):
    """For each phase: cars per hour and lane on the busiest road that has green in it."""
    pairs = collections.Counter(p for c in cars for p in zip(c["roads"], c["roads"][1:]))
    out = []
    for moves in phase_moves(light, links):
        by_road = {}
        for l in links:
            if l["move"] in moves:
                lanes, ways = by_road.setdefault(l["a"], (set(), set()))
                lanes.add(l["frm"])
                ways.add((l["a"], l["b"]))
        out.append(max(sum(pairs[w] for w in ways) / len(lanes) for lanes, ways in by_road.values()))
    return out


def write_l2(net, out, cars):
    """L2: same cycle, phases and lanes; green in proportion to the critical lane flows of OUR model's
    cars (the textbook rule). Fitted to our own demand, so it says nothing about the real street."""
    cycle = C.CYCLES["base"]
    return lights_file(signal_links(net), os.path.join(out, "lights_L2.add.xml"), "L2", cycle,
                       lambda light, links: greens(critical_flows(light, links, cars), cycle))


def build(out, without=(), two_left=False, merge="M1"):
    os.makedirs(out, exist_ok=True)
    net = build_net(out, without, two_left, merge)
    return net, write_lights(net, out)


if __name__ == "__main__":
    print(build(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "build")))
