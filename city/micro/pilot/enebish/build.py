"""Build the corridor map and its light programs from the three plain XML files here.

The extracted files stay as they are; every change we make is made below, in code.
"""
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

sumolib = pilot_sim.sumolib


def edit_files(out):
    """Copy the extracted files into `out` with our changes."""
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
    nodes.write(os.path.join(out, "nodes.nod.xml"))
    links = ET.parse(os.path.join(HERE, "connections.con.xml"))
    root = links.getroot()
    for a, b, lane in C.REMOVE_CONNECTIONS:
        found = [c for c in root.findall("connection") if (c.get("from"), c.get("to"), c.get("fromLane")) ==
                 (C.ROAD[a], C.ROAD[b], str(lane))]
        assert len(found) == 1, (a, b, lane, len(found))
        root.remove(found[0])
    links.write(os.path.join(out, "connections.con.xml"))


def build_net(out):
    edit_files(out)
    net = os.path.join(out, "corridor.net.xml")
    done = subprocess.run([pilot_sim.tool("netconvert"),
                           "--node-files", os.path.join(out, "nodes.nod.xml"),
                           "--edge-files", os.path.join(HERE, "edges.edg.xml"),
                           "--connection-files", os.path.join(out, "connections.con.xml"),
                           "--offset.disable-normalization", "true",
                           "--no-turnarounds", "true",
                           "--junctions.internal-link-detail", "20",
                           "-o", net], check=True, capture_output=True, text=True)
    with open(os.path.join(out, "netconvert.log"), "w") as f:
        f.write(done.stderr)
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


def greens(light, cycle):
    """Green seconds of each phase: the cycle minus yellow and red, shared by lanes."""
    lanes = C.PHASE_LANES[light]
    free = cycle - len(lanes) * (C.YELLOW + C.ALL_RED)
    out = [round(free * n / sum(lanes)) for n in lanes]
    out[-1] += free - sum(out)          # rounding remainder goes to the last phase
    return out


def write_lights(net, out):
    """One file per cycle variant, holding both lights."""
    lights = signal_links(net)
    files = {}
    for variant, cycle in C.CYCLES.items():
        root = ET.Element("additional")
        for light, (node, links) in lights.items():
            table = types.SimpleNamespace(PHASES=phase_moves(light, links))   # for the shared function
            tl = ET.SubElement(root, "tlLogic", id=light, type="static", programID=variant,
                               offset=str(C.OFFSET))
            for k, green in enumerate(greens(light, cycle)):
                colours = pilot_build.light_states(table, node, links, k)
                for seconds, state, part in zip((green, C.YELLOW, C.ALL_RED), colours, ("", " yellow", " all red")):
                    ET.SubElement(tl, "phase", duration=str(seconds), state=state, name="P%d%s" % (k + 1, part))
        files[variant] = os.path.join(out, "lights_%s.add.xml" % variant)
        ET.ElementTree(root).write(files[variant])
    return files


def build(out):
    os.makedirs(out, exist_ok=True)
    net = build_net(out)
    return net, write_lights(net, out)


if __name__ == "__main__":
    print(build(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "build")))
