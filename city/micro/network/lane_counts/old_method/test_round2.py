"""Geometry, yielding, physical shortlist and source limits."""
import copy
import csv
import json
import math
import xml.etree.ElementTree as ET
import paths
import priority
from common import HERE
from people import shortlist
from test_lane_counts import small_network


def test_old_curve_displacement_is_connected_and_has_no_loops():
    old=[(0,0),(4,0),(8,2),(10,5)]
    moved=paths.smooth_path(old,(0,1),(11,5))
    assert moved[0]==(0,1) and moved[-1]==(11,5)
    assert not paths.has_loop(moved)
    pieces=paths.sections(moved,2)
    assert pieces[0][-1]==pieces[1][0]
    assert math.isclose(sum(paths.length(p) for p in pieces),paths.length(moved),abs_tol=.00001)


def test_length_speed_rule_cannot_raise_speed_or_shorten_old_free_time():
    lane=ET.Element('lane');line=[(0,0),(5,0)]
    paths.assign(lane,line,10,10)
    assert float(lane.get('length'))==5
    assert float(lane.get('speed'))==5
    assert float(lane.get('length'))/float(lane.get('speed'))==1


def test_response_restore_preserves_retained_link_ordered_pair():
    old=small_network();new=copy.deepcopy(old)
    new.find('junction/request').set('response','1')
    mapping=[dict(new=['a','b','0','0'],old=['a','b','0','0'])]
    assert len(priority.compare(old,new,mapping)['differences'])==1
    priority.restore(old,new,mapping)
    assert priority.compare(old,new,mapping)==dict(ordered_pairs=1,differences=[])


def test_shortlist_has_at_most_twelve_streets_and_sensitivity_columns():
    with (HERE/'evidence/questions_short.csv').open() as f:rows=list(csv.DictReader(f))
    assert 0<len(rows)<=12
    assert len({r['street'] for r in rows})==len(rows)
    metres=[float(r['metres']) for r in rows];assert metres==sorted(metres,reverse=True)
    for r in rows:
        assert float(r['median_centre_m'])<float(r['minimum_needed_m'])
        assert float(r['flagged_metres_plus_2m'])<=float(r['flagged_metres_plus_1m'])<=float(r['metres'])
        assert r['question'] and r['map_link'].startswith('https://www.openstreetmap.org/')


def test_approach_A_is_assumed_and_not_silently_corrected():
    a=json.loads((HERE/'evidence/approach_A.json').read_text())
    assert a['status'].startswith('ASSUMED') and len(a['alternatives'])==3
    assert any(r['b_halves_do_not_fit']=='yes' for r in a['signs'])
    assert any(r['a_same_undivided_total']=='yes' for r in a['signs'])


def test_statement_limits_and_no_unplaced_source_correction():
    with (HERE/'evidence/lane_statements_comparison.csv').open() as f:rows=list(csv.DictReader(f))
    assert len(rows)==3
    assert all(r['verdict'] in ('agrees','contradicts','cannot place') for r in rows)
    assert all(r['reason'] for r in rows)
    assert all('REPORTED' in r['source'] for r in rows)


def test_new_merge_gate_finds_northern_independent_streams():
    for case in ('two','flare'):
        data=json.loads((HERE/f'evidence/{case}_new_merges.json').read_text())
        assert any(r['link'][1]=='1428339672#1' for r in data)
        assert all(r['link'][0]!=r['other'][0] for r in data)


def test_loop_guard_also_rejects_collinear_retracing():
    assert paths.has_loop([(0,0),(2,0),(1,0),(3,0)])
    assert not paths.has_loop([(0,0),(1,0),(2,0),(3,0)])
