"""Matched turning-rule SOFTWARE TESTS. All street rules remain UNKNOWN."""
import argparse
from collections import Counter
import copy
import csv
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
MICRO = HERE.parents[1]
sys.path.insert(0, str(MICRO / 'network/short_links'))
from common import BIN, Network, blocks, checksum, elements, lifts, settings, write_xml
from trials import memory_available, schedule

NODES = {'1653176512', '200778676'}
TL = 'joinedS_1653176512_200778676'
TURN = ('356298468', '134370583')
CASES = ('PERMISSIVE', 'ARROW_8', 'ARROW_12', 'BAN_KEEP', 'BAN_REUSE')
WORK = HERE / '.work'
EVIDENCE = HERE / 'evidence'
os.environ.setdefault('NUMBA_CACHE_DIR', str(WORK / 'numba'))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix('.part')
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
    temp.replace(path)


def connection_key(c):
    return tuple(c.get(k) for k in ('from', 'fromLane', 'to', 'toLane'))


def modify(root, case):
    """Work on a small exact cut; return the permitted replacement elements."""
    root = copy.deepcopy(root)
    light = next(t for t in root.findall('tlLogic') if t.get('id') == TL)
    target = [c for c in root.findall('connection') if (c.get('from'), c.get('to')) == TURN]
    require(len(target) == 1 and target[0].get('linkIndex') == '8', 'Unexpected source turn')
    if case.startswith('ARROW_'):
        seconds = int(case.split('_')[1])
        p = light[0]
        for field in ('duration', 'maxDur'):
            p.set(field, str(float(p.get(field)) - seconds - 4))
        require(float(p.get('duration')) >= float(p.get('minDur')), 'Arrow cannot fit')
        for phase in light:
            state = list(phase.get('state'))
            state[8] = 'r'
            phase.set('state', ''.join(state))
        for offset, colour, duration in ((0, 'G', seconds), (1, 'y', 4)):
            state = ['r'] * 18
            for i in (8, 12, 13):
                state[i] = colour
            light.insert(2 + offset, ET.Element('phase', duration=str(duration), state=''.join(state)))
    elif case.startswith('BAN_'):
        # No exclusive green exists, so the two ban programs are identical.
        lost = target[0]
        lane = lost.get('via')
        require(lane == ':1653176512_8_0', 'Unexpected turn internal path')
        root.remove(lost)
        for c in root.findall('connection'):
            if c.get('from') == ':1653176512_8':
                root.remove(c)
            elif c.get('tl') == TL:
                i = int(c.get('linkIndex'))
                c.set('linkIndex', str(i - (i > 8)))
        edge = next(e for e in root.findall('edge') if e.get('id') == ':1653176512_8')
        require(len(edge.findall('lane')) == 1, 'Shared internal edge')
        root.remove(edge)
        node = next(j for j in root.findall('junction') if j.get('id') == '1653176512')
        node.set('intLanes', ' '.join(x for x in node.get('intLanes').split() if x != lane))
        requests = node.findall('request')
        require(len(requests) == 9, 'Unexpected request table')
        node.remove(requests[8])
        for row in requests[:8]:
            for field in ('foes', 'response'):
                row.set(field, row.get(field)[1:])
        for phase in light:
            s = phase.get('state')
            phase.set('state', s[:8] + s[9:])
    else:
        require(case == 'PERMISSIVE', 'Unknown case')
    return root


def key(tag, e):
    return (tag, connection_key(e)) if tag == 'connection' else (tag, e.get('id'))


def patches(before, after):
    a = {key(e.tag, e): ET.tostring(e, encoding='unicode').strip() for e in before}
    b = {key(e.tag, e): ET.tostring(e, encoding='unicode').strip() for e in after}
    require(not b.keys() - a.keys(), 'Unexpected added map element')
    result = {}
    for k in a:
        if a[k] == b.get(k):
            continue
        text = b.get(k)
        if text is not None:
            element = ET.fromstring(text)
            ET.indent(element, space='    ', level=1)
            text = ET.tostring(element, encoding='unicode').strip()
        result[k] = text
    return result


def materialize(source, target, patch):
    """Only replaced XML elements may change; hash every other source byte."""
    old, new = hashlib.sha256(), hashlib.sha256()
    replaced = set()
    with gzip.open(target, 'wt', encoding='utf-8', newline='', compresslevel=1) as out:
        for tag, text in blocks(source):
            k = key(tag, ET.fromstring(text)) if tag and tag != 'header' else None
            if k in patch:
                replaced.add(k)
                if patch[k] is not None:
                    out.write('    ' + patch[k] + '\n')
            else:
                old.update(text.encode())
                out.write(text)
                new.update(text.encode())
    require(replaced == patch.keys(), 'Patch element missing from city')
    # Re-read the saved file: a construction-time hash alone is not proof.
    actual = hashlib.sha256()
    for tag, text in blocks(target):
        k = key(tag, ET.fromstring(text)) if tag and tag != 'header' else None
        if k not in patch:
            actual.update(text.encode())
    require(old.digest() == actual.digest(), 'Unrelated saved map bytes changed')
    return dict(outside_bytes_identical=True, outside_sha256=old.hexdigest(), changed_elements=len(patch))


def static_check(before, after, path, case):
    sys.path.insert(0, str(MICRO / 'checks'))
    from netfile import Net
    from signals import find_conflicts
    findings = find_conflicts(Net(path))
    require(not [f for f in findings if f['severity'] == 'error' or (f['severity'] == 'warning' and f['kind'] in
                 ('no-yellow', 'both-priority', 'state-length', 'not-checked', 'wrong-priority'))],
            'Signal gate failed: ' + str(findings))
    a = {connection_key(c): c for c in before.findall('connection')}
    b = {connection_key(c): c for c in after.findall('connection')}
    removed = set(a) - set(b)
    allowed = {k for k in a if (k[0], k[2]) == TURN or k[0] == ':1653176512_8'}
    require(removed == (allowed if case.startswith('BAN_') else set()), 'Other path lost')
    require(not set(b) - set(a), 'Path added')
    for k in a.keys() & b.keys():
        aa, bb = dict(a[k].attrib), dict(b[k].attrib)
        aa.pop('linkIndex', None)
        bb.pop('linkIndex', None)
        require(aa == bb, 'Surviving connection changed')
    old_edges = {e.get('id'): ET.tostring(e).strip() for e in before.findall('edge')}
    new_edges = {e.get('id'): ET.tostring(e).strip() for e in after.findall('edge')}
    require(not new_edges.keys() - old_edges.keys(), 'Road added')
    require(old_edges.keys() - new_edges.keys() == ({':1653176512_8'} if case.startswith('BAN_') else set()),
            'Other road removed')
    require(all(old_edges[e] == new_edges[e] for e in new_edges), 'Surviving road geometry or speed changed')
    lights = after.findall('tlLogic')
    light = next(t for t in lights if t.get('id') == TL)
    require(sum(float(p.get('duration')) for p in light) == 90, 'Cycle changed')
    require(all(float(p.get('duration')) == 4 for p in light if 'y' in p.get('state')), 'Yellow changed')
    return dict(signal_findings=findings, cycle_s=90, yellow_s=4, surviving_paths_identical=True)


def build(data):
    WORK.mkdir(exist_ok=True)
    source = data / 'v25p/working.net.xml.gz'
    net = Network(source)
    original = net.cut(NODES)
    write_xml(WORK / 'original.local.xml', original)
    shutil.copyfile(WORK / 'original.local.xml', EVIDENCE / 'source.local.xml')
    manifest = dict(status='VERIFIED SOFTWARE TEST', source_sha256=checksum(source), cases={})
    for case in CASES:
        root = modify(original, case)
        local = WORK / f'{case}.local.xml'
        write_xml(local, root)
        gate = static_check(original, root, local, case)
        patch = patches(original, root)
        proof = materialize(source, WORK / f'{case}.net.xml.gz', patch)
        save(EVIDENCE / f'{case}.patch.json', dict(source_sha256=checksum(source),
             replacements=[dict(key=k, text=v) for k, v in patch.items()]))
        manifest['cases'][case] = dict(**gate, **proof, local_sha256=checksum(local),
                                     city_sha256=checksum(WORK / f'{case}.net.xml.gz'))
    require(checksum(WORK / 'BAN_KEEP.local.xml') == checksum(WORK / 'BAN_REUSE.local.xml'), 'Ban alias differs')
    normal = set(e.get('id') for e in original.findall('edge') if e.get('from'))
    selected = [e.get('id') for e in original.findall('edge')]
    (WORK / 'edges.txt').write_text('\n'.join(selected) + '\n')
    manifest['incident_edges'] = sorted(normal)
    manifest['exclusive_green_freed_s'] = 0
    save(EVIDENCE / 'build.json', manifest)
    # A simple recognisable map, with labels and a north arrow, from supplied geometry.
    draw(original)
    print('VERIFIED structural gates: 5 cases; cycle 90 s; yellow 4 s; outside bytes identical', flush=True)


def draw(root):
    lanes = [(e, l) for e in root.findall('edge') if e.get('from') for l in e.findall('lane')]
    points = [tuple(map(float, p.split(','))) for _, l in lanes for p in l.get('shape').split()]
    xmin, xmax = min(p[0] for p in points), max(p[0] for p in points)
    ymin, ymax = min(p[1] for p in points), max(p[1] for p in points)
    def xy(point):
        x, y = map(float, point.split(','))
        return f'{80+(x-xmin)/(xmax-xmin)*640:.1f},{80+(ymax-y)/(ymax-ymin)*470:.1f}'
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="850" height="680" viewBox="0 0 850 680">',
           '<rect width="850" height="680" fill="white"/>',
           '<g font-family="sans-serif" font-size="16"><text x="20" y="28">Гэсэр сүмийн уулзвар · MAPPED (OpenStreetMap / v25p)</text>',
           '<text x="20" y="55">47.9214 N, 106.9003 E · timing and turn rule UNKNOWN</text>']
    for e, l in lanes:
        colour = '#bf3030' if e.get('id') in ('356298472', '356298468', '134370583') else '#777'
        svg.append(f'<polyline points="{" ".join(xy(p) for p in l.get("shape").split())}" fill="none" stroke="{colour}" stroke-width="3"/>')
    for label, x, y in [('Хувьсгалын зам (west)', 20, 300), ('Ж.Самбуугийн гудамж (east)', 540, 420),
                        ('Их тойруу (south-west)', 25, 580), ('Их тойруу (north-east)', 500, 95)]:
        svg.append(f'<text x="{x}" y="{y}">{label}</text>')
    svg += ['<path d="M790 180V110l-6 12m6-12 6 12" stroke="black" fill="none"/><text x="783" y="100">N</text>',
            '<text x="20" y="630">Red: questioned left-turn route. Lane lines are model geometry, not surveyed kerbs.</text>',
            '<text x="20" y="657">VERIFIED SOFTWARE TEST drawing; actual waiting position UNKNOWN.</text></g></svg>']
    (EVIDENCE / 'place.svg').write_text('\n'.join(svg))


def blocks_order():
    first = [(42, 16, 0), (7, 18, 1000), (42, 20, 2000)]
    rest = [(s, d, o) for s in (7, 42) for d in range(16, 21) for o in (0, 1000, 2000)
            if (s, d, o) not in first]
    return [(track, s, d, o) for s, d, o in first + rest for track in ('D', 'N')]


def demand(data, track, family, day):
    source = data / 'learned' / f'{track}_s{family}' / f'day_{day:03}'
    return source, settings(source / 'tripinfo.xml')


def make_routes(data, track, family, day):
    """Use the learner's route engine; preserve its original driver numbering."""
    sys.path.insert(0, str(MICRO / 'learn'))
    import numpy as np
    from paths import Router
    from roadgraph import RoadGraph
    source, _ = demand(data, track, family, day)
    cars = list(elements(source / 'routes.rou.xml'))
    # elements clears the previous root, not the detached vehicle objects.
    drivers = [v for v in cars if v.tag == 'vehicle']
    require(len(drivers) == 26352, 'Source is not the declared 30% demand')
    require(len({v.get('id') for v in drivers}) == len(drivers), 'Duplicate IDs')
    affected = [i for i, v in enumerate(drivers) if TURN in list(zip(
        v.find('route').get('edges').split(), v.find('route').get('edges').split()[1:]))]
    graph = RoadGraph(WORK / 'BAN_KEEP.net.xml.gz')
    router = Router(graph, 0, 300, 30, family)
    edge_times = graph.free_time[None, :]
    arc_times = graph.arc_times(edge_times)
    origins = [graph.index[drivers[i].find('route').get('edges').split()[0]] for i in affected]
    ends = [graph.index[drivers[i].find('route').get('edges').split()[-1]] for i in affected]
    routes, _, _ = router.best(origins, ends, affected, [float(drivers[i].get('depart')) for i in affected],
                               edge_times, arc_times, .05)
    root = ET.Element('routes')
    root.extend(copy.deepcopy(cars))
    changed = {i: [graph.ids[e] for e in r] for i, r in zip(affected, routes)}
    require(all(changed.values()), 'Ban leaves a trip without a route')
    banned_drivers = [v for v in root if v.tag == 'vehicle']
    detours, added = [], Counter()
    # A light adjacency table suffices for assigned neighbouring load.
    net = Network(WORK / 'BAN_KEEP.local.xml')
    near = {e.get('from') for e in net.normal.values()} | {e.get('to') for e in net.normal.values()}
    node_of = {}
    for e in elements(data / 'v25p/working.net.xml.gz'):
        if e.tag == 'edge' and e.get('to'):
            node_of[e.get('id')] = e.get('to')
    for i, v in enumerate(banned_drivers):
        old = drivers[i].find('route').get('edges').split()
        if i in changed:
            new = changed[i]
            require((new[0], new[-1]) == (old[0], old[-1]) and graph.valid_route([graph.index[e] for e in new]),
                    'Reroute changes ends or has invalid connections')
            require(TURN not in list(zip(new, new[1:])), 'Ban route still uses turn')
            v.find('route').set('edges', ' '.join(new))
            delta = sum(graph.length[graph.index[e]] for e in new) - sum(graph.length[graph.index[e]] for e in old)
            detours.append(float(delta))
            before = Counter(node_of[e] for e in old if node_of[e] in near - NODES)
            after = Counter(node_of[e] for e in new if node_of[e] in near - NODES)
            added.update({j: after[j] - before[j] for j in before.keys() | after.keys()})
        else:
            require(ET.tostring(v) == ET.tostring(drivers[i]), 'Unaffected car changed')
        require(v.attrib == drivers[i].attrib, 'Vehicle attributes changed')
    write_xml(WORK / 'banned.rou.xml', root)
    local_counts = schedule(source / 'routes.rou.xml', Network(WORK / 'PERMISSIVE.local.xml'), WORK / 'local.rou.xml')
    audit = dict(source_route_sha256=checksum(source / 'routes.rou.xml'), scheduled=len(drivers),
                 affected=len(affected), no_route=0, same_attributes_and_ends=True,
                 unaffected_routes_identical=True, detour_m=detours, added_neighbour_visits=dict(added),
                 local_demand=local_counts, routing='learner Router.best; empty-road costs; taste .05; U-turn 30 s')
    save(EVIDENCE / f'routes_{track}_{family}_{day}.json', audit)
    return audit


def cohort_metrics(cars, trips, lengths, end, selected):
    lower = elapsed = 0.0
    unfinished = 0
    for vid in selected:
        car, trip = cars[vid], trips[vid]
        path = car.find('route').get('edges').split()
        reference = sum(lengths[e] for e in path)
        arrival = float(trip.get('arrival'))
        seconds = (arrival if arrival >= 0 else end) - float(car.get('depart'))
        elapsed += seconds
        lower += max(0, seconds - reference)
        unfinished += arrival < 0 or bool(trip.get('vaporized'))
    n = len(selected)
    return dict(n=n, delay_lower_s=round(lower / n, 3) if n else None,
                elapsed_lower_s=round(elapsed / n, 3) if n else None,
                unfinished=unfinished, upper_unbounded=unfinished > 0)


def measure(folder, routes, original, net, end):
    cars = {v.get('id'): v for v in elements(original) if v.tag == 'vehicle'}
    trip_rows = [v for v in elements(folder / 'tripinfo.xml.gz') if v.tag == 'tripinfo']
    trips = {v.get('id'): v for v in trip_rows}
    require(len(trips) == len(trip_rows) == len(cars) and set(trips) == set(cars), 'Missing or duplicate due cars')
    entered = sum(float(t.get('depart')) >= 0 for t in trips.values())
    finished = sum(float(t.get('arrival')) >= 0 and not t.get('vaporized') for t in trips.values())
    incident = set(json.loads((EVIDENCE / 'build.json').read_text())['incident_edges'])
    local = Network(WORK / 'PERMISSIVE.local.xml')
    approaches = {e for e, row in local.normal.items() if row.get('to') in NODES}
    movements = {(c.get('from'), c.get('to')) for c in local.connections if c.get('from') in approaches}
    through = {v for v, c in cars.items() if movements.intersection(zip(
        c.find('route').get('edges').split(), c.find('route').get('edges').split()[1:]))}
    turners = {v for v, c in cars.items() if TURN in list(zip(c.find('route').get('edges').split(),
                                                           c.find('route').get('edges').split()[1:]))}
    lengths = {}
    for e in elements(net):
        if e.tag == 'edge' and e.get('from'):
            lengths[e.get('id')] = min(float(l.get('length')) / float(l.get('speed')) for l in e.findall('lane'))
    events = lifts(folder / 'sumo.log')
    site_events = [r for r in events if r['lane'].startswith((':1653176512_', ':200778676_')) or
                   r['lane'].rsplit('_', 1)[0] in approaches]
    clocks, longcars, lanes = {}, set(), set()
    for step in elements(folder / 'fcd.xml.gz'):
        now = {}
        for car in step:
            vid = car.get('id')
            lane = car.get('lane')
            if not lane.startswith((':1653176512_', ':200778676_')) and lane.rsplit('_', 1)[0] not in approaches:
                continue
            stop = clocks.get(vid, 0) + 1 if float(car.get('speed')) < .1 else 0
            now[vid] = stop
            if stop >= 300:
                longcars.add(vid)
                lanes.add(car.get('lane'))
        clocks = now
    result = dict(scheduled=len(cars), entered=entered, finished=finished, unfinished=len(cars)-finished,
                  outside=len(cars)-entered, lifts=len(events), site_lifts=len(site_events),
                  site_standing_300s=len(longcars), site_stop_lanes=sorted(lanes),
                  city=cohort_metrics(cars, trips, lengths, end, set(cars)),
                  junction=cohort_metrics(cars, trips, lengths, end, through),
                  turners=cohort_metrics(cars, trips, lengths, end, turners))
    for group in ('city', 'junction', 'turners'):
        if events:
            result[group]['upper_unbounded'] = True
    return result


def shared_checks(folder, routes, local_net):
    sys.path.insert(0, str(MICRO / 'checks'))
    import run_checks
    import runfiles
    # All checks run with their original thresholds; missing data never pass.
    checks = run_checks.run_all(str(local_net), [str(routes)], [str(folder)], junctions=NODES)
    runfiles._kept.clear()
    return [dict(check=r['check'].split(' [')[0], status=r['status'], lines=r['lines'][:12]) for r in checks]


def run_one(data, block, case, scope):
    track, family, day, offset = block
    rid = f'{scope}_{track}_{family}_{day}_{offset}_{case}'
    record = EVIDENCE / (rid + '.json')
    source, options = demand(data, track, family, day)
    net = WORK / f'{case}.{"local.xml" if scope == "local" else "net.xml.gz"}'
    routes = WORK / 'local.rou.xml' if scope == 'local' else (
        WORK / 'banned.rou.xml' if case.startswith('BAN_') else source / 'routes.rou.xml')
    original = WORK / 'local.rou.xml' if scope == 'local' else source / 'routes.rou.xml'
    seed, end = int(options['seed']) + offset, float(options['end'])
    fingerprint = dict(net=checksum(net), routes=checksum(routes), original=checksum(original),
                       code=checksum(Path(__file__)), seed=seed, end=end)
    if record.exists():
        saved = json.loads(record.read_text())
        require(saved['fingerprint'] == fingerprint, 'Resume inputs or code differ: ' + rid)
        return saved
    folder = WORK / 'run'
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir()
    add = ET.Element('additional')
    ET.SubElement(add, 'timedEvent', type='SaveTLSStates', source=TL, dest='tls_states.xml.gz')
    ET.SubElement(add, 'edgeData', id='e', period='300', file=os.devnull, withInternal='true',
                  excludeEmpty='true', writeAttributes='sampledSeconds speed left arrived waitingTime')
    write_xml(folder / 'measure.add.xml', add)
    cmd = [str(BIN / 'sumo'), '-n', str(net.relative_to(Path.cwd())), '-r', str(routes),
           '-a', str((folder / 'measure.add.xml').relative_to(Path.cwd())), '--begin', '0', '--end', str(end),
           '--seed', str(seed), '--threads', '1', '--time-to-teleport', options['time-to-teleport'],
           '--no-step-log', 'true', '--log', str(folder / 'sumo.log'),
           '--summary-output', str(folder / 'summary.xml.gz'),
           '--tripinfo-output', str(folder / 'tripinfo.xml.gz'), '--tripinfo-output.write-unfinished', 'true',
           '--tripinfo-output.write-undeparted', 'true', '--vehroute-output', str(folder / 'vehroutes.xml.gz'),
           '--vehroute-output.exit-times', 'true', '--vehroute-output.write-unfinished', 'true',
           '--collision-output', str(folder / 'collisions.xml.gz'), '--fcd-output', str(folder / 'fcd.xml.gz')]
    if scope == 'city':
        cmd += ['--fcd-output.filter-edges.input-file', str(WORK / 'edges.txt')]
    available = memory_available()
    start = time.monotonic()
    print('START', rid, 'memory', available, 'MB', flush=True)
    with (folder / 'console.txt').open('w') as out:
        done = subprocess.run(cmd, stdout=out, stderr=subprocess.STDOUT, timeout=1190)
    require(done.returncode == 0, (folder / 'console.txt').read_text()[-1800:])
    metrics = measure(folder, routes, original, net, end)
    checks = shared_checks(folder, routes, WORK / f'{case}.local.xml')
    # Local geometry checks cannot certify unrecorded city roads.
    if scope == 'city':
        checks.append(dict(check='city-wide position coverage', status='INCONCLUSIVE',
                           lines=['Only site edges recorded; distant overlaps, locks and service UNKNOWN.']))
    source_run = source if not offset else source.parent / f'chance{offset}_{day}'
    source_events = lifts(source_run / 'sumo.log')
    local = Network(WORK / 'PERMISSIVE.local.xml')
    approaches = {e for e, row in local.normal.items() if row.get('to') in NODES}
    source_local = [r for r in source_events if r['lane'].startswith((':1653176512_', ':200778676_')) or
                    r['lane'].rsplit('_', 1)[0] in approaches]
    # Save no obsolete private source paths from source headers or SUMO warnings.
    portable_cmd = [arg.replace(str(data), '$DATA').replace(str(HERE), 'city/micro/variants/sambuu_left') for arg in cmd]
    elapsed = round(time.monotonic() - start, 3)
    saved = dict(status='VERIFIED SOFTWARE TEST', id=rid, scope=scope, track=track, family=family, day=day,
                 offset=offset, case=case, seed=seed, fingerprint=fingerprint, command=portable_cmd,
                 seconds=elapsed, available_mb=available, source_site_lift_lanes=sorted({r['lane'] for r in source_local}),
                 metrics=metrics, checks=checks,
                 baseline_lift_reproduction=(lifts(folder / 'sumo.log') == source_events) if scope == 'city' and case == 'PERMISSIVE' else None,
                 raw_sha256={p.name: checksum(p) for p in folder.iterdir() if p.is_file()})
    save(record, saved)
    shutil.rmtree(folder)
    print('DONE', rid, elapsed, 's', 'lifts', metrics['lifts'], 'unfinished', metrics['unfinished'],
          'checks', ','.join(r['status'] for r in checks), flush=True)
    return saved


def run(data, budget):
    start = time.monotonic()
    prior = sum(json.loads(p.read_text())['seconds'] for pattern in ('local_*.json', 'city_*.json')
                for p in EVIDENCE.glob(pattern))
    order = blocks_order()
    for b in order[:6]:
        # Local preparation needs only the exact boundary schedule.
        source, _ = demand(data, *b[:3])
        schedule(source / 'routes.rou.xml', Network(WORK / 'PERMISSIVE.local.xml'), WORK / 'local.rou.xml')
        run_one(data, b, 'PERMISSIVE', 'local')
    report()
    old_blocks = Counter()
    for path in EVIDENCE.glob('city_*.json'):
        r = json.loads(path.read_text())
        old_blocks[(r['track'], r['family'], r['day'], r['offset'])] += r['seconds']
    times = list(old_blocks.values())
    for b in order:
        existing = list(EVIDENCE.glob(f'city_{b[0]}_{b[1]}_{b[2]}_{b[3]}_*.json'))
        remaining = budget - prior - (time.monotonic() - start)
        estimate = max(times[-3:], default=2000) * 1.1
        if len(existing) < 4 and remaining < estimate:
            print('BUDGET: no further complete block admitted;', round(remaining), 's left', flush=True)
            break
        t = time.monotonic()
        make_routes(data, *b[:3])
        for case in CASES[:-1]:
            run_one(data, b, case, 'city')
        if len(existing) < 4:
            times.append(time.monotonic() - t)
        report()
    report()


def report():
    local = [json.loads(p.read_text()) for p in sorted(EVIDENCE.glob('local_*.json'))]
    runs = [json.loads(p.read_text()) for p in sorted(EVIDENCE.glob('city_*.json'))]
    positive = [r for r in local if r['source_site_lift_lanes']]
    matches = sum(bool(set(r['source_site_lift_lanes']) & set(r['metrics']['site_stop_lanes'])) for r in positive)
    gate = dict(runs=len(local), source_positive=len(positive), matched=matches,
                passed=len(positive) >= 3 and matches / len(positive) >= .8)
    save(EVIDENCE / 'reproduction.json', gate)
    if runs:
        with (EVIDENCE / 'runs.csv').open('w', newline='') as stream:
            fields = ['track', 'family', 'day', 'offset', 'case', 'seed', 'seconds', 'scheduled', 'lifts',
                      'site_lifts', 'unfinished', 'outside', 'site_standing_300s', 'city_delay_lower_s',
                      'junction_delay_lower_s', 'turners_elapsed_lower_s', 'upper_unbounded']
            writer = csv.DictWriter(stream, fields)
            writer.writeheader()
            for r in runs:
                m = r['metrics']
                row = {k: r[k] for k in fields[:7]}
                row.update({k: m[k] for k in fields[7:13]})
                row.update(city_delay_lower_s=m['city']['delay_lower_s'],
                           junction_delay_lower_s=m['junction']['delay_lower_s'],
                           turners_elapsed_lower_s=m['turners']['elapsed_lower_s'], upper_unbounded=m['city']['upper_unbounded'])
                writer.writerow(row)
    lines = ['# Which conclusions depend on the unknown rule?', '',
             'VERIFIED SOFTWARE TESTS (evidence/*.json and runs.csv). No simulation has passed an exam.',
             'Real permission, arrow, timing and waiting position remain UNKNOWN. No case is recommended.', '',
             f'VERIFIED local reproduction: {matches}/{len(positive)} source-positive blocks match a lift lane; '
             f'{len(local)} local runs. Predeclared gate: {"PASS" if gate["passed"] else "FAIL"}.',
             'A lane match is necessary evidence only; it does not establish the same cause.', '',
             '| Track / case | blocks | city delay lower, s/car | junction-cohort delay lower, s/car | turners trip lower, s/car | city lifts | site lifts | unfinished | site 300 s |',
             '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for track in ('D', 'N'):
        for case in CASES:
            effective = 'BAN_KEEP' if case == 'BAN_REUSE' else case
            rr = [r for r in runs if r['track'] == track and r['case'] == effective]
            if rr:
                def span(fn):
                    v = [fn(r['metrics']) for r in rr]
                    return f'{min(v):g}–{max(v):g}'
                lines.append(f'| {track} / {case} | {len(rr)} | {span(lambda m:m["city"]["delay_lower_s"])} | '
                             f'{span(lambda m:m["junction"]["delay_lower_s"])} | '
                             f'{span(lambda m:m["turners"]["elapsed_lower_s"])} | '
                             f'{span(lambda m:m["lifts"])} | {span(lambda m:m["site_lifts"])} | {span(lambda m:m["unfinished"])} | '
                             f'{span(lambda m:m["site_standing_300s"])} |')
    lines += ['', 'VERIFIED: BAN_REUSE aliases BAN_KEEP: no exclusive green is freed in this source.',
              'Delay upper bounds are infinite whenever any trip is unfinished or lifted. Per-run',
              'junction-cohort delay and left-turners’ trip time are in runs.csv and run JSON.',
              'Assigned detours and neighbouring-node load changes are in routes_*.json.', '',
              '| Conclusion | Holds in all cases / only if rule X | Street observation needed |',
              '|---|---|---|',
              '| Existing turn competes for oncoming gaps | PERMISSIVE only, by construction | Watch the left-turn lamp alongside opposing through lamps for a complete cycle |',
              '| Separate service costs other green | Both ASSUMED arrows | Time every phase, including clearance, over several busy cycles |',
              '| Original left-turn users need another path | Both bans, by construction | Observe signs and lane arrows facing the south-west approach |',
              '| Green is freed by removing this permissive turn | False in both bans in this map | Record whether a separate arrow actually exists |',
              '| Model geometry and all other paths stay fixed | All five cases, structural gates | Measure stop lines and where waiting turners stand |',
              '| Clean congestion or city acceptance verdict | CANNOT TELL: checks and censoring apply | First establish the rule and timing; independent model validation remains separate |', '',
              'ASSUMED descriptive sensitivity rule: case ranges must be strictly disjoint across >=3',
              'complete matched blocks per track. It is not a confidence interval or acceptance test.']
    for track in ('D', 'N'):
        grouped = {c: [r for r in runs if r['track'] == track and r['case'] == c] for c in CASES[:-1]}
        complete = set.intersection(*({(r['family'],r['day'],r['offset']) for r in rr} for rr in grouped.values())) if runs else set()
        for name in ('site_lifts', 'site_standing_300s', 'unfinished'):
            ranges = []
            for rr in grouped.values():
                vals = [r['metrics'][name] for r in rr if (r['family'],r['day'],r['offset']) in complete]
                if vals:
                    ranges.append((min(vals), max(vals)))
            separate = len(complete) >= 3 and any(a[1] < b[0] or b[1] < a[0] for a in ranges for b in ranges)
            lines.append(f'VERIFIED {track}, {name}: {"descriptively depends on rule" if separate else "CANNOT TELL"}; {len(complete)} complete blocks.')
    failures = Counter((c['check'], c['status']) for r in runs + local for c in r['checks'])
    lines += ['', 'VERIFIED assigned ban-route changes (same for both ban labels):', '',
              '| Route morning | affected cars | length change, m/car (min / mean / max) | added neighbouring visits (node: signed count) |',
              '|---|---:|---|---|']
    for path in sorted(EVIDENCE.glob('routes_*.json')):
        a = json.loads(path.read_text())
        d = a['detour_m']
        length = f'{min(d):.1f} / {sum(d)/len(d):.1f} / {max(d):.1f}' if d else 'no affected cars'
        lines.append(f'| {path.stem.removeprefix("routes_")} | {a["affected"]} | {length} | {a["added_neighbour_visits"]} |')
    lines += ['', 'VERIFIED observed conditions; these describe recorded SOFTWARE TESTS, with all failures retained:', '',
              '| Track / condition | Holds in all tested cases / only observed if X / CANNOT TELL |',
              '|---|---|']
    for track in ('D', 'N'):
        for condition in ('site_lifts', 'site_standing_300s', 'unfinished'):
            rr = [r for r in runs if r['track'] == track]
            if not rr:
                continue
            present = {r['case'] for r in rr if r['metrics'][condition] > 0}
            if all(r['metrics'][condition] > 0 for r in rr):
                text = 'holds in all tested cases and blocks'
            elif not present:
                text = 'absent in all tested cases and blocks'
            else:
                text = 'CANNOT TELL across seeds; observed in ' + ', '.join(sorted(present))
            lines.append(f'| {track} / any {condition} | {text} |')
    baselines = [r for r in runs if r['case'] == 'PERMISSIVE']
    lines += ['', f'VERIFIED unchanged-city lift replays: {sum(r["baseline_lift_reproduction"] for r in baselines)}/{len(baselines)} match supplied logs exactly.']
    lines += ['', 'VERIFIED shared check outcomes (each run calls every check unchanged):', '']
    lines += [f'- {name}: {status}, {n} runs.' for (name, status), n in sorted(failures.items())]
    lines += ['', 'Limit: learned mornings share learning history; twenty independent mornings were not',
              'supplied. City positions cover only the site; distant geometric safety is UNKNOWN.',
              'The lost pre-morning learning memories prevent exact reproduction of rerouting costs.',
              'The brief’s claim of freed green does not hold for the supplied permissive program.',
              'All alternative programs are assumptions, including clearance adequacy on the street.']
    (HERE / 'RESULTS.md').write_text('\n'.join(lines) + '\n')
    print('VERIFIED report:', len(local), 'local runs;', len(runs), 'city runs; reproduction', gate, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, required=True)
    parser.add_argument('--stage', choices=('build', 'run', 'report'), required=True)
    parser.add_argument('--budget', type=float, default=10800)
    args = parser.parse_args()
    EVIDENCE.mkdir(exist_ok=True)
    if args.stage == 'build':
        build(args.data)
    elif args.stage == 'run':
        require((EVIDENCE / 'build.json').exists(), 'Build structural gates first')
        run(args.data, args.budget)
    else:
        report()


if __name__ == '__main__':
    main()
