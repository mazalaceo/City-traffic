"""Declared rules, collision cause census, real tiny probes and empirical gate."""
import json
from common import HERE
from merges import choose,PAIRS
from test_lane_counts import small_network


def test_real_priority_probes_both_identifier_orders():
    r=json.loads((HERE/'evidence/round3_tiny.json').read_text())
    assert len(r)==8
    assert {(x['case'],x['merge'],x['reverse_order']) for x in r}=={(c,n,b) for c in ('two','flare') for n in (0,1) for b in (False,True)}
    for x in r:
        assert x['passed'] and x['collisions']==0
        assert x['yield_delay_s']['loser']>=1 and x['yield_delay_s']['winner']<=1


def test_declared_class_and_right_hand_rules():
    for c in ('two','flare'):
        rs=json.loads((HERE/f'evidence/{c}_merge_rules.json').read_text())
        assert rs[0]['loser'][0]=='-1000000043573'
        assert rs[1]['loser'][0]=='-198680844#5~4'
        assert rs[1]['winner'][0]=='443496061#4~16'
        assert rs[0]['streams'][0]['road_class']==rs[0]['streams'][1]['road_class']=='residential'
        assert all(r['lights'].startswith('none') for r in rs)


def test_collisions_require_more_than_two_merge_repair():
    r=json.loads((HERE/'evidence/round3_collision_locations.json').read_text())
    assert r['totals']['two']['share']<.95 and r['totals']['flare']['share']<.95
    middle=[x for x in r['events'] if x['case']=='two' and x['place']=='cluster_13131426177_2087847371']
    assert len(middle)==33 and all('1010694249~4 -> 1000000043590' in x['streams'] for x in middle)
    baseline=[x for x in r['events'] if x['case']=='before']
    assert len(baseline)==3 and all('13131426197' in x['place'] for x in baseline)


def test_response_changes_only_declared_merge_exceptions():
    declared={frozenset((tuple(a),tuple(b))) for a,b in PAIRS}
    for c in ('two','flare'):
        r=json.loads((HERE/f'evidence/{c}_yielding.json').read_text())
        assert len(r['differences'])==2
        assert all(frozenset((tuple(d['link']),tuple(d['other']))) in declared for d in r['differences'])


def test_fcd_metrics_track_queues_and_continuous_stuck(tmp_path):
    import gzip
    from round3 import observations
    p=tmp_path/'trace.xml.gz'
    with gzip.open(p,'wt') as f:
        f.write('<fcd-export>')
        for t in range(301):
            f.write(f'<timestep time="{t}"><vehicle id="a" lane="road_0" speed="0"/></timestep>')
        f.write('</fcd-export>')
    r=observations(p)
    assert r['stuck_cars']==1 and r['queues']['road']=={'mean':1.0,'maximum':1}


def test_handover_needs_both_demands_and_never_ranks_by_delay():
    from handover import passing_cases
    rows=[dict(demand='D_s42',case='two',passed=True),dict(demand='N_s42',case='two',passed=False),
          dict(demand='D_s42',case='flare',passed=True),dict(demand='N_s42',case='flare',passed=True)]
    assert passing_cases(rows)==['flare']
    rows[1]['passed']=True
    assert passing_cases(rows)==['two','flare']


def test_full_run_grid_and_empirical_collision_gate():
    rows=[json.loads(f.read_text()) for f in (HERE/'evidence/round3_runs').glob('*.json')]
    assert len(rows)==50
    summary=json.loads((HERE/'evidence/round3_verdict.json').read_text())['summary']
    for demand in ('D_s42','N_s42'):
        extra=[r for r in rows if r['demand']==demand and r['seed']>=42021]
        assert len(extra)==10
        limit=max(len(r['collisions']) for r in extra)
        for s in [r for r in summary if r['demand']==demand]:
            assert s['baseline_limit']==limit
            assert s['passed']==(s['merge_collision_total']==0 and s['collision_total']<=limit)
    from handover import passing_cases
    assert passing_cases(summary)==[]


def test_all_approach_queues_and_spreads_are_present():
    import csv
    with (HERE/'evidence/round3_queues.csv').open() as f:rows=list(csv.DictReader(f))
    assert len(rows)==440
    assert sum(r['case']=='flare' for r in rows)==148
    for r in rows:
        assert 0<=float(r['mean_min'])<=float(r['mean_max'])
        assert 0<=float(r['maximum_min'])<=float(r['maximum_max'])
        assert float(r['mean_max'])<=float(r['maximum_max'])
