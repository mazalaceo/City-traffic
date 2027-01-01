"""Retained 300-trial study and agreement with the production decision."""
from pathlib import Path

import numpy as np
import pytest

from method1 import analyze
from method1_power import populations, trial
from test_method1 import value
from city.micro.learn.sequences.common import digest, read


def test_retained_equal_map_false_failed_bound():
    folder = Path(__file__).parent
    study = read(folder / "method1_power.json")
    assert study["source_sha256"] == digest(folder / "noise_runs.csv")
    assert study["tries"] == 300
    assert study["bootstrap_draws"] == 4000
    assert len(study["results"]) == 4
    for row in study["results"]:
        assert sum(row[k] for k in ("ACCEPTED", "FAILED", "INCONCLUSIVE")) == 300
        if row["true_ratio"] == 1:
            assert row["failed_share"] <= study["equal_map_failure_bound"]


def test_expanded_study_includes_the_boundary_and_passes_its_rule():
    folder = Path(__file__).parent
    study = read(folder/'chief_power_fast.json')
    assert study['source_sha256'] == digest(folder/'noise_runs.csv')
    assert (study['tries'],study['bootstrap_draws'],study['seed']) == (300,4000,91031)
    expected={(name,ratio) for name in ('N_s42','N_s7') for ratio in (.8,1,1.10,1.25,1.40)}
    assert {(r['population'],r['true_ratio']) for r in study['results']} == expected
    assert len(study['results']) == len(expected)
    for row in study['results']:
        assert sum(row[k] for k in ('ACCEPTED','FAILED','INCONCLUSIVE')) == 300
        if row['true_ratio'] == 1.25:
            assert row['ACCEPTED']/300 <= study['equal_map_failure_bound']
        if row['true_ratio'] == 1:
            assert row['FAILED']/300 <= study['equal_map_failure_bound']


@pytest.mark.parametrize("truth", [.8, 1., 1.10, 1.25, 1.40])
def test_power_gate_is_production_gate(truth):
    source = Path(__file__).with_name("noise_runs.csv")
    data = populations(source, "N_s42")
    rng = np.random.default_rng(91031)
    day = (rng.integers(5, size=20)[:, None] + np.arange(3)) % 5
    a, b = (rng.integers(3, size=(20, 3)) for _ in range(2))
    new, old = data[day, a].copy(), data[day, b].copy()
    new[:, :, :4] *= truth
    rows = []
    for i in range(20):
        mornings = {}
        for j in range(3):
            arms = {}
            for side, table in (("D", new), ("F", old)):
                low, high, lifts, unfinished, cars = table[i, j]
                row = value(low, lifts, unfinished)
                row.update(scheduled=cars, delay_upper=high)
                row["shares"] = {"lifts": lifts / cars, "not_finished": unfinished / cars}
                arms[side] = row
            mornings[10 + j] = arms
        rows.append({"seed": 101 + i, "mornings": mornings})
    expected = analyze(rows, draws=100)["answer"]
    assert trial(data, np.random.default_rng(91031), truth, draws=100) == expected


def test_cached_study_indices_match_production_draws():
    from method1_power import resample as cached
    from inference import resample as production
    rng = np.random.default_rng(81)
    groups = rng.uniform(0, 200, (20, 3, 2))
    for draws in (100, 4000):
        np.testing.assert_allclose(cached(groups, draws), production(groups, draws), rtol=2e-14)
