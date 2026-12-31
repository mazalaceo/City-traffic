"""Cut the corridor's roads out of the frozen city map and save them as plain SUMO XML files.

Run once:  python3 extract.py /path/to/bench/net.xml.gz
Writes nodes.nod.xml, edges.edg.xml, connections.con.xml next to this file. build.py then needs
only those three files. The road names (ids) stay the city map's own, so trips can be cut exactly.
"""
import math
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import pilot_sim          # noqa: E402  (finds SUMO)
import corridor as C      # noqa: E402

sumolib = pilot_sim.sumolib


def seg_distance(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    f = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)))
    return math.hypot(p[0] - a[0] - f * dx, p[1] - a[1] - f * dy)


def straightest(edge, others):
    """The road that continues `edge` best: same street name first, then the smallest bend."""
    def key(o):
        def heading(e):
            (x1, y1), (x2, y2) = e.getShape()[0][:2], e.getShape()[-1][:2]
            return math.atan2(y2 - y1, x2 - x1)
        bend = abs((heading(o) - heading(edge) + math.pi) % (2 * math.pi) - math.pi)
        return (o.getName() != edge.getName(), bend)
    return min(others, key=key)


def corridor_edges(net):
    """Roads near the avenue and the roundabout, plus long arms leading in and out."""
    x0, y0 = net.convertLonLat2XY(C.LON, C.LAT)

    def near(node):
        p = (node.getCoord()[0] - x0, node.getCoord()[1] - y0)
        d = min(seg_distance(p, a, b) for a, b in zip(C.AXIS, C.AXIS[1:]))
        return d < C.NEAR_AXIS or math.hypot(p[0] - C.RING[0], p[1] - C.RING[1]) < C.NEAR_RING

    cars = [e for e in net.getEdges() if e.allows("passenger")]
    core = {e.getID() for e in cars if near(e.getFromNode()) and near(e.getToNode())}
    keep = set(core)
    for entering, length in ((True, C.ARM_IN_M), (False, C.ARM_OUT_M)):
        for i in sorted(core):
            e = net.getEdge(i)
            near_node = e.getFromNode() if entering else e.getToNode()
            outside = near_node.getIncoming() if entering else near_node.getOutgoing()
            for first in outside:
                if first.getID() in core or not first.allows("passenger"):
                    continue
                edge, total = first, 0.0
                while edge and total < length:          # walk away from the corridor
                    keep.add(edge.getID())
                    total += edge.getLength()
                    node = edge.getFromNode() if entering else edge.getToNode()
                    if node.getType().startswith("traffic_light"):
                        break                           # an arm never reaches past another light
                    more = [o for o in (node.getIncoming() if entering else node.getOutgoing())
                            if o.allows("passenger") and o.getID() not in keep
                            and {o.getFromNode(), o.getToNode()} != {edge.getFromNode(), edge.getToNode()}]
                    edge = straightest(edge, more) if more else None
    return core, keep, (x0, y0)


def main(bench_net):
    net = sumolib.net.readNet(bench_net, withInternal=False)
    core, keep, (x0, y0) = corridor_edges(net)
    with tempfile.TemporaryDirectory() as tmp:
        names = os.path.join(tmp, "keep.txt")
        with open(names, "w") as f:
            f.write("\n".join(sorted(keep)) + "\n")
        subprocess.run([pilot_sim.tool("netconvert"), "--sumo-net-file", bench_net,
                        "--keep-edges.input-file", names,
                        "--offset.x", "%.2f" % -x0, "--offset.y", "%.2f" % -y0,   # metres from junction 1
                        "--plain-output-prefix", os.path.join(tmp, "p")],
                       check=True, capture_output=True)
        for short, name in (("nod", "nodes"), ("edg", "edges"), ("con", "connections")):
            with open(os.path.join(tmp, "p.%s.xml" % short), encoding="utf-8") as f:
                text = f.read()
            text = re.sub(r"<!--.*?-->", "<!-- cut from the frozen city map by extract.py; "
                          "OpenStreetMap data (c) OpenStreetMap contributors -->", text, count=1, flags=re.S)
            with open(os.path.join(HERE, "%s.%s.xml" % (name, short)), "w", encoding="utf-8") as f:
                f.write(text)
    print("core roads", len(core), "with arms", len(keep))


if __name__ == "__main__":
    main(sys.argv[1])
