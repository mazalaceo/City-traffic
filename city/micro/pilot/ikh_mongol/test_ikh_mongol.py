"""Tests for the Ikh Mongol junction.   python3 -m pytest -q test_ikh_mongol.py

The three simulations are short (07:45-08:10). The full hour is checked by run_ikh.py.
"""
import json
import math
import os
import random
import shutil
import sys
import xml.etree.ElementTree as ET

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "checks"))
import ikh_junction as J          # noqa: E402
import pilot_build                # noqa: E402
import pilot_export               # noqa: E402
import pilot_results              # noqa: E402
import pilot_run                  # noqa: E402
import pilot_sim                  # noqa: E402
import accounting                 # noqa: E402
import gridlock                   # noqa: E402
import overlaps                   # noqa: E402
import signals                    # noqa: E402
from netfile import Net           # noqa: E402

SEEDS = (42, 43, 44)
END = 1500
# phase lengths P1..P4 and cycle, copied from the 2022-03-09 decision (current plan table)
TABLE = {"00-06": ([19, 31, 25, 25], 100), "06-10": ([25, 45, 35, 25], 130),
         "10-17": ([25, 48, 32, 25], 130), "17-22": ([25, 45, 35, 25], 130),
         "22-24": ([19, 31, 25, 25], 100)}


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = str(tmp_path_factory.mktemp("net"))
    net, lights = pilot_build.build(J, HERE, out, "06-10")
    return out, net, lights


@pytest.fixture(scope="module")
def runs(built):
    out, net, _ = built
    flows = pilot_sim.load_flows(HERE)
    return {s: pilot_run.run_seed(J, s, out, net, None, flows, end=END) for s in SEEDS}


def read_program(path):
    logic = ET.parse(path).getroot().find("tlLogic")
    return [(int(p.get("duration")), p.get("state"), p.get("name")) for p in logic]


def segments_cross(a, b, c, d):
    def side(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0


def test_lanes_per_arm(built):
    net = pilot_sim.sumolib.net.readNet(built[1])
    want = {"w_in": 4, "e_in": 2, "n_in": 2, "s_in": 1, "w_out": 2, "e_out": 2, "n_out": 2, "s_out": 1,
            "n_slip": 1, "s_slip": 1}
    assert {e: net.getEdge(e).getLaneNumber() for e in want} == want


def test_arms_point_the_way_their_names_say(built):
    net = pilot_sim.sumolib.net.readNet(built[1])
    centre = net.getNode("J").getCoord()
    want = {"W": (-1, 0), "E": (1, 0), "N": (0, 1), "S": (0, -1)}
    for arm, edges in J.ARM_EDGES.items():
        x, y = net.getEdge(edges[0]).getFromNode().getCoord()[:2]
        dx, dy = x - centre[0], y - centre[1]
        along = (dx * want[arm][0] + dy * want[arm][1]) / math.hypot(dx, dy)
        assert along > math.cos(math.radians(45)), arm


def test_allowed_turns_exactly(built):
    _, links = pilot_build.signal_links(J, built[1])
    got = sorted({a["move"] for a in links})
    assert got == J.SIGNALLED
    assert sorted(got + list(J.SLIP_MOVES)) == J.MOVEMENTS
    assert not any(m[0] == m[2] for m in J.MOVEMENTS)                      # no U-turns
    net = pilot_sim.sumolib.net.readNet(built[1])
    for route in J.ROUTES.values():                                        # every route is drivable
        edges = route.split()
        for a, b in zip(edges, edges[1:]):
            assert net.getEdge(b) in net.getEdge(a).getOutgoing(), route


def test_slip_roads_give_way(built):
    net = pilot_sim.sumolib.net.readNet(built[1])
    for slip, exit_road in (("n_slip", "w_out"), ("s_slip", "e_out")):
        node = net.getEdge(exit_road).getFromNode()
        states = {e.getID(): [c.getState() for cs in e.getOutgoing().values() for c in cs]
                  for e in node.getIncoming() if not e.getID().startswith(":")}
        assert states.pop(slip) == ["m"]                                   # "m" = must give way
        assert all(s == "M" for ss in states.values() for s in ss)         # the avenue goes first


def test_phase_lengths(built):
    for plan, (lengths, cycle) in TABLE.items():
        rows = read_program(built[2][plan])
        assert sum(d for d, _, _ in rows) == cycle
        sums = [sum(d for d, _, n in rows if n.split()[0] == "P%d" % (k + 1)) for k in range(4)]
        assert sums == lengths


def test_no_conflicting_greens(built, tmp_path):
    for plan, light in built[2].items():
        copy = str(tmp_path / ("%s.net.xml" % plan))
        shutil.copy(built[1], copy)
        pilot_build.put_program_in_net(copy, light)
        assert signals.find_conflicts(copy) == [], plan
    # two lanes that merge into one: exactly one has priority, the other gives way ('g')
    _, links = pilot_build.signal_links(J, built[1])
    for _, state, name in read_program(built[2]["06-10"]):
        priority = [a["to"] for a in links if state[a["i"]] == "G"]
        assert len(priority) == len(set(priority)), name
    merge = [a["i"] for a in links if a["move"] == "N-S"]
    green = next(s for _, s, n in read_program(built[2]["06-10"]) if n == "P2")
    assert sorted(green[i] for i in merge) == ["G", "g"]


def test_walking_people_meet_only_turning_cars(built):
    net = pilot_sim.sumolib.net.readNet(built[1], withInternal=True)
    _, links = pilot_build.signal_links(J, built[1])
    rows = read_program(built[2]["06-10"])
    for phase, (arms, _, _) in J.PED.items():
        state = next(s for _, s, n in rows if n == "P%d" % (phase + 1))
        for name, arm, line, _ in J.CROSSINGS:
            if arm not in arms:
                continue
            for a in links:
                shape = [p[:2] for p in net.getLane(a["conn"].getViaLaneID()).getShape()]
                path = [net.getLane(a["frm"]).getShape()[-1][:2]] + shape
                hits = any(segments_cross(p, q, line[0], line[1]) for p, q in zip(path, path[1:]))
                if state[a["i"]] in "Gg" and (hits or a["move"].startswith(arm)):
                    assert a["move"].endswith(arm) and a["dir"] in "lrLR", (name, a["move"])


def test_every_turn_gets_green(built):
    _, links = pilot_build.signal_links(J, built[1])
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
        assert overlaps.check_overlaps(folder)["status"] == "PASS"
        assert gridlock.check_gridlock(folder, checked, [paths["routes"]])["status"] == "PASS"


def test_recording_matches_simulator(built, runs, tmp_path):
    cars, paths, links, res = runs[42]
    out = str(tmp_path / "trace.json")
    meta = dict(title="t", place="p", lat=J.LAT, lon=J.LON, seed=42, clock_start="08:00", scenario="test")
    pilot_export.export(J, built[1], paths["routes"], paths, links, cars, res["totals"], meta, out, 900, 120)
    with open(out, encoding="utf-8") as f:
        d = json.load(f)
    assert d["format"] == "ubtrace" and d["version"] == 1
    assert d["meta"]["n_steps"] == 240 and len(d["links"]) == 13
    assert all(len(state) == 13 and 0 <= step < 240 for step, state in d["phases"])
    # 40 random cars: every recorded position and lane equals the simulator's own file
    fcd = {t: veh for t, veh in pilot_results.read_fcd(paths["fcd"]) if t < 1020}
    for v in random.Random(1).sample(d["vehicles"], 40):
        for k in range(len(v["x"])):
            x, y, _, speed, lane, _ = fcd[900 + (v["start"] + k) * 0.5][v["id"]]
            assert abs(v["x"][k] / 10 - x) <= 0.051 and abs(v["y"][k] / 10 - y) <= 0.051
            assert abs(v["v"][k] / 10 - speed) <= 0.051 and d["lanes"][v["l"][k]]["id"] == lane
    assert sorted(v["id"] for v in d["vehicles"]) == sorted({i for t, veh in fcd.items() for i in veh})
    # right turns by slip road really drive on the slip road and never cross the light
    slips = [v for v in d["vehicles"] if (v["from"], v["to"]) in (("north", "west"), ("south", "east"))]
    used = [{d["lanes"][i]["edge"] for i in v["l"]} for v in slips]
    assert used and not any(e.startswith(":J_") for edges in used for e in edges)
    assert any("n_slip" in e or "s_slip" in e for e in used)
