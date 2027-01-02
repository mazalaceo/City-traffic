"""Serial restartable learned-visit SOFTWARE TEST matrix; no outcome tuning."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import time
import xml.etree.ElementTree as ET
from common import DATA, EVIDENCE, HERE, WORK, digest, elements, save, settings
from demand import FAMILIES
from measure import collision_metrics, overlap_metrics, schedule, trip_metrics
from runtime import SUMO, run


def fingerprint(net, routes, options):
    files = [HERE / name for name in ('runner.py', 'measure.py', 'probe.cpp', 'common.py',
                                     'demand.py', 'runtime.py', 'PLAN.md')]
    files += [HERE.parents[1] / 'checks/overlaps.py', WORK / 'probe']
    return dict(net=digest(net, True), routes=digest(routes), options=options,
                code={p.name: digest(p) for p in files})


def monitors(report):
    lanes = {}
    for e in elements(EVIDENCE / (report + '.net.xml.gz')):
        if e.tag == 'edge':
            for lane in e.findall('lane'):
                lanes[lane.get('id')] = ('near', e.get('id'))
    for path in sorted(EVIDENCE.glob(report + '*_patch.json')):
        descriptor = json.loads(path.read_text())
        for t in descriptor.get('geometry', {}).get('turns', []):
            lid = t['from'] + '_' + t['fromLane']
            lanes[lid] = 'in', t['from']
    return ''.join(f'{kind} {lid} {edge}\n' for lid, (kind, edge) in lanes.items())


def one(site, family, offset, kind):
    report = site['report']
    key = f'{report if kind == "none" else site["id"]}_{family}_k{offset}_{kind}'
    result_path = WORK / 'runs' / (key + '.json')
    net = EVIDENCE / (report + '.net.xml.gz') if kind == 'none' else WORK / (site['id'] + '_' + kind + '.net.xml.gz')
    routes = WORK / 'demand' / (report + '_' + family + '.rou.xml')
    meta = json.loads(routes.with_suffix('.json').read_text())
    options = dict(meta['source_options'])
    options.update(seed=str(int(options['seed']) + offset), threads='1',
                   **{'collision.check-junctions': 'true', 'collision.action': 'warn'})
    fp = fingerprint(net, routes, options)
    if result_path.exists():
        old = json.loads(result_path.read_text())
        if old['fingerprint'] != fp:
            raise ValueError('Stale result ' + key)
        return old
    folder = WORK / 'current'
    folder.mkdir(exist_ok=True)
    (folder / 'lanes.txt').write_text(monitors(report))
    (folder / 'city').unlink(missing_ok=True)
    source = DATA / 'learned' / family / 'day_020'
    additional = ET.parse(source / 'measure.add.xml')
    for e in additional.getroot():
        if 'file' in e.attrib:
            e.set('file', os.devnull)
    additional.write(folder / 'measure.add.xml', encoding='utf-8')
    command = [WORK / 'probe', folder, options['end'], SUMO, '-n', net, '-r', routes,
               '--additional-files', folder / 'measure.add.xml',
               '--tripinfo-output', folder / 'tripinfo.xml', '--log', folder / 'sumo.log',
               '--collision-output', folder / 'collisions.xml']
    for k, value in options.items():
        command += ['--' + k, value]
    # Exit-time writing without a route output has no effect on traffic.
    if any(k.startswith('vehroute-output.') for k in options):
        command += ['--vehroute-output', os.devnull]
    for name in ('tripinfo.xml', 'sumo.log', 'probe.json', 'positions.gz', 'collisions.xml'):
        (folder / name).unlink(missing_ok=True)
    execution = run(command, folder, key)
    if execution['returncode'] != 0:
        save(result_path.with_suffix('.failed.json'), dict(key=key, execution=execution, fingerprint=fp))
        raise RuntimeError('Run failed: ' + key + '; see work/current/console.txt')
    cars = schedule(routes)
    metrics = trip_metrics(folder / 'tripinfo.xml', cars, float(options['end']))
    probe = json.loads((folder / 'probe.json').read_text())
    begun = time.monotonic()
    overlaps = overlap_metrics(folder / 'positions.gz', net, cars)
    collisions = collision_metrics(folder / 'collisions.xml', cars)
    if overlaps['samples'] != probe['samples'] or probe['samples'] != int(float(options['end'])):
        raise ValueError('Incomplete one-second observation coverage')
    if probe['lifts']:
        metrics['eventual_delay_upper_s'] = None
    result = dict(status='VERIFIED SOFTWARE TEST; no exam passed', key=key, scope='cut',
                  site=site['id'] if kind != 'none' else report, report=report, family=family, day=20,
                  seed=options['seed'], seed_offset=offset, case=kind, fingerprint=fp, execution=execution,
                  measurement_seconds=round(time.monotonic()-begun, 3), metrics=metrics, probe=probe,
                  overlaps=overlaps, collisions=collisions,
                  source=dict(routes=meta['source_routes_sha256'], vehroute=meta['source_vehroute_sha256'],
                              unreached_boundaries=sum(meta['unreached_boundaries'].values()),
                              one_edge_visits=meta['one_edge_visits']),
                  trip_output_sha256=digest(folder / 'tripinfo.xml'),
                  collision_output_sha256=digest(folder / 'collisions.xml'))
    save(result_path, result)
    print(key, 'SOFTWARE TEST', execution['elapsed_s'], 's +', result['measurement_seconds'], 's measurement',
          metrics['scheduled'], 'visits; enter wait', metrics['waiting_to_enter_mean_per_scheduled_s'],
          'road delay', metrics['delay_on_road_mean_per_scheduled_s'],
          'collisions', len(collisions), 'overlap streams', len(overlaps['recorded']), flush=True)
    for name in ('tripinfo.xml', 'sumo.log', 'probe.json', 'positions.gz', 'collisions.xml', 'console.txt', 'clock.csv'):
        (folder / name).unlink(missing_ok=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sites', nargs='+')
    parser.add_argument('--max-new', type=int)
    args = parser.parse_args()
    count = 0
    with (WORK / 'matrix.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for site in json.loads((EVIDENCE / 'sites.json').read_text()):
            if args.sites and site['id'] not in args.sites:
                continue
            gates_path = EVIDENCE / (site['id'] + '_gates.json')
            if not gates_path.exists():
                print(site['id'], 'STRUCTURAL REJECTION; no demand simulation', flush=True)
                continue
            gates = json.loads(gates_path.read_text())['cases']
            cases = [c for c in ('none', 'rule', 'alternative') if gates.get(c, {}).get('passed')]
            if 'none' not in cases:
                raise ValueError('No passing baseline path gate')
            for family in FAMILIES:
                for offset in range(5):
                    for kind in cases:
                        key = f'{site["report"] if kind == "none" else site["id"]}_{family}_k{offset}_{kind}'
                        exists = (WORK / 'runs' / (key + '.json')).exists()
                        if not exists and args.max_new is not None and count >= args.max_new:
                            return
                        one(site, family, offset, kind)
                        count += not exists
        print('Requested local matrix complete; SOFTWARE TEST only.', flush=True)


if __name__ == '__main__':
    main()
