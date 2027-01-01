"""Small safety and accounting tests; no city simulation is started by pytest."""

from copy import deepcopy
import json
from pathlib import Path
import xml.etree.ElementTree as ET
from types import SimpleNamespace

import pytest

from common import APPROACHES, HERE, PROGRAMS, TARGET, events
from patch import altered, programme, validate
from runner import cut_visits, memory_check, trip_metrics
from audit import LOCATORS, groups, norm, pair_confidence
from analyse import compare
from safety_budget import charge_check


@pytest.fixture
def geometry():
    return json.loads((HERE / "evidence/geometry.json").read_text())


@pytest.mark.parametrize("kind", PROGRAMS)
@pytest.mark.parametrize("west", (False, True))
def test_signal_safety_and_every_movement(geometry, kind, west):
    phases = programme(kind, geometry, west)
    assert sum(p["duration"] for p in phases) == 90
    assert all(any(p["state"][i] in "Gg" for p in phases) for i in range(17))
    if west:
        assert all(p["state"][13] == "g" for p in phases)
    if kind == "equal":
        assert {p["duration"] for p in phases[::3]} == {12}
        assert min(p["duration"] for p in phases[2::3]) >= geometry["clearance"]


def test_reject_conflicting_priority_greens(geometry):
    phases = programme("equal", geometry)
    phases[0]["state"] = "G" * 17
    with pytest.raises(ValueError, match="Conflicting priority"):
        validate(phases, geometry, kind="equal")


def test_reject_missing_clearance_and_yellow(geometry):
    phases = programme("protected", geometry)
    phases[1]["state"] = "r" * 17
    with pytest.raises(ValueError, match="Unsafe change"):
        validate(phases, geometry, kind="protected")
    phases = programme("protected", geometry)
    phases[2]["duration"] = 0
    phases[0]["duration"] += geometry["clearance"]
    with pytest.raises(ValueError, match="Bad phase"):
        validate(phases, geometry, kind="protected")
    phases = programme("equal", geometry)
    phases[0]["duration"] += phases[-1]["duration"]
    phases.pop()
    with pytest.raises(ValueError, match="Incomplete green"):
        validate(phases, geometry, kind="equal")


def test_patch_whitelist_preserves_roads_and_requests(geometry):
    road = '    <edge id="other" from="a" to="b" speed="16.67"/>\n'
    assert altered("edge", road, {}) == road
    lookup = {tuple(t[k] for k in ("from", "to", "fromLane", "toLane")): t["index"] for t in geometry["turns"]}
    t = geometry["turns"][0]
    connection = '    <connection ' + " ".join(f'{k}="{v}"' for k, v in t.items() if k != "index") + '/>\n'
    new = ET.fromstring(altered("connection", connection, lookup))
    old = ET.fromstring(connection)
    assert new.attrib.pop("tl") == TARGET
    assert int(new.attrib.pop("linkIndex")) == 0
    assert old.attrib == new.attrib
    node = f'    <junction id="{TARGET}" type="priority">\n        <request index="0" foes="1"/>\n    </junction>\n'
    assert altered("junction", node, lookup) == node.replace('type="priority"', 'type="traffic_light"')


def test_delay_bounds_include_every_scheduled_car(tmp_path):
    p = tmp_path / "trip.xml"
    p.write_text('<tripinfos><tripinfo id="a" depart="0" arrival="50" timeLoss="10" departDelay="0"/>'
                 '<tripinfo id="b" depart="0" arrival="60" timeLoss="20" departDelay="0"/>'
                 '<tripinfo id="c" depart="0" arrival="-1" timeLoss="30" departDelay="0"/>'
                 '<tripinfo id="d" depart="-1" arrival="-1" timeLoss="-1" departDelay="-1"/></tripinfos>')
    result, _ = trip_metrics(p, dict.fromkeys("abcd", 0), {"b", "d"}, [{"vehicle": "b"}], 100)
    assert result["city"]["delay_lower_s"] == 40
    assert result["city"]["delay_upper_s"] == 77.5
    assert result["city"]["never_entered"] == 1
    assert result["city"]["eventual_delay_upper"] == "infinity"
    assert result["crossing"]["cars"] == 2
    assert result["crossing"]["delay_lower_s"] == 60


def test_missing_tripinfo_is_failure(tmp_path):
    p = tmp_path / "trip.xml"
    p.write_text('<tripinfos/>')
    with pytest.raises(ValueError, match="Missing tripinfo"):
        trip_metrics(p, {"a": 0}, set(), [], 100)


def test_collision_lift_and_unknown_format(tmp_path):
    p = tmp_path / "log"
    p.write_text("Warning: Teleporting vehicle 'v1'; junction collision with vehicle 'v2', lane='x_0', time=123.00.\n")
    assert events(p)[0]["reason"] == "junction collision"
    p.write_text("Warning: Teleporting vehicle 'v1'; unknown format\n")
    with pytest.raises(ValueError, match="Unknown lift"):
        events(p)


def test_cut_preserves_repeated_contiguous_visits(tmp_path):
    p = tmp_path / "vehroute.xml"
    p.write_text('<routes><vehicle id="a" depart="0"><route edges="x a b x a b" '
                 'exitTimes="5 6 7 20 22 24"/></vehicle></routes>')
    out = tmp_path / "cut.xml"
    info = cut_visits(tmp_path, out, {"cut_edges": ["a", "b"]})
    v = ET.parse(out).getroot().findall("vehicle")
    assert info["visits"] == 2
    assert [float(x.get("depart")) for x in v] == [5, 20]
    assert [x.find("route").get("edges") for x in v] == ["a b", "a b"]


def test_memory_gate_refuses_low_available_memory(monkeypatch):
    monkeypatch.setattr("runner.subprocess.run", lambda *a, **k: SimpleNamespace(stdout="Mem: 8000 1000 1000 0 0 3000\n"))
    with pytest.raises(RuntimeError, match="Less than 4000"):
        memory_check()


def test_audit_does_not_chain_separate_crossings():
    candidates = [(str(i), dict(lat=47.9, lon=106.9 + i * .0007)) for i in range(3)]
    result = groups(candidates)
    assert len(result) == 2
    assert max(len(g) for g in result) == 2
    assert len(LOCATORS) == 52
    assert norm("Энх тайвны өргөн чөлөө") == norm("Энхтайваны өргөн чөлөө")


def test_landmark_alias_cannot_be_a_sure_street_pair():
    assert pair_confidence("Ж.Самбуугийн гудамж, Гэсэр сүмийн уулзвар", "Их тойруу") == "likely"
    assert pair_confidence("Олимпын гудамж, Гэндэнгийн уулзвар", "П.Гэндэнгийн гудамж") == "sure"


def test_safety_budget_refuses_and_recovers_interrupted_check(tmp_path):
    path = tmp_path / "state.json"
    path.write_text(json.dumps(dict(elapsed_s=10750, safety_in_progress=dict(ceiling_s=40))))
    with pytest.raises(RuntimeError, match="Insufficient remaining"):
        with charge_check("test", 60, path):
            pytest.fail("Budget must block the simulation")
    assert json.loads(path.read_text())["elapsed_s"] == 10790


def test_safety_budget_charges_failed_check(tmp_path, monkeypatch):
    path = tmp_path / "state.json"
    clock = iter((0, 3))
    monkeypatch.setattr("safety_budget.time.monotonic", lambda: next(clock))
    with pytest.raises(ValueError):
        with charge_check("test", 60, path):
            raise ValueError("failed check")
    saved = json.loads(path.read_text())
    assert saved["elapsed_s"] == 3 and saved["safety_in_progress"] is None


def comparison_case():
    return dict(scope="cut", family="N_s42", day=16, case="baseline",
                metrics={"city": dict(unfinished=0, delay_lower_s=10, delay_upper_s=20)},
                local_lifts=[{}], nearby_lifts=[{}],
                probe=dict(standing_local=["a"], standing_nearby=["a"],
                           standing_by_lane={"side": ["a"]}, main_service={"main": 100}, collision_cars=[]))


def test_clearing_target_cannot_hide_new_jams():
    base = comparison_case()
    new = deepcopy(base)
    new["case"] = "equal"
    new["local_lifts"] = []
    new["probe"].update(standing_local=[], standing_nearby=["b"], standing_by_lane={"upstream": ["b"]},
                        main_service={"main": 70})
    result = compare(base, new)
    assert result["local_lifts_improve"] and result["stand300_improves"]
    assert result["diagnostic_screen"] == "REJECT"
    assert "new_long_stop_lanes" in result["failed_screens"]
    assert "main_service" in result["failed_screens"]
    assert result["delay_ratio_lower"] == .5
    assert result["delay_ratio_upper"] == 2


def test_global_collision_count_cannot_hide_new_local_collision():
    base = comparison_case()
    base["probe"]["collision_cars"] = ["old_collision_elsewhere"]
    new = deepcopy(base)
    new["local_lifts"] = [{"reason": "junction collision", "lane": "target_0"}]
    new["probe"]["collision_cars"] = ["new_local_collision"]
    result = compare(base, new)
    assert "collisions" in result["failed_screens"]
