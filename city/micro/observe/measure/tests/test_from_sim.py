"""A short run of pilot 1 -> CSV -> measure.py.  The published light phases must come back, and the seconds
between cars must agree with the pilot's own count.  (20 simulated minutes, under a minute of work.)

Why the two counts need not be identical: the pilot takes only pairs where both cars had ever waited,
includes cars crossing on yellow, and times a car in steps of 0.5 s when it is first inside the junction.
measure.py takes every gap from the 4th car to L (the last one standing in the lane at green), on green, at
the front wheels.  On the SOUTH arm the two differ on purpose (left-turners held upstream are in the pilot's
count, not in L's queue), so the south arm is not compared."""
import os
import statistics
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
MICRO = os.path.join(HERE, "..", "..", "..")
for folder in (os.path.join(HERE, ".."), os.path.join(MICRO, "pilot"), os.path.join(MICRO, "pilot", "central_post")):
    sys.path.append(os.path.abspath(folder))
import from_sim        # noqa: E402
import junction as J   # noqa: E402
import measure         # noqa: E402
import pilot_build     # noqa: E402
import pilot_run       # noqa: E402
import pilot_sim       # noqa: E402

BEGIN, END = 300, 1800          # first and last second looked at
ARMS = ("w_in", "e_in", "s_in", "n_in")


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    out = str(tmp_path_factory.mktemp("pilot1"))
    net, _ = pilot_build.build(J, os.path.join(MICRO, "pilot", "central_post"), out, "06-10")
    flows = pilot_sim.load_flows(os.path.join(MICRO, "pilot", "central_post"))
    _, _, _, result = pilot_run.run_seed(J, 42, out, net, None, flows, end=END, t_from=BEGIN)
    folder = os.path.join(out, "seed42")
    csvs = {}
    for arm in ARMS:
        meta, taps = from_sim.taps_from_run(folder, arm, BEGIN, END)
        path = os.path.join(out, arm + ".csv")
        from_sim.write(path, meta, taps)
        csvs[arm] = measure.measure(measure.read(path)[1], draws=50)
    return csvs, result


def test_published_phases_come_back(run):
    m, _ = run
    p1, p2, p3, p4 = J.PLANS["06-10"]
    assert (p1, p2, p3, p4) == (53, 17, 46, 24)
    want = dict(w_in=p1, e_in=p1 + p2, s_in=p3, n_in=p4)      # the east straight lanes stay green in P2
    for arm, seconds in want.items():
        assert m[arm]["go"]["value"] == pytest.approx(seconds), arm         # green + yellow
        assert m[arm]["yellow"]["value"] == pytest.approx(J.YELLOW)
        assert m[arm]["cycle"]["value"] == pytest.approx(p1 + p2 + p3 + p4)


def test_seconds_between_cars_match_the_pilot(run):
    m, result = run
    compared = 0
    for arm in ("w_in", "e_in", "n_in"):                      # not south: see the top of this file
        for lane, row in m[arm]["lanes"].items():
            pilot = result["discharge"].get("%s_%d" % (arm, lane - 1))      # pilot lanes count from 0
            if pilot and row["headway"]["cars"] >= 30:
                compared += 1
                assert row["headway"]["value"] == pytest.approx(pilot["mean_s"], abs=0.1), (arm, lane)
                # the pilot can only say 1.5, 2.0 ... (steps of 0.5 s), so its middle gap is coarser
                assert row["median"]["value"] == pytest.approx(pilot["median_s"], abs=0.5), (arm, lane)
    assert compared >= 6
