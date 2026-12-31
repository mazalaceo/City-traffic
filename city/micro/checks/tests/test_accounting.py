import re
import shutil

import runfiles
from accounting import check_accounting
from conftest import cross_roads, flow, write_routes


def a_run(folder, teleport=-1, extra=(), per_hour=600, seconds=300):
    net = cross_roads(folder)
    routes = write_routes(folder / "r.rou.xml", flow("a", ["w_in", "e_out"], per_hour, seconds)
                          + flow("b", ["s_in", "n_out"], per_hour, seconds))
    runfiles.simulate(str(folder / "run"), net, [routes], 1, seconds + 100, teleport)
    return str(folder / "run"), [routes]


def spoil(run, name, old, new, folder, count=1):
    """A copy of the run with one text changed."""
    bad = folder / "bad"
    shutil.copytree(run, bad, dirs_exist_ok=True)
    text = (bad / name).read_text()
    text, n = re.subn(old, new, text, count=count)
    assert n
    (bad / name).write_text(text)
    return str(bad)


def test_good_run_passes_and_numbers_add_up(tmp_path):
    run, routes = a_run(tmp_path)
    r = check_accounting(run, routes)
    assert r["status"] == "PASS", r["lines"]
    d = r["data"]
    assert d["scheduled"] == 100 == d["entered"] + d["waiting_outside"]
    assert d["entered"] == d["finished"] + d["driving"] + d["removed"]


def test_a_lost_car_fails(tmp_path):
    run, routes = a_run(tmp_path)
    bad = spoil(run, "tripinfo.xml", r"<tripinfo id=[^\n]*?/>", "", tmp_path)          # one car's record removed
    assert check_accounting(bad, routes)["status"] == "FAIL"


def test_a_car_missing_from_the_count_fails(tmp_path):
    run, routes = a_run(tmp_path)
    bad = spoil(run, "summary.xml", r'running="5"', 'running="4"', tmp_path)
    assert check_accounting(bad, routes)["status"] == "FAIL"


def test_cars_thrown_away_fail(tmp_path):
    """--max-depart-delay drops cars that cannot get in: that is cutting demand."""
    net = cross_roads(tmp_path)
    routes = write_routes(tmp_path / "r.rou.xml", [(f"a{i}", 0, ["w_in", "e_out"]) for i in range(40)])
    run = str(tmp_path / "run")
    options = runfiles.sumo_options(run, net, [routes], 1, 100)
    import subprocess
    subprocess.run([runfiles.sumo_binary()] + options + ["--max-depart-delay", "5"], check=True, capture_output=True)
    r = check_accounting(run, [routes])
    assert r["status"] == "FAIL" and "thrown away" in " ".join(r["lines"])


def test_teleport_finishes_are_counted_apart(tmp_path):
    """A jam with teleporting on: SUMO lifts cars off the road.  Accounting still has to add up."""
    net = cross_roads(tmp_path)
    cars = flow("a", ["w_in", "e_out"], 900, 200)
    cars.append(("stuck", 0, ["w_in", "e_out"], "", '<stop lane="w_in_0" endPos="150" duration="300"/>'))
    routes = write_routes(tmp_path / "r.rou.xml", cars)
    run = str(tmp_path / "run")
    runfiles.simulate(run, net, [routes], 1, 400, teleport=15)
    r = check_accounting(run, [routes])
    assert r["status"] == "PASS", r["lines"]
    assert r["data"]["teleports"] > 0


def test_missing_files_are_inconclusive(tmp_path):
    run, routes = a_run(tmp_path)
    (tmp_path / "run" / "summary.xml").unlink()
    assert check_accounting(run, routes)["status"] == "INCONCLUSIVE"
