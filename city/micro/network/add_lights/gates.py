"""VERIFIED load, clock and one-car-per-movement SOFTWARE TEST gates."""
import csv
import json
import xml.etree.ElementTree as ET
from pathlib import Path
from common import EVIDENCE, WORK, digest, save
from runtime import SUMO, run, warnings


def isolated(site, g, kind, net):
    folder = WORK / 'gate_current'
    folder.mkdir(exist_ok=True)
    paths = folder / 'paths.txt'
    paths.write_text(''.join(f'm{t["index"]} {t["fromLane"]} {t["from"]} {t["to"]}\n' for t in g['turns']))
    execution = run([WORK / 'isolate', net, paths, folder, '42'], folder, site['id'] + '_' + kind + '_isolated')
    rows = list(csv.DictReader((folder / 'paths.csv').open())) if execution['returncode'] == 0 else []
    trips = {}
    if execution['returncode'] == 0:
        trips = {t.get('id'): t for t in ET.parse(folder / 'tripinfo.xml').getroot().findall('tripinfo')}
    for row in rows:
        trip = trips.get(row['id'])
        if trip is None:
            raise ValueError('Missing isolated delay record')
        row['waiting_to_enter_departDelay_s'] = float(trip.get('departDelay'))
        row['delay_on_road_timeLoss_s'] = float(trip.get('timeLoss'))
    good = (len(rows) == len(g['turns']) and all(r['entered'] == r['finished'] == '1' and
            r['lifts'] == r['collisions'] == '0' and float(r['longest_stop_s']) < 300 for r in rows))
    return dict(status='VERIFIED SOFTWARE TEST', passed=good, execution=execution,
                paths=rows, net_content_sha256=digest(net, True))


def clock(site, descriptor, kind, net):
    folder = WORK / 'clock_current'
    folder.mkdir(exist_ok=True)
    (folder / 'lanes.txt').write_text('')
    (folder / 'empty.rou.xml').write_text('<routes/>\n')
    command = [WORK / 'probe', folder, '400', SUMO, '-n', net, '-r', folder / 'empty.rou.xml',
               '--end', '400', '--threads', '1', '--no-step-log', 'true',
               '--log', folder / 'sumo.log', '--time-to-teleport', '-1']
    execution = run(command, folder, site['id'] + '_' + kind + '_clock')
    rows = list(csv.DictReader((folder / 'clock.csv').open())) if execution['returncode'] == 0 else []
    rows = [r for r in rows if r['controller'] == descriptor['geometry']['node']]
    phases = descriptor[kind]['patch']['programme']['phases']
    durations = {i: [] for i in range(len(phases))}
    states_ok = True
    for a, b in zip(rows[1:], rows[2:]):
        i = int(a['phase'])
        durations[i].append(float(b['time']) - float(a['time']))
        states_ok &= a['state'] == phases[i]['state']
    passed = states_ok and all(v and all(d == phases[i]['duration'] for d in v) for i, v in durations.items())
    return dict(status='VERIFIED SOFTWARE TEST', passed=passed, execution=execution, realised_durations=durations)


def main():
    for site in json.loads((EVIDENCE / 'sites.json').read_text()):
        descriptor = json.loads((EVIDENCE / (site['id'] + '_patch.json')).read_text())
        if 'geometry' not in descriptor:
            continue
        g = descriptor['geometry']
        source = EVIDENCE / (site['report'] + '.net.xml.gz')
        result_path = EVIDENCE / (site['id'] + '_gates.json')
        fingerprint = {p.name: digest(p) for p in [Path(__file__), WORK / 'probe', WORK / 'isolate',
                       EVIDENCE / (site['id'] + '_patch.json'), Path(__file__).with_name('runtime.py'),
                       Path(__file__).with_name('PLAN.md')]}
        fingerprint['source'] = digest(source, True)
        result = json.loads(result_path.read_text()) if result_path.exists() else dict(
            status='VERIFIED SOFTWARE TEST', site=site['id'], cases={}, fingerprint=fingerprint)
        if result['fingerprint'] != fingerprint:
            raise ValueError('Stale gates; preserve previous evidence before an explicit rerun')
        baseline_warnings = None
        for kind in ('none', 'rule', 'alternative'):
            if kind != 'none' and not descriptor.get(kind, {}).get('passed'):
                continue
            net = source if kind == 'none' else WORK / (site['id'] + '_' + kind + '.net.xml.gz')
            cached = result['cases'].get(kind)
            if cached is not None:
                if cached['net_content_sha256'] != digest(net, True):
                    raise ValueError('Stale gate network')
                if kind == 'none':
                    from collections import Counter
                    baseline_warnings = Counter(cached['warnings'])
                print(site['id'], kind, 'CACHED', 'PASS' if cached['passed'] else 'FAIL', flush=True)
                continue
            folder = WORK / 'load_current'
            execution = run([SUMO, '-n', net, '--end', '0', '--threads', '1', '--no-step-log', 'true',
                             '--log', folder / 'sumo.log'], folder, site['id'] + '_' + kind + '_load')
            w = warnings(folder / 'console.txt')
            if kind == 'none':
                baseline_warnings = w
            extra = dict(w - baseline_warnings)
            isolated_result = isolated(site, g, kind, net)
            measured_clock = clock(site, descriptor, kind, net) if kind != 'none' else None
            passed = (execution['returncode'] == 0 and not extra and isolated_result['passed'] and
                      (measured_clock is None or measured_clock['passed']))
            result['cases'][kind] = dict(passed=passed, load=execution, new_load_warnings=extra,
                 warnings=dict(w), isolated=isolated_result, clock=measured_clock,
                 net_content_sha256=digest(net, True))
            save(EVIDENCE / (site['id'] + '_gates.json'), result)
            print(site['id'], kind, 'PASS' if passed else 'FAIL', 'paths',
                  sum(r['finished'] == '1' for r in isolated_result['paths']), '/', len(g['turns']),
                  'new warnings', len(extra), flush=True)


if __name__ == '__main__':
    main()
