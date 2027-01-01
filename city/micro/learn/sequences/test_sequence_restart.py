"""Live tiny SUMO proof of restart, hard stops and lossless I/O. SOFTWARE TEST."""
import gzip
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import pytest

from city.micro.learn.sequences import common, run


def tiny(tmp_path):
    nodes = tmp_path / "nodes.xml"
    nodes.write_text('<nodes><node id="a" x="0" y="0"/><node id="b" x="100" y="0"/>'
                     '<node id="c" x="200" y="0"/></nodes>')
    edges = tmp_path / "edges.xml"
    edges.write_text('<edges><edge id="in" from="a" to="b" numLanes="1" speed="10"/>'
                     '<edge id="out" from="b" to="c" numLanes="1" speed="10"/></edges>')
    net = tmp_path / "net.xml"
    subprocess.run([str(common.binary().with_name("netconvert")), "-n", str(nodes), "-e", str(edges),
                    "-o", str(net), "--no-turnarounds", "true"], check=True, capture_output=True)
    return net


def setup(root, net):
    import gzip
    root.mkdir()
    lock = {"mode": "proof", "inputs": {"net_F": common.relative(net)}, "policy": {"end": 60}, "created_ns": 0}
    common.atomic(root / "lock.json", lock)
    pair = root / "seed_101"
    pair.mkdir()
    with open(pair / "F.trips.xml.gz", "wb") as output:
        with gzip.GzipFile(filename="", fileobj=output, mode="wb", mtime=0) as stream:
            stream.write(('<routes>' + ''.join(f'<trip id="c{i}" depart="{i}" from="in" to="out"/>'
                                              for i in range(10)) + '</routes>').encode())
    return lock


def test_stop_and_continue_is_byte_identical(tmp_path, monkeypatch):
    net = tiny(tmp_path)
    whole, parts = tmp_path / "whole", tmp_path / "parts"
    lock = setup(whole, net)
    setup(parts, net)
    monkeypatch.setenv("NUMBA_CACHE_DIR", str(tmp_path / "cache"))
    run.sequence(whole, 101, "F", lock, days=3, measured=[1, 2, 3])
    run.sequence(parts, 101, "F", lock, days=3, measured=[1, 2, 3], stop_after=1)
    original_sumo = run.measured_sumo

    def interrupted(command, folder):
        partial = command.copy()
        partial[partial.index("--end") + 1] = "10"
        original_sumo(partial, folder)
        raise KeyboardInterrupt

    # Leave genuinely partial SUMO files after the last finished checkpoint.
    monkeypatch.setattr(run, "measured_sumo", interrupted)
    with pytest.raises(KeyboardInterrupt):
        run.sequence(parts, 101, "F", lock, days=3, measured=[1, 2, 3])
    monkeypatch.setattr(run, "measured_sumo", original_sumo)
    # Also exercise a stop after checkpoint replacement but before archiving.
    script = '''import os, signal, sys
from pathlib import Path
from city.micro.learn.sequences import run
from city.micro.learn.sequences.common import read
root = Path(sys.argv[1])
original = run.archive
def stop(folder, seed, side, day, root):
    if day == 2:
        os.kill(os.getpid(), signal.SIGKILL)
    return original(folder, seed, side, day, root)
run.archive = stop
run.sequence(root, 101, "F", read(root / "lock.json"), days=3, measured=[1,2,3])
'''
    killed = subprocess.run([sys.executable, "-c", script, str(parts)], cwd=common.REPO,
                            env={**os.environ, "NUMBA_CACHE_DIR": str(tmp_path / "cache")},
                            capture_output=True, text=True, timeout=45)
    assert killed.returncode == -9, killed.stderr
    run.sequence(parts, 101, "F", lock, days=3, measured=[1, 2, 3])
    a, b = whole / "seed_101/F", parts / "seed_101/F"
    for day in range(1, 4):
        for name in ("outcome.json", "routes.rou.xml.xz"):
            assert (a / f"day_{day:03d}" / name).read_bytes() == (b / f"day_{day:03d}" / name).read_bytes()
    assert (a / "details.jsonl").read_bytes() == (b / "details.jsonl").read_bytes()
    assert not (b / "state.npz").exists()
    assert common.size(b) < 20_000_000


def test_compressed_outputs_equal_the_unchanged_learner(tmp_path, monkeypatch):
    net = tiny(tmp_path)
    root = tmp_path / "compressed"
    lock = setup(root, net)
    monkeypatch.setenv("NUMBA_CACHE_DIR", str(tmp_path / "cache"))
    sys.path.insert(0, str(common.MICRO / "learn"))
    import learning
    from xml.etree import ElementTree as ET
    baseline = tmp_path / "original"
    cfg = learning.load_config({"net": str(net), "trips": str(root / "seed_101/F.trips.xml.gz"),
                                "seed": 101, "days": 1, "end_s": 60, "keep_raw_days": 12})
    common.resources(root)
    original = learning.Learner(cfg, baseline)
    import simulate
    base = simulate.sumo_command
    with monkeypatch.context() as context:
        context.setattr(simulate, "sumo_command", lambda *args: base(*args) + ["--precision", "17"])
        expected = original.run_day()
    run.sequence(root, 101, "F", lock, days=1, measured=[1])
    raw = root / "seed_101/F/day_001"
    with gzip.open(raw / "tripinfo.xml.gz", "rb") as stream:
        observed = ET.parse(stream)
    known = ET.parse(baseline / "day_001/tripinfo.xml")
    assert [r.attrib for r in known.getroot()] == [r.attrib for r in observed.getroot()]
    for key in ("sumo_s", "total_s"):
        expected.pop(key)
    assert common.read(raw / "outcome.json")["summary"] == expected
    assert common.read(raw / "outcome.json")["memory_sha256"] == run.memory_digest(baseline / "state.npz")
    assert (root / "seed_101/F/details.jsonl").read_bytes() == (baseline / "details.jsonl").read_bytes()


def test_failed_simulation_retried_once_with_identical_seed(tmp_path, monkeypatch):
    net = tiny(tmp_path)
    root = tmp_path / "failed"
    lock = setup(root, net)
    monkeypatch.setenv("NUMBA_CACHE_DIR", str(tmp_path / "cache"))
    seeds = []

    def broken(command, folder):
        seeds.append(command[command.index("--seed") + 1])
        raise run.SimulationCrash("made-up simulator failure")

    monkeypatch.setattr(run, "measured_sumo", broken)
    run.sequence(root, 101, "F", lock, days=1, measured=[1])
    assert seeds == ["101001", "101001"]
    failure = common.read(root / "seed_101/F/failed.json")
    assert failure["attempts"] == 2
    assert not (root / "seed_101/F/day_001").exists()
    assert not (root / "seed_101/F/state.npz").exists()
    run.sequence(root, 101, "F", lock, days=1, measured=[1])
    assert len(seeds) == 2


def test_memory_drop_waits_and_does_not_spend_retry(tmp_path, monkeypatch):
    calls = []
    def resource_drop(folder):
        calls.append(1)
        if len(calls) == 1:
            raise common.ResourceShortage("test low memory")
        return {"available_memory_mb": 5000}
    monkeypatch.setattr(run, "resources", resource_drop)
    sleeps = []
    monkeypatch.setattr(run.time, "sleep", lambda seconds: sleeps.append(seconds))
    assert run.wait_resources(tmp_path, tmp_path)["available_memory_mb"] == 5000
    assert sleeps == [30]
    assert not (tmp_path / "waiting.json").exists()


def test_stop_after_second_failure_never_launches_a_third(tmp_path, monkeypatch):
    net = tiny(tmp_path)
    root = tmp_path / "second_failure"
    lock = setup(root, net)
    monkeypatch.setenv("NUMBA_CACHE_DIR", str(tmp_path / "cache"))
    seeds = []
    def broken(command, folder):
        seeds.append(command[command.index("--seed") + 1])
        raise run.SimulationCrash("test failure")
    original = run.fail_sequence
    def stop(*args):
        raise KeyboardInterrupt
    monkeypatch.setattr(run, "measured_sumo", broken)
    monkeypatch.setattr(run, "fail_sequence", stop)
    with pytest.raises(KeyboardInterrupt):
        run.sequence(root, 101, "F", lock, days=1, measured=[1])
    assert len(seeds) == 2
    monkeypatch.setattr(run, "fail_sequence", original)
    run.sequence(root, 101, "F", lock, days=1, measured=[1])
    assert len(seeds) == 2
    assert common.read(root / "seed_101/F/failed.json")["attempts"] == 2


def test_live_sumo_keeps_writer_lock_after_parent_handle_closes(tmp_path):
    net = tiny(tmp_path)
    routes = tmp_path / "routes.xml"
    routes.write_text('<routes><vehicle id="a" depart="0"><route edges="in out"/></vehicle></routes>')
    output = tmp_path / "tripinfo.fifo"
    os.mkfifo(output)
    common.resources(tmp_path)
    with common.writer() as fd:
        child = subprocess.Popen([str(common.binary()), "-n", str(net), "-r", str(routes),
            "--end", "60", "--tripinfo-output", str(output), "--threads", "1", "--no-step-log", "true"],
            pass_fds=(fd,), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(0.15)
        assert child.poll() is None
        with pytest.raises(ValueError, match="another sequence tool"):
            with common.writer():
                pass
        with open(output, "rb") as stream:
            assert b"tripinfo" in stream.read()
        assert child.wait(timeout=10) == 0
    finally:
        if child.poll() is None:
            child.terminate()
            child.wait(timeout=5)
    with common.writer():
        pass
