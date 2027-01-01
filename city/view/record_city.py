"""Record the declared median D morning without changing traffic. SOFTWARE TEST."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
import xml.etree.ElementTree as ET

from export_learned import lifts, options, require, trip_rows

HERE = Path(__file__).resolve().parent
SUMO_HOME = Path('/usr/local/lib/python3.13/site-packages/sumo').resolve()    # follow a shortcut: the helper libraries lie beside the real folder


def digest(path):
    with path.open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest()


def save(path, value):
    temp = path.with_suffix(path.suffix + '.part')
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')
    temp.replace(path)


def selection(data):
    names = [f'day_{i:03}' for i in range(16, 21)]
    names += [f'chance{k}_{i}' for k in (1000, 2000) for i in range(16, 21)]
    rows = sorted((len(lifts(data / n / 'sumo.log')), n) for n in names)
    return dict(status='VERIFIED (source logs); SOFTWARE TEST', rule='CITY_PLAN.md',
                counts=rows, selected=rows[7][1], lifts=rows[7][0])


def compile_probe(out):
    target = out / 'city_probe'
    subprocess.run(['g++', '-O2', '-std=c++17', str(HERE / 'city_probe.cpp'),
                    '-I' + str(SUMO_HOME / 'include'), '-L' + str(SUMO_HOME / 'lib64'),
                    '-Wl,-rpath,' + str(SUMO_HOME / 'lib64'),
                    '-Wl,-rpath,' + str(SUMO_HOME.parent / 'sumo_data/.libs'),
                    '-Wl,--disable-new-dtags', '-lsumocpp', '-lz',
                    '-o', str(target)], check=True, timeout=60)
    return target


def lane_ids(net):
    with gzip.open(net) as source:
        for _, e in ET.iterparse(source):
            if e.tag == 'lane':
                yield e.get('id')
            if e.tag in ('edge', 'junction', 'connection', 'tlLogic'):
                e.clear()


def record(data, net, work):
    work.mkdir(parents=True, exist_ok=True)
    chosen = selection(data)
    save(work / 'selection.json', chosen)
    source = data / chosen['selected']
    day = int(chosen['selected'][-2:])
    routes = data / f'day_{day:03}' / 'routes.rou.xml'
    config = options(source / 'tripinfo.xml')
    known = {'net-file', 'route-files', 'begin', 'end', 'time-to-teleport', 'seed',
             'tripinfo-output', 'tripinfo-output.write-unfinished',
             'tripinfo-output.write-undeparted', 'log', 'no-step-log'}
    require({e.tag for section in config for e in section} <= known, 'unhandled source option')
    fingerprints = {str(p.name): digest(p) for p in
                    [net, routes, source / 'tripinfo.xml', source / 'sumo.log',
                     HERE / 'city_probe.cpp', HERE / 'city_queries.h', Path(__file__)]}
    complete = work / 'replay.json'
    if complete.exists():
        proof = json.loads(complete.read_text())
        require(proof['inputs'] == fingerprints, 'completed replay has different inputs')
        require(all(digest(work / name) == h for name, h in proof['outputs'].items()),
                'completed replay output changed')
        verify(source, work)
        print('VERIFIED cached replay: every trip and lift agrees', flush=True)
        return
    # An interrupted run is not a saved simulator state: restart from zero.
    ids = [e.get('id') for e in ET.parse(routes).getroot().findall('vehicle')]
    require(len(set(ids)) == len(ids) <= 26352, 'duplicate IDs or more than 30 percent demand')
    (work / 'ids.txt').write_text('\n'.join(ids) + '\n')
    (work / 'lanes.txt').write_text('\n'.join(lane_ids(net)) + '\n')
    probe = compile_probe(work)
    cmd = [str(probe), str(work), 'sumo', '-n', str(net), '-r', str(routes)]
    for section in config:
        for e in section:
            if section.tag not in ('input', 'output', 'report'):
                cmd += ['--' + e.tag, e.get('value')]
    cmd += ['--threads', '1', '--no-step-log', 'true', '--log', str(work / 'sumo.log'),
            '--tripinfo-output', str(work / 'tripinfo.xml'),
            '--tripinfo-output.write-unfinished', 'true',
            '--tripinfo-output.write-undeparted', 'true']
    memory = subprocess.run(['free', '-m'], capture_output=True, text=True, check=True).stdout
    print(memory, flush=True)
    require(int(next(l for l in memory.splitlines() if l.startswith('Mem:')).split()[-1]) >= 4000,
            'less than 4000 MB available')
    started = time.monotonic()
    with (work / 'console.txt').open('w') as console:
        subprocess.run(cmd, stdout=console, stderr=subprocess.STDOUT, check=True, timeout=1190,
                       env={**os.environ, 'OMP_NUM_THREADS': '1', 'OPENBLAS_NUM_THREADS': '1'})
    checked = verify(source, work)
    outputs = [p for p in work.iterdir() if p.name.startswith(('positions-', 'queries-'))]
    outputs += [work / n for n in ('tripinfo.xml', 'sumo.log', 'ids.txt', 'lanes.txt', 'interpolation.json')]
    proof = dict(status='VERIFIED SOFTWARE TEST', inputs=fingerprints,
                 outputs={p.name: digest(p) for p in outputs}, **checked,
                 seconds=round(time.monotonic() - started, 3),
                 command=['city_probe', 'WORK', 'sumo', 'source options retained; see source headers'])
    save(complete, proof)
    print(json.dumps({k:v for k,v in proof.items() if k not in ('inputs','outputs')}, indent=2), flush=True)


def verify(source, work):
    expected, actual = trip_rows(source / 'tripinfo.xml'), trip_rows(work / 'tripinfo.xml')
    require(actual == expected, 'FAIL: trip attributes differ')
    require(lifts(work / 'sumo.log') == lifts(source / 'sumo.log'), 'FAIL: ordered lifts differ')
    return dict(trips=len(actual), lifts=len(lifts(work / 'sumo.log')),
                all_trip_attributes_match=True, entire_lift_sequence_matches=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data', type=Path)
    parser.add_argument('net', type=Path)
    parser.add_argument('work', type=Path)
    args = parser.parse_args()
    record(args.data.resolve(), args.net.resolve(), args.work.resolve())
