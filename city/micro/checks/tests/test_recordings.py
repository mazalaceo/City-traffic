"""ASSUMED small networks. SOFTWARE TESTS with SUMO's own recording options."""
import subprocess

import pytest

import accounting
import choke
import gridlock
import overlaps
import runfiles
import stuck
from conftest import cross_roads, flow, write_routes


def record(folder, net, routes, seed, end, *extra):
    options = runfiles.sumo_options(folder, net, [routes], seed, end)
    subprocess.run([runfiles.sumo_binary(), *options, *extra], check=True, capture_output=True)


@pytest.mark.parametrize("seed", [42, 43, 44])
@pytest.mark.parametrize("step", ["1", "0.5"])
def test_exact_window(tmp_path, seed, step):
    net = cross_roads(tmp_path)
    routes = write_routes(tmp_path / "r.xml", flow("v", ["w_in", "e_out"], 120, 300))
    for timed in ("true", "false"):
        folder = tmp_path / timed
        record(folder, net, routes, seed, 300, "--step-length", step, "--vehroute-output.exit-times", timed)
        for r in (choke.check_choke(folder, net, [routes]), overlaps.check_overlaps(folder, [routes], net),
                  accounting.check_accounting(folder, [routes])):
            assert r["status"] == "PASS", r["lines"]
        assert gridlock.check_gridlock(folder, net, [routes])["status"] == "INCONCLUSIVE"


@pytest.mark.parametrize("period", ["1", "10"])
def test_late_and_sparse(tmp_path, period):
    net = cross_roads(tmp_path)
    routes = write_routes(tmp_path / "r.xml", flow("v", ["w_in", "e_out"], 120, 700))
    record(tmp_path, net, routes, 42, 700, "--device.fcd.begin", "300", "--device.fcd.period", period)
    for check in (gridlock.check_gridlock, stuck.check_stuck):
        r = check(tmp_path, net, [routes])
        assert r["status"] == "PASS", r["lines"]
    assert overlaps.check_overlaps(tmp_path)["status"] == ("PASS" if period == "1" else "INCONCLUSIVE")


@pytest.mark.parametrize("write_waiting", ["true", "false"])
def test_undeparted_future(tmp_path, write_waiting):
    net = cross_roads(tmp_path)
    trips = [(str(i), t, ["w_in", "e_out"]) for i, t in enumerate((0, 0, 0, 1.22, 5, 6, 700))]
    routes = write_routes(tmp_path / "r.xml", trips)
    record(tmp_path, net, routes, 42, 5, "--tripinfo-output.write-undeparted", write_waiting)
    r = accounting.check_accounting(tmp_path, [routes])
    assert r["status"] == "PASS", r["lines"]
    assert r["data"]["scheduled"] == 4 and r["data"]["waiting_outside"] == 1


@pytest.mark.parametrize("seed", [42, 43, 44])
def test_busy_without_socket(tmp_path, seed):
    from test_choke import BUSY, END

    net = cross_roads(tmp_path)
    routes = write_routes(tmp_path / "r.xml", BUSY)
    for name, args in (("timed", ["--vehroute-output.exit-times", "true"]), ("positions", []),
                       ("late", ["--device.fcd.begin", "900"])):
        folder = tmp_path / name
        record(folder, net, routes, seed, END, *args)
        r = choke.check_choke(folder, net, [routes])
        assert r["status"] == "PASS", r["lines"]
        assert r["data"]["judged"] >= 2 and not r["data"]["places"]


def test_offset_recording(tmp_path):
    net = cross_roads(tmp_path)
    routes = write_routes(tmp_path / "r.xml", flow("v", ["w_in", "e_out"], 120, 700))
    record(tmp_path, net, routes, 42, 700, "--device.fcd.begin", "303", "--device.fcd.period", "10")
    for check in (gridlock.check_gridlock, stuck.check_stuck):
        r = check(tmp_path, net, [routes])
        assert r["status"] == "PASS", r["lines"]
