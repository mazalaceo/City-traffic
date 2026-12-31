import pytest

import runfiles
import shortlanes
import stuck
from conftest import build, cross_roads, drive, flow, write_routes
from gridlock import check_gridlock
from netfile import Net


# ---------------- two cars side by side, each needing the other's lane ------------------------------------

def swap_network(folder):
    """Roads p and q (one lane each) feed a 4 m road with 2 lanes: p into lane 0, q into lane 1.
    Lane 0 leads only to x, lane 1 only to y.  A car from p bound for y must change lane within 4 m."""
    nodes = {"a": (-150, 4), "b": (-150, -4), "m": (0, 0), "n": (12, 0), "x": (160, -30), "y": (160, 30)}
    edges = [("p", "a", "m", 1), ("q", "b", "m", 1), ("mid", "m", "n", 2, 'length="4"'),
             ("x", "n", "x", 1), ("y", "n", "y", 1)]
    return build(folder, nodes, edges, [("p", "mid", 0, 0), ("q", "mid", 0, 1), ("mid", "x", 0, 0),
                                        ("mid", "y", 1, 0)])


def run(tmp_path, net, cars, seconds=420):
    routes = write_routes(tmp_path / "r.rou.xml", cars)
    folder = str(tmp_path / "run")
    runfiles.simulate(folder, net, [routes], 1, seconds)
    return folder, [routes]


def test_side_by_side_lane_swap_lock_fails(tmp_path):
    net = swap_network(tmp_path)
    queue = [(f"l{i}", 10 + 4 * i, ["p", "mid", "x"]) for i in range(20)]
    folder, routes = run(tmp_path, net, [("a", 0, ["p", "mid", "y"]), ("b", 0, ["q", "mid", "x"])] + queue)
    r = stuck.check_stuck(folder, net, routes)
    assert r["status"] == "FAIL", r["lines"]
    first = r["data"]["groups"][0]
    assert first["kind"] == "lane-swap lock" and first["cars"] == ["a", "b"] and first["queued"] == 20
    assert first["since"] < 60 and "LANE-SWAP LOCK at road mid" in "\n".join(r["lines"])
    assert check_gridlock(folder, net, routes)["status"] == "PASS"          # the ring check cannot see it


def test_a_circle_closes_when_its_last_car_stops(tmp_path, monkeypatch):
    """Car b stands 3 m further back until second 100: until then there is no closed circle, only waiting cars."""
    net = swap_network(tmp_path)
    queue = [(f"l{i}", 10 + 4 * i, ["p", "mid", "x"]) for i in range(20)]
    folder, routes = run(tmp_path, net, [("a", 0, ["p", "mid", "y"]), ("b", 0, ["q", "mid", "x"])] + queue, 600)
    real = runfiles.frames

    def frames(*args):
        for t, cars in real(*args):
            if "b" in cars and t < 100:
                cars["b"] = dict(cars["b"], pos=cars["b"]["pos"] - 3)
            yield t, cars
    monkeypatch.setattr(runfiles, "frames", frames)
    r = stuck.check_stuck(folder, net, routes)
    first = r["data"]["groups"][0]
    assert first["since"] < 60 and first["closed"] == 100
    assert "the circle closed at second 100" in "\n".join(r["lines"])


def test_one_car_changing_lane_passes(tmp_path):
    net = swap_network(tmp_path)
    folder, routes = run(tmp_path, net, [("a", 0, ["p", "mid", "y"]), ("b", 0, ["q", "mid", "y"])])
    r = stuck.check_stuck(folder, net, routes)
    assert r["status"] == "PASS" and not r["data"]["groups"], r["lines"]


# ---------------- queues ----------------------------------------------------------------------------------

def test_a_long_queue_that_moves_passes(tmp_path):
    """More cars than the green can take: the queue grows for ten minutes but moves every cycle."""
    net = cross_roads(tmp_path)
    folder, routes = run(tmp_path, net, flow("w", ["w_in", "e_out"], 1500, 600)
                         + flow("s", ["s_in", "n_out"], 1500, 600), 600)
    r = stuck.check_stuck(folder, net, routes)
    assert r["status"] == "PASS" and not r["data"]["groups"] and not r["data"]["ended"], r["lines"]
    assert r["data"]["queue"][0] > 10


def parked(tmp_path, release, seconds=600):
    """The first car from the west is held just before the stop line until second `release`."""
    net = cross_roads(tmp_path)
    routes = write_routes(tmp_path / "r.rou.xml", flow("w", ["w_in", "e_out"], 200, 400))
    folder = str(tmp_path / "run")

    def hold(traci, t):
        if "w0" not in traci.vehicle.getIDList():
            return
        if t == release:
            traci.vehicle.setSpeed("w0", -1)
        elif t < release and traci.vehicle.getRoadID("w0") == "w_in" and traci.vehicle.getLanePosition("w0") > 150:
            traci.vehicle.setSpeed("w0", 0)
    drive(folder, net, routes, seconds, hold)
    return stuck.check_stuck(folder, net, [routes])


def test_a_front_that_never_moves_fails(tmp_path):
    r = parked(tmp_path, release=10_000)
    assert r["status"] == "FAIL", r["lines"]
    first = r["data"]["groups"][0]
    assert first["kind"] == "front never moves" and first["cars"] == ["w0"] and first["queued"] > 5
    assert first["greens"] >= 3 and first["reason"].startswith("unknown")


def test_a_long_wait_that_ends_is_only_an_alert(tmp_path):
    r = parked(tmp_path, release=450)
    assert r["status"] == "PASS", r["lines"]
    assert [e["car"] for e in r["data"]["ended"]] == ["w0"] and "ALERT 1 long waits" in "\n".join(r["lines"])


def test_too_short_a_run_gives_no_answer(tmp_path):
    r = parked(tmp_path, release=10_000, seconds=200)
    assert r["status"] == "INCONCLUSIVE", r["lines"]


# ---------------- the map-only check ------------------------------------------------------------------------

def test_map_check_finds_the_short_road(tmp_path):
    net = swap_network(tmp_path)
    found = shortlanes.find(Net(net), shortlanes.car_lanes(net))
    assert sorted((f["roads"][0], f["roads"][-1], f["changes"]) for f in found) == [("p", "y", 1), ("q", "x", 1)]
    top = shortlanes.worst(found, 30)
    assert len(top) == 1 and top[0]["movements"] == 2 and top[0]["metres"] == pytest.approx(4, abs=.5)


def test_map_check_is_quiet_on_an_ordinary_crossing(tmp_path):
    net = cross_roads(tmp_path, lanes=2)
    assert shortlanes.find(Net(net), shortlanes.car_lanes(net)) == []


def test_lane_needed_one_road_early_is_seen(tmp_path):
    """From "up" both lanes lead into a very short road, but only its lane 1 leads on."""
    nodes = {"a": (-150, 0), "m": (0, 0), "n": (12, 0), "x": (160, -30), "y": (160, 30)}
    edges = [("up", "a", "m", 2), ("s", "m", "n", 2, 'length="1"'), ("x", "n", "x", 1), ("y", "n", "y", 1)]
    net = Net(build(tmp_path, nodes, edges, [("up", "s", 0, 0), ("up", "s", 1, 1), ("s", "x", 0, 0),
                                            ("s", "y", 1, 0)]))
    road = stuck.Road(net, lambda v: (5.0, 1.8))
    assert road.wrong_lane("up_0", ["up", "s", "y"], 0) == {1}
    assert road.wrong_lane("up_1", ["up", "s", "y"], 0) == set()
