import runfiles
from conftest import cross_roads, drive, flow, write_routes
from overlaps import check_overlaps


def test_clean_run_passes(tmp_path):
    net = cross_roads(tmp_path)
    routes = write_routes(tmp_path / "r.rou.xml", flow("a", ["w_in", "e_out"], 400, 200)
                          + flow("b", ["s_in", "n_out"], 400, 200))
    runfiles.simulate(str(tmp_path / "run"), net, [routes], 1, 300)
    r = check_overlaps(str(tmp_path / "run"))
    assert r["status"] == "PASS", r["lines"]


def test_a_car_driven_through_another_fails(tmp_path):
    """One car stops in the middle of the junction; the other is told to ignore all safety rules."""
    net = cross_roads(tmp_path)
    routes = write_routes(tmp_path / "r.rou.xml", [("a", 0, ["w_in", "e_out"]), ("b", 8, ["s_in", "n_out"])])

    def blind(traci, t):
        for car in traci.vehicle.getIDList():
            traci.vehicle.setSpeedMode(car, 0)
            here = traci.vehicle.getPosition(car)
            # car "a" stops across the other road; car "b" crawls on regardless
            traci.vehicle.setSpeed(car, 0 if car == "a" and here[0] >= 201 else 10 if car == "a" else 3)
    run = str(tmp_path / "run")
    drive(run, net, routes, 90, blind)
    r = check_overlaps(run)
    assert r["status"] == "FAIL", r["lines"]
    assert r["data"]["by_place"] == {"junction C": 1}
    assert r["data"]["by_kind"]


def test_without_the_junction_check_no_answer(tmp_path):
    net = cross_roads(tmp_path)
    routes = write_routes(tmp_path / "r.rou.xml", [("a", 0, ["w_in", "e_out"])])
    run = str(tmp_path / "run")
    options = runfiles.sumo_options(run, net, [routes], 1, 60)
    i = options.index("--collision.check-junctions")
    del options[i:i + 2]
    import subprocess
    subprocess.run([runfiles.sumo_binary()] + options, check=True, capture_output=True)
    assert check_overlaps(run)["status"] == "INCONCLUSIVE"
