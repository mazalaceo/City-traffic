"""Replace selected lane links on a copy of a finished SUMO junction."""
from collections import Counter
import math
from pathlib import Path
import sys
import subprocess
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'checks'))
import runfiles


def signature(el):
    return el.tag, tuple(sorted(el.items())), tuple(signature(child) for child in el)


# ASSUMED trials. Each tuple is (incoming edge, outgoing edge, old lane, new lane).
# Only the receiving lane changes. Lane zero is on the right.
CHANGES = {
    1: [('39904951#2~3', '39904951#2-AddedOffRampEdge', 1, 0),
        ('-1000000045676#0', '39904951#2-AddedOffRampEdge', 2, 0)],
    2: [('741855439', '741855440#0', 1, 0)],
    3: [('-1000000045703', '159026667#3~5', 0, 1),
        ('159026667#3~5', '90810958#3', 1, 0)],
    4: [('443496061#4~16', '1428339672#1', 1, 0),
        ('198680844#1~6', '1428339672#1', 3, 0)],
    5: [('845269160#1~2', '619300021', 1, 0)],
    6: [('1000000017054', '-619300028', 0, 1)],
    7: [('-1546395017#0', '1528152091#0', 1, 0)],
    8: [('1000000008688#1', '1343517839#2~1', 0, 1)],
    9: [('-1000000011242#0', '1394074576#1', 2, 1)],
    10: [('922862750', '1047090956', 1, 0)],
    11: [('-1528152090~2', '1528252074#0', 1, 0)],
}


def normal_links(net):
    return [c for c in net.findall('connection') if not c.get('from').startswith(':')]


def link(c):
    return c.get('from'), c.get('to'), int(c.get('fromLane')), int(c.get('toLane'))


def write_patch(net, changes, path):
    replace = {(a, b, old): new for a, b, old, new in changes}
    matches = Counter((a, b, j) for a, b, i, j in map(link, normal_links(net)))
    if len(replace) != len(changes) or any(matches[key] != 1 for key in replace):
        raise ValueError('Missing or ambiguous replacement')
    patch = ET.Element('connections')
    expected = Counter()
    for c in normal_links(net):
        a, b, i, j = link(c)
        if (a, b, j) in replace:
            ET.SubElement(patch, 'delete', {'from': a, 'to': b, 'fromLane': str(i), 'toLane': str(j)})
            j = replace.pop((a, b, j))
            ET.SubElement(patch, 'connection', {'from': a, 'to': b, 'fromLane': str(i), 'toLane': str(j)})
        expected[a, b, i, j] += 1
    if replace or max(expected.values()) != 1:
        raise ValueError('Missing or duplicate connection')
    ET.indent(patch)
    ET.ElementTree(patch).write(path)
    return expected


def speeds(root):
    """The speed on each link, including any second internal lane."""
    lanes = {l.get('id'): float(l.get('speed')) for l in root.iter('lane')}
    onward = {c.get('from') + '_' + c.get('fromLane'): c.get('via')
              for c in root.findall('connection') if c.get('from').startswith(':')}
    result = {}
    for c in normal_links(root):
        via = c.get('via')
        speed = lanes[via]
        while via:
            if lanes[via] != speed:
                raise ValueError('Inconsistent internal speeds', link(c))
            via = onward.get(via)
        result[link(c)] = speed
    return result


def cap_speeds(path, base, generated):
    """Prevent a redrawn turn from receiving a higher speed limit."""
    old, new = speeds(base), speeds(generated)
    patch = ET.parse(path)
    caps = {}
    for drop, add in zip(patch.findall('delete'), patch.findall('connection'), strict=True):
        previous = old[link(drop)]
        if new[link(add)] > previous:
            caps[link(add)] = previous
            add.set('speed', str(previous))
    if caps:
        patch.write(path)
    return caps


def convert(site, directory):
    before = directory / 'before.net.xml'
    base = ET.parse(before).getroot()
    patch = directory / 'trial.con.xml'
    expected = write_patch(base, CHANGES[site], patch)
    output = directory / 'converted.net.xml'
    cmd = [runfiles.sumo_binary('netconvert'), '-s', str(before), '-x', str(patch), '-o', str(output),
           '--offset.disable-normalization', '--no-turnarounds']
    if site == 6:
        # Otherwise the converter moves the end of this 24 cm road by 5 m.
        road = base.find("edge[@id='-619300028']")
        shape = ET.Element('edges')
        edge = ET.SubElement(shape, 'edge', id=road.get('id'))
        for lane in road.findall('lane'):
            ET.SubElement(edge, 'lane', index=lane.get('index'), shape=lane.get('shape'))
        keep = directory / 'keep.edg.xml'
        ET.ElementTree(shape).write(keep)
        cmd += ['-e', str(keep)]
    def rebuild():
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        (directory / 'conversion.log').write_text(result.stderr)
        if result.returncode:
            raise ValueError(result.stderr)
        root = ET.parse(output).getroot()
        actual = Counter(map(link, normal_links(root)))
        if actual != expected:
            raise ValueError((expected - actual, actual - expected))
        return root

    generated = rebuild()
    caps = cap_speeds(patch, base, generated)
    if caps:
        output.replace(directory / 'uncapped.net.xml')
        return base, rebuild(), speeds(generated)
    return base, generated, speeds(generated)


def inside(el, nodes, ends):
    """Only the edited junction and its internal lanes, requests and links."""
    key = el.get('id')
    if el.tag == 'connection':
        key = el.get('from')
        if not key.startswith(':'):
            return ends[key] in nodes
    elif el.tag == 'junction' and not key.startswith(':'):
        return key in nodes
    elif el.tag not in ('edge', 'junction'):
        return False
    return key.startswith(':') and key[1:].rsplit('_', 2 if el.tag == 'junction' else 1)[0] in nodes


def graft(base, rebuilt, nodes):
    ends = {e.get('id'): e.get('to') for e in base.findall('edge')}
    out = ET.Element('net', base.attrib)
    for tag in ('location', 'type', 'edge', 'tlLogic', 'junction', 'connection'):
        old = [el for el in base.findall(tag) if not inside(el, nodes, ends)]
        new = [el for el in rebuilt.findall(tag) if inside(el, nodes, ends)]
        # SUMO reads normal junctions before internal junctions.
        if tag == 'junction':
            out.extend(sorted(old + new, key=lambda el: el.get('id').startswith(':')))
        else:
            out.extend(old + new)
    return out


def check_joins(net, nodes):
    lanes = {l.get('id'): l.get('shape').split() for l in net.iter('lane')}
    for c in net.findall('connection'):
        a, b, i, j = link(c)
        start, end = f'{a}_{i}', c.get('via', f'{b}_{j}')
        internal = a if a.startswith(':') else c.get('via').rsplit('_', 1)[0]
        if internal[1:].rsplit('_', 1)[0] in nodes:
            p = list(map(float, lanes[start][-1].split(',')))
            q = list(map(float, lanes[end][0].split(',')))
            if math.dist(p, q) > 0.02:  # ASSUMED rounding allowance in metres
                raise ValueError((start, end, p, q))


def build(site, directory):
    base, rebuilt, automatic = convert(site, directory)
    ends = {e.get('id'): e.get('to') for e in base.findall('edge')}
    nodes = {ends[a] for a, b, old, new in CHANGES[site]}
    out = graft(base, rebuilt, nodes)
    def keys(net):
        return Counter((link(c)[:3], c.get('tl'), c.get('linkIndex'), c.get('linkIndex2'),
                        c.get('allow'), c.get('disallow')) for c in normal_links(net))
    if keys(base) != keys(out):
        raise ValueError('Changed approach, turn, signal or permission')
    check_joins(out, nodes)
    verify(base, out, automatic, directory / 'trial.con.xml')
    ET.indent(out)
    ET.ElementTree(out).write(directory / 'after.net.xml', encoding='utf-8')


def verify(base, out, automatic, path):
    """Validate the actual cut-out, not just netconvert's intermediate file."""
    def roads(net):
        return {e.get('id'): signature(e) for e in net.findall('edge') if not e.get('function')}

    if roads(base) != roads(out):
        raise ValueError('Road changed')
    if list(map(signature, base.findall('tlLogic'))) != list(map(signature, out.findall('tlLogic'))):
        raise ValueError('Signal program changed')
    lanes = {l.get('id'): (l.get('allow'), l.get('disallow')) for l in base.iter('lane')}
    old, new = speeds(base), speeds(out)
    expected = old.copy()
    patch = ET.parse(path)
    for drop, add in zip(patch.findall('delete'), patch.findall('connection'), strict=True):
        a, b, i, j = link(drop)
        target = link(add)
        if target[:3] != (a, b, i) or lanes[f'{b}_{j}'] != lanes[f'{b}_{target[3]}']:
            raise ValueError('Changed turn or receiving permissions')
        expected[target] = min(expected.pop(link(drop)), automatic[target])
    if expected != new:
        raise ValueError('Unexpected link or internal speed change')


def evidence(site, directory):
    """Audit the saved trial, including converter changes outside the patch."""
    base = ET.parse(directory / 'before.net.xml')
    out = ET.parse(directory / 'after.net.xml')
    path = directory / 'trial.con.xml'
    patch = ET.parse(path)
    capped = any(c.get('speed') for c in patch.findall('connection'))
    automatic = speeds(ET.parse(directory / ('uncapped.net.xml' if capped else 'converted.net.xml')))
    verify(base, out, automatic, path)

    old, new = speeds(base), speeds(out)
    targets = {link(d): link(a) for d, a in zip(patch.findall('delete'), patch.findall('connection'), strict=True)}
    current = {link(c): c for c in normal_links(out)}
    for c in normal_links(base):
        k = link(c)
        dest = targets.get(k, k)
        if k in targets or any(c.get(f) != current[dest].get(f) for f in ('dir', 'state')):
            yield dict(site=site, approach=k[0], exit=k[1], from_lane=k[2], old_lane=k[3], new_lane=dest[3],
                       old_speed=old[k], automatic_speed=automatic[dest], final_speed=new[dest],
                       old_dir=c.get('dir'), new_dir=current[dest].get('dir'),
                       old_state=c.get('state'), new_state=current[dest].get('state'))
