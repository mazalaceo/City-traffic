import os
import subprocess
import sys

from conftest import flow, set_program, write_routes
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


def test_each_seed_can_have_its_own_routes(tmp_path):
    """Arrivals differ from seed to seed, so each run folder comes with its own route file."""
    net, _, _ = scenario(tmp_path, "ok", runs=1)
    pairs = []
    for i, per_hour in enumerate((880, 900, 920)):
        routes = write_routes(tmp_path / f"r{i}.rou.xml", flow("w", ["w_in", "e_out"], per_hour, 900)
                              + flow("s", ["s_in", "n_out"], per_hour, 900))
        pairs += ["--routes", routes, "--run-dir", str(tmp_path / f"own{i}")]

    def run(args):
        return subprocess.run([sys.executable, SCRIPT, "--net", net, *args], capture_output=True, text=True)
    done = run(pairs + ["--simulate", "--end", "900"])
    assert done.returncode == 0, done.stdout
    assert "scheduled 220 " not in done.stdout and "scheduled 440 " in done.stdout    # 2 x 880 x 0.25 h
    assert "scheduled 460 " in done.stdout
    two_for_three = run(pairs[:2] + ["--routes", pairs[5]] + pairs[2:4] + pairs[6:8] + pairs[10:])
    assert two_for_three.returncode == 2 and "one per run" in two_for_three.stdout
