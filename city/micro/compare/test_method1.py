"""Known-truth SOFTWARE TESTS for the sequence decision table."""
import copy

import pytest

from method1 import analyze, average


def value(delay=100, events=10, unfinished=8):
    return {"scheduled": 1000, "lifts": events, "lifted_cars": events,
            "not_finished": unfinished, "never_entered": 0,
            "shares": {"lifts": events / 1000, "lifted_cars": events / 1000,
                       "not_finished": unfinished / 1000, "never_entered": 0},
            "delay_lower": delay, "delay_upper": delay, "trip_time_s": delay + 40,
            "distance_m": 100, "stand300": None,
            "trip_time_is_lower_bound": False, "distance_is_lower_bound": False}


def sequences(ratio=1, events=10, unfinished=8):
    return [{"seed": seed, "mornings": {d: {"F": value(100, events, unfinished),
        "D": value(100 * ratio, events, unfinished)} for d in (10, 11, 12)}}
        for seed in range(101, 121)]


@pytest.mark.parametrize("ratio,expected", [(1, "ACCEPTED"), (1.5, "FAILED"), (0.7, "ACCEPTED")])
def test_known_truth(ratio, expected):
    result = analyze(sequences(ratio), draws=100)
    assert result["answer"] == expected
    assert result["observations"] == 20
    assert result["measures"]["delay"]["for_met"]["sequences"] == 20
    assert result["measures"]["delay"]["for_met"]["measured_mornings"] == 60


def test_secondary_can_reject_but_cannot_demand_acceptance():
    rows = sequences(0.7)
    for row in rows:
        for arms in row["mornings"].values():
            arms["D"] = value(70, events=30)
    assert analyze(rows, draws=100)["answer"] == "FAILED"
    rows = sequences(0.7, events=0, unfinished=0)
    result = analyze(rows, draws=100)
    assert result["answer"] == "ACCEPTED"
    assert result["measures"]["lifts"]["answer"] == "CANNOT TELL"
    assert "no events" in result["measures"]["lifts"]["note"]
    rows = sequences(0.7)
    for row in rows:
        for arms in row["mornings"].values():
            arms["D"] = value(70, unfinished=30)
    assert analyze(rows, draws=100)["answer"] == "FAILED"


def test_main_inconclusive_and_finite_bounds():
    rows = sequences(0.8)
    for row in rows:
        for arms in row["mornings"].values():
            arms["D"]["delay_upper"] = 140
    assert analyze(rows, draws=100)["answer"] == "INCONCLUSIVE"
    assert analyze(sequences(1, 0, 0), draws=100)["answer"] == "ACCEPTED"


@pytest.mark.parametrize("kind", ["duplicate", "42", "7", "missing", "extra", "split", "bool"])
def test_bad_observations_are_refused(kind):
    rows = sequences()
    if kind == "duplicate":
        rows[1]["seed"] = rows[0]["seed"]
    elif kind in ("42", "7"):
        rows[0]["seed"] = int(kind)
    elif kind == "missing":
        rows.pop()
    elif kind == "extra":
        rows.append(copy.deepcopy(rows[0]))
    elif kind == "bool":
        rows[0]["seed"] = True
    else:
        rows[0]["mornings"] = {10: rows[0]["mornings"][10]}
    with pytest.raises(ValueError):
        analyze(rows, draws=100)


def test_mornings_average_inside_sequences_and_counts_and_shares_are_kept():
    row = average([value(30, 0), value(60, 3), value(90, 6)])
    assert row["delay_lower"] == 60
    assert row["lifts"] == 3
    assert row["shares"]["lifts"] == pytest.approx(0.003)
    assert row["stand300"] is None


def test_sign_check_is_at_sequence_level():
    rows = sequences(1.5)
    for row in rows[:19]:
        for arms in row["mornings"].values():
            arms["D"] = value(125)
    result = analyze(rows, draws=100)
    assert result["answer"] == "INCONCLUSIVE"
