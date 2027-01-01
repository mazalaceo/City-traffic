"""Known-truth numerical tests. All limits here are synthetic test fixtures."""
import numpy as np
import pytest

from inference import compare_delay, compare, decision, interval, resample
from study import answer_from_gate, gates, generate


def test_equal_maps_and_zero_lifts():
    same = [[(10, 10), (20, 20)]] * 10
    assert compare(same, 1)["answer"] == "CANNOT TELL"
    assert compare(same, 1)["range90"] == [1, 1]
    zero = compare([[(0, 0)]] * 5, 1)
    assert zero["answer"] == "CANNOT TELL"
    assert np.isnan(zero["ratio"])
    assert zero["range90"] == [0, float("inf")]
    assert compare([[(5, 0)]] * 5, 1)["answer"] == "CANNOT TELL"


def test_known_effects_and_censoring():
    good = [[(5, 10), (10, 20)]] * 10
    bad = [[(20, 10), (40, 20)]] * 10
    assert compare(good, 1)["answer"] == "MET"
    assert compare(bad, 1)["answer"] == "BROKEN"
    assert compare_delay([[(5, 20, 10, 10)]] * 10, 1)["answer"] == "CANNOT TELL"
    assert compare_delay([[(20, 20, 10, 40)]] * 10, 1)["answer"] == "CANNOT TELL"
    assert compare(good[:1], 1)["answer"] == "CANNOT TELL"


def test_grouping_wider_and_huge_outlier_retained():
    groups = [[(a, 100)] * 3 for a in (10, 10, 10, 10, 500)]
    result = compare(groups, 1)
    assert result["width_ratio"] > 1.2
    assert result["ratio"] == pytest.approx(1.08)
    assert result["answer"] == "CANNOT TELL"


def test_five_mornings_are_insufficient_for_four_measure_decision():
    assert compare([[(1, 10)]] * 5, 1)["answer"] == "CANNOT TELL"
    assert compare([[(20, 10)]] * 5, 1)["answer"] == "CANNOT TELL"


def test_missing_empty_and_unbalanced():
    for groups in ([], [[]], [[(float("nan"), 1)]], [[(-1, 1)]], [[(1, 2)], [(1, 2), (3, 4)]]):
        with pytest.raises(ValueError):
            resample(groups)


def test_equal_population_false_broken():
    rng = np.random.default_rng(351)
    repeats, broken = 600, 0
    for _ in range(repeats):
        # Independent mornings, shared route effects, exchangeable map errors.
        route = rng.lognormal(3, 0.8, size=(10, 1))
        data = route[:, :, None] * rng.lognormal(0, 0.8, size=(10, 3, 2))
        groups = list(data)
        low, high = interval(resample(groups, 500, int(rng.integers(2**30))))
        broken += decision(groups, low, high, 1) == "BROKEN"
    allowance = 0.05 + 3 * np.sqrt(0.05 * 0.95 / repeats)
    assert broken / repeats <= allowance
    print(f"equal-population BROKEN: {broken}/{repeats}={broken/repeats:.4f}; predeclared bound={allowance:.4f}")


def test_planning_gate_is_production_gate():
    for n in (5, 15):
        groups = [np.array([(2+i, 7+i), (4+i, 10+i)], dtype=float) for i in range(n)]
        low, high = interval(resample(groups, 500))
        for limit in (0.1, 0.5, 1, 2):
            assert answer_from_gate(low, high, gates(groups), limit) == decision(groups, low, high, limit)


def test_equal_maps_four_measure_family():
    rng = np.random.default_rng(581)
    repeats, broken = 600, 0
    for _ in range(repeats):
        any_broken = False
        for _ in range(4):
            route = rng.lognormal(3, 0.8, size=(10, 1))
            groups = list(route[:, :, None] * rng.lognormal(0, 0.8, size=(10, 3, 2)))
            low, high = interval(resample(groups, 500, int(rng.integers(2**30))))
            any_broken |= decision(groups, low, high, 1) == "BROKEN"
        broken += any_broken
    allowance = 0.05 + 3 * np.sqrt(0.05 * 0.95 / repeats)
    assert broken / repeats <= allowance
    print(f"four-measure equal-map BROKEN: {broken}/{repeats}={broken/repeats:.4f}; predeclared bound={allowance:.4f}")


def test_planning_zero_control_matches_production():
    groups = [[(20, 10)]] * 9 + [[(1, 0)]]
    low, high = interval(resample(groups, 500))
    assert decision(groups, low, high, 1) == "CANNOT TELL"
    assert answer_from_gate(low, high, gates(groups), 1) == "CANNOT TELL"


def test_few_lifted_cars_with_large_gain_can_pass():
    # 999 cars at 50 s; one lifted car reports zero, window is 1000 s.
    low = 999 * 50 / 1000
    high = (999 * 50 + 1000) / 1000
    result = compare_delay([[(low, high, 100, 100)]] * 20, 1)
    assert result["answer"] == "MET"
    assert result["for_met"]["ratio"] < 0.51


def test_lifting_worse_cars_cannot_create_met():
    # Before censoring all cars cost 150 s against 100 s in control.
    for lifted in (1, 100, 500, 1000):
        low = (1000 - lifted) * 150 / 1000
        high = low + lifted * 1000 / 1000
        result = compare_delay([[(low, high, 100, 100)]] * 20, 1)
        assert result["answer"] != "MET"
