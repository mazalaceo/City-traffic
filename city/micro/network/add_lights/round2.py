"""Round 2 of the light tests: 16 unused mornings, a control without any change, and the rule of PLAN2.md. SOFTWARE TEST."""
import gzip
import json
import math
import os
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from itertools import groupby
from pathlib import Path

from common import DATA, EVIDENCE, HERE, WORK, digest, elements, save, settings
from demand import FAMILIES, segments
from measure import Finder, collision_metrics, schedule, trip_metrics
from runtime import SUMO, run

WORK2, OUT = HERE / 'work2', EVIDENCE / 'round2.json.gz'
PLACES, DAYS, CASES = ('R16', 'R43'), (16, 17, 18, 19), ('none', 'none2', 'rule', 'alternative')
OPPOSITE = 150.0                # degrees between two cars on ordinary road: only a drawing fault can stack them
LIMIT = 0.05 / 3                # PLAN2.md: three tests share 5 %
PLAN, SUMMARY = HERE / 'PLAN2.md', EVIDENCE / 'round2_summary.json'


def source_folder(family, day):
    return DATA / 'learned' / family / f'day_{day:03}'


def cut_demand(family, day):
    """Cut the cars that pass each place out of one learned city morning, with their real arrival times there."""
    source = source_folder(family, day)
    keep, links = {}, {}
    for place in PLACES:
        net = list(elements(EVIDENCE / (place + '.net.xml.gz')))
        keep[place] = {e.get('id') for e in net if e.tag == 'edge' and e.get('function') is None}
        links[place] = {(e.get('from'), e.get('to')) for e in net if e.tag == 'connection'}
    original, types = {}, []
    for e in elements(source / 'routes.rou.xml'):
        if e.tag == 'vType':
            types.append(ET.tostring(e, encoding='unicode'))
        elif e.tag == 'vehicle':
            original[e.get('id')] = dict(e.attrib)
    rows, unknown = {p: [] for p in PLACES}, Counter()
    for v in elements(source / 'vehroute.xml'):
        if v.tag != 'vehicle':
            continue
        route = v.find('route')
        if route is None:
            route, = [e for e in v.find('routeDistribution') if e.get('exitTimes')]
        edges, exits = route.get('edges').split(), [float(x) for x in route.get('exitTimes', '').split()]
        mine = original[v.get('id')]
        for place in PLACES:
            for a, b in segments(edges, keep[place], links[place]):
                if a == 0:
                    depart = float(mine['depart'])
                elif a - 1 < len(exits) and exits[a - 1] >= 0:
                    depart = exits[a - 1]
                else:                                   # the car never got here in the city run
                    unknown[place] += 1
                    continue
                at = {k: x for k, x in mine.items() if k not in ('fromTaz', 'toTaz') and not k.startswith('arrival')}
                at.update(id=f'{v.get("id")}__{a}', depart=f'{depart:.2f}')
                if a:
                    at.update(departLane='best', departPos='base', departSpeed='0')
                if b == len(edges):
                    at.update({k: x for k, x in mine.items() if k.startswith('arrival')})
                car = ET.Element('vehicle', at)
                ET.SubElement(car, 'route', edges=' '.join(edges[a:b]))
                rows[place].append((depart, at['id'], car))
    options = settings(source / 'tripinfo.xml')
    for k in ('net-file', 'route-files', 'additional-files', 'tripinfo-output', 'vehroute-output', 'log'):
        options.pop(k, None)
    for place in PLACES:
        root = ET.Element('routes')
        root.extend(ET.fromstring(t) for t in types)
        root.extend(car for _, _, car in sorted(rows[place], key=lambda r: r[:2]))
        path = WORK2 / 'demand' / f'{place}_{family}_{day}.rou.xml'
        path.parent.mkdir(parents=True, exist_ok=True)
        ET.ElementTree(root).write(path, encoding='utf-8', xml_declaration=True)
        save(path.with_suffix('.json'), dict(options=options, scheduled=len(rows[place]), arrival_unknown=unknown[place]))


def is_stacked(one, two):
    """Two cars (x, y, angle, speed, lane) on ordinary road pointing in opposite directions."""
    turn = abs((one[2] - two[2] + 180) % 360 - 180)
    return turn > OPPOSITE and not one[4].startswith(':') and not two[4].startswith(':')


def overlaps(path, net, cars):
    """Overlapping car pairs of a run: genuine ones and ones explained by stacked drawing, with their movements."""
    shapes = {l.get('id'): [tuple(map(float, p.split(',')[:2])) for p in l.get('shape').split()]
              for e in elements(net) if e.tag == 'edge' for l in e.findall('lane')}
    sizes, step_of, road_of, first = {}, {}, {}, {}
    finder, samples = Finder(sizes.__getitem__, shapes, sweep=False), 0
    with gzip.open(path, 'rt') as stream:
        for line in stream:
            _, t, n = line.split()
            now = {}
            for _ in range(int(n)):
                name, x, y, angle, speed, lane, length, width = next(stream).split()
                sizes[name] = float(length), float(width)
                now[name] = float(x), float(y), float(angle), float(speed), lane
                road = lane.rsplit('_', 1)[0]
                if not road.startswith(':') and road != road_of.get(name):
                    step_of[name] = cars[name]['edges'].index(road, step_of.get(name, 0))
                    road_of[name] = road
            finder.step(float(t), now)
            samples += 1
            for pair in finder.seen.keys() - first.keys():
                first[pair] = is_stacked(now[pair[0]], now[pair[1]]), '|'.join(sorted(move(cars[v]['edges'], step_of.get(v, 0)) for v in pair))
    real, stacked = Counter(), 0
    for pair, event in finder.pairs().items():
        if event['clip']:
            continue
        if first[pair][0]:
            stacked += 1
        else:
            real[first[pair][1]] += 1
    return dict(samples=samples, real=dict(real), stacked=stacked)


def move(edges, i):
    return edges[i] + '>' + (edges[i + 1] if i + 1 < len(edges) else 'END')


def one(place, family, day, case):
    """Run one case, or read it back if it was already saved."""
    key = f'{place}_{family}_{day}_{case}'
    saved = WORK2 / 'runs' / (key + '.json')
    net = EVIDENCE / (place + '.net.xml.gz') if case.startswith('none') else WORK / f'{place}_{case}.net.xml.gz'
    routes = WORK2 / 'demand' / f'{place}_{family}_{day}.rou.xml'
    meta = json.loads(routes.with_suffix('.json').read_text())
    options = dict(meta['options'], threads='1', **{'collision.check-junctions': 'true', 'collision.action': 'warn'})
    options['seed'] = str(int(options['seed']) + (case == 'none2'))
    stamp = dict(net=digest(net, True), routes=digest(routes), options=options, probe=digest(WORK / 'probe'),
                 plan=digest(PLAN))
    if saved.exists():
        old = json.loads(saved.read_text())
        if old['stamp'] != stamp:
            raise ValueError('Inputs changed since this run was saved: ' + key)
        return old
    folder = WORK2 / 'current'
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.iterdir():
        old.unlink()
    descriptor = json.loads((EVIDENCE / (place + '_patch.json')).read_text())
    watched = {t['from'] + '_' + t['fromLane']: t['from'] for t in descriptor['geometry']['turns']}
    (folder / 'lanes.txt').write_text(''.join(f'in {lane} {edge}\n' for lane, edge in watched.items()))
    command = [WORK / 'probe', folder, options['end'], SUMO, '-n', net, '-r', routes, '--tripinfo-output',
               folder / 'tripinfo.xml', '--log', folder / 'sumo.log', '--collision-output', folder / 'collisions.xml']
    for k, value in options.items():
        command += ['--' + k, value]
    if any(k.startswith('vehroute-output.') for k in options):
        command += ['--vehroute-output', os.devnull]
    done = run(command, folder, key)
    if done['returncode'] != 0:
        raise RuntimeError('Run failed: ' + key)
    cars = schedule(routes)
    probe = json.loads((folder / 'probe.json').read_text())
    hits = {tuple(sorted((c['collider'], c['victim']))) for c in collision_metrics(folder / 'collisions.xml', cars)}
    found = overlaps(folder / 'positions.gz', net, cars)
    if found['samples'] != int(float(options['end'])) or probe['samples'] != found['samples']:
        raise ValueError('Seconds missing in the record of ' + key)
    starved = [m for m in {t['from'] + '>' + t['to'] for t in descriptor['geometry']['turns']}
               if probe['queued_seconds'].get(m, 0) and not probe['service'].get(m, 0)]
    result = dict(place=place, family=family, day=day, case=case, collisions=len(hits), overlaps=sum(found['real'].values()),
                  stacked=found['stacked'], streams=found['real'], starved=sorted(starved),
                  served={m: n for m, n in probe['service'].items() if m.split('>')[0] in set(watched.values())},
                  lifts=len(probe['lifts']), stood300=len({v for ids in probe['standing_by_lane'].values() for v in ids}),
                  trips=trip_metrics(folder / 'tripinfo.xml', cars, float(options['end'])), stamp=stamp)
    save(saved, result)
    print(key, done['elapsed_s'], 's; collisions', result['collisions'], 'overlaps', result['overlaps'], 'stacked',
          result['stacked'], 'lifts', result['lifts'], flush=True)
    return result


def sign_flip(differences):
    """Chance of a sum at least this large if the light made no difference (each sign equally likely)."""
    sums = Counter({0: 1})
    for d in differences:
        new = Counter()
        for total, n in sums.items():
            new[total + d] += n
            new[total - d] += n
        sums = new
    return sum(n for total, n in sums.items() if total >= sum(differences)) / 2 ** len(differences)


def mcnemar(more, less):
    """One-sided exact chance of at least `more` changes in one direction out of more + less."""
    n = more + less
    return sum(math.comb(n, k) for k in range(more, n + 1)) / 2 ** n


def judge(base, light):
    """The four tests of PLAN2.md. base and light are lists of runs, morning by morning."""
    p1 = sign_flip([b['collisions'] - a['collisions'] for a, b in zip(base, light)])
    p2 = sign_flip([b['overlaps'] - a['overlaps'] for a, b in zip(base, light)])
    names = {s for r in base + light for s in r['streams']}
    rows = sorted((mcnemar(sum(s in b['streams'] and s not in a['streams'] for a, b in zip(base, light)),
                           sum(s in a['streams'] and s not in b['streams'] for a, b in zip(base, light))), s) for s in names)
    shown, worst = [], 0.0
    for i, (p, s) in enumerate(rows):                       # Holm: stop at the first that is not small enough
        worst = max(worst, min(1.0, p * (len(rows) - i)))
        if worst >= LIMIT:
            break
        shown.append(dict(stream=s, p=worst, mornings_without=sum(s in a['streams'] for a in base),
                          mornings_with=sum(s in b['streams'] for b in light)))
    starved = Counter(m for a, b in zip(base, light) for m in b['starved'] if a['served'].get(m, 0))
    starved = {m: n for m, n in starved.items() if n >= 4}
    return dict(fault=bool(p1 < LIMIT or p2 < LIMIT or shown or starved), p_collisions=p1, p_overlaps=p2,
                streams_tested=len(rows), streams_shown=shown, starved=starved)


def smallest_visible(base, control, field):
    """Smallest equal extra number per morning that test 1 or 2 would have called a fault, given the run-to-run noise.

    The noise is tried in both directions and the worse answer is given."""
    noise = [b[field] - a[field] for a, b in zip(base, control)]
    return max(next(k for k in range(1000) if sign_flip([sign * d + k for d in noise]) < LIMIT) for sign in (1, -1))


def summary(runs):
    out = {}
    for place, group in groupby(sorted(runs, key=lambda r: (r['place'], r['case'], r['family'], r['day'])), lambda r: r['place']):
        by = {case: list(g) for case, g in groupby(list(group), lambda r: r['case'])}
        none, none2 = by['none'], by['none2']
        mornings = {c: [(r['family'], r['day']) for r in rs] for c, rs in by.items()}
        if len(mornings['none']) != len(FAMILIES) * len(DAYS) or any(m != mornings['none'] for m in mornings.values()):
            raise ValueError('Mornings are missing at ' + place)
        control = dict(forward=judge(none, none2), backward=judge(none2, none))
        usable = not (control['forward']['fault'] or control['backward']['fault'])
        tests = {c: judge(none, by[c]) for c in ('rule', 'alternative')}
        out[place] = dict(
            control=control, rule_usable=usable, tests=tests,
            verdict={c: 'CANNOT TELL' if not usable else 'SHOWN FAULT' if t['fault'] else 'NO EXTRA FAULT SHOWN' for c, t in tests.items()},
            smallest_visible_per_morning={f: smallest_visible(none, none2, f) for f in ('collisions', 'overlaps')},
            numbers={c: dict({f: [min(x), sum(x) / len(x), max(x)] for f, x in
                              [(f, [r[f] for r in rs]) for f in ('collisions', 'overlaps', 'stacked', 'lifts', 'stood300')] +
                              [(f, [r['trips'].get(f, 0) for r in rs]) for f in
                               ('scheduled', 'never_entered', 'unfinished_on_road', 'waiting_to_enter_mean_per_scheduled_s',
                                'delay_on_road_mean_per_scheduled_s')]}) for c, rs in by.items()})
    return out


def main():
    if 'judge' not in sys.argv:
        for family in FAMILIES:
            for day in DAYS:
                if not (WORK2 / 'demand' / f'{PLACES[-1]}_{family}_{day}.rou.json').exists():
                    cut_demand(family, day)
                for place in PLACES:
                    for case in CASES:
                        one(place, family, day, case)
        runs = [json.loads(p.read_text()) for p in sorted((WORK2 / 'runs').glob('*.json'))]
        with gzip.open(OUT, 'wt') as stream:
            json.dump(runs, stream, ensure_ascii=False, separators=(',', ':'))
    with gzip.open(OUT, 'rt') as stream:
        result = summary(json.load(stream))
    save(SUMMARY, dict(status='SOFTWARE TEST; no exam passed; all light timings ASSUMED', places=result))
    for place, r in result.items():
        print(place, r['verdict'], 'control usable:', r['rule_usable'], 'smallest visible:', r['smallest_visible_per_morning'])
        for c, t in list(r['control'].items()) + list(r['tests'].items()):
            print('  ', c, {k: round(v, 4) if isinstance(v, float) else v for k, v in t.items()})
        for c, n in r['numbers'].items():
            print('  ', c, {k: '{:.1f}..{:.1f}..{:.1f}'.format(*v) for k, v in n.items()})


if __name__ == '__main__':
    main()
