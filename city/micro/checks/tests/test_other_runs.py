"""Runs made by someone else: half-second steps, recording that starts late, or a column left out."""
import subprocess

import runfiles
from accounting import check_accounting
from gridlock import check_gridlock
from service import check_service
from test_service import WE, scenario, turn


def rerun(net, folder, routes, seed, extra, attributes=None):
    options = runfiles.sumo_options(folder, net, routes, seed, 1200)
    if attributes:
        options[options.index("--fcd-output.attributes") + 1] = attributes
    subprocess.run([runfiles.sumo_binary()] + options + extra, check=True, capture_output=True)
    return folder


def test_half_second_steps_and_late_recording(tmp_path):
    net, _, routes = scenario(tmp_path, "ok", runs=1)
    dirs = [rerun(net, str(tmp_path / f"h{s}"), routes, s, ["--step-length", "0.5", "--device.fcd.begin", "300"])
            for s in (42, 43, 44)]
    assert check_accounting(dirs[0], routes)["status"] == "PASS"
    assert check_gridlock(dirs[0], net, routes)["status"] == "PASS"
    r = check_service(net, dirs, routes)
    assert turn(r, WE)["verdict"] == "ABOVE FLOOR", r["lines"]
    assert turn(r, WE)["scheduled"] < 225                      # only the recorded part counts as demand


def test_positions_without_lane_position_give_no_answer(tmp_path):
    net, _, routes = scenario(tmp_path, "ok", runs=1)
    run = rerun(net, str(tmp_path / "nopos"), routes, 42, [], attributes="x,y,angle,speed,lane")
    for r in (check_gridlock(run, net, routes), check_service(net, [run], routes)):
        assert r["status"] == "INCONCLUSIVE" and "pos" in r["lines"][0]
