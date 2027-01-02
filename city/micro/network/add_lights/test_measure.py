"""VERIFIED boundary and accounting regressions; no external data."""
import gzip
import pytest
from common import EVIDENCE
from demand import segments
from measure import overlap_metrics, trip_metrics


def test_a_boundary_turn_splits_visits_without_dropping_any_road():
    edges = ['a', 'b', 'c', 'outside', 'd', 'a', 'b']
    visits = list(segments(edges, {'a', 'b', 'c', 'd'}, {('b', 'c'), ('d', 'a')}))
    assert visits == [(0, 1), (1, 3), (4, 6), (6, 7)]
    assert [e for a, b in visits for e in edges[a:b]] == [e for e in edges if e != 'outside']


def test_entrance_wait_and_road_delay_are_separate_and_include_undeparted(tmp_path):
    path = tmp_path / 'trips.xml'
    path.write_text('<tripinfos><tripinfo id="done" depart="2" arrival="12" departDelay="2" timeLoss="3"/>'
                    '<tripinfo id="road" depart="5" arrival="-1" departDelay="4" timeLoss="6"/>'
                    '<tripinfo id="outside" depart="-1" arrival="-1" departDelay="-1" timeLoss="-1"/></tripinfos>')
    cars = {v: dict(depart=d) for v, d in [('done', 0), ('road', 1), ('outside', 7)]}
    m = trip_metrics(path, cars, 20)
    assert m['waiting_to_enter_departDelay_s_sum'] == 19
    assert m['delay_on_road_timeLoss_s_sum'] == 9
    assert m['never_entered'] == m['finished'] == m['unfinished_on_road'] == 1
    assert m['eventual_delay_upper_s'] is None


def test_missing_or_duplicate_trip_evidence_cannot_pass(tmp_path):
    path = tmp_path / 'trips.xml'
    path.write_text('<tripinfos/>')
    with pytest.raises(ValueError, match='Missing'):
        trip_metrics(path, {'a': dict(depart=0)}, 20)
    path.write_text('<tripinfos><tripinfo id="a"/><tripinfo id="a"/></tripinfos>')
    with pytest.raises(ValueError, match='Duplicate'):
        trip_metrics(path, {'a': dict(depart=0)}, 20)


def test_existing_rectangle_checker_records_overlapping_streams(tmp_path):
    path = tmp_path / 'positions.gz'
    with gzip.open(path, 'wt') as stream:
        stream.write('T 1 2\na 10 10 0 0 road_0 5 1.8\nb 10.5 10 0 0 road_0 5 1.8\n')
        stream.write('T 2 2\na 10 10 0 0 road_0 5 1.8\nb 10.5 10 0 0 road_0 5 1.8\n')
    cars = {name: dict(edges=['road', 'exit']) for name in ('a', 'b')}
    result = overlap_metrics(path, EVIDENCE / 'R16.net.xml.gz', cars)
    assert result['samples'] == 2 and result['car_samples'] == 4
    assert result['recorded']['road>exit|road>exit']['pairs'] == 1
    assert not result['swept_only']


def test_truncated_position_evidence_cannot_pass(tmp_path):
    path = tmp_path / 'positions.gz'
    with gzip.open(path, 'wt') as stream:
        stream.write('T 1 1\n')
    with pytest.raises(ValueError, match='Truncated'):
        overlap_metrics(path, EVIDENCE / 'R16.net.xml.gz', {})


def test_lifted_finished_cars_do_not_keep_a_finite_observed_horizon_bound():
    from bounds import road_upper
    cars={'lifted':dict(depart=0),'other':dict(depart=20)}
    r=dict(metrics=dict(within_horizon_road_upper_s=10),probe=dict(lifts=['lifted']),
           fingerprint=dict(options={'end':'100'}))
    assert road_upper(r,cars)==110
    r['metrics']['within_horizon_road_upper_s']=150
    assert road_upper(r,cars)==180
    r['probe']['lifts']=[]
    assert road_upper(r,cars)==150
