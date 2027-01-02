"""Check coverage and provenance, including failures that must remain failures."""
import csv
import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parent))
from inventory import HERE, digest
from run_tests import one, routes

# The raw results (55 MB) are not in the repository; README.md says how to make them again.
needs_raw = pytest.mark.skipif(not (HERE/'runs').exists(), reason='raw results are not in the repository')


@needs_raw
def test_complete_saved_grid_and_unchanged_inputs(tmp_path):
    records = json.loads((HERE/'laboratories.json').read_text())
    files = sorted((HERE/'runs').glob('*.json'))
    assert len(files) == 7560
    expected = {(c,m,g,s,k) for c in range(21) for m in ('base','move','before')
                for g in (2,4,8) for s in range(61001,61021) for k in (True,False)}
    code = {p:digest(HERE/p) for p in ('inventory.py','laboratory.py','run_tests.py')}
    schema = json.loads((HERE/'schema_proof.json').read_text())
    seen = set()
    hashes = {}
    for path in files:
        r = json.loads(path.read_text())
        key = r['case'],r['mode'],r['gap_s'],r['seed'],r['control']
        assert key not in seen
        seen.add(key)
        assert r['inputs']['code_sha256'] == code
        assert r['inputs']['map_sha256'] == records[r['case']]['variants'][r['mode']]['sha256']
        route_key = r['case'],r['gap_s'],r['control']
        if route_key not in hashes:
            row = records[r['case']]
            p = tmp_path/'routes.xml'
            routes(p,row['row'],row['through'],r['gap_s'],r['control'])
            hashes[route_key] = digest(p)
        assert r['inputs']['routes_sha256'] == hashes[route_key]
        assert schema['maps'][records[r['case']]['variants'][r['mode']]['file']] == r['inputs']['map_sha256']
        assert schema['routes'][f'{r["case"]}_{r["gap_s"]}_{r["control"]}'] == r['inputs']['routes_sha256']
        for option in ('--xml-validation','--xml-validation.net','--xml-validation.routes'):
            command = r['inputs']['command']
            assert command[command.index(option)+1] == 'local'
        assert r['fingerprint'] == hashlib.sha256(json.dumps(r['inputs'],sort_keys=True).encode()).hexdigest()
        assert r['available_memory_mb'] >= 4000 and r['wall_s'] < 1200
        assert 'teleporting' not in r['sumo_stderr'].lower()
        if r['control']:
            assert r['collision_count'] == 0
            assert r['finished'] == r['scheduled']
        assert r['pass'] == (r['collision_count']==0 and r['finished']==r['scheduled'] and
                             r['overlap_frames']==0 and r['stopped_intrusion_frames']==0)
    assert seen == expected


def test_stale_saved_run_is_rejected_before_simulation(tmp_path):
    record = json.loads((HERE/'laboratories.json').read_text())[0]
    target = tmp_path/'saved.json'
    original = '{"fingerprint":"stale"}\n'
    target.write_text(original)
    with pytest.raises(ValueError,match='refusing stale result'):
        one(record,'base',2,61001,True,tmp_path,target)
    assert target.read_text() == original


@needs_raw
def test_exposure_table_is_sorted_and_keeps_unknowns():
    rows = list(csv.DictReader(open(HERE/'main_street_exposures.csv')))
    assert len(rows) == 1657
    assert [int(r['edge_pair_uses']) for r in rows] == sorted((int(r['edge_pair_uses']) for r in rows),reverse=True)
    assert all(r['street_permission']=='UNKNOWN' for r in rows)
    assert all(r['simulation_collision'].startswith('UNKNOWN') for r in rows)
    assert all((r['from_edge'],r['from_lane']) != (r['through_from'],r['through_from_lane']) for r in rows)
    assert any(r['junction']=='13912743044' and r['through_from']=='1526814849~1' for r in rows)


@needs_raw
def test_fine_step_clearance_is_separate_and_complete():
    rows = [json.loads(p.read_text()) for p in (HERE/'clearance_runs').glob('*.json')]
    assert len(rows)==120
    assert {(r['gap_s'],r['seed'],r['control']) for r in rows} == {
        (g,s,c) for g in (2,4,8) for s in range(61001,61021) for c in (True,False)}
    assert all(r['finished']==r['scheduled'] and r['step_s']==0.05 for r in rows)
    assert all(r['clearance_s'] is not None for r in rows if not r['control'])
    assert all(r['collision_count']==0 for r in rows if r['control'])
    assert all(r['available_memory_mb']>=4000 and r['wall_s']<1200 for r in rows)
    primary = [json.loads(p.read_text()) for p in (HERE/'runs').glob('12_base_*turn.json')]
    assert any(r['clearance_s'] is None for r in primary)
