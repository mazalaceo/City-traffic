import subprocess

import pytest

import runfiles
from conftest import build, cross_roads, drive, flow, write_routes
from overlaps import Finder, check_overlaps, depth, overlaps_in_step, rect


def car(x, y, angle=90, speed=0.0, lane="r_0"):
    return (x, y, angle, speed, lane)


def small(vid):
    return (5.0, 1.8)


# ---------------- the rectangle test on hand-placed cars -------------------------------------------------

def test_depth_in_metres():
    a = rect(0, 0, 90, 5, 1.8)                                   # heading east, front bumper at x = 0
    assert depth(a, rect(0, 3.2, 90, 5, 1.8)) == 0               # next lane
    assert depth(a, rect(0, 1.2, 90, 5, 1.8)) == pytest.approx(.6)   # slid 0.6 m into it
    assert depth(a, rect(6, 0, 90, 5, 1.8)) == 0                 # queued 1 m behind
    assert depth(a, rect(4, 0, 90, 5, 1.8)) == pytest.approx(1.0)
    assert depth(a, rect(-2.5, 2.4, 0, 5, 1.8)) > 0              # crossing at right angles
    assert depth(a, rect(1.0, 2.4, 0, 5, 1.8)) == 0              # just past its nose


def test_each_car_has_its_own_size():
    both = {"a": car(0, 0), "b": car(8, 0)}                      # 8 m from nose to nose
    assert overlaps_in_step(both, small) == []
    assert overlaps_in_step(both, lambda v: (12.0, 2.5) if v == "b" else (5.0, 1.8))   # b is a bus


def test_step_overlap_and_sweep():
    """A car at 20 m/s is on one side of a standing car at one step and on the other side at the next."""
    finder = Finder(small)
    wall = car(2.5, 0, 0)                                        # stands across the road
    finder.step(0, {"wall": (0, 2.5, 0, 0.0, "a_0"), "fast": car(-4, 0, speed=20)})
    finder.step(1, {"wall": (0, 2.5, 0, 0.0, "a_0"), "fast": car(16, 0, speed=20)})
    assert finder.pairs() == {}
    assert list(finder.between_steps()) == [("fast", "wall")]


def test_a_car_moved_a_lane_at_once_is_not_swept():
    """SUMO's instant lane change: the path between the two places is unknown, so no guess."""
    finder = Finder(small)
    finder.step(0, {"a": car(0, 0, speed=10), "b": car(4, 3.2, lane="r_1")})
    finder.step(1, {"a": car(10, 6.4, speed=10, lane="r_2"), "b": car(4, 3.2, lane="r_1")})
    assert finder.pairs() == {} and finder.between_steps() == {}


# ---------------- real SUMO runs -------------------------------------------------------------------------

def test_clean_run_passes(tmp_path):
    net = cross_roads(tmp_path)
    routes = write_routes(tmp_path / "r.rou.xml", flow("a", ["w_in", "e_out"], 400, 200)
                          + flow("b", ["s_in", "n_out"], 400, 200))
    runfiles.simulate(str(tmp_path / "run"), net, [routes], 1, 300)
    r = check_overlaps(str(tmp_path / "run"))
    assert r["status"] == "PASS", r["lines"]


def sliding_run(tmp_path, step):
    """Two cars side by side; one is ordered to slide into the other's lane over 3 s without looking."""
    net = build(tmp_path, {"a": (0, 0), "b": (400, 0)}, [("ab", "a", "b", 2)])
    routes = write_routes(tmp_path / "r.rou.xml", [("left", 0, ["ab"], 'departLane="1" departSpeed="5"'),
                                                   ("right", 0, ["ab"], 'departLane="0" departSpeed="5"')])
    run = str(tmp_path / "run")
    options = runfiles.sumo_options(run, net, [routes], 1, 30) + ["--lanechange.duration", "3",
                                                                  "--step-length", str(step)]
    import traci
    traci.start([runfiles.sumo_binary()] + options)
    try:
        for n in range(int(20 / step)):
            traci.simulationStep()
            for v in traci.vehicle.getIDList():
                traci.vehicle.setSpeedMode(v, 0)
                traci.vehicle.setLaneChangeMode(v, 0)
                traci.vehicle.setSpeed(v, 5)
            if abs(n * step - 5) < step / 2:
                traci.vehicle.changeLane("right", 1, 100)
    finally:
        traci.close()
    return run


@pytest.mark.parametrize("step", [0.5, 1])
def test_sliding_into_a_neighbour_is_a_lane_change_clip(tmp_path, step):
    run = sliding_run(tmp_path, step)
    r = check_overlaps(run)
    assert r["status"] == "FAIL", r["lines"]
    assert r["data"]["lane_change_clips"] == 1 and r["data"]["other"] == 0
    assert r["data"]["deepest_m"] > 1


def crawl_through(tmp_path, speed_b):
    """One car stops in the middle of the junction; the other is told to ignore all safety rules."""
    net = cross_roads(tmp_path)
    routes = write_routes(tmp_path / "r.rou.xml", [("a", 0, ["w_in", "e_out"]), ("b", 8, ["s_in", "n_out"])])

    def blind(traci, t):
        for v in traci.vehicle.getIDList():
            traci.vehicle.setSpeedMode(v, 0)
            here = traci.vehicle.getPosition(v)
            traci.vehicle.setSpeed(v, 0 if v == "a" and here[0] >= 201 else 10 if v == "a" else speed_b)
    run = str(tmp_path / "run")
    drive(run, net, routes, 90, blind)
    return run


def test_a_car_driven_through_another_fails(tmp_path):
    r = check_overlaps(crawl_through(tmp_path, 3))
    assert r["status"] == "FAIL", r["lines"]
    assert r["data"]["by_place"] == {"junction C": 1}
    assert r["data"]["by_kind"] == {"other": 1}
    assert r["data"]["sumo_pairs"] == 1                         # both sources see this one


def test_fast_pass_between_steps_is_not_a_pass(tmp_path):
    """At 10 m/s with 1 s steps no step shows the two together, and SUMO reports nothing."""
    r = check_overlaps(crawl_through(tmp_path, 10))
    assert r["data"]["overlaps"] == 0 and r["data"]["between_steps"] == 1, r["lines"]
    assert r["status"] == "INCONCLUSIVE"


def test_without_the_junction_check_no_answer(tmp_path):
    net = cross_roads(tmp_path)
    routes = write_routes(tmp_path / "r.rou.xml", [("a", 0, ["w_in", "e_out"])])
    run = str(tmp_path / "run")
    options = runfiles.sumo_options(run, net, [routes], 1, 60)
    i = options.index("--collision.check-junctions")
    del options[i:i + 2]
    subprocess.run([runfiles.sumo_binary()] + options, check=True, capture_output=True)
    assert check_overlaps(run)["status"] == "INCONCLUSIVE"


def test_unknown_car_type_gives_no_pass(tmp_path):
    net = cross_roads(tmp_path)
    routes = write_routes(tmp_path / "r.rou.xml", [("a", 0, ["w_in", "e_out"])])
    run = str(tmp_path / "run")
    runfiles.simulate(run, net, [routes], 1, 60)
    path = tmp_path / "run" / "tripinfo.xml"
    path.write_text(path.read_text().replace('vType="DEFAULT_VEHTYPE"', 'vType="mystery"'))
    r = check_overlaps(run)
    assert r["status"] == "INCONCLUSIVE" and "unknown type" in " ".join(r["lines"])
