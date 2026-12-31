"""SOFTWARE TESTS. ASSUMED decimal clocks, route memory and incomplete reports."""
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np
import pytest

import learn_maps as tiny
import learning
import paths
import run
import simulate


def settings(folder, **changes):
    net = tiny.build(folder, "two", tiny.ENDS + tiny.SHORT + tiny.LONG)
    trips = tiny.demand(folder, seconds=8)
    return learning.load_config(dict(net=net, trips=trips, **changes))


@pytest.mark.parametrize("start,width,boundary", [(0., .1, .3), (10., .2, 10.6), (0., 10., 30.)])
def test_decimal_boundary(start, width, boundary):
    assert paths.slice_of(boundary, start, width, 4) == 3
    assert paths.slice_of(np.nextafter(boundary, -np.inf), start, width, 4) == 2


def test_warm_decimal_clock(tmp_path):
    cfg = settings(tmp_path, end_s=5, slice_s=.1)
    old = learning.Learner(cfg, tmp_path / "old")
    old.belief[:, 0] = np.arange(1, 51)
    old.save()
    for width, row in [(.3, 1), (.1, 3), (.05, 6)]:
        other = learning.Learner(dict(cfg, slice_s=width), tmp_path / str(width), warm_start=old.out)
        assert other.belief[row, 0] == 4


def test_preserve_departure(tmp_path):
    path = tmp_path / "plans.xml"
    drivers = [dict(id=str(i), depart=t, attrs={}) for i, t in enumerate([.999, 1.0])]
    simulate.write_routes(path, [], drivers, [[0], [0]], ["road"])
    assert [float(v.get("depart")) for v in ET.parse(path).iter("vehicle")] == [.999, 1.]


@pytest.mark.parametrize("change", ["destination", "departure", "seed", "end_s"])
def test_restart_inputs(tmp_path, change):
    cfg = settings(tmp_path)
    old = learning.Learner(cfg, tmp_path / "base")
    old.save()
    learning.Learner(dict(cfg, days=50), old.out)
    trips = Path(cfg["trips"])
    if change == "destination":
        trips.write_text(trips.read_text().replace('to="out"', 'to="s2"'))
    elif change == "departure":
        trips.write_text(trips.read_text().replace('depart="4.0"', 'depart="4.5"'))
    else:
        cfg[change] = 100
    with pytest.raises(ValueError, match="demand|settings|clock"):
        learning.Learner(cfg, old.out)


def test_internal_start_is_not_a_road(tmp_path, monkeypatch):
    cfg = settings(tmp_path)
    old = learning.Learner(cfg, tmp_path / "base")
    old.save()
    internal = old.graph.ids[old.graph.n_road]
    path = Path(cfg["trips"])
    path.write_text(path.read_text().replace('from="in"', f'from="{internal}"'))
    # File loading must refuse this before passing indices to compiled search.
    def unsafe(*args):
        pytest.fail("internal index reached road search")

    monkeypatch.setattr(paths.Router, "best", unsafe)
    with pytest.raises(ValueError, match="road"):
        learning.Learner(cfg, tmp_path / "bad")


def test_one_slot_warm_import(tmp_path):
    cfg = settings(tmp_path)
    old = learning.Learner(cfg, tmp_path / "old")
    ids = old.graph.index
    current = np.array([ids[k] for k in ["in", "l1", "l2", "out"]])
    old.routes[0].append(current)
    old.chosen[0] = 1
    old.save()
    for slots in (1, 2):
        other = learning.Learner(dict(cfg, route_set_max=slots), tmp_path / str(slots), warm_start=old.out)
        assert len(other.routes[0]) == slots
        assert np.array_equal(other.routes[0][other.chosen[0]], current)


@pytest.mark.parametrize("weight", [-1., 2., float("nan")])
def test_nonnegative_times(weight):
    with pytest.raises(ValueError, match="learn_weight"):
        learning.load_config(dict(net="n", trips="t", learn_weight=weight))
    for value in (0., 1.):
        assert learning.load_config(dict(net="n", trips="t", learn_weight=value))["learn_weight"] == value


def test_report_recovers_counts_and_checks_conflicts(tmp_path, capsys):
    cfg = settings(tmp_path, min_days=1, stop_days=1)
    cfg["trips"] = tiny.demand(tmp_path, per_hour=3600, seconds=1001)
    out = tmp_path / "run"
    learner = learning.Learner(cfg, out)
    # An ASSUMED one-day stop just below the boundary.
    learner.day = learner.good_days = 1
    learner.summaries = [dict(day=1, scheduled=1001, gap=.01, can_save_share=.05, mean_trip_min=2, converged=True,
                              unfinished_on_road=0, never_entered=0, teleports=0)]
    learner.diagnostics = [dict(day=1, can_save_count=50, sample_size=1001, mean_current_drive_s=10,
                                mean_current_felt_s=11, gap_search=dict(method="exact"))]
    learner.save()
    (out / "config.json").write_text(json.dumps(cfg))
    run.report([out])
    assert "1/1 converged" in capsys.readouterr().out
    (out / "details.jsonl").unlink()
    run.report([out])
    result = capsys.readouterr().out
    assert "1/1 converged" in result and "50/1001" in result and "gap search exact" in result
    wrong = dict(learner.diagnostics[0], sample_size=1002)
    (out / "details.jsonl").write_text(json.dumps(wrong))
    with pytest.raises(ValueError, match="checkpoint"):
        run.report([out])


def test_invalid_sample_cannot_certify():
    cfg = dict(min_days=1, stop_days=1, stop_share=.05, gap_sample=3000)
    days = [dict(day=1, scheduled=1000, can_save_share=.05, converged=True)]
    details = [dict(day=1, can_save_count=50, sample_size=1001)]
    assert run.met_rule(days, cfg, details) is None
    days[0]["scheduled"] = 1001
    assert run.met_rule(days, cfg, details) is True


def test_old_and_repaired_reports_are_separate(tmp_path, capsys):
    cfg = settings(tmp_path, min_days=1, stop_days=1)
    out = tmp_path / "fresh"
    learner = learning.Learner(cfg, out)
    learner.run_day()
    legacy = tmp_path / "legacy"
    legacy.mkdir()
    for folder in (out, legacy):
        (folder / "config.json").write_text(json.dumps(cfg))
    (legacy / "days.jsonl").write_bytes((out / "days.jsonl").read_bytes())
    run.report([out, legacy])
    lines = capsys.readouterr().out.splitlines()
    assert any(line.startswith("fresh ") for line in lines)
    assert any(line.startswith("legacy ") for line in lines)


def test_route_count_must_match_demand(tmp_path):
    drivers = [dict(id="v", depart=0., attrs={})]
    with pytest.raises(ValueError, match="route"):
        simulate.write_routes(tmp_path / "bad.xml", [], drivers, [], ["a"])


@pytest.mark.parametrize("width", [0., -1., .0001])
def test_incompatible_clock_precision(width):
    with pytest.raises(ValueError, match="slice_s"):
        learning.load_config(dict(net="n", trips="t", slice_s=width))


def test_previous_rule_version(tmp_path):
    cfg = settings(tmp_path)
    old = learning.Learner(cfg, tmp_path / "base")
    old.save()
    path = old.out / "state.npz"
    with np.load(path) as z:
        data = dict(z)
    meta = json.loads(str(data["meta"]))
    meta["rules_version"] = 2
    data["meta"] = np.array(json.dumps(meta))
    np.savez(path, **data)
    with pytest.raises(ValueError, match="learning rules"):
        learning.Learner(cfg, old.out)
    with pytest.raises(ValueError, match="learning rules"):
        learning.Learner(cfg, tmp_path / "new", warm_start=old.out)


def test_comparison_checks_the_details_file(tmp_path):
    from check_profile import compare_memory

    details = [dict(day=1, can_save_count=1, sample_size=4)]
    row = dict(day=1, total_s=10, sumo_s=8)
    for name in ("whole", "parts"):
        out = tmp_path / name
        out.mkdir()
        meta = dict(diagnostics=details, summaries=[row])
        np.savez(out / "state.npz", meta=np.array(json.dumps(meta)))
        (out / "days.jsonl").write_text(json.dumps(row))
        (out / "details.jsonl").write_text(json.dumps(details[0]))
    compare_memory(tmp_path / "whole", tmp_path / "parts")
    (tmp_path / "parts" / "details.jsonl").write_text("{}")
    with pytest.raises(AssertionError):
        compare_memory(tmp_path / "whole", tmp_path / "parts")
