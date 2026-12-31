"""Tests for the corridor. They need only the files in this folder, not the frozen city files.

    python3 -m pytest -q test_enebish.py
"""
import collections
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
    assert build.greens("J1", 135) == [24, 48, 48]      # lanes 2 : 4 : 4 of 120 s
    assert build.greens("J2", 135) == [75, 50]          # lanes 6 : 4 of 125 s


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
    for check in (run_checks.check_accounting(str(tmp_path), [routes]), run_checks.check_overlaps(str(tmp_path))):
        assert check["status"] == "PASS", check["lines"]
    res["overlaps"] = 0
    trace = export.export(net, routes, paths, cars, res, 42, "loaded", "base", 0, str(tmp_path / "t.json"))
    links = sum(len(mine) for _, mine in build.signal_links(net).values())
    assert len(trace["links"]) == links and [l["i"] for l in trace["links"]] == list(range(links))
    assert all(len(state) == links for _, state in trace["phases"]) and len(trace["phases"]) > 6
    assert len(trace["vehicles"]) == 120
    assert export.clock(2700) == "08:45"
