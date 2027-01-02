"""Tests of the round-2 rule with made-up runs. No simulation, no city data."""
import random

import pytest

from round2 import LIMIT, is_stacked, judge, mcnemar, sign_flip, smallest_visible


def run(collisions=0, overlaps=0, streams=(), starved=(), served=None):
    return dict(collisions=collisions, overlaps=overlaps, streams={s: 1 for s in streams}, starved=list(starved),
                served=served or {'a>b': 9})


def test_sign_flip_by_hand():
    assert sign_flip([1] * 4) == 1 / 16                 # only one of 16 sign patterns is this large
    assert sign_flip([0] * 4) == 1.0
    assert sign_flip([3, -3]) == 0.75                   # sums 6, 0, 0, -6: three of four are at least 0


def test_mcnemar_by_hand():
    assert mcnemar(0, 0) == 1.0
    assert mcnemar(3, 0) == 1 / 8
    assert mcnemar(2, 1) == 0.5                         # (3 + 1) / 8


def test_unchanged_map_passes_and_better_light_passes():
    base = [run(5, 7, ['x|y'])] * 16
    assert not judge(base, base)['fault']
    assert not judge(base, [run(0, 0)] * 16)['fault']


@pytest.mark.parametrize('bad', [dict(collisions=7), dict(overlaps=4), dict(streams=['new|pair'])])
def test_planted_fault_is_found(bad):
    assert judge([run()] * 16, [run(**bad)] * 16)['fault']


def test_starved_movement_needs_four_mornings_and_service_without_light():
    base, stuck = run(), run(starved=['a>b'])
    assert not judge([base] * 16, [stuck] * 3 + [base] * 13)['fault']
    assert judge([base] * 16, [stuck] * 4 + [base] * 12)['starved'] == {'a>b': 4}
    never = run(starved=['c>d'])                        # does not discharge without the light either
    assert not judge([base] * 16, [never] * 16)['fault']


def test_false_alarms_stay_rare():
    """The fault of round 1: a rule that rejects unchanged maps. Here at most about 5 % may be rejected."""
    dice, wrong = random.Random(1), 0
    def noisy():
        return run(dice.randint(0, 8), dice.randint(0, 12), [f's{i}' for i in range(30) if dice.random() < 0.2])
    for _ in range(300):
        wrong += judge([noisy() for _ in range(16)], [noisy() for _ in range(16)])['fault']
    assert wrong / 300 < 0.08


def test_smallest_visible():
    base = [run(5)] * 16
    assert smallest_visible(base, base, 'collisions') == 1
    wild = [run(20 + (12 if i % 2 else -12)) for i in range(16)]
    assert smallest_visible([run(20)] * 16, wild, 'collisions') > 5
    tilted = [run(5 + 7)] * 16                          # noise that leans to one side must not look like good sight
    assert smallest_visible(base, tilted, 'collisions') == 8


def test_only_opposite_cars_on_ordinary_road_are_a_drawing_fault():
    north, south, inside = (0, 0, 2, 5, 'a_0'), (0, 0, 181, 5, 'b_0'), (0, 0, 181, 5, ':j_0_0')
    assert is_stacked(north, south)
    assert not is_stacked(north, inside)                # inside a crossing head-on contact is a real fault
    assert not is_stacked(north, (0, 0, 90, 5, 'b_0'))
    assert LIMIT == pytest.approx(0.05 / 3)
