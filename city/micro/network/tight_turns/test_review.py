"""Independent checks of aggregates and the fixed sample, not just file counts."""
import collections
import csv
import hashlib
import json
import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parent))
from inventory import HERE, digest

# The raw results (55 MB) are not in the repository; README.md says how to make them again.
needs_raw = pytest.mark.skipif(not (HERE/'runs').exists(), reason='raw results are not in the repository')


@needs_raw
def test_aggregates_match_every_saved_run():
    groups = collections.defaultdict(list)
    for path in (HERE/'runs').glob('*.json'):
        r = json.loads(path.read_text())
        groups[r['case'],r['mode'],r['control']].append(r)
    results = list(csv.DictReader(open(HERE/'results.csv')))
    assert len(results)==126
    for row in results:
        group = groups[int(row['case']),row['variant'],row['control']=='True']
        assert int(row['collision_events'])==sum(r['collision_count'] for r in group)
        assert int(row['body_overlap_runs'])==sum(r['overlap_frames']>0 for r in group)
        assert int(row['clear_observations'])==sum(r['clearance_s'] is not None for r in group)
        count = sum(r['scheduled'] for r in group)
        for field,raw in [('departDelay_mean_s','departDelay_sum_s'),('timeLoss_mean_s','timeLoss_sum_s')]:
            assert float(row[field])==round(sum(r[raw] for r in group)/count,6)
    gaps = list(csv.DictReader(open(HERE/'gap_results.csv')))
    assert len(gaps)==189
    for row in gaps:
        assert row['status'].startswith('SOFTWARE TEST')
        group = [r for r in groups[int(row['case']),row['variant'],False] if r['gap_s']==int(row['gap_s'])]
        count = sum(r['scheduled'] for r in group)
        assert len(group)==20
        assert int(row['collisions'])==sum(r['collision_count'] for r in group)
        for field,raw in [('departDelay_mean_s','departDelay_sum_s'),('timeLoss_mean_s','timeLoss_sum_s')]:
            assert float(row[field])==round(sum(r[raw] for r in group)/count,6)


@needs_raw
def test_sample_matches_registered_random_draw():
    rows = list(csv.DictReader(open(HERE/'inventory.csv')))
    candidates = [r for r in rows if r['kind']=='b' and int(r['edge_pair_uses'])>0]
    key = lambda r:tuple(r[k] for k in ('from_edge','to_edge','from_lane','to_lane'))
    actual = json.loads((HERE/'sample.json').read_text())
    assert [key(r) for r in actual[:20]]==[key(r) for r in random.Random(20270102).sample(candidates,20)]


@needs_raw
def test_fine_step_provenance_not_only_coverage():
    schema = json.loads((HERE/'schema_proof.json').read_text())
    for path in (HERE/'clearance_runs').glob('*.json'):
        r = json.loads(path.read_text())
        inputs = r['inputs']
        assert r['fingerprint']==hashlib.sha256(json.dumps(inputs,sort_keys=True).encode()).hexdigest()
        assert all(digest(HERE/p)==h for p,h in inputs['code_sha256'].items())
        assert inputs['map_sha256']==schema['maps']['12_base.net.xml']
        assert inputs['routes_sha256']==schema['routes'][f'12_{r["gap_s"]}_{r["control"]}']
