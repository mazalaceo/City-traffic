"""SOFTWARE TEST. Replaying an interrupted day must give the same memory and files."""
import json

import pytest

import learn_maps as tiny
import learning
import run
import simulate
from test_exact import fingerprint
from check_profile import compare_memory


@pytest.mark.parametrize("live_rerouting", [False, True])
def test_resume_at_each_boundary_and_during_a_morning(tmp_path, monkeypatch, live_rerouting):
    import traci
    net = tiny.build(tmp_path, "two", tiny.ENDS + tiny.SHORT + tiny.LONG, lights={"m": (20, 40)})
    trips = tiny.demand(tmp_path, seconds=360)
    cfg = learning.load_config(dict(net=net, trips=trips, days=3, end_s=420, slice_s=120,
                                    keep_raw_days=3, choice_rule="logit", reroute_share=0.2 if live_rerouting else 0,
                                    reroute_period_s=30, reroute_min_saving_s=10))
    whole, parts = tmp_path / "whole", tmp_path / "parts"
    learning.Learner(cfg, whole).run()
    run_sumo = simulate.run_sumo
    step = traci.simulationStep

    def stop_live(t):
        step(t)
        if t == 210:
            assert traci.vehicle.getIDList()
            raise KeyboardInterrupt

    def stop_during_sumo(cmd, day_dir):
        # Run only the first half, leaving actual SUMO output for the restart to discard.
        partial = cmd.copy()
        partial[cmd.index("--end") + 1] = "210"
        run_sumo(partial, day_dir)
        raise KeyboardInterrupt

    for day in range(1, 4):
        with monkeypatch.context() as m:
            if live_rerouting:
                m.setattr(traci, "simulationStep", stop_live)
            else:
                m.setattr(simulate, "run_sumo", stop_during_sumo)
            with pytest.raises(KeyboardInterrupt):
                learning.Learner(cfg, parts).run()
        # Leave a partial output behind. Nothing from this attempt may be used.
        raw = parts / f"day_{day:03d}"
        (raw / "tripinfo.xml").write_text("<tripinfo")
        (parts / "state.tmp.npz").write_bytes(b"partial")
        resumed = learning.Learner(cfg, parts)
        assert resumed.day == day - 1
        resumed.run(days=day)
        assert simulate.read_tripinfo(raw / "tripinfo.xml") == simulate.read_tripinfo(whole / raw.name / "tripinfo.xml")
        if live_rerouting:
            assert (raw / "reroutes.jsonl").read_bytes() == (whole / raw.name / "reroutes.jsonl").read_bytes()
    if live_rerouting:
        assert sum(d["reroutes"] for d in tiny.day_lines(whole)) > 0
    assert fingerprint(parts) == fingerprint(whole)
    compare_memory(whole, parts)


def test_restart_after_last_checkpoint_before_log_update(tmp_path):
    net = tiny.build(tmp_path, "one", tiny.ENDS + tiny.SHORT)
    trips = tiny.demand(tmp_path, seconds=60)
    cfg = tmp_path / "settings.json"
    cfg.write_text(json.dumps(dict(net=net, trips=trips, days=2)))
    out = tmp_path / "out"
    run.main([str(cfg), "--out", str(out)])
    expected = (out / "days.jsonl").read_bytes()
    (out / "days.jsonl").write_bytes(expected[:20])
    run.main([str(cfg), "--out", str(out)])
    assert (out / "days.jsonl").read_bytes() == expected


def test_interruption_after_final_state_repeats_cleanup(tmp_path, monkeypatch):
    net = tiny.build(tmp_path, "one", tiny.ENDS + tiny.SHORT)
    trips = tiny.demand(tmp_path, seconds=60)
    cfg = learning.load_config(dict(net=net, trips=trips, days=2))
    out = tmp_path / "stopped"
    first = learning.Learner(cfg, out)
    first.run(days=1)

    def stop_before_log():
        raise KeyboardInterrupt

    monkeypatch.setattr(first, "write_days", stop_before_log)
    with pytest.raises(KeyboardInterrupt):
        first.run()
    assert len(tiny.day_lines(out)) == 1
    resumed = learning.Learner(cfg, out)
    assert resumed.day == 2
    resumed.run()
    assert len(tiny.day_lines(out)) == 2
    assert sorted(p.name for p in out.glob("day_*")) == ["day_002"]


def test_stop_counter_survives_a_restart(tmp_path, capsys):
    """ASSUMED one possible path. Expect the third good day to end both runs."""
    net = tiny.build(tmp_path, "one", tiny.ENDS + tiny.SHORT)
    trips = tiny.demand(tmp_path, seconds=60)
    cfg = tmp_path / "settings.json"
    cfg.write_text(json.dumps(dict(net=net, trips=trips, days=6, min_days=3, stop_days=3, keep_raw_days=6)))
    whole, parts = tmp_path / "whole", tmp_path / "parts"
    run.main([str(cfg), "--out", str(whole)])
    capsys.readouterr()
    run.main([str(cfg), "--out", str(parts), "--days", "2"])
    assert "converged" not in capsys.readouterr().out
    run.main([str(cfg), "--out", str(parts)])
    assert len(tiny.day_lines(parts)) == 3
    assert fingerprint(whole) == fingerprint(parts)
    compare_memory(whole, parts)
    capsys.readouterr()
    run.main(["--report", str(parts)])
    assert "1/1 converged" in capsys.readouterr().out
