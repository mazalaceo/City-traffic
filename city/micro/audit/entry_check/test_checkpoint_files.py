"""ASSUMED tiny output stubs test checkpoint protection, without SUMO."""

import gzip
import json
from types import SimpleNamespace

import pytest

import measure_runs
import pack


def test_failed_flush_preserves_previous_checkpoint(tmp_path, monkeypatch):
    path = tmp_path / "saved.json.gz"
    measure_runs.save(path, {"finished": 1})
    original = path.read_bytes()

    def fail(descriptor):
        raise OSError("made-up flush failure")

    monkeypatch.setattr(measure_runs.os, "fsync", fail)
    with pytest.raises(OSError, match="flush failure"):
        measure_runs.save(path, {"finished": 2})
    assert path.read_bytes() == original
    assert json.loads(gzip.decompress(original)) == {"finished": 1}


def test_finished_run_resumes_and_changed_input_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(measure_runs, "ROOT", tmp_path)
    monkeypatch.setattr(measure_runs, "HERE", tmp_path)
    monkeypatch.setattr(measure_runs, "memory", lambda: 4001)
    (tmp_path / "entry_guard.py").write_text("# synthetic fingerprint\n")
    (tmp_path / "net.xml").write_text('<net><edge id="entry" from="a" to="b"><lane length="17"/></edge></net>')
    (tmp_path / "routes.xml").write_text('<routes><vehicle id="a" depart="0"><route edges="entry"/></vehicle></routes>')
    calls = []

    def fake(command, **kwargs):
        calls.append(command)
        out = tmp_path / ".work/runs/toy/base/42"
        (out / "trips.xml").write_text('<tripinfos><tripinfo id="a" depart="100" departDelay="100" timeLoss="4"/></tripinfos>')
        (out / "sumo.log").write_text("made-up successful output\n")
        (out / "collisions.xml").write_text("<collisions/>")
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(measure_runs.subprocess, "run", fake)
    job = dict(name="toy/base", seed=42, net="net.xml", routes="routes.xml", end=600, options=[])
    first = measure_runs.run(job, tmp_path / "data")
    assert first["waiting_mean_per_due_s"] == 100
    assert first["road_mean_per_entered_s"] == 4
    assert first["by_entrance"]["entry"]["warning"]
    assert not (tmp_path / ".work/runs/toy/base/42/trips.xml").exists()
    assert measure_runs.run(job, tmp_path / "data")["trip_sha256"] == first["trip_sha256"]
    assert len(calls) == 1
    (tmp_path / "routes.xml").write_text("<routes/>")
    with pytest.raises(ValueError, match="Stale"):
        measure_runs.run(job, tmp_path / "data")
    assert len(calls) == 1


def test_pack_restore_preserves_bytes_and_refuses_conflicting_copy(tmp_path, monkeypatch):
    monkeypatch.setattr(pack, "HERE", tmp_path)
    monkeypatch.setattr(pack.sys, "argv", ["pack.py", "--restore"])
    saved = tmp_path / ".work/checkpoints"
    saved.mkdir(parents=True)
    evidence = tmp_path / "evidence"
    evidence.mkdir()
    original = gzip.compress(b'{"finished": 1}', mtime=7)
    (saved / "toy_42.json.gz").write_bytes(original)
    pack.main()
    target = evidence / "toy_42.json.gz"
    assert target.read_bytes() == original
    assert not list(evidence.glob("*.part"))
    target.write_bytes(b"conflicting record")
    with pytest.raises(ValueError, match="Different checkpoint"):
        pack.main()
    assert (saved / "toy_42.json.gz").read_bytes() == original


def test_pack_keeps_finished_checkpoints_for_restart(tmp_path, monkeypatch):
    monkeypatch.setattr(pack, "HERE", tmp_path)
    monkeypatch.setattr(pack, "collect", lambda: None)
    monkeypatch.setattr(pack.sys, "argv", ["pack.py"])
    evidence = tmp_path / "evidence"
    evidence.mkdir()
    original = gzip.compress(b'{"finished": 1}', mtime=7)
    (evidence / "toy_42.json.gz").write_bytes(original)
    (evidence / "runs.json.gz").write_bytes(b"kept bundle")
    pack.main()
    assert not (evidence / "toy_42.json.gz").exists()
    assert (evidence / "runs.json.gz").read_bytes() == b"kept bundle"
    assert (tmp_path / ".work/checkpoints/toy_42.json.gz").read_bytes() == original
