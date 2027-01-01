"""Independent small-record audit; does not run traffic or change any inputs."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
import study


def check_patch_scope(root, changes, case):
    """Check the permitted footprint without using the patch builder."""
    allowed = set()
    if case.startswith('ARROW_'):
        allowed.add(('tlLogic', study.TL))
    elif case.startswith('BAN_'):
        allowed.update({('tlLogic', study.TL), ('edge', ':1653176512_8'), ('junction', '1653176512')})
        for c in root.findall('connection'):
            if (c.get('from') == ':1653176512_8' or
                    (c.get('tl') == study.TL and int(c.get('linkIndex')) >= 8)):
                allowed.add(('connection', study.connection_key(c)))
    assert set(changes) == allowed, 'Patch changes an unrelated element or omits a required edit'
    if case.startswith('BAN_'):
        before = root.find("junction[@id='1653176512']")
        after = ET.fromstring(changes[('junction', '1653176512')])
        assert {k:v for k,v in before.attrib.items() if k != 'intLanes'} == {
            k:v for k,v in after.attrib.items() if k != 'intLanes'}
        assert after.get('intLanes').split() == [v for v in before.get('intLanes').split() if v != ':1653176512_8_0']
        old, new = before.findall('request'), after.findall('request')
        assert len(new) == len(old)-1 == 8
        for a,b in zip(old[:8],new):
            assert a.get('index') == b.get('index') and a.get('cont') == b.get('cont')
            for field in ('foes','response'):
                assert b.get(field) == a.get(field)[1:]


def isolation_records(build):
    runs = []
    for path in sorted((study.WORK / 'pytest').rglob('paths.csv')):
        net = path.parent.parent / 'net.xml'
        digest = study.checksum(net)
        case = next(c for c in study.CASES[:-1] if build['cases'][c]['local_sha256'] == digest)
        with path.open() as stream:
            rows = list(csv.DictReader(stream))
        assert len(rows) == len(study.Network(net).paths(study.NODES))
        assert all(r['entered'] == r['finished'] == '1' and r['lifts'] == r['collisions'] == '0'
                   and int(r['longest_stop_s']) < 300 for r in rows)
        runs.append(dict(case=case, seed=int(path.parent.name), trials=len(rows),
                         net_sha256=digest, results_sha256=study.checksum(path),
                         longest_stop_s=max(int(r['longest_stop_s']) for r in rows)))
    if runs:
        assert len(runs) == 12
        assert {(r['case'],r['seed']) for r in runs} == {(c,s) for c in study.CASES[:-1] for s in (42,7,1042)}
        result = dict(status='VERIFIED SOFTWARE TEST single-car paths', trials=sum(r['trials'] for r in runs),
                      all_entered_and_finished=True, lifts=0, collisions=0, runs=runs)
        study.save(study.EVIDENCE / 'isolation.json', result)
        print('VERIFIED isolated paths:', result['trials'], 'trials; all entered and finished; no lifts or collisions')


def audit(data):
    build = json.loads((study.EVIDENCE / 'build.json').read_text())
    assert study.checksum(data / 'v25p/working.net.xml.gz') == build['source_sha256']
    original = ET.parse(study.EVIDENCE / 'source.local.xml').getroot()
    for case in study.CASES:
        expected = study.patches(original, study.modify(original, case))
        stored = json.loads((study.EVIDENCE / (case + '.patch.json')).read_text())
        actual = {(row['key'][0], tuple(row['key'][1]) if row['key'][0] == 'connection' else row['key'][1]): row['text']
                  for row in stored['replacements']}
        check_patch_scope(original, actual, case)
        assert actual == expected, 'Saved patch contains an unrelated change'
        assert stored['source_sha256'] == build['source_sha256']
    records = [json.loads(p.read_text()) for pattern in ('city_*.json', 'local_*.json')
               for p in study.EVIDENCE.glob(pattern)]
    code = study.checksum(Path(study.__file__))
    grouped = defaultdict(dict)
    checks = Counter()
    source_hashes = {}
    for r in records:
        assert r['fingerprint']['code'] == code
        assert r['fingerprint']['net'] == build['cases'][r['case']][
            'city_sha256' if r['scope'] == 'city' else 'local_sha256']
        assert 0 < r['seconds'] < 1190
        assert r['available_mb'] >= 4000
        command = r['command']
        assert command[command.index('--threads')+1] == '1'
        assert int(command[command.index('--seed')+1]) == r['seed']
        assert float(command[command.index('--end')+1]) == r['fingerprint']['end']
        source, options = study.demand(data, r['track'], r['family'], r['day'])
        assert int(options['seed']) + r['offset'] == r['seed']
        assert float(command[command.index('--time-to-teleport')+1]) == float(options['time-to-teleport'])
        assert r['metrics']['scheduled'] == r['metrics']['entered'] + r['metrics']['outside']
        assert r['metrics']['scheduled'] == r['metrics']['finished'] + r['metrics']['unfinished']
        if r['scope'] == 'city':
            assert r['metrics']['scheduled'] == 26352
            route_file = source / 'routes.rou.xml'
            if route_file not in source_hashes:
                source_hashes[route_file] = study.checksum(route_file)
            assert r['fingerprint']['original'] == source_hashes[route_file]
            if not r['case'].startswith('BAN_'):
                assert r['fingerprint']['routes'] == source_hashes[route_file]
            assert any(c['check'] == 'city-wide position coverage' and c['status'] == 'INCONCLUSIVE'
                       for c in r['checks'])
            block = (r['track'], r['family'], r['day'], r['offset'])
            assert r['case'] not in grouped[block]
            grouped[block][r['case']] = r
        assert len(r['checks']) >= 7
        assert r['checks'][1]['check'] == 'accounting'
        assert r['checks'][1]['status'] == 'PASS'
        for group in ('city', 'junction', 'turners'):
            m = r['metrics'][group]
            assert m['n'] >= m['unfinished'] >= 0
            if m['n']:
                assert 0 <= m['delay_lower_s'] <= m['elapsed_lower_s']
            if m['unfinished'] or r['metrics']['lifts']:
                assert m['upper_unbounded']
        checks.update((c['check'], c['status']) for c in r['checks'])
    complete = 0
    for block, cases in grouped.items():
        complete += set(cases) == set(study.CASES[:-1])
        assert len({r['seed'] for r in cases.values()}) == 1
        assert len({r['fingerprint']['original'] for r in cases.values()}) == 1
        unchanged = [r for c, r in cases.items() if not c.startswith('BAN_')]
        assert len({r['fingerprint']['routes'] for r in unchanged}) == 1
    route_audits = [json.loads(p.read_text()) for p in study.EVIDENCE.glob('routes_*.json')]
    for r in route_audits:
        assert r['scheduled'] == 26352 and r['no_route'] == 0
        assert r['same_attributes_and_ends'] and r['unaffected_routes_identical']
        assert len(r['detour_m']) == r['affected']
    kept = sum(p.stat().st_size for p in study.EVIDENCE.rglob('*') if p.is_file())
    assert kept < 2_000_000
    for case in study.CASES:
        assert build['cases'][case]['outside_bytes_identical']
    result = dict(status='VERIFIED SOFTWARE TEST record audit', records=len(records), city_blocks=len(grouped),
                  complete_city_blocks=complete, all_blocks_complete=complete == len(grouped),
                  evidence_bytes=kept, route_mornings=len(route_audits),
                  unchanged_city_lift_replays=sum(r['baseline_lift_reproduction'] for r in records
                                                if r['scope'] == 'city' and r['case'] == 'PERMISSIVE'),
                  shared_checks=[dict(check=k[0], status=k[1], runs=v) for k,v in sorted(checks.items())])
    study.save(study.EVIDENCE / 'audit.json', result)
    isolation_records(build)
    print(json.dumps({k:v for k,v in result.items() if k != 'shared_checks'}, sort_keys=True))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, required=True)
    audit(parser.parse_args().data)
