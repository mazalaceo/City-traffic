"""Declared comparisons, repeatable from completed individual runs."""
import argparse
import csv
from decimal import Decimal, ROUND_HALF_UP
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

from counter import HERE, digest, execute, lifts, read_trip, save, sumo_command
sys.path.insert(0, str(HERE.parent.parent / 'compare'))
from measures import stands, teleport_windows

BIN = Path('/usr/local/lib/python3.13/site-packages/sumo/bin')
ROOT = HERE.relative_to(Path.cwd())


def build_tiny(folder):
    folder.mkdir(parents=True, exist_ok=True)
    nodes = ''.join(f'<node id="n{i}" x="{i*3}" y="0"/>' for i in range(13))
    nodes += '<node id="a" x="0" y="100"/><node id="b" x="200" y="100"/>'
    nodes += '<node id="c" x="0" y="200"/><node id="d" x="100" y="200" type="traffic_light"/>'
    nodes += '<node id="f" x="200" y="200"/>'
    (folder / 'nodes.xml').write_text('<nodes>' + nodes + '</nodes>')
    edges = ''.join(f'<edge id="e{i}" from="n{i}" to="n{i+1}" speed="10"/>' for i in range(12))
    edges += '<edge id="twice" from="a" to="b" speed="10"/>'
    edges += '<edge id="red" from="c" to="d" speed="10"/><edge id="exit" from="d" to="f" speed="10"/>'
    (folder / 'edges.xml').write_text('<edges>' + edges + '</edges>')
    subprocess.run([str(BIN / 'netconvert'), '-n', str(folder / 'nodes.xml'), '-e', str(folder / 'edges.xml'),
                    '-o', str(folder / 'net.xml'), '--no-turnarounds', 'true', '--no-internal-links', 'true'],
                   capture_output=True, check=True, timeout=60)
    tree = ET.parse(folder / 'net.xml')
    for logic in tree.getroot().findall('tlLogic'):
        for phase in list(logic):
            logic.remove(phase)
        ET.SubElement(logic, 'phase', duration='10000', state='r')
    tree.write(folder / 'net.xml')
    cars = '<vType id="slow" length="1" minGap="1" maxSpeed="0.05" sigma="0" speedFactor="1"/>'
    cars += '<vType id="border" length="1" minGap="1" maxSpeed="0.1" sigma="0" speedFactor="1"/>'
    cars += '<vType id="normal" sigma="0" speedFactor="1"/>'
    cars += '<vehicle id="front" type="slow" depart="0" departPos="2.9" departSpeed="0.05"><route edges="e0 e1 e2 e3 e4 e5 e6 e7 e8 e9 e10 e11"/></vehicle>'
    cars += '<vehicle id="rear" type="slow" depart="0" departPos="1" departSpeed="0.05"><route edges="e0 e1 e2 e3 e4 e5 e6 e7 e8 e9 e10 e11"/></vehicle>'
    cars += '<vehicle id="twice" type="normal" depart="0"><route edges="twice"/><stop lane="twice_0" endPos="40" duration="310"/><stop lane="twice_0" endPos="100" duration="310"/></vehicle>'
    cars += '<vehicle id="held" type="normal" depart="0" departPos="150"><route edges="twice"/><stop lane="twice_0" endPos="180" duration="2000"/></vehicle>'
    cars += '<vehicle id="lift" type="normal" depart="0"><route edges="red exit"/></vehicle>'
    cars += '<vehicle id="boundary" type="border" depart="0" departSpeed="0.1"><route edges="e11"/></vehicle>'
    for i in range(45):
        cars += f'<vehicle id="outside{i}" type="slow" depart="1"><route edges="e0 e1 e2 e3 e4 e5 e6 e7 e8 e9 e10 e11"/></vehicle>'
    (folder / 'routes.xml').write_text('<routes>' + cars + '</routes>')
    return folder / 'net.xml', folder / 'routes.xml', 1501


def build_cutout(data, folder):
    folder.mkdir(parents=True, exist_ok=True)
    if (folder/'selection.json').exists():
        return folder/'net.xml', folder/'routes.xml', 5399
    source = data / 'v25p/working.net.xml.gz'
    with gzip.open(source, 'rb') as stream:
        for _, item in ET.iterparse(stream):
            if item.tag == 'junction' and item.get('id') == '1241686782':
                x, y = float(item.get('x')), float(item.get('y'))
                break
        else:
            raise ValueError('cut-out junction not found')
    boundary = ','.join(str(v) for v in (x-500, y-500, x+500, y+500))
    subprocess.run([str(BIN / 'netconvert'), '-s', str(source), '--keep-edges.in-boundary', boundary,
                    '-o', str(folder / 'net.xml')], capture_output=True, check=True, timeout=120)
    edges = {item.get('id') for item in ET.parse(folder / 'net.xml').getroot().findall('edge')}
    count = 0
    with open(folder / 'routes.xml', 'w') as out:
        out.write('<routes>\n')
        for _, item in ET.iterparse(data / 'learned/D_s42/day_016/routes.rou.xml'):
            if item.tag == 'vType':
                out.write(ET.tostring(item, encoding='unicode'))
            if item.tag != 'vehicle':
                continue
            route = item.find('route').get('edges').split()
            positions = [i for i, edge in enumerate(route) if edge in edges]
            if positions:
                first = positions[0]
                last = first
                while last + 1 < len(route) and route[last+1] in edges:
                    last += 1
                item.find('route').set('edges', ' '.join(route[first:last+1]))
                out.write(ET.tostring(item, encoding='unicode'))
                count += 1
            item.clear()
        out.write('</routes>\n')
    save(folder / 'selection.json', dict(status='ASSUMED cut-out geometry and entry times',
                                       source='D_s42/day_016; first contiguous local passage per touching car',
                                       vehicles=count, boundary=boundary))
    return folder / 'net.xml', folder / 'routes.xml', 5399


def xml_input(path):
    path = Path(path)
    if not path.exists():
        path = Path(str(path) + '.gz')
    return gzip.open(path,'rb') if str(path).endswith('.gz') else path.open('rb')


def output_digest(path):
    path = Path(path)
    if path.exists():
        return digest(path)
    with gzip.open(str(path)+'.gz','rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def attributes(path, tag):
    with xml_input(path) as stream:
        return _attributes(stream,tag)


def _attributes(stream,tag):
    result = {}
    for _, item in ET.iterparse(stream):
        if item.tag == tag:
            row = dict(item.attrib)
            row.pop('devices', None)
            if row['id'] in result:
                raise ValueError('duplicate XML vehicle ID')
            result[row['id']] = row
            item.clear()
    return result


def equal_trips(left, right, source_precision=False):
    """Precision 17 changes print decimals, so compare at the source's precision 2."""
    a, b = attributes(left, 'tripinfo'), attributes(right, 'tripinfo')
    if a.keys() != b.keys():
        raise AssertionError('trip IDs differ')
    for car in a:
        if a[car].keys() != b[car].keys():
            raise AssertionError(f'trip attributes differ: {car}')
        for key in a[car]:
            x, y = a[car][key], b[car][key]
            try:
                if source_precision and key == 'timeLoss':
                    # SUMO time strings round milliseconds half up.
                    same = Decimal(x) == Decimal(y).quantize(Decimal('.01'),rounding=ROUND_HALF_UP)
                elif source_precision and key not in ('depart','arrival','duration','departDelay','waitingTime','stopTime'):
                    same = float(x) == round(float(y),2)
                else:
                    same = float(x) == float(y)
            except ValueError:
                same = x == y
            if not same:
                raise AssertionError(f'trip differs: {car} {key} {x} {y}')
    return len(a)


def equal_routes(left, right):
    def rows(path):
        result = {}
        with xml_input(path) as stream:
            context = ET.iterparse(stream)
            for _, item in context:
                if item.tag == 'vehicle':
                    route = item.findall('route')[-1]
                    if item.get('id') in result:
                        raise ValueError('duplicate XML route vehicle ID')
                    result[item.get('id')] = (route.get('edges'), tuple(float(t) for t in route.get('exitTimes', '').split()))
                    item.clear()
        return result
    if rows(left) != rows(right):
        raise AssertionError('routes or exit times differ')


def full_intervals(path, trip, text, end):
    """Independent, intentionally simple full-trace interval reader for tiny cases."""
    teleports = teleport_windows(text, end)
    active, events = {}, []
    def close(car, at, why):
        s = active.pop(car)
        if s['end'] - s['start'] >= 300:
            events.append(dict(car=car, **s, closed_at=at, ended_by=why))
    with gzip.open(path, 'rb') as stream:
        for _, frame in ET.iterparse(stream):
            if frame.tag != 'timestep':
                continue
            t = float(frame.get('time'))
            for car in list(active):
                if any(start == t for start, _ in teleports.get(car, [])):
                    close(car, t, 'lifted')
            present = set()
            for item in frame:
                car, speed = item.get('id'), float(item.get('speed'))
                present.add(car)
                if speed >= .1:
                    if car in active:
                        close(car, t, 'drove on')
                else:
                    road = item.get('lane').rsplit('_', 1)[0]
                    if car not in active:
                        active[car] = dict(start=t, end=t, road_start=road, road_end=road)
                    active[car].update(end=t, road_end=road)
            for car in list(active.keys() - present):
                close(car, t, 'drove on' if float(trip[car]['arrival']) == t else 'removed')
            frame.clear()
    for car in list(active):
        close(car, end, 'end of window')
    return sorted(events, key=lambda r: (r['car'], r['start']))


def run_case(name, net, routes, end, seed, lift, output, source=None):
    output.mkdir(parents=True, exist_ok=True)
    fingerprint = dict(net=digest(net), routes=digest(routes), end=end, seed=seed, lift=lift,
                       code={p.name:digest(p) for p in (HERE/'counter.py', HERE/'probe.cpp', HERE/'stand_probe')})
    # All new methods use precision 17; source comparison uses saved precision.
    for method in ('plain', 'pipe', 'libsumo'):
        folder = output / method
        folder.mkdir(exist_ok=True)
        prior = folder / 'result.json'
        if prior.exists():
            saved = json.loads(prior.read_text())
            recorded = saved.get('inputs')
            if recorded is None and (folder/'inputs.json').exists():
                recorded = json.loads((folder/'inputs.json').read_text())
            if recorded is not None:
                recorded = dict(recorded, code={k:v for k,v in recorded['code'].items() if k != 'validate.py'})
            if recorded != fingerprint:
                raise ValueError('inputs changed; use a fresh output directory')
            for file, expected in saved['outputs'].items():
                if output_digest(folder / file) != expected:
                    raise ValueError('completed output changed')
            if method == 'plain' and saved.get('stand300') is not None:
                saved.update(stand300=None, stand_events=None, stand300_ids=None)
                save(prior,saved)
            print(name, method, 'resumed', flush=True)
            continue
        command = sumo_command(net, routes, folder, 0, end, 300, seed, lift)
        command += ['--precision', '17']
        if name == 'tiny' and method == 'plain':
            command += ['--fcd-output', str(folder / 'fcd.xml.gz')]
        save(folder/'inputs.json', fingerprint)
        result = execute(command, folder, 0, end, method)
        for file in ('vehroute.xml','fcd.xml.gz','command.json'):
            if (folder/file).exists():
                result['outputs'][file] = digest(folder/file)
        if name == 'city':
            result['discarded_edges_sha256'] = digest(folder/'edges.xml')
            (folder/'edges.xml').unlink()
        if method == 'plain':
            result.update(stand300=None, stand_events=None, stand300_ids=None)
        result['inputs'] = fingerprint
        save(prior, result)
        print(name, method, result['seconds'], 'seconds;', result['stand300'], 'stand cars;', result['lifts'], 'lifts', flush=True)
    baseline = output / 'plain'
    for method in ('pipe', 'libsumo'):
        folder = output / method
        n = equal_trips(baseline/'tripinfo.xml', folder/'tripinfo.xml')
        equal_routes(baseline/'vehroute.xml', folder/'vehroute.xml')
        if lifts(baseline/'sumo.log') != lifts(folder/'sumo.log'):
            raise AssertionError('lift events differ')
    a = (output/'pipe/stands.jsonl').read_text()
    b = (output/'libsumo/stands.jsonl').read_text()
    if a != b:
        raise AssertionError('pipe/libsumo stand intervals differ')
    if source:
        equal_trips(source/'tripinfo.xml', baseline/'tripinfo.xml', source_precision=True)
        equal_routes(source/'vehroute.xml', baseline/'vehroute.xml')
        if lifts(source/'sumo.log') != lifts(baseline/'sumo.log'):
            raise AssertionError('source lifts differ')
    extra = {}
    if name == 'tiny':
        trip = read_trip(baseline/'tripinfo.xml')
        text = (baseline/'sumo.log').read_text()
        ids = stands(baseline/'fcd.xml.gz', {k:dict(depart=float(v['depart']), arrival=float(v['arrival']))
                                          for k,v in trip.items()}, 0, end, 1, teleport_windows(text, end))
        events = full_intervals(baseline/'fcd.xml.gz', trip, text, end)
        actual = [json.loads(line) for line in b.splitlines()]
        if events != actual or ids != {r['car'] for r in actual}:
            raise AssertionError('full-recording cross-check failed')
        twice = [r for r in actual if r['car'] == 'twice']
        assert len(twice) == 2 and all(r['ended_by'] == 'drove on' for r in twice)
        assert 'boundary' not in ids
        assert 'lift' not in ids and float(trip['lift']['waitingTime']) > 300
        with (output/'libsumo/spans.tsv.waiting.tsv').open() as stream:
            proof = list(csv.reader(stream,delimiter='\t'))
        assert any(row[0]=='held' and float(row[1])-float(row[2])==300
                   and float(row[-1])==0 for row in proof)
        assert any(r['ended_by'] == 'lifted' for r in actual)
        assert any(r['ended_by'] == 'end of window' for r in actual)
        assert any(r['car'] == 'front' and r['road_start'] != r['road_end'] for r in actual)
        extra = dict(full_reader_ids=sorted(ids), full_reader_events=len(events))
    validation = dict(status='VERIFIED SOFTWARE TEST', passed=True, case=name, cars=n,
                      source_matched=bool(source), trips_routes_lifts_identical=True,
                      intervals_identical=True, validator_sha256=digest(HERE/'validate.py'), **extra)
    save(output/'validation.json', validation)
    print(json.dumps(validation, sort_keys=True), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('case', choices=('tiny', 'cutout', 'city'))
    parser.add_argument('--data', type=Path, default=Path('../../data'))
    parser.add_argument('--output', type=Path, default=ROOT/'evidence')
    args = parser.parse_args()
    output = args.output/args.case
    if args.case == 'tiny':
        net, routes, end = build_tiny(output/'input')
        seed, lift, source = 42, 300, None
    elif args.case == 'cutout':
        net, routes, end = build_cutout(args.data, output/'input')
        seed, lift, source = 42016, 300, None
    else:
        source = args.data/'learned/D_s42/day_016'
        with (source/'tripinfo.xml').open() as stream:
            header = stream.read(5000)
        def value(key):
            return re.search(rf'<{key} value="([^"]+)"', header)[1]
        import re
        net, routes = args.data/'v25p/working.net.xml.gz', source/'routes.rou.xml'
        seed, lift, end = int(value('seed')), float(value('time-to-teleport')), float(value('end'))
        assert value('begin') == '0.0'
    run_case(args.case, net, routes, end, seed, lift, output, source)


if __name__ == '__main__':
    main()
