"""At most eight 30% city breakage SOFTWARE TESTS, never a benefit comparison."""
import json
import os
from pathlib import Path
import xml.etree.ElementTree as ET
from common import DATA, EVIDENCE, HERE, NET, WORK, digest, save, settings
from demand import FAMILIES
from bounds import road_upper
from measure import collision_metrics, schedule, trip_metrics
from patch import apply
from runner import fingerprint, monitors
from runtime import SUMO, run


def main():
    admission = json.loads((EVIDENCE / 'admission.json').read_text())
    if not admission['local_matrix_complete']:
        raise ValueError('Complete local comparisons first')
    admitted = admission['admitted']
    if not admitted:
        save(EVIDENCE / 'city_checks.json', dict(status='VERIFIED conditional city stage', complete=True,
             passed=None, admitted=[], city_demand_runs=0, reason='No light admitted; no city demand run started',
             conclusion='No city improvement or worsening inference is available'))
        print('City demand runs: 0; no admitted lights. No city comparison is claimed.')
        return
    base_record = json.loads((EVIDENCE / 'base.json').read_text())
    source_net = WORK / 'v25x.net.xml.gz' if base_record.get('matched') else NET
    patches = [json.loads((EVIDENCE / (sid + '_patch.json')).read_text())['rule']['patch'] for sid in admitted]
    rule_net = WORK / 'city_rule.net.xml.gz'
    proof = apply(source_net, rule_net, patches)
    results = []
    state_path = WORK / 'city_attempts.json'
    attempts = json.loads(state_path.read_text()) if state_path.exists() else []
    for family in FAMILIES:
        source = DATA / 'learned' / family / 'day_020'
        routes = source / 'routes.rou.xml'
        cars = schedule(routes)
        if len(cars) != 26352:
            raise ValueError('Require unchanged supplied 30% sample: 26352 cars')
        original = settings(source / 'tripinfo.xml')
        paths = {'net-file', 'route-files', 'additional-files', 'tripinfo-output', 'vehroute-output', 'log'}
        options = {k:v for k,v in original.items() if k not in paths}
        options.update(threads='1', **{'collision.check-junctions':'true', 'collision.action':'warn'})
        for kind, net in (('none', source_net), ('rule', rule_net)):
            key = family + '_' + kind
            out = WORK / 'city' / (key + '.json')
            fp = fingerprint(net, routes, options)
            fp['city.py'] = digest(Path(__file__))
            fp['bounds.py'] = digest(HERE / 'bounds.py')
            if out.exists():
                r = json.loads(out.read_text())
                if r['fingerprint'] != fp:
                    raise ValueError('Stale city result')
                results.append(r)
                continue
            if len(attempts) >= 8:
                raise ValueError('Eight city attempts used; cannot exceed the brief even after interruption')
            attempts.append(key)
            save(state_path, attempts)
            folder = WORK / 'city_current'
            folder.mkdir(exist_ok=True)
            (folder / 'city').unlink(missing_ok=True)
            trace = folder / 'positions.gz'
            trace.unlink(missing_ok=True)
            trace.symlink_to(os.devnull)
            reports = sorted({p['site']['report'] for p in
                              (json.loads((EVIDENCE / (sid + '_patch.json')).read_text()) for sid in admitted)})
            (folder / 'lanes.txt').write_text(''.join(monitors(report) for report in reports))
            additional = ET.parse(source / 'measure.add.xml')
            for e in additional.getroot():
                if 'file' in e.attrib:
                    e.set('file', os.devnull)
            additional.write(folder / 'measure.add.xml', encoding='utf-8')
            command = [WORK / 'probe', folder, options['end'], SUMO, '-n', net, '-r', routes,
                       '--additional-files', folder / 'measure.add.xml', '--tripinfo-output', folder / 'tripinfo.xml',
                       '--log', folder / 'sumo.log', '--collision-output', folder / 'collisions.xml',
                       '--vehroute-output', os.devnull]
            for k,v in options.items():
                command += ['--' + k, v]
            execution = run(command, folder, 'city_' + key)
            if execution['returncode']:
                raise RuntimeError('City run failed; attempt retained')
            metrics = trip_metrics(folder / 'tripinfo.xml', cars, float(options['end']))
            collisions = collision_metrics(folder / 'collisions.xml', cars)
            probe = json.loads((folder / 'probe.json').read_text())
            if probe['samples'] != int(float(options['end'])):
                raise ValueError('Incomplete city observation coverage')
            if probe['lifts']:
                metrics['eventual_delay_upper_s'] = None
            metrics['within_horizon_road_upper_s'] = road_upper(
                dict(metrics=metrics, probe=probe, fingerprint=fp), cars)
            r = dict(status='VERIFIED SOFTWARE TEST; four pairs cannot show better or worse',
                     key=key, family=family, case=kind, fingerprint=fp, execution=execution,
                     metrics=metrics, collisions=collisions, probe=probe)
            save(out, r)
            results.append(r)
            for name in ('positions.gz', 'tripinfo.xml', 'collisions.xml', 'sumo.log', 'console.txt', 'clock.csv'):
                (folder / name).unlink(missing_ok=True)
            print('City', key, 'finished', metrics.get('finished',0), 'of', metrics['scheduled'], flush=True)
    # New collision locations are breakage warnings, never delay-based rejection.
    pairs = []
    for family in FAMILIES:
        b, a = [next(r for r in results if r['family']==family and r['case']==c) for c in ('none','rule')]
        old = {(e['type'], e['lane']) for e in b['collisions']}
        new = sorted({(e['type'], e['lane']) for e in a['collisions']} - old)
        pairs.append(dict(family=family, new_collision_locations=new, passed=not new,
                          none=b['metrics'], rule=a['metrics']))
    save(EVIDENCE / 'city_checks.json', dict(status='VERIFIED SOFTWARE TEST breakage screen',
         admitted=admitted, complete=True, passed=all(p['passed'] for p in pairs),
         city_demand_runs=len(attempts), pairs=pairs, text_proof=proof,
         conclusion='Four paired seeds cannot establish improvement or worsening; full demand untested'))


if __name__ == '__main__':
    main()
