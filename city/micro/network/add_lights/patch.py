"""ASSUMED common programmes; strict text-only signal patch and byte proof."""
import argparse
from collections import Counter
import gzip
import itertools
import json
import math
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from common import EVIDENCE, NET, WORK, attrs, blocks, digest, save


def bit(requests, i, field, j):
    return requests[i][field][::-1][j] == '1'


def geometry(path, site):
    root = ET.parse(gzip.open(path, 'rb')).getroot() if str(path).endswith('.gz') else ET.parse(path).getroot()
    if len(site['nodes']) != 1:
        return divided_geometry(path, site, root)
    node = site['nodes'][0]
    junction = next(j for j in root.findall('junction') if j.get('id') == node)
    if junction.get('type') not in ('priority', 'right_before_left', 'priority_stop'):
        raise ValueError('Expected an unsignalised crossing')
    edges = {e.get('id'): e for e in root.findall('edge')}
    inner = {l.get('id'): dict(l.attrib) for e in edges.values() if e.get('function') == 'internal'
             for l in e.findall('lane')}
    incoming = {k: e for k, e in edges.items() if e.get('to') == node}
    turns = [dict(c.attrib) for c in root.findall('connection') if c.get('from') in incoming]
    after = {c.get('from') + '_' + c.get('fromLane'): c.get('via')
             for c in root.findall('connection') if c.get('from', '').startswith(':')}
    indices = {lane: i for i, lane in enumerate(junction.get('intLanes').split())}
    requests = [dict(r.attrib) for r in junction.findall('request')]
    paths, moving = {}, []
    for t in turns:
        via, path = t['via'], []
        while via:
            if via in path or via not in inner:
                raise ValueError('Bad internal path')
            path.append(via)
            via = after.get(via)
        t['index'] = indices[path[-1]]
        t['path'] = path
        moving.append((sum(float(inner[l]['length']) for l in path) + 5) /
                      min(float(inner[l]['speed']) for l in path))
        if 'tl' in t:
            raise ValueError('Movement already signalled')
    turns.sort(key=lambda t: t['index'])
    if [t['index'] for t in turns] != list(range(len(requests))):
        raise ValueError('Request table coverage differs from movements')
    headings = {}
    for k, e in incoming.items():
        points = [tuple(map(float, p.split(',')[:2])) for p in e.find('lane').get('shape').split()]
        a, b = points[-2:]
        headings[k] = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 360
    speed = max(float(l.get('speed')) for e in incoming.values() for l in e.findall('lane'))
    return dict(node=node, nodes=[node], turns=turns, requests=requests, headings=headings,
                incoming_lanes={k: len(e.findall('lane')) for k, e in incoming.items()},
                clearance=math.ceil(max(moving)) + 1, moving_clearance=max(moving),
                yellow=max(4, math.ceil(1 + speed / 6)), max_approach_speed=speed,
                internal_red_gates=0, cycle=site['cycle'])



def divided_geometry(path, site, root):
    """One clock at separated offset arms; refuse any unproved intermediate gate."""
    connectors = [e.get('id') for e in root.findall('edge')
                  if e.get('from') in site['nodes'] and e.get('to') in site['nodes']]
    if connectors:
        raise ValueError('Connecting roads need a joint path/gate proof: ' + ' '.join(connectors))
    parts = [geometry(path, dict(site, nodes=[n])) for n in site['nodes']]
    lanes = {l.get('id'): l for e in root.findall('edge') for l in e.findall('lane')}
    boxes = []
    for part in parts:
        points = [tuple(map(float, point.split(',')[:2]))
                  for t in part['turns'] for lane in t['path']
                  for point in lanes[lane].get('shape').split()]
        boxes.append((min(p[0] for p in points)-2.5, min(p[1] for p in points)-2.5,
                      max(p[0] for p in points)+2.5, max(p[1] for p in points)+2.5))
    for a, b in itertools.combinations(boxes, 2):
        if not (a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1]):
            raise ValueError('Parts have overlapping path bounds; cross-part conflicts unproved')
    total = sum(len(p['turns']) for p in parts)
    turns, requests, headings, incoming = [], [], {}, {}
    offset = 0
    for part in parts:
        size = len(part['turns'])
        for turn in part['turns']:
            turns.append(dict(turn, index=turn['index']+offset, junction=part['node']))
        for request in part['requests']:
            r = dict(request, index=str(int(request['index'])+offset))
            for field in ('foes', 'response'):
                r[field] = '0' * (total-offset-size) + request[field] + '0' * offset
            requests.append(r)
        headings.update(part['headings'])
        incoming.update(part['incoming_lanes'])
        offset += size
    return dict(node='provisional_' + site['id'], nodes=site['nodes'], turns=turns, requests=requests,
                headings=headings, incoming_lanes=incoming, cycle=site['cycle'],
                clearance=max(p['clearance'] for p in parts),
                moving_clearance=max(p['moving_clearance'] for p in parts),
                yellow=max(p['yellow'] for p in parts),
                max_approach_speed=max(p['max_approach_speed'] for p in parts),
                internal_red_gates=0, connectors=connectors, expanded_path_bounds=boxes,
                shared_control_proof='Separated offset arms, no direct connector or intermediate gate; one clock')


def compatible(g, i, j):
    r = g['requests']
    foes = bit(r, i, 'foes', j) or bit(r, j, 'foes', i)
    return not foes or bit(r, i, 'response', j) or bit(r, j, 'response', i)


def green_state(g, active):
    state = ['r'] * len(g['turns'])
    for i in active:
        yields = any(bit(g['requests'], i, 'response', j) for j in active if j != i)
        state[i] = 'g' if yields else 'G'
    return ''.join(state)


def allocate(total, weights):
    if total < len(weights) or total != int(total) or any(w <= 0 for w in weights):
        raise ValueError('Cycle cannot fit positive integer greens')
    # Proportional integer quotas, with a one-second floor.
    ideal = [total * w / sum(weights) for w in weights]
    greens = [max(1, math.floor(v)) for v in ideal]
    while sum(greens) < total:
        i = max(range(len(weights)), key=lambda k: (ideal[k] - greens[k], -k))
        greens[i] += 1
    while sum(greens) > total:
        eligible = [i for i, v in enumerate(greens) if v > 1]
        if not eligible:
            raise ValueError('Impossible green allocation')
        i = max(eligible, key=lambda k: (greens[k] - ideal[k], -k))
        greens[i] -= 1
    return greens


def programme(g, kind):
    if kind not in ('rule', 'alternative'):
        raise ValueError('Unknown programme')
    axes, remaining = [], sorted(g['headings'])
    while remaining:
        a = remaining.pop(0)
        opposite = [b for b in remaining if abs((g['headings'][b] - g['headings'][a]) % 360 - 180) <= 30]
        group = [a]
        if opposite:
            b = min(opposite, key=lambda b: (abs((g['headings'][b] - g['headings'][a]) % 360 - 180), b))
            remaining.remove(b)
            group.append(b)
        axes.append(group)
    stages = []
    for axis in axes:
        parts = (False, True) if kind == 'alternative' else (None,)
        for left in parts:
            active = [i for i, t in enumerate(g['turns']) if t['from'] in axis and
                      (left is None or (t.get('dir') in ('l', 'L', 't')) == left)]
            split = []
            for i in active:
                stage = next((s for s in split if all(compatible(g, i, j) for j in s)), None)
                if stage is None:
                    split.append([i])
                else:
                    stage.append(i)
            stages.extend(split)
    weights = [len({(g['turns'][i]['from'], g['turns'][i]['fromLane']) for i in active}) for active in stages]
    greens = allocate(g['cycle'] - len(stages) * (g['yellow'] + g['clearance']), weights)
    phases = []
    for active, green in zip(stages, greens, strict=True):
        state = green_state(g, active)
        phases.extend([dict(duration=green, state=state),
                       dict(duration=g['yellow'], state=''.join('y' if s in 'Gg' else 'r' for s in state)),
                       dict(duration=g['clearance'], state='r' * len(state))])
    validate(g, phases)
    return dict(phases=phases, weights=weights, stages=stages, greens=greens)


def validate(g, phases):
    n = len(g['turns'])
    if not phases or len(phases) % 3 or sum(p['duration'] for p in phases) != g['cycle']:
        raise ValueError('Invalid cycle or stage sequence')
    for i in range(n):
        if not any(p['state'][i] in 'Gg' for p in phases):
            raise ValueError('Movement never green')
    for green, yellow, red in zip(phases[::3], phases[1::3], phases[2::3]):
        for p in (green, yellow, red):
            if len(p['state']) != n or p['duration'] <= 0 or int(p['duration']) != p['duration']:
                raise ValueError('Invalid phase')
        if yellow['duration'] < g['yellow'] or red['duration'] < g['clearance']:
            raise ValueError('Insufficient yellow or clearing')
        if red['state'] != 'r' * n:
            raise ValueError('Clearing is not all red')
        if any(s not in 'Ggr' for s in green['state']):
            raise ValueError('Invalid green colour')
        if yellow['state'] != ''.join('y' if s in 'Gg' else 'r' for s in green['state']):
            raise ValueError('Missing yellow transition')
        active = [i for i, s in enumerate(green['state']) if s in 'Gg']
        for i, j in itertools.combinations(active, 2):
            r = g['requests']
            if not (bit(r, i, 'foes', j) or bit(r, j, 'foes', i)):
                continue
            if green['state'][i] == green['state'][j] == 'G':
                raise ValueError('Conflicting priority greens')
            if not ((green['state'][i] == 'g' and bit(r, i, 'response', j)) or
                    (green['state'][j] == 'g' and bit(r, j, 'response', i))):
                raise ValueError('Conflict without existing yielding rule')


def set_attr(text, key, value):
    pattern = rf' {key}="[^"]*"'
    if re.search(pattern, text.split('\n', 1)[0]):
        return re.sub(pattern, f' {key}="{value}"', text, count=1)
    position = text.find('/>') if '/>' in text.split('\n', 1)[0] else text.find('>')
    return text[:position] + f' {key}="{value}"' + text[position:]


def logic(g, program, kind):
    lines = [f'    <tlLogic id="{g["node"]}" type="static" programID="provisional_{kind}" offset="0">\n']
    lines += [f'        <phase duration="{p["duration"]}" state="{p["state"]}"/>\n' for p in program['phases']]
    return ''.join(lines) + '    </tlLogic>\n'


def whitelist(patches):
    junctions, connections = {}, {}
    for patch in patches:
        g = patch['geometry']
        for node in g.get('nodes', [g['node']]):
            if node in junctions:
                raise ValueError('Two patches change the same junction')
            junctions[node] = g['node']
        for turn in g['turns']:
            key = tuple(turn[k] for k in ('from', 'to', 'fromLane', 'toLane'))
            if key in connections:
                raise ValueError('Two patches change the same movement')
            connections[key] = g['node'], turn['index']
    return junctions, connections


def transform(tag, text, patches, rules=None):
    if tag not in ('junction', 'connection'):
        return text
    junctions, connections = rules if rules is not None else whitelist(patches)
    a = attrs(text)
    if tag == 'junction' and a.get('id') in junctions:
        return set_attr(text, 'type', 'traffic_light')
    if tag == 'connection':
        key = tuple(a.get(k) for k in ('from', 'to', 'fromLane', 'toLane'))
        if key in connections:
            if 'tl' in a or 'linkIndex' in a:
                raise ValueError('Source movement already controlled')
            node, index = connections[key]
            return set_attr(set_attr(text, 'tl', node), 'linkIndex', str(index))
    return text


def apply(source, target, patches):
    if Path(source).resolve() == Path(target).resolve():
        raise ValueError('Never overwrite source')
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_suffix('.part.gz')
    counts = Counter()
    rules = whitelist(patches)
    inserted = False
    with gzip.open(part, 'wt', compresslevel=1) as stream:
        for tag, text in blocks(source):
            if not inserted and tag == 'junction':
                for p in patches:
                    stream.write(logic(p['geometry'], p['programme'], p['kind']))
                inserted = True
            new = transform(tag, text, patches, rules)
            if new != text:
                counts[tag] += 1
            stream.write(new)
    expected = Counter(junction=sum(len(p['geometry'].get('nodes', [p['geometry']['node']])) for p in patches), connection=sum(len(p['geometry']['turns']) for p in patches))
    if counts != expected:
        part.unlink()
        raise ValueError('Patch extent differs from whitelist')
    part.replace(target)
    return prove(source, target, patches)


def prove(source, target, patches):
    actual = iter(blocks(target))
    rules = whitelist(patches)
    count, added = 0, 0
    for tag, text in blocks(source):
        if tag == 'junction' and not added and patches:
            for patch in patches:
                t, block = next(actual)
                if t != 'tlLogic' or block != logic(patch['geometry'], patch['programme'], patch['kind']):
                    raise ValueError('Wrong controller bytes')
            added = len(patches)
        actual_tag, actual_text = next(actual)
        if actual_tag != tag or actual_text != transform(tag, text, patches, rules):
            raise ValueError('Byte proof failed outside whitelist')
        count += 1
    if next(actual, None) is not None or added != len(patches):
        raise ValueError('Extra or missing elements')
    return dict(status='VERIFIED strict text comparison; ASSUMED programme', passed=True,
                original_blocks_checked=count, controllers_added=added,
                source_content_sha256=digest(source, True), patched_content_sha256=digest(target, True))


def build():
    for site in json.loads((EVIDENCE / 'sites.json').read_text()):
        existing = EVIDENCE / (site['id'] + '_patch.json')
        if existing.exists():
            saved = json.loads(existing.read_text())
            if 'geometry' not in saved:
                raise ValueError('Existing rejected geometry needs explicit review before rebuilding')
            fresh = geometry(EVIDENCE / (site['report'] + '.net.xml.gz'), site)
            if 'nodes' not in saved['geometry']:
                fresh.pop('nodes', None)
            if json.dumps(fresh, sort_keys=True) != json.dumps(saved['geometry'], sort_keys=True):
                raise ValueError('Stale geometry: preserve previous evidence before rebuilding')
            for kind in ('rule', 'alternative'):
                try:
                    current = programme(fresh, kind)
                except ValueError as error:
                    if saved.get(kind, {}).get('passed') or saved.get(kind, {}).get('reason') != str(error):
                        raise ValueError('Stale programme rejection') from error
                    continue
                if not saved.get(kind, {}).get('passed') or current != saved[kind]['patch']['programme']:
                    raise ValueError('Stale programme: preserve previous evidence before rebuilding')
                output = WORK / (site['id'] + '_' + kind + '.net.xml.gz')
                if output.exists():
                    prove(EVIDENCE / (site['report'] + '.net.xml.gz'), output, [saved[kind]['patch']])
                else:
                    apply(EVIDENCE / (site['report'] + '.net.xml.gz'), output, [saved[kind]['patch']])
            print(site['id'], 'CACHED programme and byte checks PASS', flush=True)
            continue
        result = dict(site=site, status='ASSUMED programme; MAPPED geometry')
        try:
            g = geometry(EVIDENCE / (site['report'] + '.net.xml.gz'), site)
            result['geometry'] = g
            for kind in ('rule', 'alternative'):
                try:
                    p = dict(geometry=g, kind=kind, programme=programme(g, kind))
                    proof = apply(EVIDENCE / (site['report'] + '.net.xml.gz'),
                                  WORK / (site['id'] + '_' + kind + '.net.xml.gz'), [p])
                    result[kind] = dict(patch=p, proof=proof, passed=True)
                    print(site['id'], kind, 'PASS', 'cycle', g['cycle'], 'green', p['programme']['greens'],
                          'yellow', g['yellow'], 'clearing', g['clearance'], flush=True)
                except ValueError as e:
                    result[kind] = dict(passed=False, reason=str(e))
                    print(site['id'], kind, 'REJECTED', str(e), flush=True)
        except ValueError as e:
            result['reason'] = str(e)
            print(site['id'], 'REJECTED', str(e), flush=True)
        save(EVIDENCE / (site['id'] + '_patch.json'), result)


if __name__ == '__main__':
    build()
