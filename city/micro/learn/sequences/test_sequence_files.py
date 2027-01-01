"""SOFTWARE TESTS for matching, locks, resource checks and one writer."""
import gzip
import json
import lzma
from pathlib import Path
import subprocess
import sys

import pytest

from city.micro.learn.sequences.common import REPO
from city.micro.learn.sequences import common, make
from city.micro.learn.sequences.status import status


def test_pair_translation_departures_missing_car_and_driver_settings():
    old = {"a": {"depart": 0, "from": "in", "to": "out", "attrs": {}}}
    new = {"a": {"depart": 0, "from": "in", "to": "out~1", "attrs": {}}}
    mapping = {"out": ["out", "out~1"]}
    make.matched(old, new, mapping)
    for field, value in (("depart", 1), ("from", "wrong"), ("to", "out"), ("attrs", {"type": "fast"})):
        bad = {"a": {**new["a"], field: value}}
        with pytest.raises(ValueError):
            make.matched(old, bad, mapping)
    with pytest.raises(ValueError, match="cars"):
        make.matched(old, {}, mapping)
    # control.py's fallback for ramps must be used too.
    ramp = {"a": {**old["a"], "to": "out-AddedOffRampEdge"}}
    make.matched(ramp, new, mapping)


def test_changed_map_code_method_and_settings_refused(tmp_path, monkeypatch):
    source = tmp_path / "source"
    source.write_text("initial")
    method = tmp_path / "method"
    method.write_text("frozen")
    code = tmp_path / "code.py"
    code.write_text("x = 1")
    monkeypatch.setattr(common, "METHOD", method)
    monkeypatch.setattr(common, "code_files", lambda: [code])
    monkeypatch.setattr(common, "binary", lambda: source)
    root = tmp_path / "queue"
    common.freeze(root, {"map": source})
    common.checked(root)
    for path in (source, method, code):
        original = path.read_text()
        path.write_text(original + "\n")
        with pytest.raises(ValueError, match="changed after lock"):
            common.checked(root)
        path.write_text(original)
    lock = common.read(root / "lock.json")
    lock["policy"]["draws"] = 500
    common.atomic(root / "lock.json", lock)
    with pytest.raises(ValueError, match="settings"):
        common.checked(root)


def test_two_writers_cannot_run_together():
    with common.writer():
        command = [sys.executable, "-c", "from city.micro.learn.sequences.common import writer\nwith writer(): pass"]
        done = subprocess.run(command, cwd=REPO, capture_output=True, text=True)
        assert done.returncode != 0
        assert "another sequence tool" in done.stderr
    with common.writer():
        pass


def test_resource_minimum_matches_chief_brief(tmp_path, monkeypatch):
    monkeypatch.setattr(common.subprocess, "run", lambda *a, **k:
                        subprocess.CompletedProcess([], 0, "Mem: 10000 0 0 0 0 3499\n"))
    with pytest.raises(ValueError, match="resources"):
        common.resources(tmp_path)


def test_repeatable_compression_preserves_all_bytes(tmp_path):
    source = tmp_path / "source"
    source.write_bytes(b"test\n" * 100)
    a, b = tmp_path / "a.gz", tmp_path / "b.gz"
    common.compress(source, a)
    common.compress(source, b)
    assert a.read_bytes() == b.read_bytes()
    assert gzip.decompress(a.read_bytes()) == source.read_bytes()
    common.compress(a, a)
    assert a.read_bytes() == b.read_bytes()
    xz = tmp_path / "source.xz"
    common.compress(source, xz)
    assert lzma.decompress(xz.read_bytes()) == source.read_bytes()


def test_initial_lock_write_can_resume_after_a_hard_stop(tmp_path, monkeypatch):
    source = tmp_path / "input"
    source.write_text("unchanged")
    monkeypatch.setattr(common, "METHOD", source)
    monkeypatch.setattr(common, "binary", lambda: source)
    monkeypatch.setattr(common, "code_files", lambda: [])
    root = tmp_path / "queue"
    root.mkdir()
    (root / ".method1-owned").mkdir()
    (root / "lock.json.tmp").write_text('{"partial')
    common.freeze(root, {"map": source})
    common.checked(root)


def test_status_cannot_leak_ratios_from_partial_results(tmp_path):
    common.atomic(tmp_path / "lock.json", {"mode": "method1"})
    run = tmp_path / "seed_101/F"
    run.mkdir(parents=True)
    (run / "days.jsonl").write_text(json.dumps({"day": 1, "total_s": 120, "teleports": 9999}) + "\n")
    common.atomic(tmp_path / "result.json", {"ratio": 0.1})
    result = status(tmp_path)
    assert result["finished_mornings"] == 1
    assert result["hours_used"] == 120 / 3600
    assert result["comparison"] == "withheld"
    assert "ratio" not in json.dumps(result)
    assert "9999" not in json.dumps(result)


def test_bad_seed_rejected_without_reading_data(tmp_path):
    for seed in (42, 7, 101.0, True, 121):
        with pytest.raises(ValueError, match="sequence seed"):
            make.prepare(tmp_path, seed, {"unused": True})


def test_vehicle_type_matching_ignores_outer_xml_whitespace(tmp_path):
    first, second = tmp_path / "first.xml", tmp_path / "second.xml"
    car = '<trip id="a" depart="0" from="in" to="out"/>'
    first.write_text('<routes><vType id="car"/>\n  ' + car + '</routes>')
    second.write_text('<routes><vType id="car"/>' + car + '</routes>')
    assert make.records(first) == make.records(second)
