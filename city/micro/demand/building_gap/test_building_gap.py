"""Small checks for joins, censoring, route mixtures and durable evidence."""
import json
import os
import sys
from collections import Counter
from types import SimpleNamespace

import pytest

from common import HERE, Network, digest, events, routes, same_cars, save, trips
from mixtures import make_routes, trim
import mixtures
from access_audit import minor_movements
from study import groups, totals


@pytest.fixture
def net():
    edges = {name: dict(length=length, kind=kind, usable=True) for name, length, kind in
             (("a", 20, "residential"), ("b", 30, "primary"), ("c", 40, "secondary"),
              ("d", 25, "residential"), ("e", 15, "service"))}
    return SimpleNamespace(edges=edges, moves={(a, b): ("s", 0, 0) for a, b in zip("abcd", "bcde")})


def car(path=None):
    return dict(attrs=dict(depart="12.00", departPos="7.0", arrivalPos="10.0", departSpeed="0.00",
                           departLane="best", fromTaz="z1", toTaz="z2"), edges=path or list("abcde"))


@pytest.mark.parametrize("arm,path,changed", [("starts", list("bcde"), (True, False)),
                                             ("ends", list("abc"), (False, True)),
                                             ("both", list("bc"), (True, True))])
def test_one_side_keeps_other_and_clock(net, arm, path, changed):
    source = car()
    new, moved = trim(source, net, arm)
    assert new["edges"] == path and moved == changed
    assert new["attrs"]["depart"] == "12.00"
    assert new["attrs"]["departSpeed"] == "0.00"
    if arm == "starts":
        assert new["attrs"]["arrivalPos"] == "10.0"
    if arm == "ends":
        assert new["attrs"]["departPos"] == "7.0"
    assert source == car()


def test_single_main_edge_retains_trip(net):
    source = car(list("abd"))
    new, changed = trim(source, net, "both")
    assert new["edges"] == ["b"] and changed == (True, True)
    assert new["attrs"]["departPos"] == "0.00"
    assert new["attrs"]["arrivalPos"] == "30.00"
    unchanged, changed = trim(car(["a", "d"]), net, "both")
    assert unchanged == car(["a", "d"]) and changed == (False, False)


def test_writer_preserves_every_car_and_fixed_side(tmp_path, net):
    source = {"v0": car(), "v1": car()}
    written, changed = make_routes(source, tmp_path / "routes.xml", net, "starts")
    assert set(written) == set(source)
    assert changed["starts"] == 2 and changed["ends"] == 0
    assert routes(tmp_path / "routes.xml", net) == written


def test_join_rejects_same_count_different_ids_or_times():
    a, b = {"v0": car()}, {"v1": car()}
    with pytest.raises(ValueError, match="IDs"):
        same_cars(a, b)
    b = {"v0": car()}
    b["v0"]["attrs"]["depart"] = "13"
    with pytest.raises(ValueError, match="times"):
        same_cars(a, b)


def write_tripinfo(path, rows):
    defaults = dict(depart="12", arrival="50", waitingTime="3", timeLoss="10", departDelay="0",
                    routeLength="90", duration="38", departPos="7", vaporized="")
    path.write_text("<tripinfos>" + "".join("<tripinfo " + " ".join(f'{k}="{v}"' for k, v in
                    {"id": name, **defaults, **values}.items()) + "/>" for name, values in rows) + "</tripinfos>")


def test_delay_includes_lifted_unfinished_and_never_entered(tmp_path):
    cars = {k: car() for k in ("normal", "lift", "unfinished", "outside")}
    path = tmp_path / "trip.xml"
    write_tripinfo(path, [("normal", {}), ("lift", {}), ("unfinished", {"arrival": "-1"}),
                          ("outside", {"depart": "-1", "arrival": "-1", "timeLoss": "-1", "departDelay": "-1"})])
    trip = trips(path, cars, 100, [{"car": "lift"}])
    assert trip["outside"]["lower"] == trip["outside"]["upper"] == 88
    assert trip["lift"]["lower"] == 10 and trip["lift"]["upper"] == 88
    got = totals(list(cars), trip, Counter(lift=2))
    assert got["cars"] == 4 and got["lifts"] == 2 and got["lifted_cars"] == 1
    assert got["unfinished"] == 2 and got["never_entered"] == 1
    assert got["delay_lower_s"] == 118 and got["delay_upper_s"] == 274


@pytest.mark.parametrize("rows,message", [([("v0", {}), ("v0", {})], "duplicate"),
                                         ([], "missing"), ([("v0", {"arrival": "101"})], "horizon"),
                                         ([("v0", {"timeLoss": "nan"})], "nonfinite")])
def test_bad_tripinfo_is_rejected(tmp_path, rows, message):
    path = tmp_path / "trip.xml"
    write_tripinfo(path, rows)
    with pytest.raises(ValueError, match=message):
        trips(path, {"v0": car()}, 100, [])


def test_positive_arrival_after_removal_is_still_censored(tmp_path):
    path = tmp_path / "trip.xml"
    write_tripinfo(path, [("v0", {"vaporized": "teleport"})])
    row = trips(path, {"v0": car()}, 100, [{"car": "v0"}])["v0"]
    assert row["arrival"] == 50 and row["unfinished"] == 1
    assert row["lower"] == 10 and row["upper"] == 88


def test_collision_lift_and_unknown_format(tmp_path):
    path = tmp_path / "sumo.log"
    path.write_text("Warning: Teleporting vehicle 'v0'; collision with vehicle 'v1', lane=':j_2_0', time=50.00.\n"
                    "Simulation ended at time: 100.00.\n Teleports: 1\n")
    got = events(path, 100)
    assert len(got) == 1 and got[0]["why"].startswith("collision")
    path.write_text("Warning: Teleporting vehicle 'v0'; junction collision with vehicle 'v1', "
                    "lane=':j_2_0', gap=-0.18, time=50.00, stage=move.\n"
                    "Simulation ended at time: 100.00.\n Teleports: 1\n")
    assert events(path, 100)[0]["time"] == 50
    path.write_text("Teleporting vehicle 'v0' unexpected\nSimulation ended at time: 100.00.\n")
    with pytest.raises(ValueError, match="format"):
        events(path, 100)


def test_network_respects_bus_only_lanes_and_mixed_priority(tmp_path):
    path = tmp_path / "net.xml"
    path.write_text('''<net>
    <edge id="a" from="x" to="j" type="highway.residential"><lane id="a_0" length="20" speed="8"/>
      <lane id="a_1" length="20" speed="8" allow="bus"/></edge>
    <edge id="b" from="j" to="y" type="highway.primary"><lane id="b_0" length="20" speed="16"/></edge>
    <edge id="c" from="j" to="z" type="highway.service"><lane id="c_0" length="20" speed="8"/></edge>
    <junction id="j" type="priority"/>
    <connection from="a" to="b" fromLane="0" toLane="0" dir="l" state="m"/>
    <connection from="a" to="b" fromLane="0" toLane="0" dir="l" state="M"/>
    <connection from="a" to="c" fromLane="1" toLane="0" dir="r" state="m"/>
    </net>''')
    net = Network(path)
    assert net.moves[("a", "b")] == ("l", 0, 1)
    assert ("a", "c") not in net.moves


def test_minor_approach_excludes_main_road_yield_and_lights():
    net = SimpleNamespace(
        edges={"main": dict(usable=True, b="j"), "side": dict(usable=True, b="j"),
               "out": dict(usable=True, b="k")},
        nodes={"j": "priority", "k": "priority"},
        connections={("main", "out"): [("l", "m", False)],
                     ("side", "out"): [("r", "m", False)]})
    priority = {"main": 10, "side": 3, "out": 10}
    assert minor_movements(net, priority) == {("side", "out")}
    net.connections[("side", "out")] = [("r", "m", True)]
    assert not minor_movements(net, priority)


def test_atomic_record_and_overlapping_groups(tmp_path):
    path = tmp_path / "record.json"
    save(path, {"complete": True})
    assert json.loads(path.read_text()) == {"complete": True}
    assert not path.with_suffix(".json.part").exists()
    feature = {k: 0 for k in ("external_m", "turns", "local_m", "minor", "busy_main", "short", "crossing",
                             "initial_uturn", "near_start", "near_end", "short_start", "short_end", "dense_start",
                             "dense_end", "local_start", "local_end")}
    feature.update(local_start=1, near_start=1)
    labels = groups(feature, {k: 0 for k in feature}, 600)
    assert {"all", "depart_1", "near_start", "local_start"} <= set(labels)
    assert len(labels) > 1


def test_checkpoint_syncs_file_then_renamed_directory(tmp_path, monkeypatch):
    path = tmp_path / "record.json"
    sync = os.fsync
    states = []
    def observe(fd):
        states.append((path.exists(), path.with_suffix(".json.part").exists()))
        sync(fd)
    monkeypatch.setattr(os, "fsync", observe)
    save(path, {"complete": True})
    assert states == [(False, True), (True, False)]


@pytest.mark.parametrize("extra", ['<flow id="f"/>', '<trip id="t"/>', '<person id="p"/>',
                                  '<vType id="custom"/>', '<route id="r" edges="a b"/>',
                                  '<unknown/>'])
def test_route_reader_rejects_unpreserved_demand(tmp_path, net, extra):
    path = tmp_path / "routes.xml"
    make_routes({"v0": car()}, path, net, "replay")
    path.write_text(path.read_text().replace("</routes>", extra + "</routes>"))
    with pytest.raises(ValueError, match="unsupported demand"):
        routes(path, net)


@pytest.mark.parametrize("replacement", ['<route edges="a b c d e" repeat="2"/>',
                                        '<route edges="a b c d e"/><stop lane="a_0"/>'])
def test_route_reader_rejects_unpreserved_vehicle_content(tmp_path, net, replacement):
    path = tmp_path / "routes.xml"
    path.write_text('<routes><vehicle id="v0" depart="12">' + replacement + '</vehicle></routes>')
    with pytest.raises(ValueError, match="unsupported"):
        routes(path, net)


@pytest.mark.parametrize("reservation,ledger,message", [(2100, 10745.32, "budget"),
                                                        (0, 10745.32, "reservation"),
                                                        (float("nan"), 10745.32, "reservation"),
                                                        (2100, float("nan"), "ledger")])
def test_restart_blocks_before_reading_map_or_preparing_routes(tmp_path, monkeypatch, reservation, ledger, message):
    work = tmp_path / "work"
    work.mkdir()
    (work / "budget.json").write_text(json.dumps({"spent_s": ledger}))
    original = (work / "budget.json").read_bytes()
    monkeypatch.setattr(sys, "argv", ["mixtures.py", "--data", str(tmp_path / "absent"),
                                    "--evidence", str(tmp_path / "evidence"), "--work", str(work),
                                    "--analysis-seconds", str(reservation)])
    def forbidden(*args, **kwargs):
        raise AssertionError("map or routes were opened")
    monkeypatch.setattr(mixtures, "Network", forbidden)
    monkeypatch.setattr(mixtures, "make_routes", forbidden)
    with pytest.raises(ValueError, match=message):
        mixtures.main()
    assert (work / "budget.json").read_bytes() == original
    assert list(work.iterdir()) == [work / "budget.json"]


def test_memory_and_other_simulation_blocks(monkeypatch):
    monkeypatch.setattr(mixtures.subprocess, "check_output", lambda *a, **k: "Mem: 16000 0 0 0 0 3999\n")
    with pytest.raises(ValueError, match="3999 MB"):
        mixtures.resources()
    def output(command, **kwargs):
        return "Mem: 16000 0 0 0 0 4000\n" if command[0] == "free" else "PID COMMAND\n77 sumo\n"
    monkeypatch.setattr(mixtures.subprocess, "check_output", output)
    with pytest.raises(ValueError, match="another visible"):
        mixtures.resources()


def test_changed_resume_and_budget_block_before_simulation(tmp_path, net, monkeypatch):
    evidence, work = tmp_path / "evidence", tmp_path / "work"
    evidence.mkdir()
    monkeypatch.setattr(mixtures, "settings", lambda path: {"seed": 42020, "end": 5399., "time-to-teleport": 300.})
    monkeypatch.setattr(mixtures, "digest", lambda path: "fake-checksum")
    def forbidden(*args, **kwargs):
        raise AssertionError("simulation was started")
    monkeypatch.setattr(mixtures.subprocess, "run", forbidden)
    source = {"v0": car()}
    with pytest.raises(ValueError, match="budget"):
        mixtures.run_one(tmp_path, net, source, "N_s42", "starts", 0, evidence, work, 10800)
    save(evidence / "N_s42_starts_0.json", {"inputs": {}, "command": []})
    with pytest.raises(ValueError, match="resume inputs changed"):
        mixtures.run_one(tmp_path, net, source, "N_s42", "starts", 0, evidence, work, 0)


def test_retained_source_totals_reconcile():
    records = list((HERE / "evidence").glob("morning_*.json"))
    if not records:
        pytest.skip("source study not yet run")
    for path in records:
        record = json.loads(path.read_text())
        for arm in record["arms"].values():
            for run in arm["runs"]:
                assert run["totals"] == run["groups"]["all"]
                assert run["totals"]["cars"] == 26352
                for key in run["totals"]:
                    value = sum(run["groups"][f"depart_{i}"][key] for i in range(6))
                    assert value == pytest.approx(run["totals"][key], abs=.01)
                locations = run["locations"]
                assert sum(v for k, v in locations.items() if k.endswith("_node")) == run["totals"]["lifts"]


def test_retained_mixtures_have_all_cases_and_source_controls():
    all_paths = list((HERE / "evidence/mixtures").glob("N_*.json"))
    if not all_paths:
        pytest.skip("controlled simulations not yet run")
    paths = [p for p in all_paths if not p.name.endswith(".failed.json")]
    rows = [json.loads(p.read_text()) for p in paths]
    require_cases = {(family, arm, offset) for family in ("N_s42", "N_s7")
                     for arm in ("starts", "ends", "both") for offset in (0, 1000, 2000)}
    require_cases.add(("N_s42", "replay", 0))
    actual_cases = {(r["family"], r["arm"], r["offset"]) for r in rows}
    assert actual_cases <= require_cases
    for row in rows:
        assert row["totals"]["cars"] == row["baseline"]["cars"] == 26352
        assert row["memory"]["available_mb"] >= 4000
        assert row["sumo_wall_s"] < 1190
        assert row["command"][row["command"].index("--threads") + 1] == "1"
        assert row["settings"]["end"] == 5399 and row["settings"]["time-to-teleport"] == 300
        if row["arm"] == "replay":
            assert row["replay_equal"] and row["totals"] == row["baseline"]
        source = json.loads((HERE / "evidence" / f"morning_s{row['family'].split('s')[-1]}_20.json").read_text())
        control = next(r for r in source["arms"]["N"]["runs"] if r["offset"] == row["offset"])
        assert row["baseline"] == control["totals"]
    assert actual_cases == require_cases, f"incomplete controlled coverage: missing {sorted(require_cases - actual_cases)}"


def test_refined_access_keeps_the_same_cars_and_outcomes():
    paths = list((HERE / "evidence/access").glob("access_*.json"))
    if not paths:
        pytest.skip("refined access audit not yet run")
    assert len(paths) == 10
    paired = ("N>D:minor_approach", "N_only_short", "N_crossing", "N_initial_uturn")
    for path in paths:
        row = json.loads(path.read_text())
        original = json.loads((HERE / "evidence" / f"morning_s{row['seed_family']}_{row['day']}.json").read_text())
        for arm in ("N", "D"):
            for result in row["arms"][arm]:
                reference = next(r for r in original["arms"][arm]["runs"] if r["offset"] == result["offset"])
                assert result["groups"]["all"] == reference["totals"]
        for n, d in zip(row["arms"]["N"], row["arms"]["D"]):
            for key in paired:
                assert n["groups"][key]["cars"] == d["groups"][key]["cars"]


LATE = {f"N_s7_{arm}_{offset}" for arm in ("starts", "ends", "both") for offset in (1000, 2000)}


def test_historical_code_fingerprints_match_preserved_originals():
    review = HERE / "evidence/review"
    original_common = digest(review / "original_common.py.txt")
    original_mixtures = digest(review / "original_mixtures.py.txt")
    assert digest(HERE / "common.py") != original_common
    assert digest(HERE / "mixtures.py") != original_mixtures
    for path in (HERE / "evidence").glob("morning_*.json"):
        inputs = json.loads(path.read_text())["inputs"]
        assert inputs["city/micro/demand/building_gap/common.py"] == original_common
    for path in (HERE / "evidence/mixtures").glob("N_*.json"):
        inputs = json.loads(path.read_text())["inputs"]
        late = path.stem in LATE          # finish.py ran these after the review had added input and budget checks
        assert inputs["common_code"] == (digest(HERE / "common.py") if late else original_common)
        assert inputs["mixtures_code"] == (digest(HERE / "mixtures.py") if late else original_mixtures)
