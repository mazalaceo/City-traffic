"""Tests of the round-4 repair and of its locks."""
import gzip
import sys

import pytest

import round4

J = 'cluster_a_b_#1more'
LANE = '<lane id=":{}_{}" index="0" speed="9" shape="0,0 1,1" />'


def test_only_the_straight_movements_of_this_crossing_change():
    text = ''.join(LANE.format(J, x) for x in ('1_0', '1_2', '10_1', '12_0', '16_0')) + LANE.format('cluster_other', '1_0')
    new, count = round4.stay_in_lane(text, J)
    assert count == 3 and new.count('changeLeft="authority" changeRight="authority"/>') == 3
    assert new.replace(' changeLeft="authority" changeRight="authority"/>', ' />') == text      # nothing else moved


def test_build_refuses_an_unexpected_crossing(tmp_path):
    with gzip.open(tmp_path / 'a.gz', 'wt') as out:
        out.write(LANE.format(J, '1_0'))
    with pytest.raises(ValueError, match='1 lanes'):
        round4.build(tmp_path / 'a.gz', tmp_path / 'b.gz', J)


def test_it_refuses_before_the_comparison_is_judged(tmp_path, monkeypatch):
    for name in ('PLAN', 'OUT', 'SUMMARY', 'WORK2', 'PLACES', 'DAYS', 'CASES', 'FAMILIES', 'source_folder', 'is_stacked'):
        monkeypatch.setattr(round4.round2, name, getattr(round4.round2, name))
    monkeypatch.setattr(round4.round3, 'DAY', round4.round3.DAY)
    monkeypatch.setattr(sys, 'argv', ['round4.py', str(tmp_path)])
    with pytest.raises(SystemExit, match='not judged'):
        round4.main()
