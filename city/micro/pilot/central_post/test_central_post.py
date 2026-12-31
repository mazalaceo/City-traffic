"""Tests for the Central Post junction.  Run:  python3 -m pytest -q test_central_post.py

The expected facts are typed in here again, on purpose, so that a mistake in the source files is caught.
The three simulations are short (07:45-08:10). The full hour is checked by run.py.
"""
import json
import os
import random
import shutil
import sys
import xml.etree.ElementTree as ET

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(HERE, "..", "..", "checks"))
import build                      # noqa: E402
import pilot_build                # noqa: E402
import junction as J              # noqa: E402
import pilot_export               # noqa: E402
import pilot_results              # noqa: E402
import pilot_sim                  # noqa: E402
import run                        # noqa: E402
import accounting                 # noqa: E402
import gridlock                   # noqa: E402
import overlaps                   # noqa: E402
import signals                    # noqa: E402
from netfile import Net           # noqa: E402

SEEDS = (42, 43, 44)
END = 1500
# phase lengths P1..P4 and cycle, copied from the 2022 signal decision
TABLE = {"00-06": ([35, 18, 34, 23], 110), "06-10": ([53, 17, 46, 24], 140),
         "10-17": ([56, 18, 41, 25], 140), "17-22": ([57, 18, 39, 26], 140),
         "22-24": ([35, 18, 34, 23], 110)}


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = str(tmp_path_factory.mktemp("net"))
    net, lights = build.build(out, "06-10")
    return out, net, lights


@pytest.fixture(scope="module")
def runs(built):
    out, net, _ = built
    flows = pilot_sim.load_flows(HERE)
    return {s: run.run_seed(s, out, net, None, flows, end=END) for s in SEEDS}


def test_slow_driver_set_is_off_unless_asked(tmp_path):
    def tau(name, **kw):
        path = str(tmp_path / name)
        pilot_sim.write_routes(J, path, pilot_sim.load_flows(HERE), 42, 60, **kw)
        return {v.get("id"): v.get("tau") for v in ET.parse(path).getroot().findall("vType")}
    assert tau("a.xml") == {"car": "1.0", "bus": "1.0"}
    assert tau("b.xml", driver=pilot_sim.DRIVER_SETS["textbook"]) == {"car": "1.4", "bus": "1.4"}


def test_lanes_per_arm(built):
    net = pilot_sim.sumolib.net.readNet(built[1])
    want = {"w_in": 4, "e_in": 5, "n_in": 4, "s_in": 4, "w_out": 3, "e_out": 3, "n_out": 2, "s_out": 2}
    assert {e: net.getEdge(e).getLaneNumber() for e in want} == want


def test_allowed_turns_exactly(built):
    _, links = build.signal_links(built[1])
    got = sorted((a["frm"], a["to"].rsplit("_", 1)[0]) for a in links)
    want = sorted([("w_in_0", "s_out")] + [("w_in_%d" % i, "e_out") for i in (1, 2, 3)] +
                  [("e_in_0", "n_out"), ("e_in_1", "w_out"), ("e_in_2", "w_out"),
                   ("e_in_3", "s_out"), ("e_in_4", "s_out")] +
                  [("s_in_0", "e_out"), ("s_in_1", "n_out"), ("s_in_2", "n_out"), ("s_in_3", "w_out")] +
                  [("n_in_0", "w_out"), ("n_in_1", "s_out"), ("n_in_2", "s_out"), ("n_in_3", "e_out")])
    assert got == want          # in particular: no left turn from the west and no U-turn


def read_program(path):
    logic = ET.parse(path).getroot().find("tlLogic")
    return [(int(p.get("duration")), p.get("state"), p.get("name")) for p in logic.findall("phase")]


def test_phase_lengths(built):
    for plan, (lengths, cycle) in TABLE.items():
        rows = read_program(built[2][plan])
        per_phase = [sum(d for d, _, n in rows if n.split()[0] == "P%d" % k) for k in (1, 2, 3, 4)]
        assert per_phase == lengths, plan
        assert sum(d for d, _, _ in rows) == cycle, plan


def test_no_conflicting_greens(built, tmp_path):
    out, net, lights = built
    for plan, light in lights.items():
        copy = str(tmp_path / ("net_%s.net.xml" % plan))
        shutil.copy(net, copy)
        build.put_program_in_net(copy, light)
        assert signals.find_conflicts(copy) == [], plan
    # and, independently of that tool: two priority greens never share an exit lane or cross
    node, links = build.signal_links(net)
    for _, state, _ in read_program(lights["06-10"]):
        green = [a for a in links if state[a["i"]] == "G"]
        assert len({a["to"] for a in green}) == len(green)
        for a in green:
            for b in green:
                if a is not b:
                    assert not node.areFoes(node.getLinkIndex(a["conn"]), node.getLinkIndex(b["conn"]))


def segments_cross(a, b, c, d):
    def side(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0


def test_walking_people_meet_only_turning_cars(built):
    net = pilot_sim.sumolib.net.readNet(built[1], withInternal=True)
    _, links = build.signal_links(built[1])
    rows = read_program(built[2]["06-10"])
    arms_of = {name: arm for name, arm, _, _ in J.CROSSINGS}
    for phase, (arms, _, _) in J.PED.items():
        state = next(s for _, s, n in rows if n == "P%d" % (phase + 1))
        for name, _, line, _ in J.CROSSINGS:
            if arms_of[name] not in arms:
                continue
            for a in links:
                shape = [p[:2] for p in net.getLane(a["conn"].getViaLaneID()).getShape()]
                start = net.getLane(a["frm"]).getShape()[-1][:2]
                path = [start] + shape
                hits = any(segments_cross(p, q, line[0], line[1]) for p, q in zip(path, path[1:]))
                if state[a["i"]] in "Gg" and (hits or a["move"].startswith(arms_of[name])):
                    assert a["move"].endswith(arms_of[name]) and a["dir"] in "lr", (name, a["move"])


def test_every_turn_gets_green(built):
    _, links = build.signal_links(built[1])
    for plan, light in built[2].items():
        rows = read_program(light)
        for a in links:
            assert any(s[a["i"]] in "Gg" for _, s, _ in rows), (plan, a["move"])


def test_no_all_red_in_base_and_variant_has_it(built, tmp_path, monkeypatch):
    out, net, lights = built
    assert not [n for _, _, n in read_program(lights["06-10"]) if n.endswith("all red")]
    monkeypatch.setattr(J, "ALL_RED", 2)
    variant = pilot_build.write_lights(J, net, str(tmp_path))["06-10"]
    rows = read_program(variant)
    assert [d for d, _, n in rows if n.endswith("all red")] == [2] * 4
    assert [sum(d for d, _, n in rows if n.split()[0] == "P%d" % k) for k in (1, 2, 3, 4)] == TABLE["06-10"][0]


def test_every_car_accounted(runs):
    for seed, (cars, paths, _, res) in runs.items():
        t = res["totals"]
        assert t["scheduled"] == len(cars)
        assert t["scheduled"] == t["finished"] + t["running"] + t["waiting_outside"]
        assert t["entered"] == t["sumo_says"]["inserted"] and t["running"] == t["sumo_says"]["running"]
        assert t["teleports"] == 0
        assert t["crossed_stop_line"] > 0 and t["crossed_on_red"] == 0
        folder = os.path.dirname(paths["routes"])
        assert accounting.check_accounting(folder, [paths["routes"]])["status"] == "PASS"


def test_no_overlaps_no_gridlock(built, runs):
    checked = Net(built[1])
    for seed, (_, paths, _, res) in runs.items():
        folder = os.path.dirname(paths["routes"])
        assert res["totals"]["overlapping_pairs"] == 0, (seed, res["overlap_examples"])   # by car rectangles
        assert overlaps.check_overlaps(folder)["status"] == "PASS"                       # by SUMO itself
        assert gridlock.check_gridlock(folder, checked, [paths["routes"]])["status"] == "PASS"
        assert res["totals"]["cars_standing_over_5_min"] == 0


def test_recording_matches_simulator(built, runs, tmp_path):
    cars, paths, links, res = runs[42]
    out = str(tmp_path / "trace.json")
    meta = dict(title="t", place="p", lat=J.LAT, lon=J.LON, seed=42, clock_start="08:00", scenario="test")
    pilot_export.export(J, built[1], paths["routes"], paths, links, cars, res["totals"], meta, out, 900, 120)
    with open(out, encoding="utf-8") as f:
        d = json.load(f)
    assert d["format"] == "ubtrace" and d["version"] == 1
    assert set(d["meta"]) == {"title", "place", "lat", "lon", "scenario", "seed", "step_s", "t0", "n_steps",
                              "clock_start", "sumo_version", "net_sha256", "trips_sha256", "facts", "result"}
    assert d["meta"]["sumo_version"][0].isdigit()
    assert d["meta"]["n_steps"] == 240 and len(d["links"]) == 17
    assert all(len(state) == 17 and 0 <= step < 240 for step, state in d["phases"])
    assert d["phases"][0][0] == 0
    for v in d["vehicles"]:
        n = len(v["x"])
        assert all(len(v[k]) == n for k in "yavls") and v["start"] + n <= 240
        assert all(isinstance(i, int) for k in "xyavls" for i in v[k])
        assert all(0 <= i < len(d["lanes"]) for i in v["l"])
    # 40 random cars: every recorded position and lane equals the simulator's own file
    fcd = {t: veh for t, veh in pilot_results.read_fcd(paths["fcd"]) if t < 1020}
    for v in random.Random(1).sample(d["vehicles"], 40):
        for k in range(len(v["x"])):
            x, y, _, speed, lane, _ = fcd[900 + (v["start"] + k) * 0.5][v["id"]]
            assert abs(v["x"][k] / 10 - x) <= 0.051 and abs(v["y"][k] / 10 - y) <= 0.051
            assert abs(v["v"][k] / 10 - speed) <= 0.051 and d["lanes"][v["l"][k]]["id"] == lane
    # and nothing is missing
    assert sorted(v["id"] for v in d["vehicles"]) == sorted({i for t, veh in fcd.items() for i in veh})
