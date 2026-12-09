"""
Step 1: build the SYNTHETIC road network (two versions).

IMPORTANT: this is NOT the real map of Peace Avenue. The real map
(OpenStreetMap) could not be downloaded, so we draw a simple straight road.
All sizes come from config.py and are labelled ASSUMPTION there.

What it looks like (west on the left, east on the right):

   W ----- J1 ----- J2 ----- J3 ----- J4 ----- J5 ----- J6 ----- J7 ----- E
           |        |        |        |        |        |        |
       side streets north (N1..N7) and south (S1..S7) at every junction

  - 7 junctions with traffic lights, 620 m apart; 400 m of road before J1/after J7
  - Peace Avenue: 3 lanes each way; side streets: 2 lanes each way; 50 km/h
  - every junction approach has a left-turn-only lane: on Peace Avenue an extra
    80 m "pocket" next to the 3 lanes; on side streets lane 1 is left-only and
    lane 0 is for right turns and straight on (written explicitly in *.con.xml)
  - Each block of Peace Avenue is cut into two pieces ("edges"):
        <a>_<b>      the main part of the block
        <a>_<b>_app  the last 80 m before junction <b> (the "approach")
    In the bus-lane version, the kerb lane (lane 0) of the main part is for
    buses only, and the approach part is open to everyone so cars can get into
    the kerb lane to turn right (like the real "bus priority lane", which
    right-turning cars may enter - data record PG00014).

Writes into network/:
  corridor.nod.xml           the points (nodes) with x/y coordinates in metres
  open.edg.xml / open.con.xml / open.net.xml   all lanes open to all (scenarios A, D)
  buslane.edg.xml / .con.xml / .net.xml        kerb lane bus-only (scenarios B, C, E)
  layout.json                junction positions and edge names, used by the other scripts

Traffic-light timings are NOT decided here; scripts/simlib.py writes them for
every run, because the calibration and the scenarios change them.
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, ROOT)
import config as C  # noqa: E402

NET = os.path.join(ROOT, "network")
os.makedirs(NET, exist_ok=True)

N = C.N_JUNCTIONS["value"]
BLOCK = C.BLOCK_LENGTH_M["value"]
END = C.END_LINK_M["value"]
SIDE = C.SIDE_STREET_M["value"]
GAP = C.BUS_LANE_GAP_BEFORE_JUNCTION_M["value"]
SPEED = C.SPEED_LIMIT_KMH["value"] / 3.6          # metres per second
MAIN_LANES = C.MAIN_LANES["value"]
SIDE_LANES = C.SIDE_LANES["value"]

# x-position of every main-road point, west to east
names = ["W"] + [f"J{i}" for i in range(1, N + 1)] + ["E"]
xs = [0.0] + [END + (i - 1) * BLOCK for i in range(1, N + 1)] + [2 * END + (N - 1) * BLOCK]
X = dict(zip(names, xs))


def main_pieces(a, b):
    """Edges for driving from point a to point b on Peace Avenue.

    If b is a junction, the block is split into a main part and an 80 m
    approach. If b is the end of the road (W or E), there is no junction, so
    the block is one piece.
    """
    if b in ("W", "E"):
        return [f"{a}_{b}"]
    return [f"{a}_{b}", f"{a}_{b}_app"]


def write_and_build(layout, bus_lane):
    # ---- nodes (points) ----
    nodes = ['<nodes>']
    for n in names:
        kind = "traffic_light" if n.startswith("J") else "priority"
        nodes.append(f'  <node id="{n}" x="{X[n]:.1f}" y="0" type="{kind}"/>')
    for i in range(1, N + 1):
        x = X[f"J{i}"]
        nodes.append(f'  <node id="N{i}" x="{x:.1f}" y="{SIDE:.1f}" type="priority"/>')
        nodes.append(f'  <node id="S{i}" x="{x:.1f}" y="{-SIDE:.1f}" type="priority"/>')
    # split points 80 m before each junction (one per direction)
    for a, b in zip(names[:-1], names[1:]):
        if b != "E":   # eastbound a->b, split before b
            nodes.append(f'  <node id="{a}_{b}_s" x="{X[b] - GAP:.1f}" y="0" type="priority"/>')
        if a != "W":   # westbound b->a, split before a
            nodes.append(f'  <node id="{b}_{a}_s" x="{X[a] + GAP:.1f}" y="0" type="priority"/>')
    nodes.append('</nodes>')

    # ---- edges (road pieces) ----
    edges = ['<edges>']

    def edge(eid, frm, to, lanes, prio, kerb_bus_only):
        attrs = f'id="{eid}" from="{frm}" to="{to}" numLanes="{lanes}" speed="{SPEED:.2f}" priority="{prio}"'
        if kerb_bus_only:
            # lane 0 = kerb (right-most) lane. Only buses may use it; "custom1" is
            # the vehicle class we give to bus-lane VIOLATORS in scenario E (in all
            # other scenarios no vehicle has that class).
            edges.append(f'  <edge {attrs}>')
            edges.append('    <lane index="0" allow="bus custom1"/>')
            edges.append('  </edge>')
        else:
            edges.append(f'  <edge {attrs}/>')

    for a, b in zip(names[:-1], names[1:]):
        for frm, to in ((a, b), (b, a)):           # eastbound, then westbound
            pieces = main_pieces(frm, to)
            if len(pieces) == 1:
                edge(pieces[0], frm, to, MAIN_LANES, 3, bus_lane)
            else:
                split = f"{frm}_{to}_s"
                edge(pieces[0], frm, split, MAIN_LANES, 3, bus_lane)
                # approach: open to all, plus one extra lane on the left that is
                # a left-turn pocket (so waiting left-turners do not block through traffic)
                edge(pieces[1], split, to, MAIN_LANES + 1, 3, False)
    for i in range(1, N + 1):
        for s in ("N", "S"):
            edge(f"{s}{i}_J{i}", f"{s}{i}", f"J{i}", SIDE_LANES, 1, False)
            edge(f"J{i}_{s}{i}", f"J{i}", f"{s}{i}", SIDE_LANES, 1, False)
    edges.append('</edges>')

    # ---- lane-to-lane connections at every junction (which lane may go where) ----
    cons = ['<connections>']

    def con(frm, to, from_lane, to_lanes):
        for tl in to_lanes:
            cons.append(f'  <connection from="{frm}" to="{to}" fromLane="{from_lane}" toLane="{tl}"/>')

    for k in range(1, N + 1):
        j = f"J{k}"
        west = "W" if k == 1 else f"J{k - 1}"
        east = "E" if k == N else f"J{k + 1}"
        out = {"east": f"{j}_{east}", "west": f"{j}_{west}",
               "north": f"{j}_N{k}", "south": f"{j}_S{k}"}
        # Peace Avenue approaches: (edge, right exit, straight exit, left exit)
        for app, r, s_, l in ((f"{west}_{j}_app", "south", "east", "north"),     # eastbound
                              (f"{east}_{j}_app", "north", "west", "south")):    # westbound
            con(app, out[r], 0, [0])                  # kerb lane: right turn ...
            for lane in range(MAIN_LANES):            # ... and all 3 normal lanes: straight on
                con(app, out[s_], lane, [lane])
            con(app, out[l], MAIN_LANES, [1])          # pocket lane: left turn only
        # side-street approaches: lane 0 = right turn + straight on, lane 1 = left turn only
        for app, r, s_, l in ((f"N{k}_{j}", "west", "south", "east"),            # from the north
                              (f"S{k}_{j}", "east", "north", "west")):           # from the south
            con(app, out[r], 0, [0, 1])               # right turn (lane 1 too: kerb lane may be bus-only)
            con(app, out[s_], 0, [0])
            con(app, out[l], 1, [MAIN_LANES - 1])
    cons.append('</connections>')
    con_file = os.path.join(NET, f"{layout}.con.xml")
    with open(con_file, "w") as fh:
        fh.write("\n".join(cons) + "\n")

    nod = os.path.join(NET, "corridor.nod.xml")
    edg = os.path.join(NET, f"{layout}.edg.xml")
    with open(nod, "w") as fh:
        fh.write("\n".join(nodes) + "\n")
    with open(edg, "w") as fh:
        fh.write("\n".join(edges) + "\n")
    out = os.path.join(NET, f"{layout}.net.xml")
    cmd = ["netconvert",
           "--node-files", nod,
           "--edge-files", edg,
           "--connection-files", con_file,
           "--output-file", out,
           "--no-turnarounds", "true",        # no U-turns at junctions
           "--tls.default-type", "static",    # fixed-time signals (replaced per run)
           "--junctions.join", "false",
           "--no-warnings", "false"]
    print("Running:", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)


write_and_build("open", bus_lane=False)
write_and_build("buslane", bus_lane=True)

# Save the layout so the other scripts use exactly the same names and distances
layout = {"names": names, "x": X, "n_junctions": N,
          "eb_edges": [e for a, b in zip(names[:-1], names[1:]) for e in main_pieces(a, b)],
          "wb_edges": [e for a, b in zip(names[::-1][:-1], names[::-1][1:]) for e in main_pieces(a, b)]}
with open(os.path.join(NET, "layout.json"), "w") as fh:
    json.dump(layout, fh, indent=1)
print("Junction x-positions (m):", {n: round(X[n]) for n in names})
print("Corridor length (m):", X["E"])
