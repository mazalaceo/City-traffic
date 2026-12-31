"""Hand-computed tiny junctions. Run: python3 -m pytest -q test_junction_load.py"""
import math
import subprocess

import pytest

import capacity
import study


def junction(flows, crossing, lanes_in=1, any_lane=True, lanes=None):
    """flows: [(from, to, cars)]"""
    movements = [{"from": a, "to": b, "flow": q, "lanes": set(lanes[i]) if lanes else {0}}
                 for i, (a, b, q) in enumerate(flows)]
    return capacity.Junction(movements, crossing, {m["from"]: lanes_in for m in movements},
                             {m["to"]: lanes_in for m in movements}, any_lane)


def test_two_crossing_roads():
    j = junction([("W", "E", 1000), ("S", "N", 1000)], {(0, 1)})
    assert j.needed_time(1800) == pytest.approx(2000 / 1800)          # they take turns
    assert j.most_served(1800) == pytest.approx(1800)                 # so 200 cars cannot be served
    assert j.k == 2


def test_two_lanes_halve_the_time():
    j = junction([("W", "E", 1000), ("S", "N", 1000)], {(0, 1)}, lanes_in=2)
    assert j.needed_time(1800) == pytest.approx(1000 / 1800)


def test_critical_sum_of_a_cross():
    flows = [("N", "S", 1200), ("S", "N", 600), ("E", "W", 900), ("W", "E", 300)]
    crossing = {(0, 2), (0, 3), (1, 2), (1, 3)}                       # north-south against east-west
    j = junction(flows, crossing)
    assert j.needed_time(1800) == pytest.approx((1200 + 900) / 1800)  # the larger one of each pair


def test_three_that_all_cross_each_other():
    j = junction([("A", "a", 600), ("B", "b", 600), ("C", "c", 600)], {(0, 1), (0, 2), (1, 2)})
    assert j.needed_time(1800) == pytest.approx(1.0)
    assert j.k == 3


def test_merge_is_limited_by_the_road_entered():
    j = junction([("A", "x", 1000), ("B", "x", 1000)], set())
    assert j.needed_time(1800) == pytest.approx(2000 / 1800)


def test_lanes_as_drawn():
    flows = [("W", "E", 1800), ("W", "N", 200)]                       # straight drawn on lane 0, left on lane 1
    free = junction(flows, set(), lanes_in=2)
    drawn = junction(flows, set(), lanes_in=2, any_lane=False, lanes=[{0}, {1}])
    assert free.needed_time(1800) == pytest.approx(2000 / 3600)
    assert drawn.needed_time(1800) == pytest.approx(1.0)


def test_lost_time():
    assert capacity.lost_share(1, 4, 120) == 0
    assert capacity.lost_share(2, 4, 120) == pytest.approx(8 / 120)


def test_roundabout_formula():
    assert capacity.entry_capacity(0, 2, 4.0, 2.5) == pytest.approx(2 * 1440)
    assert capacity.entry_capacity(1000, 1, 4.0, 2.5) == pytest.approx(1440 * math.exp(-1000 * 2.75 / 3600))


class Ring:
    """A made-up roundabout with two entries (at nodes p and q) on a one-lane ring."""
    roundabouts = [(["p", "q"], {"pq", "qp"})]
    lanes = {"pq": 1, "qp": 1, "inP": 1, "inQ": 1, "outP": 1, "outQ": 1}
    to_node = {"qp": "p", "pq": "q", "inP": "p", "inQ": "q"}
    main = dict.fromkeys(lanes, True)


def test_roundabout_counts_the_cars_in_front():
    routes = [(0.0, ["inP", "pq", "outQ"])] * 500 + [(0.0, ["inP", "pq", "qp", "outP"])] * 300 \
        + [(0.0, ["inQ", "qp", "outP"])] * 400
    r = study.roundabout_results(Ring, study.passes(routes, None)(Ring), routes, study.STRICT, throttle=False)[0]
    by_road = {e["road"]: e for e in r["entries"].values()}
    assert by_road["inP"]["want"] == 800 and by_road["inQ"]["want"] == 400
    assert by_road["inQ"]["circulating"] == 300      # the cars from P that pass Q and go on round
    assert by_road["inP"]["circulating"] == 0        # nobody from Q passes P
    assert by_road["inP"]["can"] == pytest.approx(3600 / 3.2)


@pytest.fixture(scope="module")
def cross(tmp_path_factory):
    """A real tiny map: one-lane cross with a light, built by the same map converter as the city."""
    d = tmp_path_factory.mktemp("cross")
    ends = dict(w=(-200, 0), e=(200, 0), s=(0, -200), n=(0, 200))
    nodes = ['<node id="c" x="0" y="0" type="traffic_light"/>'] + \
        [f'<node id="{k}" x="{x}" y="{y}"/>' for k, (x, y) in ends.items()]
    edges = [f'<edge id="{k}c" from="{k}" to="c" type="highway.primary"/>'
             f'<edge id="c{k}" from="c" to="{k}" type="highway.primary"/>' for k in ends]
    (d / "a.nod.xml").write_text("<nodes>" + "".join(nodes) + "</nodes>")
    (d / "a.edg.xml").write_text("<edges>" + "".join(edges) + "</edges>")
    subprocess.run(["/usr/local/lib/python3.13/site-packages/sumo/bin/netconvert", "-n", str(d / "a.nod.xml"),
                    "-e", str(d / "a.edg.xml"), "-o", str(d / "a.net.xml"), "--no-turnarounds"],
                   check=True, capture_output=True)
    return study.Map(d / "a.net.xml")


def test_map_crossing_streams(cross):
    r = study.junction_result(cross, "c", {("wc", "ce"): 1000, ("sc", "cn"): 1000})
    assert r["kind"] == "crossing" and r["main"]
    assert r["ratio"] == pytest.approx(2000 / 1800) and r["excess"] == pytest.approx(200)


def test_map_opposite_straight_and_opposite_lefts_go_together(cross):
    straight = study.junction_result(cross, "c", {("wc", "ce"): 1000, ("ec", "cw"): 1000})
    lefts = study.junction_result(cross, "c", {("wc", "cn"): 1000, ("ec", "cs"): 1000})
    assert straight is None                          # no conflict at all
    assert lefts is None
    against = study.junction_result(cross, "c", {("wc", "cn"): 1000, ("ec", "cw"): 1000})
    assert against["ratio"] == pytest.approx(2000 / 1800)    # left turn against straight on


def test_agrees_with_the_earlier_hand_table():
    """The roundabout table in ../../pilot/enebish/README.md (two lanes, one circulating stream)."""
    assert capacity.entry_capacity(1786, 2, 5.0, 3.2) == pytest.approx(417, abs=1)
    assert capacity.entry_capacity(189, 2, 4.0, 2.5) == pytest.approx(2493, abs=1)
