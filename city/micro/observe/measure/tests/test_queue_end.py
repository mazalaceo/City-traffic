"""from_sim.py on a tiny SUMO run made for the three hard cases of the "L" rule: a car that joins after
green, a car that leaves the queue, and a green with nobody standing.

The road: far -> (splits into) in, two lanes, and a slip road; then the light at C."""
import importlib.util
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
CHECKS = os.path.abspath(os.path.join(HERE, "..", "..", "..", "checks"))
sys.path.append(os.path.abspath(os.path.join(HERE, "..")))
sys.path.append(CHECKS)
import from_sim      # noqa: E402
import measure       # noqa: E402
import netfile       # noqa: E402

spec = importlib.util.spec_from_file_location("checks_helpers", os.path.join(CHECKS, "tests", "conftest.py"))
helpers = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helpers)

GREEN_1, GREEN_2 = 60, 150


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    folder = tmp_path_factory.mktemp("queue_end")
    net = helpers.build(folder, {"A": (-500, 0), "S": (-150, 0), "C": (0, 0, 'type="traffic_light"'),
                                 "D": (150, 0), "E": (-100, -80), "N": (0, 150), "Z": (0, -150)},
                        [("far", "A", "S", 2), ("in", "S", "C", 2), ("out", "C", "D", 2), ("slip", "S", "E", 1),
                         ("cross_in", "N", "C", 1), ("cross_out", "C", "Z", 1)],
                        [("far", "slip", 0, 0), ("far", "in", 0, 0), ("far", "in", 1, 1), ("in", "out", 0, 0),
                         ("in", "out", 1, 1), ("cross_in", "cross_out", 0, 0)])
    links = netfile.Net(net).links
    ours = {k["li"] for k in links if k["frm"] == "in"}
    size = max(k["li"] for k in links if k["tl"] == "C") + 1

    def state(mine, other):
        return "".join(mine if i in ours else other for i in range(size))

    net = helpers.set_program(net, folder / "lit.net.xml", "C", [
        (GREEN_1, state("r", "G")), (30, state("G", "r")), (3, state("y", "r")),
        (GREEN_2 - GREEN_1 - 33, state("r", "G")), (30, state("G", "r")), (3, state("y", "r"))])

    # 8 cars that are standing at the first green, 1 that is still on its way, 6 after everyone has gone
    departs = [("q%d" % i, 2 * i) for i in range(8)] + [("late", 36)] + [("free%d" % i, 115 + 2 * i) for i in range(6)]
    routes = str(folder / "routes.xml")
    with open(routes, "w") as f:
        f.write('<routes><vType id="stay" lcStrategic="1" lcSpeedGain="0" lcKeepRight="0" lcCooperative="0" '
                'sigma="0"/><route id="r" edges="far in out"/>\n')
        for vid, t in departs:
            f.write('<vehicle id="%s" type="stay" route="r" depart="%d" departLane="0" departSpeed="max"/>\n' % (vid, t))
        f.write("</routes>\n")

    def act(traci, t):
        if t == GREEN_1 - 2:                       # the third car is standing; soon it changes to lane 2
            assert traci.vehicle.getSpeed("q2") < 0.1
        if t == GREEN_1 + 1:
            traci.vehicle.changeLane("q2", 1, 100)

    out = str(folder / "run")
    helpers.drive(out, net, routes, 200, act)
    meta, taps = from_sim.taps_from_run(out, "in")
    return netfile.Net(net), taps


def green(taps, which):
    return [x["t"] for x in taps if x["event"] == "green"][which]


def lane_cars(taps, lane, start):
    return [x for x in taps if x["event"] == "car" and x["lane"] == lane and start <= x["t"] < start + 33]


def test_the_shared_road_is_not_part_of_the_lane(run):
    net, _ = run
    assert from_sim.own_road(net, "in_0") == {"in_0"}              # "far" lane 1 also feeds the slip road
    assert {"in_1", "far_1"} <= from_sim.own_road(net, "in_1")     # "far" lane 2 leads only into lane 2


def test_the_first_car_does_not_cross_before_green(run):
    _, taps = run
    assert green(taps, 0) == GREEN_1 - 1                            # one step of 1 s before SUMO's label
    assert min(x["t"] for x in taps if x["event"] == "car") > green(taps, 0)


def test_a_car_that_joins_and_a_car_that_leaves(run):
    _, taps = run
    standing = {x["lane"]: x["value"] for x in taps if x["event"] == "queue" and x["t"] == green(taps, 0)}
    assert standing == {1: 8, 2: 0}                                # the leaver was standing in lane 1 at green
    cars = lane_cars(taps, 1, green(taps, 0))
    assert len(cars) == 8 and len(lane_cars(taps, 2, green(taps, 0))) == 1    # 7 stayed + the late one; 1 left
    assert [x["last"] for x in cars] == [False] * 6 + [True, False]    # L on the 7th, never on the late car
    cycle = measure.cycles_of(taps)[0][0]
    assert len(cycle["lanes"][1]["gaps"]) == 3                     # cars 5, 6 and 7 only


def test_an_empty_queue_says_no_data(run):
    _, taps = run
    assert green(taps, 1) == GREEN_2 - 1
    assert {x["value"] for x in taps if x["event"] == "queue" and x["t"] == green(taps, 1)} == {0}
    cars = lane_cars(taps, 1, green(taps, 1))
    assert len(cars) >= 5 and not any(x["last"] for x in cars)     # cars cross, but none had stood there
    later = [x for x in taps if x["t"] >= green(taps, 1)]
    m = measure.measure(later)
    assert m["cycles"] == 1 and measure.text(m["headway"]) == "no data (0 cycles)"
