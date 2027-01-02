"""VERIFIED input/code, coverage, storage and safety audit without new runs."""
import json
from pathlib import Path
from common import EVIDENCE, HERE, NET, WORK, digest, save
from runner import fingerprint
from demand import FAMILIES


def main():
    admission = json.loads((EVIDENCE / 'admission.json').read_text())
    if not admission['local_matrix_complete']:
        raise ValueError('Incomplete local matrix')
    for name, expected in admission['postprocessing_code'].items():
        if digest(HERE / name) != expected:
            raise ValueError('Changed postprocessing code: ' + name)
    for name, expected in admission['evidence_hashes'].items():
        if digest(EVIDENCE / name) != expected:
            raise ValueError('Changed compact evidence: ' + name)
    service = json.loads((EVIDENCE / 'service_regression.json').read_text())
    if (not service['passed'] or service['probe_sha256'] != digest(WORK / 'probe') or
            service['source_sha256'] != digest(HERE / 'probe.cpp') or
            service['net_sha256'] != digest(EVIDENCE / 'R28.net.xml.gz', True)):
        raise ValueError('Missing or stale consecutive-movement regression')
    actual = set()
    failures = []
    maximum_run = 0.0
    for path in sorted((WORK / 'runs').glob('*.json')):
        if path.name.endswith('.failed.json'):
            continue
        r = json.loads(path.read_text())
        report, site, case = r['report'], r['site'], r['case']
        routes = WORK / 'demand' / (report + '_' + r['family'] + '.rou.xml')
        net = EVIDENCE / (report + '.net.xml.gz') if case == 'none' else WORK / (site + '_' + case + '.net.xml.gz')
        if r['fingerprint'] != fingerprint(net, routes, r['fingerprint']['options']):
            failures.append(r['key'] + ': stale inputs/code')
        if r['execution']['returncode'] or r['execution']['timed_out'] or r['execution']['available_mb'] < 4000:
            failures.append(r['key'] + ': run resource/exit gate failed')
        if r['execution']['elapsed_s'] + r['measurement_seconds'] > 1200:
            failures.append(r['key'] + ': simulation plus measurement exceeded 20 minutes')
        if r['execution']['elapsed_s'] > 1190:
            failures.append(r['key'] + ': run exceeded ceiling')
        if r['overlaps']['samples'] != 5399 or r['probe']['samples'] != 5399:
            failures.append(r['key'] + ': missing one-second samples')
        m = r['metrics']
        if m.get('finished', 0) + m.get('unfinished_on_road', 0) + m.get('never_entered', 0) != m['scheduled']:
            failures.append(r['key'] + ': scheduled cars unaccounted')
        actual.add(r['key'])
        maximum_run = max(maximum_run, r['execution']['elapsed_s'])
    exact = json.loads((EVIDENCE / 'exact_paths.json').read_text())
    required = set()
    for site in json.loads((EVIDENCE / 'sites.json').read_text()):
        gates_path = EVIDENCE / (site['id'] + '_gates.json')
        if not gates_path.exists():
            raise ValueError('Missing isolated gates: ' + site['id'])
        gates = json.loads(gates_path.read_text())
        for name, expected in gates['fingerprint'].items():
            if name == 'source':
                got = digest(EVIDENCE / (site['report'] + '.net.xml.gz'), True)
            else:
                path = WORK / name if name in ('probe', 'isolate') else EVIDENCE / name if name.endswith('_patch.json') else HERE / name
                got = digest(path)
            if got != expected:
                failures.append(site['id'] + ': stale isolated gate ' + name)
        for kind, c in gates['cases'].items():
            if not c['passed']:
                continue
            net = EVIDENCE / (site['report'] + '.net.xml.gz') if kind == 'none' else WORK / (site['id'] + '_' + kind + '.net.xml.gz')
            strict = exact.get(site['id']+'_'+kind,{})
            if not strict.get('passed') or strict['fingerprint']['net'] != digest(net, True):
                failures.append(site['id'] + ': exact lane coverage missing/failed/stale ' + kind)
            else:
                fp = strict['fingerprint']
                for name,path in [('probe',WORK/'paths'),('code',HERE/'paths.py'),('source',HERE/'paths.cpp'),
                                  ('runtime',HERE/'runtime.py'),('common',HERE/'common.py')]:
                    if fp[name] != digest(path):
                        failures.append(site['id'] + ': stale exact lane recorder ' + name)
            if c['net_content_sha256'] != digest(net, True):
                failures.append(site['id'] + ': stale isolated network ' + kind)
            for family in FAMILIES:
                for k in range(5):
                    required.add(f'{site["report"] if kind == "none" else site["id"]}_{family}_k{k}_{kind}')
    missing = sorted(required - actual)
    failures += [key + ': missing required run' for key in missing]
    evidence_bytes = sum(p.stat().st_size for p in EVIDENCE.rglob('*') if p.is_file())
    total_bytes = sum(p.stat().st_size for p in HERE.rglob('*') if p.is_file())
    if evidence_bytes >= 2_000_000:
        failures.append('Evidence exceeds 2 MB')
    if total_bytes >= 400_000_000:
        failures.append('Owned files exceed 400 MB')
    result = dict(status='VERIFIED SOFTWARE TEST audit', passed=not failures, failures=failures,
                  required_runs=len(required), completed_runs=len(actual), maximum_run_s=maximum_run,
                  evidence_bytes=evidence_bytes, total_owned_bytes=total_bytes,
                  city_demand_runs=0 if not admission['admitted'] else 'See city_checks.json',
                  admitted=admission['admitted'], admission_sha256=digest(EVIDENCE / 'admission.json'), limitations='No street exam or full-demand test')
    save(EVIDENCE / 'verification.json', result)
    print('Audit', 'PASS' if result['passed'] else 'FAIL', len(actual), '/', len(required),
          'local runs;', evidence_bytes, 'evidence bytes;', total_bytes, 'owned bytes;',
          'maximum run', maximum_run, 'seconds')
    if failures:
        for failure in failures[:20]:
            print(failure)
        raise SystemExit(1)


if __name__ == '__main__':
    main()
