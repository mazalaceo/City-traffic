"""Tests for the corridor. They need only the files in this folder, not the frozen city files.

    python3 -m pytest -q test_enebish.py
"""
import collections
import math
import os
import sys
import xml.etree.ElementTree as ET

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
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
    assert not roads & (set(C.JOINS) | {C.SHIFT_SLIVER})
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
    fixed, found = run.repair_routes(cars, road_net)
    assert [(c["id"], c["enter"]) for c in fixed] == [(c["id"], c["enter"]) for c in cars]
    for car, (first, _, after, straight) in zip(fixed, KNOWN_LOOPS):
        assert car["roads"] == [r for r in [first] + straight + after if r not in C.JOINS]
    assert fixed[-1]["roads"] == cars[-1]["roads"]
    assert sorted(found.values()) == [[1, 0]] * len(KNOWN_LOOPS)       # [taken out, left in]
    assert "4          4     0  all places" in run.loops_text(road_net, found)
    untouched, nothing = run.repair_routes(cars, road_net, without=("loops", "join", "shift"))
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
    cars = ([dict(roads=["356298483#1", "1527901564#2", "262059430"])] * 5 +
            [dict(roads=["32297473", "1527901564#2", "262059430"])] * 2 +
            [dict(roads=["1447107119", "1527901564#0", "1527901564#1", "1527901564#2", "262059430"])] * 3)
    rows = {r["road"]: r for r in results.roundabout(net, cars)}
    assert set(rows) == {"1447107119", "356298483#1", "32297473", "1543026278"}
    assert [rows["356298483#1"][k] for k in ("lanes", "wanted_per_h", "circulating_per_h")] == [2, 5, 3]
    assert rows["32297473"]["circulating_per_h"] == 3 + 5       # the ring and the road next to it
    assert results.entry_capacity(0, 4.0, 2.5) == 3600 / 2.5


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
