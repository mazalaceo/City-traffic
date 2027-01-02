"""Tests of the round-3 definition and of the lock that keeps it from running too early."""
import sys

import pytest

import round3

J = 'cluster_x_#1more'


def car(angle, lane):
    return 0, 0, angle, 5, lane


def test_opposite_cars_count_only_inside_the_tested_crossing():
    assert round3.is_stacked(car(0, 'a_0'), car(180, 'b_0'), J)
    assert round3.is_stacked(car(0, 'a_0'), car(179, ':side_3_2'), J)           # mouth of a side street
    assert round3.is_stacked(car(0, 'a_0'), car(180, f':{J}_4_0'), J)
    assert not round3.is_stacked(car(0, f':{J}_1_0'), car(180, f':{J}_4_0'), J)
    assert not round3.is_stacked(car(0, 'a_0'), car(90, 'b_0'), J)              # not opposite: a real fault
    assert not round3.is_stacked(car(0, 'a_0'), car(20, 'a_1'), J)


def test_name_of_the_tested_crossing():
    assert round3.crossing().startswith('cluster_')


def test_it_refuses_to_start_before_the_comparison_is_judged(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, 'argv', ['round3.py', str(tmp_path)])
    for name in ('PLAN', 'OUT', 'SUMMARY', 'WORK2', 'PLACES', 'DAYS', 'source_folder', 'is_stacked'):
        monkeypatch.setattr(round3.round2, name, getattr(round3.round2, name))  # put back after the test
    with pytest.raises(SystemExit, match='not judged'):
        round3.main()


def test_same_trips(tmp_path):
    for name, delay in (('a', 3), ('b', 3), ('c', 4)):
        (tmp_path / name).write_text(f'<t><tripinfo id="1" depart="0" arrival="9" timeLoss="{delay}" departDelay="0"/></t>')
    assert round3.same_trips(tmp_path / 'a', tmp_path / 'b')
    assert not round3.same_trips(tmp_path / 'a', tmp_path / 'c')
