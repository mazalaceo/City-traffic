import os
import subprocess
import sys

from conftest import set_program
from test_service import scenario, states

SCRIPT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "run_checks.py")


def command(net, routes, dirs, extra=()):
    args = [sys.executable, SCRIPT, "--net", net, "--routes", *routes, *extra]
    for d in dirs:
        args += ["--run-dir", d]
    return subprocess.run(args, capture_output=True, text=True)


def test_exit_0_pass_and_2_inconclusive(tmp_path):
    net, dirs, routes = scenario(tmp_path, "ok")
    done = command(net, routes, dirs)
    assert done.returncode == 0, done.stdout
    assert "OVERALL: PASS" in done.stdout
    one = command(net, routes, dirs[:1])                       # one seed cannot settle the blocked-turn rule
    assert one.returncode == 2 and "OVERALL: INCONCLUSIVE" in one.stdout


def test_exit_1_for_a_bad_light(tmp_path):
    net, dirs, routes = scenario(tmp_path, "ok")
    n = len(states(net, "G", "G"))                             # everybody green at once
    bad = set_program(net, tmp_path / "bad.net.xml", "C", [(30, states(net, "G", "G")), (3, "y" * n)])
    done = command(bad, routes, dirs)
    assert done.returncode == 1
    assert "crossing-straights" in done.stdout and "OVERALL: FAIL" in done.stdout


def test_simulate_option_runs_sumo_first(tmp_path):
    net, _, routes = scenario(tmp_path, "ok")
    dirs = [str(tmp_path / f"new{i}") for i in range(3)]
    done = command(net, routes, dirs, ["--simulate", "--end", "900"])
    assert done.returncode == 0, done.stdout


def test_empty_folder_is_inconclusive(tmp_path):
    net, _, routes = scenario(tmp_path, "ok", runs=1)
    done = command(net, routes, [str(tmp_path / "nothing")])
    assert done.returncode == 2
