"""Extra SOFTWARE TESTS where through service can also be judged."""
import pytest

from test_false_gridlock import check_run, left_turn, merge


@pytest.mark.parametrize("make", [left_turn, merge])
@pytest.mark.parametrize("faulty", [True, False], ids=["fault", "control"])
def test_with_prior_queue(tmp_path, make, faulty):
    path, original = make(tmp_path, faulty)
    if make == left_turn:
        # ASSUMED two arrival waves, seven signal cycles apart.
        start = 1080
        history = [(f"wave{t}_{i}", t + 2 * i, ["w_in", "e_out"])
                   for t in (0, 630) for i in range(65)]
    else:
        # ASSUMED temporary loading stop and a line of cars behind it.
        start = 360
        stop = '<stop lane="stream_0" endPos="130" until="265"/>'
        history = [("loading", 0, ["stream", "out"], "", stop)]
        history += [(f"early{i}", i * 4, ["stream", "out"]) for i in range(1, 13)]
    cars = history + [(v, start + t, *rest) for v, t, *rest in original]
    check_run(tmp_path, make, faulty, path, cars, start)
