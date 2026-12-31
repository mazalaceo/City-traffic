"""SOFTWARE TESTS on ASSUMED clocks, streets and permissions."""
import json
from pathlib import Path

import numpy as np
import pytest

import learn_maps as tiny
import learning
import reroute
import run
from roadgraph import RoadGraph


def test_old_checkpoint(tmp_path):
    net = tiny.build(tmp_path, "one", tiny.ENDS + tiny.SHORT)
    trips = tiny.demand(tmp_path, seconds=60)
    cfg = learning.load_config(dict(net=net, trips=trips))
    out = tmp_path / "old"
    learner = learning.Learner(cfg, out)
    learner.save()
    learning.Learner(cfg, out)
    path = out / "state.npz"
    with np.load(path) as archive:
        saved = dict(archive)
    meta = json.loads(str(saved["meta"]))
    meta.pop("rules_version", None)
    saved["meta"] = np.array(json.dumps(meta))
    np.savez(path, **saved)
    with pytest.raises(ValueError, match="rules"):
        learning.Learner(cfg, out)
    with pytest.raises(ValueError, match="rules"):
        learning.Learner(cfg, tmp_path / "warm", warm_start=out)


def test_look_ahead_is_not_history():
    # 100 m into road 1. Road 2 lies ahead, even if a turn there is fixed.
    from types import SimpleNamespace
    graph = SimpleNamespace(n_road=6, length=[10, 120, 2000], opposite=[{3}, {4}, {5}])
    mask = reroute.banned_behind(graph, [0, 1, 2], 1, 2, 1000, 100)
    assert mask.tolist() == [False, False, False, True, True, False]


@pytest.mark.parametrize("closed", ["", "turn", "via", "inner"])
def test_turn_permission(tmp_path, closed):
    def deny(place):
        return 'disallow="all"' if place == closed else 'allow="all"'

    path = tmp_path / "net.xml"
    path.write_text(f'''<net>
    <edge id="a"><lane index="0" shape="0,0 10,0" length="10" speed="10"/></edge>
    <edge id="b"><lane index="0" shape="15,0 25,0" length="10" speed="10"/></edge>
    <edge id=":j" function="internal">
      <lane index="0" length="5" speed="5" {deny('via')}/>
      <lane index="1" length="5" speed="5"/>
    </edge>
    <connection from="a" to="b" fromLane="0" toLane="0" via=":j_0" {deny('turn')}/>
    <connection from=":j" to="b" fromLane="0" toLane="0" {deny('inner')}/>
    </net>''')
    graph = RoadGraph(path)
    assert graph.valid_route([0, 1]) == (not closed)
    assert graph.arc_times(graph.free_time[None, :]).tolist() == ([[]] if closed else [[1.]])


def test_report_uses_counts(tmp_path, capsys):
    (tmp_path / "config.json").write_text(json.dumps(dict(min_days=8, stop_days=3, stop_share=.05)))
    rows = [dict(day=i, can_save_share=.05, gap=.01, mean_trip_min=10, teleports=0,
                 unfinished_on_road=0, never_entered=0, converged=i == 8) for i in range(1, 9)]
    (tmp_path / "days.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))
    for size in (1001, 1000):
        details = [dict(day=i, can_save_count=50, sample_size=size, mean_current_felt_s=41,
                        mean_current_drive_s=11,
                        gap_search=dict(method="approximate", misses=3, checked=8, unresolved=2,
                                        mean_s=1.5, max_s=5.25)) for i in range(1, 9)]
        (tmp_path / "details.jsonl").write_text("".join(json.dumps(row) + "\n" for row in details))
        run.report([tmp_path])
        output = capsys.readouterr().out
        assert ("1/1 converged" in output) == (size == 1001)
        assert "felt" in output.lower() and "search" in output.lower()
        assert "misses 3/8, unresolved 2, error mean/max 1.5/5.25 s" in output


def test_overnight_option_can_reach_faster_slice(tmp_path):
    # Both routes merge before the last road. Reaching it later saves 98 s.
    net = tiny.build(tmp_path, "two", tiny.ENDS + tiny.SHORT + tiny.LONG)
    trips = tiny.demand(tmp_path, seconds=4)
    cfg = learning.load_config(dict(net=net, trips=trips, end_s=20, slice_s=10,
                                    reconsider_first=1, taste_spread=0, route_set_max=1))
    obj = learning.Learner(cfg, tmp_path / "one")
    g = obj.graph
    g.start_xy[:] = g.end_xy[:] = 0
    obj.belief[:] = 1
    obj.belief[:, g.index["s1"]] = 7
    obj.belief[:, g.index["l1"]] = 8
    obj.belief[0, g.index["out"]] = 100
    arcs = np.zeros((2, g.n_arcs))
    assert tiny.share(obj, "s1") == 1
    switched, _, _ = obj.choose(1, obj.chosen, np.array([0.]), np.array([109.]), arcs)
    assert switched == 1 and tiny.share(obj, "l1") == 1


def test_new_clock_origin_and_restart(tmp_path):
    net = tiny.build(tmp_path, "one", tiny.ENDS + tiny.SHORT)
    trips = tiny.demand(tmp_path, per_hour=3600, seconds=1)
    cfg = learning.load_config(dict(net=net, trips=trips, end_s=3, slice_s=1))
    first = learning.Learner(cfg, tmp_path / "base")
    first.belief[:, 0] = [2, 3, 4]
    first.save()
    shifted = tmp_path / "shifted.xml"
    shifted.write_text(Path(trips).read_text().replace('depart="0.0"', 'depart="1.0"'))
    other = learning.Learner(dict(cfg, trips=str(shifted)), tmp_path / "new", warm_start=first.out)
    assert list(other.belief[:, 0]) == [3, 4]
    with pytest.raises(ValueError, match="clock"):
        learning.Learner(dict(cfg, slice_s=.5), first.out)


def test_both_logs_restored(tmp_path):
    net = tiny.build(tmp_path, "one", tiny.ENDS + tiny.SHORT)
    trips = tiny.demand(tmp_path, seconds=60)
    learner = tiny.learn(tmp_path, "one", net, trips, 1)
    log = learner.out / "details.jsonl"
    expected = log.read_bytes()
    log.write_bytes(b"partial")
    resumed = learning.Learner(learner.cfg, learner.out)
    assert expected == log.read_bytes()
    assert resumed.diagnostics == learner.diagnostics
