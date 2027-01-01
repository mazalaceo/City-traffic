"""Fixed-grid, replay, physical evidence and no-release checks; no SUMO calls."""
import csv
import gzip
import json
import pytest
from common import HERE
from local_handover import passing_cases,deliver


def test_entire_instrumented_grid_obeys_declared_collision_gate():
    rows=[json.loads(f.read_text()) for f in (HERE/'evidence/local_measured').glob('*.json')]
    seeds=list(range(42016,42021))+list(range(45016,45021))
    assert {(r['demand'],r['case'],r['seed']) for r in rows}=={(d,c,s) for d in ('D_s42','N_s42') for c in ('before','control','two','flare') for s in seeds}
    verdict=json.loads((HERE/'evidence/local_candidate_verdict.json').read_text())
    for group in verdict['groups']:
        reference=[r for r in rows if r['demand']==group['demand'] and r['case'] in ('before','control')]
        candidate=[r for r in rows if r['demand']==group['demand'] and r['case']==group['case'] and group['first_seed']<=r['seed']<group['first_seed']+5]
        limit=max(len(r['collisions']) for r in reference);total=sum(len(r['collisions']) for r in candidate);joining=sum(r['joining_collisions'] for r in candidate)
        assert group['limit']==limit and group['total']==total and group['joining']==joining
        assert group['passed']==(joining==0 and total<=limit)
    assert not passing_cases(verdict)


def test_replays_match_and_invalid_position_runs_stay_labelled():
    replay=json.loads((HERE/'evidence/local_replay_check.json').read_text())
    assert len(replay)==40 and all(r['same'] for r in replay)
    with gzip.open(HERE/'evidence/local_invalid_runs.json.gz','rt') as f:invalid=json.load(f)
    assert len(invalid)==50 and all('INVALID' in r['validity'] for r in invalid)
    fixed=json.loads((HERE/'evidence/local_positions.json').read_text())
    assert fixed['count']==35 and fixed['flare_count']==2
    assert all(abs(r['actual']+r['offset']-r['original'])<1e-5 for r in fixed['flare_rows'])
    assert all(abs(r['actual']+r['offset']-r['original'])<1e-5 for r in fixed['rows'])
    blocks=json.loads((HERE/'evidence/local_block_review.json').read_text())
    assert blocks['all_control_visits_finished']


def test_all_91_movements_and_all_approach_queue_spreads_are_explicit():
    with (HERE/'evidence/local_91_movements.csv').open() as f:rows=list(csv.DictReader(f))
    assert len(rows)==273
    for c in ('control','two','flare'):
        subset=[r for r in rows if r['case']==c]
        assert len(subset)==91 and all(r['preserved']=='True' for r in subset)
        assert sum(r['proof'].startswith('outside') for r in subset)==6
    with (HERE/'evidence/local_queues.csv').open() as f:queues=list(csv.DictReader(f))
    groups={}
    for r in queues:
        groups.setdefault((r['demand'],r['case'],r['first_seed']),set()).add(r['approach'])
        assert 0<=float(r['mean_min'])<=float(r['mean'])<=float(r['mean_max'])<=float(r['peak_max'])
    assert len(groups)==16 and all(s==next(iter(groups.values())) for s in groups.values())


def test_source_attributes_byte_proofs_and_tiny_priority_tests():
    boundary=json.loads((HERE/'evidence/local_boundary_proof.json').read_text())
    assert boundary['passed'] and all(r['geometry_error_m']<.0001 for r in boundary['rows'])
    data=json.loads((HERE/'evidence/local_preservation.json').read_text())
    for c in ('control','two','flare'):
        assert data[c]['attributes_preserved'] and data[c]['programmes_byte_identical']
    for c in ('two','flare'):
        proof=json.loads((HERE/f'evidence/local_{c}_bytes.json').read_text())
        assert proof['admitted'] and proof['independent_source']['sha256']==proof['independent_output']['sha256']
        with gzip.open(HERE/f'evidence/local_{c}_clearance.csv.gz','rt') as f:rows=list(csv.DictReader(f))
        assert all(r['explanation'] and not r['explanation'].endswith('inputs ') for r in rows if r['worse']=='True')
    tiny=json.loads((HERE/'evidence/local_tiny.json').read_text())
    assert len(tiny)==8 and all(r['passed'] and r['collisions']==0 and abs(r['delay']['0'])<.2 and r['delay']['1']>0 for r in tiny)


def test_handover_refuses_failed_drawings_without_creating_output(tmp_path):
    with pytest.raises(RuntimeError,match='Neither drawing passes'):
        deliver(tmp_path/'not-read.gz',tmp_path/'delivery')
    assert not (tmp_path/'delivery').exists()


def test_handover_requires_both_demands_and_seed_groups_and_never_ranks_delay():
    groups=[dict(case=c,demand=d,first_seed=s,passed=True) for c in ('two','flare') for d in ('D_s42','N_s42') for s in (42016,45016)]
    assert passing_cases(dict(groups=groups))==['two','flare']
    groups[-1]['passed']=False
    assert passing_cases(dict(groups=groups))==['two']
    assert passing_cases(dict(groups=groups[:1]))==[]
