"""VERIFIED consecutive monitored movements, using one car and a kept cut-out."""
import argparse
import json
import xml.etree.ElementTree as ET
from common import EVIDENCE, HERE, WORK, digest, elements, save
from measure import schedule, trip_metrics, collision_metrics
from runtime import SUMO, run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--old', action='store_true')
    args = parser.parse_args()
    turns = [t for path in EVIDENCE.glob('R28*_patch.json')
             for t in json.loads(path.read_text())['geometry']['turns']]
    choices = [(a, b) for a in turns for b in turns if a['to'] == b['from']
               and a['toLane'] == b['fromLane'] and a['from'] != b['to']]
    a, b = min(choices, key=lambda pair: (sum(t['dir'] != 's' for t in pair),
                                         pair[0]['from'], pair[1]['to']))
    edges = [a['from'], a['to'], b['to']]
    folder = WORK / ('old_service_test' if args.old else 'service_test')
    folder.mkdir(exist_ok=True)
    root = ET.Element('routes')
    vehicle = ET.SubElement(root, 'vehicle', id='one', depart='0', departLane=a['fromLane'])
    ET.SubElement(vehicle, 'route', edges=' '.join(edges))
    routes = folder / 'routes.xml'
    ET.ElementTree(root).write(routes, encoding='utf-8')
    net = EVIDENCE / 'R28.net.xml.gz'
    lanes = [(l.get('id'), e.get('id')) for e in elements(net) if e.tag == 'edge'
             and e.get('id') in edges[:2] for l in e.findall('lane')]
    (folder / 'lanes.txt').write_text(''.join(f'in {lane} {edge}\n' for lane, edge in lanes))
    probe = WORK / 'discharge_before_fix/probe' if args.old else WORK / 'probe'
    command = [probe, folder, '600', SUMO, '-n', net, '-r', routes, '--end', '600',
               '--threads', '1', '--no-step-log', 'true', '--time-to-teleport', '-1',
               '--collision.action', 'warn', '--collision.check-junctions', 'true',
               '--tripinfo-output', folder / 'tripinfo.xml', '--collision-output', folder / 'collisions.xml']
    execution = run(command, folder, 'old_service_regression' if args.old else 'service_regression')
    if execution['returncode'] != 0:
        raise ValueError('Service regression did not run')
    measured = json.loads((folder / 'probe.json').read_text())
    metrics = trip_metrics(folder / 'tripinfo.xml', schedule(routes), 600)
    expected = {x + '>' + y: 1 for x, y in zip(edges, edges[1:])}
    passed = (measured['service'] == expected and metrics.get('finished') == 1 and
              not measured['lifts'] and not collision_metrics(folder / 'collisions.xml', {}))
    result = dict(status='VERIFIED SOFTWARE TEST; no exam passed', passed=passed,
                  expected=expected, observed=measured['service'], execution=execution, metrics=metrics,
                  net_sha256=digest(net, True), probe_sha256=digest(probe),
                  source_sha256=digest(WORK / 'discharge_before_fix/probe.cpp' if args.old else HERE / 'probe.cpp'))
    save(folder / 'result.json' if args.old else EVIDENCE / 'service_regression.json', result)
    print('Consecutive movement regression:', 'PASS' if passed else 'FAIL',
          'expected', expected, 'observed', measured['service'], flush=True)
    if args.old:
        if passed:
            raise ValueError('Old recorder did not expose the expected regression')
    elif not passed:
        raise ValueError('Corrected recorder missed a movement')


if __name__ == '__main__':
    main()
