"""Small checks for evidence selection, replay equality and capacity arithmetic."""

import gzip
import json
from pathlib import Path

import pytest

from analyse import chain, gap_capacity, maximum_green, responding_movements, summarize_replay
from diagnose import events, lane_node, pick_cases, settings, vehicles
from replay import require_current_cache, require_current_outputs, require_frozen_routes, validate_prefix
from diagnose import checksum


def test_cache_refuses_modified_or_missing_recording(tmp_path):
    for name in ("sumo.log","trace.jsonl.gz"):
        (tmp_path / name).write_bytes(b"original")
    result = dict(output_hashes={name:checksum(tmp_path/name) for name in ("sumo.log","trace.jsonl.gz")})
    require_current_outputs(tmp_path,result)
    (tmp_path / "trace.jsonl.gz").write_bytes(b"changed")
    with pytest.raises(ValueError,match="Replay output changed"):
        require_current_outputs(tmp_path,result)
    (tmp_path / "trace.jsonl.gz").unlink()
    with pytest.raises(ValueError,match="Replay output changed"):
        require_current_outputs(tmp_path,result)


def test_frozen_route_guard_rejects_changed_and_oversize_demand():
    require_frozen_routes("same",dict(sha256="same",vehicles=26352))
    for digest,count in (("different",26352),("same",26353),("same",0)):
        with pytest.raises(ValueError,match="Routes changed or exceed"):
            require_frozen_routes(digest,dict(sha256="same",vehicles=count))


def test_route_reader_refuses_uncounted_flows(tmp_path):
    path = tmp_path / "flow.xml"
    path.write_text('<routes><flow id="extra" number="10"/></routes>')
    with pytest.raises(ValueError,match="individual routed vehicles"):
        list(vehicles(path))


def test_cache_refuses_changed_inputs_and_legacy_metadata():
    fingerprint = dict(net="a",routes="b",source_log="c",windows=[1])
    require_current_cache(dict(input_fingerprint=fingerprint),fingerprint)
    with pytest.raises(ValueError,match="Stale or legacy"):
        require_current_cache(dict(passed=True),fingerprint)
    for field in fingerprint:
        changed = dict(fingerprint,**{field:"changed"})
        with pytest.raises(ValueError,match="Stale or legacy"):
            require_current_cache(dict(input_fingerprint=fingerprint),changed)


def test_all_lift_fields_and_order_must_repeat():
    source = [dict(time=20., vehicle="a", lane="road_1", reason="yield"),
              dict(time=25., vehicle="b", lane=":junction_4_0", reason="jam")]
    assert validate_prefix(source, source, 30)["passed"]
    assert validate_prefix(source, source[:1], 25)["passed"]
    for field, changed in (("time", 21.), ("vehicle", "different"), ("lane", "road_0"), ("reason", "jam")):
        wrong = [dict(source[0], **{field: changed}), source[1]]
        assert not validate_prefix(source, wrong, 30)["passed"]
    assert not validate_prefix(source, source[::-1], 30)["passed"]
    assert not validate_prefix(source, source + [source[1]], 30)["passed"]
    assert validate_prefix(source, [], 10)["empty_prefix"]


def test_log_parser_keeps_distinct_repeated_lifts(tmp_path):
    log = tmp_path / "sumo.log"
    log.write_text("Warning: Teleporting vehicle 'a'; waited too long (wrong lane), lane='road_part_1', time=100.00.\n"
                   "Warning: Vehicle 'a' ends teleporting on edge 'next', time=101.00.\n"
                   "Warning: Teleporting vehicle 'a'; waited too long (jam), lane=':cluster_a_b_12_0', time=450.00.\n")
    parsed = events(log)
    assert len(parsed) == 2
    assert parsed[0]["reason"] == "wrong lane"
    assert parsed[1]["time"] == 450
    assert lane_node(parsed[1]["lane"], {}) == "cluster_a_b"
    assert lane_node("road_part_1", {"road_part": {"to": "end"}}) == "end"
    assert lane_node("missing_0", {}) is None


def test_unrecognised_lift_is_never_silently_ignored(tmp_path):
    log = tmp_path / "sumo.log"
    log.write_text("Warning: Teleporting vehicle 'a'; an unsupported reason.\n")
    with pytest.raises(ValueError,match="Unparsed lift"):
        events(log)


def test_collision_lifts_are_included_in_original_log_order(tmp_path):
    log = tmp_path / "sumo.log"
    log.write_text("Warning: Teleporting vehicle 'a'; waited too long (yield), lane='road_0', time=100.00.\n"
                   "Warning: Teleporting vehicle 'b'; junction collision with vehicle 'c', lane=':j_2_0', gap=-0.18, time=101.00, stage=move.\n")
    result = events(log)
    assert [e["vehicle"] for e in result] == ["a","b"]
    assert result[1] == dict(vehicle="b",reason="junction collision",lane=":j_2_0",time=101.,other_vehicle="c")
    assert not validate_prefix(result,result[:1],200)["passed"]


def test_selection_keeps_three_days_and_zero_lift_controls():
    rows = []
    for day in range(16, 19):
        for chance, cls in ((0, "bad"), (1000, "good"), (2000, "bad")):
            rows.append(dict(id=f"N/day{day}_{chance}", place="chingelt", family="N", day=day,
                             first_time=100+day+chance, **{"class": cls}))
    cases = pick_cases(rows)
    assert len(cases) == 6
    assert len({c["paired"] for c in cases}) == 3
    assert all(c["same_demand"] for c in cases if c["role"] == "good")
    assert len(pick_cases([r for r in rows if r["class"] == "bad"])) == 3


def test_green_bound_respects_actuation_and_permissive_green():
    phases = [dict(duration="26", minDur="7", maxDur="50", state="Gr"),
              dict(duration="4", state="yr"),
              dict(duration="26", minDur="13", maxDur="50", state="rg"),
              dict(duration="4", state="ry")]
    assert maximum_green(phases, {0}) == pytest.approx(50/71)
    assert maximum_green(phases, {1}) == pytest.approx(50/65)
    assert maximum_green([], set()) == 1
    assert maximum_green([dict(duration="10", state="r")], {0}) == 0


def test_gap_and_response_screen_does_not_count_multiple_lanes_twice():
    assert gap_capacity(0, 4, 2.5) == 1440
    assert 0 < gap_capacity(1500, 4, 2.5) < gap_capacity(500, 4, 2.5) < 1440
    assert gap_capacity(1000, 5, 3.2) < gap_capacity(1000, 4, 2.5)
    cs = [dict(fromLane="0", via=":j_0_0", **{"from":"minor", "to":"out"}),
          dict(fromLane="0", via=":j_1_0", **{"from":"major", "to":"exit"}),
          dict(fromLane="1", via=":j_1_1", **{"from":"major", "to":"exit"})]
    f = dict(edges={"minor":{"to":"j"},"major":{"to":"j"}}, connections=cs,
             nodes={"j":{"requests":[dict(index="0",response="110"),dict(index="1",response="000"),dict(index="2",response="000")]}})
    assert responding_movements(f,cs[0]) == {("major","exit")}


def test_priority_car_can_be_blocked_by_a_body_in_the_crossing():
    base = dict(lane="road_0",pos=1,speed=0,wait=20,route_index=0)
    cars = {"a":dict(base,foes=[["b",2,-4,9,1,"ego","foe",False,True]]),
            "b":dict(base,leader=["a",0.01],foes=[])}
    result = chain(cars,"a",{})
    assert result[0]["candidate_dependencies"][0]["kind"] == "stationary crossing occupant"
    assert len(result) == 2
    reverse = chain(cars,"b",{})
    assert any(c["vehicle"] == "a" for c in reverse[0]["candidate_dependencies"])


def test_header_read_and_route_stream(tmp_path):
    header = tmp_path / "tripinfo.xml"
    header.write_text('<!-- <sumoConfiguration><time><begin value="0"/><end value="900"/></time>'
                      '<random_number><seed value="42"/></random_number></sumoConfiguration> -->\n<tripinfos/>')
    assert settings(header)["seed"] == "42"
    bad = tmp_path / "bad.xml"
    bad.write_text("<tripinfos/>")
    with pytest.raises(ValueError, match="Missing"):
        settings(bad)
    route = tmp_path / "routes.xml"
    route.write_text('<routes><vehicle id="a" depart="0"><route edges="a b a b"/></vehicle></routes>')
    assert list(vehicles(route))[0][1] == ["a", "b", "a", "b"]


def test_window_summary_excludes_lift_from_discharge_and_marks_censored_stop(tmp_path):
    validation = dict(passed=True, actual=1, empty_prefix=False, actual_events=[
        dict(time=25, vehicle="car", lane="a_0", reason="yield")])
    (tmp_path / "validation.json").write_text(json.dumps(validation))
    with gzip.open(tmp_path / "trace.jsonl.gz", "wt") as stream:
        records = [dict(kind="route", vehicle="car", edges=["a", "b"]),
                   dict(time=25, places=["chingelt"], cars={"car": dict(lane="a_0", pos=9, speed=0, wait=24, route_index=0)}, lights={}, links={}),
                   dict(time=26, places=["chingelt"], cars={"car": dict(lane="b_0", pos=1, speed=0, wait=0, route_index=1)}, lights={}, links={})]
        stream.write("\n".join(json.dumps(r) for r in records))
    facts = dict(places=dict(chingelt=dict(nodes={"j": {}}, edges={"a": {"to": "j"}, "b": {"to": "other"}}, lights={}, connections=[])))
    window = dict(id="test", place="chingelt", role="bad", start=20, stop=30, paired="test")
    result = summarize_replay(tmp_path, [window], facts)[0]
    assert result["persistent_stops"][0]["left_censored"]
    assert result["discharge"] == []
    assert result["first_lift"]["time"] == 25
