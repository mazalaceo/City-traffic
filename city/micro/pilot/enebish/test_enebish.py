"""Tests for the corridor. They need only the files in this folder, not the frozen city files.

    python3 -m pytest -q test_enebish.py
"""
import collections
import heapq
import math
import os
import subprocess
import sys
import xml.etree.ElementTree as ET

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bayanburd             # noqa: E402
import build                 # noqa: E402
import corridor as C         # noqa: E402
import demand                # noqa: E402
import export                # noqa: E402
import results               # noqa: E402
import run                   # noqa: E402

sys.path.append(os.path.join(HERE, "..", "..", "network", "junction_repair"))
sys.path.insert(0, os.path.join(HERE, "..", "..", "checks"))
import run_checks            # noqa: E402


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = str(tmp_path_factory.mktemp("corridor"))
    net, lights = build.build(out)
    return out, net, lights


def program(path, light):
    for tl in ET.parse(path).getroot().findall("tlLogic"):
        if tl.get("id") == light:
            return [(int(p.get("duration")), p.get("state"), p.get("name")) for p in tl.findall("phase")]


def test_a_stuck_run_is_marked_in_the_recording():
    res = dict(stuck_places=2, window_entered=100, window_cars=100, overlaps=0)
    assert "LOCKS UP" in run.warnings(res)[0][0] and "2 places" in run.warnings(res)[0][0]
    assert run.warnings(dict(res, stuck_places=0)) == []


def test_two_lights_without_conflicting_greens(built):
    _, net, _ = built
    assert set(build.signal_links(net)) == {"J1", "J2"}
    assert run_checks.check_signals(run_checks.Net(net))["status"] == "PASS"


def test_cycles_follow_the_written_rule(built):
    _, _, lights = built
    assert C.CYCLES == {"base": 135, "short": 100, "long": 140}
    for variant, path in lights.items():
        for light in C.LIGHTS:
            rows = program(path, light)
            assert sum(d for d, _, _ in rows) == C.CYCLES[variant]
            assert [d for d, _, n in rows if n.endswith("yellow")] == [C.YELLOW] * len(C.PHASES[light])
    assert build.greens([2, 4, 4], 135) == [25, 50, 51]      # lanes 2 : 4 : 4 of 126 s
    assert build.greens([6, 4], 135) == [77, 52]             # lanes 6 : 4 of 129 s
    for path in lights.values():                             # base: no all red (REPORTED)
        assert not [n for light in C.LIGHTS for _, _, n in program(path, light) if n.endswith("all red")]


def test_phase_lane_numbers_match_the_map(built):
    _, net, _ = built
    lanes = collections.Counter()
    for (light, _, phase), group in results.lane_groups(net).items():
        lanes[(light, phase)] += len(group["lanes"])
    for light, wanted in C.PHASE_LANES.items():
        assert [lanes[(light, k)] for k in range(len(wanted))] == wanted


def test_left_lane_is_left_only_at_junction_1(built):
    _, net, _ = built
    by_lane = collections.defaultdict(set)
    for l in build.signal_links(net)["J1"][1]:
        by_lane[l["frm"]].add(l["dir"])
    for road in (C.ROAD["j1_east_in"], C.ROAD["j1_west_in"]):
        assert by_lane[road + "_2"] == {"l"}


def test_repairs_change_the_map_as_declared(built, tmp_path):
    _, net_path, _ = built
    net = run.sumolib.net.readNet(net_path)
    roads = {e.getID() for e in net.getEdges()}
    assert not roads & (set(build.joined()) | {C.SHIFT_SLIVER})
    before = run.sumolib.net.readNet(build.build_net(str(tmp_path), without=C.REPAIRS))
    assert set(C.JOINS) | {C.SHIFT_SLIVER} <= {e.getID() for e in before.getEdges()}
    # the slip roads are still there for cars that really use them
    linked = {(a.getID(), b.getID()) for a in net.getEdges() for b in a.getOutgoing()}
    assert set(zip(SLIP, SLIP[1:])) <= linked
    # the shifted side roads are clear of the road beside them (2.8 m between lane centres)
    for side, other in (("587347974", "1191585930#1"), ("427358482#0", "-134370647#1"),
                        ("427358482#0", "134370647#1")):
        assert lane_gap(net, side, other) >= 2.8, (side, other)
        assert lane_gap(before, side, other) < 2.8, (side, other)


def lane_gap(net, side, other):
    """Smallest sideways distance between the lane centres of two roads."""
    from carriageway import side_distance       # the junction-repair team's measure
    a = [[p[:2] for p in l.getShape()] for l in net.getEdge(side).getLanes()]
    b = [[p[:2] for p in l.getShape()] for l in net.getEdge(other).getLanes()]

    def along(shape):
        for p, q in zip(shape, shape[1:]):
            n = max(1, int(math.dist(p, q) / 0.5))
            for i in range(n + 1):
                yield p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n
    return min([side_distance(p, y) for x in a for p in along(x) for y in b] +
               [side_distance(p, x) for y in b for p in along(y) for x in a])


# The loops we know about: (first road, the pieces that loop, the roads after it, the straight way instead)
KNOWN_LOOPS = [
    ("386643952#4-AddedOffRampEdge", ["587347972", "587347975#1", "587347976#0", "587347973"],
     ["1191585932#2"], ["386643952#5", "1191585932#1"]),                     # junction 1, by slip roads
    ("356298483#0", ["198492220", "32297473"], ["356298483#2", "1527901564#2"],
     ["356298483#1"]),                                                       # U-turn at Bayanburd
    ("1528252073#0", ["427358482#0", "134370647#1", "696495982"], ["386644347#2-AddedOnRampEdge"],
     ["1528252073#1", "386644347#0"]),                                       # round junction 2's light
    ("198492224#1", ["427358483", "158516565"], ["386643952#2"], ["198492224#2", "386643952#0"]),
]
SLIP = ["587347972", "587347975#1", "587347973"]      # still drivable after the 4 m weave is joined


@pytest.fixture(scope="module")
def road_net(tmp_path_factory):
    """The corridor map as cut from the city map, before any repair (same roads, names and turns)."""
    out = str(tmp_path_factory.mktemp("unrepaired"))
    return run.loops.RoadNet(build.build_net(out, without=C.REPAIRS))


def test_known_loops_are_taken_out_and_no_car_is_lost(road_net):
    cars = [dict(id="v%d.1" % k, enter=5.0 + k, roads=[a] + loop + b) for k, (a, loop, b, _) in
            enumerate(KNOWN_LOOPS)]
    cars.append(dict(id="v9.1", enter=20.0, roads=["386643952#4-AddedOffRampEdge", "587347972",
                                                   "587347975#1", "-84013293"]))       # no loop: it turns off
    fixed, found = run.repair_routes(cars, road_net, without=("ends",))    # loops only, ends tested below
    assert [(c["id"], c["enter"]) for c in fixed] == [(c["id"], c["enter"]) for c in cars]
    for car, (first, _, after, straight) in zip(fixed, KNOWN_LOOPS):
        assert car["roads"] == [r for r in [first] + straight + after if r not in build.joined()]
    assert fixed[-1]["roads"] == cars[-1]["roads"]
    assert sorted(found.values()) == [[1, 0]] * len(KNOWN_LOOPS)       # [taken out, left in]
    assert "4          4     0  all places" in run.loops_text(road_net, found)
    untouched, nothing = run.repair_routes(cars, road_net, without=("loops", "join", "shift", "ends"))
    assert [c["roads"] for c in untouched] == [c["roads"] for c in cars] and nothing == {}


def test_waiting_cars_stand_clear_at_junction_1(built, tmp_path):
    """R9: after the repair no waiting spot is on another path, and the lights are the same."""
    import waiting
    _, net_path, lights = built
    node = C.LIGHTS["J1"]
    before_path, before_lights = build.build(str(tmp_path), without=("spot",))
    assert sum(1 for r in waiting.waiting_spots(node, waiting.read(before_path)) if r["blocks"]) == 3
    assert not [r for r in waiting.waiting_spots(node, waiting.read(net_path)) if r["blocks"]]
    for variant in C.CYCLES:
        for light in C.LIGHTS:
            assert program(lights[variant], light) == program(before_lights[variant], light)


def test_roundabout_table_reads_who_gives_way(built):
    _, net, _ = built
    cars = ([dict(roads=["356298483#1", "356298483#2", "1527901564#2", "262059430"])] * 5 +
            [dict(roads=["32297473", "356298483#2", "1527901564#2", "262059430"])] * 2 +
            [dict(roads=["1447107119", "1527901564#0", "1527901564#1", "1527901564#2", "262059430"])] * 3)
    rows = {r["road"]: r for r in results.roundabout(net, cars)}
    # the two south roads merge into 356298483#2 before the ring, so the ring has three entries
    assert set(rows) == {"1447107119", "356298483#2", "1543026278"}
    assert [rows["356298483#2"][k] for k in ("lanes", "wanted_per_h", "circulating_per_h")] == [2, 7, 3]
    assert results.entry_capacity(0, 4.0, 2.5) == 3600 / 2.5


# ---- version 4: the roundabout and the split drawn by hand ------------------------------------
def turns_of(net_path):
    """{from road: [(from lane, to road, to lane, connection)]} of a built map."""
    out = collections.defaultdict(list)
    for c in ET.parse(net_path).getroot().findall("connection"):
        if not c.get("from").startswith(":"):
            out[c.get("from")].append((int(c.get("fromLane")), c.get("to"), int(c.get("toLane")), c))
    return out


def test_drawn_roundabout_keeps_every_movement(built, tmp_path):
    _, net_path, _ = built
    before = turns_of(build.build_net(str(tmp_path), without=("ring", "split")))
    after = turns_of(net_path)
    pairs = lambda turns: {(a, b) for a, ways in turns.items() for _, b, _, _ in ways}     # noqa: E731
    south = "356298483#2"       # kept by the drawing, taken out by the older join: compare without it
    lost = pairs(before) - pairs(after)
    assert lost <= {("32297473", "1527901564#2"), ("356298483#1", "1527901564#2")}
    assert {("32297473", south), ("356298483#1", south), (south, "1527901564#2")} <= pairs(after)
    net = run.sumolib.net.readNet(net_path)
    for road, lanes in bayanburd.LANES.items():
        assert net.getEdge(road).getLaneNumber() == lanes, road
    for road in bayanburd.RING:
        e = net.getEdge(road)
        assert abs(e.getSpeed() - 8.5) < 0.5 and e.getLength() > 9, road
        # both lanes go on round the ring without changing lane
        onward = bayanburd.RING[(bayanburd.RING.index(road) + 1) % len(bayanburd.RING)]
        assert {(0, onward, 0), (1, onward, 1)} <= {t[:3] for t in after[road]}, road


def test_the_drawing_does_not_eat_the_roads_around_it(built, tmp_path):
    _, net_path, _ = built
    before = run.sumolib.net.readNet(build.build_net(str(tmp_path), without=("ring", "split")))
    after = run.sumolib.net.readNet(net_path)
    for road in ("198492223#0", "-198492223#0", "356298475", "386644347#3", "262059428#0", "198492224#1",
                 "1447107119", "1543026278", "58269091", "262059430", "1528252073#0"):
        assert after.getEdge(road).getLength() > before.getEdge(road).getLength() - 15, road


def test_only_ring_exits_cross_and_they_wait_before_the_junction(built):
    _, net_path, _ = built
    net = run.sumolib.net.readNet(net_path)
    turns = turns_of(net_path)

    def side(a, b, lane):           # where the turn's new lane starts: metres LEFT of the arriving road's line
        p, q = net.getEdge(a).getLanes()[0].getShape()[-2:]
        x, y = net.getEdge(b).getLanes()[lane].getShape()[0][:2]
        return ((q[0] - p[0]) * (y - q[1]) - (q[1] - p[1]) * (x - q[0])) / math.dist(p[:2], q[:2])
    crossing = set()
    for a in list(bayanburd.TURNS) + list(bayanburd.SPLIT_TURNS):
        for i, b, x, _ in turns[a]:
            for j, c, y, _ in turns[a]:
                if i < j and ((b == c and x > y) or (b != c and side(a, b, x) > side(a, c, y) + 1)):
                    crossing.add((a, j, c))
    assert crossing and all(a in bayanburd.RING and c not in bayanburd.RING and j == 1 for a, j, c in crossing)
    for a, j, c in crossing:
        assert all(float(t[3].get("contPos")) == 0 for t in turns[a] if t[0] == j and t[1] == c), (a, c)


# ---- version 4.1: tests of the drawing over the WHOLE corridor map --------------------------
COVER_M = 2.8       # metres between lane centres of two roads, side by side. Cars are 1.8 m wide and a
#                     lane 3.2 m; under this the drawing is wrong, whatever kind of split it is. ASSUMED


def self_crossing(points):
    """How often the outline through these points crosses itself."""
    def turn(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    sides = list(zip(points, points[1:] + points[:1]))
    return sum(turn(a, b, c) * turn(a, b, d) < -1e-9 and turn(c, d, a) * turn(c, d, b) < -1e-9
               for k, (a, b) in enumerate(sides) for c, d in sides[k + 1:])


def covering_roads(net):
    """[(gap, road, road)] for every two roads whose lanes come closer than COVER_M outside a junction."""
    boxes = {}
    for e in net.getEdges():
        pts = [p for lane in e.getLanes() for p in lane.getShape()]
        boxes[e.getID()] = [(min(p[k] for p in pts), max(p[k] for p in pts)) for k in (0, 1)]
    found = []
    ids = sorted(boxes)
    for k, a in enumerate(ids):
        for b in ids[k + 1:]:
            if all(boxes[a][d][0] <= boxes[b][d][1] + 4 and boxes[b][d][0] <= boxes[a][d][1] + 4 for d in (0, 1)):
                gap = lane_gap(net, a, b)
                if gap < COVER_M:
                    found.append((round(gap, 2), a, b))
    return found


def test_the_two_drawing_tests_can_fail():
    assert self_crossing([(0, 0), (2, 2), (2, 0), (0, 2)]) == 1
    assert self_crossing([(0, 0), (2, 0), (2, 2), (0, 2)]) == 0


def test_no_junction_outline_crosses_itself(built):
    _, net_path, _ = built
    bad = [n.getID() for n in run.sumolib.net.readNet(net_path).getNodes()
           if self_crossing([p[:2] for p in n.getShape()])]
    assert not bad


def test_no_two_roads_cover_each_other(built):
    _, net_path, _ = built
    assert not covering_roads(run.sumolib.net.readNet(net_path))


def waiting_on_a_path(net_path):
    """[(gap, road, lane, other road, lane)]: the stop line of a lane lies closer than a car's width to
    another road's way through a junction, so a car waiting there is in that road's way."""
    net = run.sumolib.net.readNet(net_path, withInternal=True)
    found = set()
    for c in ET.parse(net_path).getroot().findall("connection"):
        a, b, via = c.get("from"), c.get("to"), c.get("via")
        if not via or a.startswith(":"):
            continue
        way = [p[:2] for p in net.getLane(via).getShape()]
        node = net.getEdge(a).getToNode()
        for edge in node.getIncoming():
            f = edge.getID()
            if f.startswith(":") or f in (a, b, "-" + a) or a == "-" + f:     # feeding in or its own two-way
                continue
            for lane in edge.getLanes():
                end = lane.getShape()[-1][:2]
                gap = min(seg_distance(end, u, v) for u, v in zip(way, way[1:]))
                if gap < float(build.C.CAR["width"]):
                    found.add((round(gap, 2), f, lane.getIndex(), a, int(c.get("fromLane"))))
    return sorted(found)


def seg_distance(p, u, v):
    dx, dy = v[0] - u[0], v[1] - u[1]
    l2 = dx * dx + dy * dy
    t = 0 if l2 == 0 else max(0, min(1, ((p[0] - u[0]) * dx + (p[1] - u[1]) * dy) / l2))
    return math.dist(p, (u[0] + t * dx, u[1] + t * dy))


def test_no_waiting_car_stands_on_another_way(built):
    _, net_path, _ = built
    assert not waiting_on_a_path(net_path)


def test_split_has_one_avenue_lane_per_slip_lane_and_stands_clear(built):
    _, net_path, _ = built
    mine = {t[:3] for t in turns_of(net_path)["1528252073#0"]}
    assert {(0, "427358482#0", 0), (1, "427358482#0", 1)} <= mine
    assert not [t for t in mine if t[1] == "427358482#0" and t[0] == 2]
    net = run.sumolib.net.readNet(net_path)
    assert net.getEdge("1528252073#1").getLength() > 35          # the converter had left 9 m
    assert lane_gap(net, "427358482#0", "1528252073#1") >= 2.8
    # version 4.2: at both splits no lane leads into two lanes of the same road
    for road, avenue in (("1528252073#0", "1528252073#1"), ("198492224#1", "198492224#2")):
        ways = [t[:3] for t in turns_of(net_path)[road]]
        assert max(collections.Counter((lane, to) for lane, to, _ in ways).values()) == 1, road
        assert {(0, "slip"), (1, "slip"), (1, "avenue"), (2, "avenue")} == {
            (lane, "avenue" if to == avenue else "slip") for lane, to, _ in ways}, road


def pinched(net_path):
    """Pairs of turns from different lanes of one road into different lanes of one road whose paths come
    closer than a car is wide (C.CAR): two cars there drive through each other."""
    net = run.sumolib.net.readNet(net_path, withInternal=True)
    found = []
    for road, ways in turns_of(net_path).items():
        lines = [(a, to, b, net.getLane(c.get("via")).getShape()) for a, to, b, c in ways if c.get("via")]
        for a, to, b, line in lines:
            for a2, to2, b2, other in lines:
                if a < a2 and to == to2 and b != b2:
                    gap = min(seg_distance(p[:2], u[:2], v[:2]) for p in line for u, v in zip(other, other[1:]))
                    if gap < float(C.CAR["width"]):
                        found.append((road, to, round(gap, 2)))
    return found


def test_no_two_turn_paths_pinch_each_other(built, tmp_path):
    assert pinched(built[1]) == []
    drawn_by_converter = pinched(build.build_net(str(tmp_path), without=("paths",)))
    assert {(a, b) for a, b, _ in drawn_by_converter} == set(C.STRAIGHT)        # the test can fail


def made_to_wait(net_path):
    """Junctions without lights where a road that goes on (same OpenStreetMap way number) gives way to a
    road that ends there, of the same class and lane count. Roundabout pieces are left out."""
    way = lambda edge: edge.lstrip("-").split("#")[0]                              # noqa: E731
    net = run.sumolib.net.readNet(net_path)
    states = collections.defaultdict(set)                                          # (from, to) -> M, m, Z
    for road, ways in turns_of(net_path).items():
        for _, to, _, c in ways:
            if not c.get("tl") and road not in bayanburd.RING and to not in bayanburd.RING:
                states[road, to].add(c.get("state"))
    found = set()
    for (road, to), mine in states.items():
        for (other, to2), its in states.items():
            a, b = net.getEdge(road), net.getEdge(other)
            if (to2 == to and other != road and way(road) == way(to) and way(other) != way(to) and "m" in mine
                    and "M" in its and a.getType() == b.getType() and a.getLaneNumber() == b.getLaneNumber()):
                found.add((a.getToNode().getID(), road, other))
    return found


def give_way_marks(net_path):
    """{(from road, lane, to road, lane): (junction, M = goes first, m = waits, Z = takes turns)}."""
    net = run.sumolib.net.readNet(net_path)
    return {(road, lane, to, to_lane): (net.getEdge(road).getToNode().getID(), c.get("state"))
            for road, ways in turns_of(net_path).items() for lane, to, to_lane, c in ways if not c.get("tl")}


def test_the_three_merge_scenarios_differ_at_that_junction_only(built, tmp_path):
    """Who goes first there is not known. M1 is the one place where a road that goes on waits."""
    assert {node for node, _, _ in made_to_wait(built[1])} == {C.MERGE_NODE}
    marks = {"M1": give_way_marks(built[1])}
    for name in ("M2", "M3"):
        net, _ = build.build(str(tmp_path / name), merge=name)
        assert made_to_wait(net) == set()
        marks[name] = give_way_marks(net)
    for name in ("M2", "M3"):
        assert marks[name].keys() == marks["M1"].keys()           # the same turns, only the order differs
        changed = {k for k in marks[name] if marks[name][k] != marks["M1"][k]}
        assert changed and {marks[name][k][0] for k in changed} == {C.MERGE_NODE}, name
    mark = lambda name, road: {s for (a, _, to, _), (_, s) in marks[name].items()      # noqa: E731
                               if a == road and to == "356298483#1"}
    assert (mark("M1", "356298483#0"), mark("M1", "356298475")) == ({"m"}, {"M"})
    assert (mark("M2", "356298483#0"), mark("M2", "356298475")) == ({"M"}, {"m"})
    assert (mark("M3", "356298483#0"), mark("M3", "356298475")) == ({"Z"}, {"Z"})


def test_a_light_can_be_added_to_the_roundabout_without_redrawing(built, tmp_path):
    out, net_path, _ = built
    nodes = ET.parse(os.path.join(out, "nodes.nod.xml"))
    for n in nodes.getroot().findall("node"):
        if n.get("id") in bayanburd.ENTRY_NODES:
            n.set("type", "traffic_light")
    path = str(tmp_path / "nodes.nod.xml")
    nodes.write(path)
    lit = str(tmp_path / "lit.net.xml")
    subprocess.run([build.pilot_sim.tool("netconvert"), "-n", path, "-e", os.path.join(out, "edges.edg.xml"),
                    "-x", os.path.join(out, "connections.con.xml"), "--offset.disable-normalization", "true",
                    "--no-turnarounds", "true", "--junctions.internal-link-detail", "20", "-o", lit],
                   check=True, capture_output=True)

    def lengths(p):
        net = run.sumolib.net.readNet(p)
        return {r: round(net.getEdge(r).getLength(), 1) for r in bayanburd.LANES}
    assert lengths(lit) == lengths(net_path)
    lights = {t.get("id") for t in ET.parse(lit).getroot().findall("tlLogic")}
    assert set(bayanburd.ENTRY_NODES) <= lights


def nearest_ordinary(net, road, ahead):
    """The roads from `road` to the nearest ordinary road (no ring piece, C.SHORT_M or longer) before it,
    or after it with ahead=True."""
    queue, seen = [(0.0, road, [])], set()
    while queue:
        far, at, way = heapq.heappop(queue)
        edge = net.getEdge(at)
        if way and at not in bayanburd.RING and edge.getLength() >= C.SHORT_M:
            return way
        if at not in seen:
            seen.add(at)
            for n in (edge.getOutgoing() if ahead else edge.getIncoming()):
                heapq.heappush(queue, (far + (edge.getLength() if way else 0.0), n.getID(), way + [n.getID()]))


def test_trips_leave_the_short_pieces_and_none_is_lost():
    cars = [dict(id="v1.1", enter=5.0, roads=["332726687#0", "1475201391", "198492220", "198492223#0"]),
            dict(id="v2.1", enter=6.0, roads=["332726687#0", "1475201391", "356298483#1"]),
            dict(id="v3.1", enter=7.0, roads=["1543026278", "58269120#1", "58269120#2", "1527901564#0"]),
            dict(id="v4.1", enter=8.0, roads=["1447107119", "1527901564#0", "198492224#0"])]
    out, moved = run.move_ends(cars)
    assert [(c["id"], c["enter"]) for c in out] == [(c["id"], c["enter"]) for c in cars]
    assert [c["roads"] for c in out] == [
        ["198492220", "198492223#0"], ["356298483#1"],
        ["1543026278", "58269120#1", "58269120#2", "1527901564#0", "198492224#0"], cars[3]["roads"]]
    assert moved == {("start", "332726687#0", "198492220"): 1, ("start", "332726687#0", "356298483#1"): 1,
                     ("end", "1527901564#0", "198492224#0"): 1}


def test_the_what_if_trip_ends_leave_the_ring_and_short_pieces(built):
    net = run.sumolib.net.readNet(built[1])
    for road, before in C.START_FROM.items():
        assert nearest_ordinary(net, road, False) == before[::-1], road
    for road, after in C.END_ON.items():
        assert nearest_ordinary(net, road, True) == after, road
    cars = [dict(id="v1.1", enter=5.0, roads=["332726687#0", "1475201391", "356298483#1", "356298483#2", "1527901564#2",
                                              "262059430"]),
            dict(id="v2.1", enter=6.0, roads=["1543026278", "58269120#1", "58269120#2", "1527901564#0"]),
            dict(id="v3.1", enter=7.0, roads=["1447107119", "1527901564#0", "198492224#0", "198492224#1"])]
    out, moved = run.move_ends_ordinary(cars)
    assert [(c["id"], c["enter"]) for c in out] == [(c["id"], c["enter"]) for c in cars]
    assert [c["roads"] for c in out] == [
        C.START_FROM["332726687#0"] + cars[0]["roads"], cars[1]["roads"] + C.END_ON["1527901564#0"],
        cars[2]["roads"]]
    assert moved == {("start", "332726687#0", "1447107119"): 1, ("end", "1527901564#0", "198492224#1"): 1}
    run.check_routes(built[1], out)
    run.check_ends(built[1], out)
    with pytest.raises(AssertionError):
        run.check_ends(built[1], cars)


def test_load_steps_are_nested():
    cars = [dict(id="v%d.1" % k) for k in range(1000)]
    steps = [{c["id"] for c in run.take_share(cars, s)} for s in (0.25, 0.5, 0.75, 1.0)]
    assert [len(x) for x in steps] == [250, 500, 750, 1000]
    assert steps[0] < steps[1] < steps[2] < steps[3]
    assert export.title(1.0).startswith("Unverified") and export.title(0.5).startswith("50 % of the cars, software test")
    assert export.share_fact(1.0) == [] and "50 %" in export.share_fact(0.5)[0][0]


def test_l2_shares_green_by_flow_and_changes_nothing_else(built, tmp_path):
    _, net_path, lights = built
    links = build.signal_links(net_path)
    east_left = [C.ROAD["j1_west_in"], C.ROAD["j1_south_out"]]        # the left turn from the east
    west = [C.ROAD["j1_east_in"], C.ROAD["j1_east_out"]]
    north = [C.ROAD["j1_north_in"], C.ROAD["j1_south_out"]]
    cars = [dict(roads=east_left)] * 300 + [dict(roads=west)] * 400 + [dict(roads=north)] * 100
    assert build.critical_flows("J1", links["J1"][1], cars) == [300, 200, 50]
    cars += [dict(roads=[C.ROAD["j2_east_in"], "386644347#0"])] * 30       # junction 2 needs some too
    path = build.write_l2(net_path, str(tmp_path), cars)
    for light in C.LIGHTS:
        new, base = program(path, light), program(lights["base"], light)
        assert sum(d for d, _, _ in new) == C.CYCLES["base"]
        assert [d for d, _, n in new if n.endswith("yellow")] == [C.YELLOW] * len(C.PHASES[light])
    assert [s for _, s, _ in program(path, "J1")] == [s for _, s, _ in program(lights["base"], "J1")]
    assert [d for d, _, n in program(path, "J1") if len(n) == 2] == [69, 46, 11]     # 126 s by 300 : 200 : 50


def test_left_turn_variant(tmp_path):
    net = build.build_net(str(tmp_path), two_left=True)
    by_lane = collections.defaultdict(set)
    for l in build.signal_links(net)["J1"][1]:
        by_lane[l["frm"]].add(l["dir"])
    for road in (C.ROAD["j1_east_in"], C.ROAD["j1_west_in"]):
        assert by_lane[road + "_2"] == by_lane[road + "_1"] == {"l"} and "l" not in by_lane[road + "_0"]


def test_trips_are_cut_and_none_is_lost():
    trips = [(1, 100.0, ["out1", "a", "b", "out2", "c"]),     # leaves and comes back: two pieces
             (2, 200.0, ["a", "b"]),                          # starts and ends inside
             (3, 300.0, ["out1", "out2"])]                    # never touches the corridor
    seconds = dict(out1=10, out2=20, a=1, b=2, c=3)
    cars = demand.cut(trips, seconds, {"a", "b", "c"}, lambda x, y: (x, y) == ("a", "b"))
    assert [(c["id"], c["enter"], c["roads"]) for c in cars] == [
        ("v1.1", 110.0, ["a", "b"]), ("v1.2", 133.0, ["c"]), ("v2.1", 200.0, ["a", "b"])]
    assert [(c["starts_here"], c["ends_here"]) for c in cars] == [(False, False), (False, True), (True, True)]
    counts = demand.window_counts(cars, 120, 150, 180)
    assert counts == dict(total=3, before_window=1, in_window=1, after_window=0, after_run_ends=1)


def test_warm_up_rule():
    cars = [{"before": x} for x in range(100)]
    assert demand.fill_time(cars, 0.95, 100) == 300       # 95th of 100 cars needs 94 s, +100 -> next 300


def test_short_run_and_recording(built, tmp_path):
    """A few hundred made-up cars on real roads of the corridor: the run must be clean, and the
    recording must hold the same cars and both lights."""
    _, net, lights = built
    through = [C.ROAD["j1_east_in"], C.ROAD["j1_east_out"]]
    side = [C.ROAD["j1_north_in"], C.ROAD["j1_south_out"]]
    cars = []
    for k in range(120):
        roads = through if k % 3 else side
        cars.append(dict(id="v%d.1" % k, enter=k * 2.0, roads=roads, starts_here=False, ends_here=True))
    routes = str(tmp_path / "trips.rou.xml")
    run.write_routes(cars, routes, 600)
    paths = run.simulate(net, lights["base"], routes, str(tmp_path), 42, 0, 600)
    res = results.analyse(net, cars, paths, 0, 300, 600)
    assert res["scheduled"] == res["entered"] == 120
    assert res["teleports"] == 0 and res["sumo_collisions"] == 0
    for check in (run_checks.check_accounting(str(tmp_path), [routes]), run_checks.check_overlaps(str(tmp_path)),
                  run_checks.check_stuck(str(tmp_path), net, [routes])):
        assert check["status"] == "PASS", check["lines"]
    res["overlaps"] = 0
    trace = export.export(net, routes, paths, cars, res, 42, "loaded", "base", 0, str(tmp_path / "t.json"))
    links = sum(len(mine) for _, mine in build.signal_links(net).values())
    assert len(trace["links"]) == links and [l["i"] for l in trace["links"]] == list(range(links))
    assert all(len(state) == links for _, state in trace["phases"]) and len(trace["phases"]) > 6
    assert len(trace["vehicles"]) == 120
    assert export.clock(2700) == "08:45"
