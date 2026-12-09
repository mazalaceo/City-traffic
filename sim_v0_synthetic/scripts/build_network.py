"""
Step 1: build a STYLIZED (synthetic) Peace Avenue corridor.

This is NOT the real map of Peace Avenue. Real OpenStreetMap data could not be
downloaded from this computer, so we draw a simple straight road that has the
same rough "shape" as the real one:
  - about 8 km long, running west -> east
  - 3 lanes in each direction, 50 km/h speed limit
  - 14 crossings with traffic lights, each with a short side street north and south

The script writes small XML text files (nodes = points, edges = road pieces)
and then asks SUMO's `netconvert` tool to turn them into a full road network.
It builds TWO versions:
  network/baseline.net.xml  - today's layout (all 3 lanes open to everyone)
  network/buslane.net.xml   - same road, but the right-hand lane of the main
                              road is reserved for buses
"""
import os
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
NET = os.path.join(HERE, "..", "network")
os.makedirs(NET, exist_ok=True)

N_JUNCTIONS = 14
LENGTH = 8000.0           # metres, west end to east end
SIDE = 400.0              # length of each side street stub, metres
SPEED = 50 / 3.6          # 50 km/h in metres per second
MAIN_LANES = 3
SIDE_LANES = 2

# junction x-positions, evenly spaced between 500 m and 7500 m
xs = [500 + i * (7000 / (N_JUNCTIONS - 1)) for i in range(N_JUNCTIONS)]


def write_files(prefix, bus_lane):
    nodes = ['<nodes>',
             f'  <node id="W" x="0" y="0" type="priority"/>',
             f'  <node id="E" x="{LENGTH}" y="0" type="priority"/>']
    for i, x in enumerate(xs, start=1):
        nodes.append(f'  <node id="J{i}" x="{x:.1f}" y="0" type="traffic_light"/>')
        nodes.append(f'  <node id="N{i}" x="{x:.1f}" y="{SIDE}" type="priority"/>')
        nodes.append(f'  <node id="S{i}" x="{x:.1f}" y="{-SIDE}" type="priority"/>')
    nodes.append('</nodes>')

    chain = ["W"] + [f"J{i}" for i in range(1, N_JUNCTIONS + 1)] + ["E"]
    edges = ['<edges>']

    def main_edge(eid, a, b):
        if bus_lane:
            # lane index 0 = right-most lane -> buses only
            edges.append(f'  <edge id="{eid}" from="{a}" to="{b}" numLanes="{MAIN_LANES}" '
                         f'speed="{SPEED:.2f}" priority="3">')
            edges.append('    <lane index="0" allow="bus emergency"/>')
            edges.append('  </edge>')
        else:
            edges.append(f'  <edge id="{eid}" from="{a}" to="{b}" numLanes="{MAIN_LANES}" '
                         f'speed="{SPEED:.2f}" priority="3"/>')

    for a, b in zip(chain[:-1], chain[1:]):
        main_edge(f"{a}_{b}", a, b)   # eastbound
        main_edge(f"{b}_{a}", b, a)   # westbound
    for i in range(1, N_JUNCTIONS + 1):
        for side in ("N", "S"):
            edges.append(f'  <edge id="{side}{i}_J{i}" from="{side}{i}" to="J{i}" '
                         f'numLanes="{SIDE_LANES}" speed="{SPEED:.2f}" priority="1"/>')
            edges.append(f'  <edge id="J{i}_{side}{i}" from="J{i}" to="{side}{i}" '
                         f'numLanes="{SIDE_LANES}" speed="{SPEED:.2f}" priority="1"/>')
    edges.append('</edges>')

    nod = os.path.join(NET, "corridor.nod.xml")
    edg = os.path.join(NET, f"{prefix}.edg.xml")
    with open(nod, "w") as f:
        f.write("\n".join(nodes) + "\n")
    with open(edg, "w") as f:
        f.write("\n".join(edges) + "\n")
    out = os.path.join(NET, f"{prefix}.net.xml")
    cmd = ["netconvert",
           "--node-files", nod,
           "--edge-files", edg,
           "--output-file", out,
           "--no-turnarounds", "true",     # no U-turns at junctions
           "--tls.default-type", "static", # fixed-time signals (like most of UB)
           "--tls.cycle.time", "90",       # 90-second signal cycle (ASSUMPTION)
           "--junctions.join", "false",
           "--no-warnings", "false"]
    print("Running:", " ".join(cmd))
    subprocess.run(cmd, check=True)


write_files("baseline", bus_lane=False)
write_files("buslane", bus_lane=True)
print("Junction x-positions (m):", [round(x) for x in xs])
