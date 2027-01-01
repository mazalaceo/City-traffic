"""Small streaming readers; source files are never changed."""

from collections import defaultdict
import gzip
import hashlib
import json
import math
from pathlib import Path
import re
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
SITES = {
    "sambuu": {"1653176512", "200778676"},
    "zaluu": {"cluster_1054352853_200778875_2351898127_2351898128",
              "8708814705", "8708814706"},
}
SEEDS = (42, 7, 1042)
BIN = Path('/usr/local/lib/python3.13/site-packages/sumo/bin')
MAIN = {'motorway', 'trunk', 'primary', 'secondary'}
WAIT_LIFT = re.compile(r"Teleporting vehicle '([^']+)'; waited too long \(([^)]+)\), lane='([^']+)', time=([\d.]+)")
HIT_LIFT = re.compile(r"Teleporting vehicle '([^']+)'; (junction collision|collision) with vehicle '([^']+)', lane='([^']+)'.*?time=([\d.]+)")


def opened(path, mode='rt'):
    opener = gzip.open if str(path).endswith('.gz') else open
    if 'b' in mode:
        return opener(path, mode)
    return opener(path, mode, encoding='utf-8', newline='')


def blocks(path):
    """Yield original text chunks, including whitespace and the file header."""
    with opened(path) as stream:
        header = []
        for line in stream:
            header.append(line)
            if line.startswith('<net '):
                break
        yield 'header', ''.join(header)
        indent = None
        for line in stream:
            match = re.match(r'( +)<(\w+)\b', line)
            if match and indent is None:
                indent = match[1]
            if not match or match[1] != indent:
                yield '', line
                continue
            tag = match[2]
            if not line.rstrip().endswith(('/>', f'</{tag}>')):
                part = [line]
                for line in stream:
                    part.append(line)
                    if line.startswith(f'{indent}</{tag}>'):
                        break
                line = ''.join(part)
            yield tag, line


def elements(path):
    """Top-level XML elements, clearing the root to bound memory."""
    with opened(path, 'rb') as stream:
        iterator = ET.iterparse(stream, events=('start', 'end'))
        _, root = next(iterator)
        depth = 0
        for event, element in iterator:
            depth += 1 if event == 'start' else -1
            if depth == 0:
                yield element
                root.clear()


def xy(shape):
    return [tuple(map(float, p.split(',')[:2])) for p in shape.split()]


def shape_text(points):
    return ' '.join(f'{x:.2f},{y:.2f}' for x, y in points)


def checksum(path):
    value = hashlib.sha256()
    with open(path, 'rb') as stream:
        for part in iter(lambda: stream.read(1024 * 1024), b''):
            value.update(part)
    return value.hexdigest()


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n')


def write_xml(path, root):
    path.parent.mkdir(parents=True, exist_ok=True)
    ET.indent(root)
    ET.ElementTree(root).write(path, encoding='utf-8', xml_declaration=True)


def lifts(path):
    found = []
    for line in path.read_text().splitlines():
        if "Teleporting vehicle '" not in line:
            continue
        wait, hit = WAIT_LIFT.search(line), HIT_LIFT.search(line)
        if wait:
            car, reason, lane, time = wait.groups()
        elif hit:
            car, reason, _, lane, time = hit.groups()
        else:
            raise ValueError('Unknown lift format')
        found.append(dict(car=car, reason=reason, lane=lane, time=float(time.rstrip('.'))))
    return found


def settings(path):
    head = path.open().read(12000)
    match = re.search(r'<sumoConfiguration\b.*?</sumoConfiguration>', head, re.S)
    if not match:
        raise ValueError('Missing source configuration')
    return {e.tag: e.get('value') for group in ET.fromstring(match[0]) for e in group}


def vehicles(path):
    for car in elements(path):
        if car.tag == 'vType':
            yield car
            continue
        if car.tag != 'vehicle':
            raise ValueError('Expected individual vehicles: ' + car.tag)
        route = car.find('route')
        if route is None or car.find('routeDistribution') is not None:
            raise ValueError('Missing or ambiguous vehicle route')
        yield car


def connection_key(c):
    return c.get('from'), c.get('fromLane'), c.get('to'), c.get('toLane')


class Network:
    def __init__(self, path):
        self.path = path
        self.edges, self.nodes, self.types, self.lights = {}, {}, {}, {}
        self.connections = []
        self.root_attrs, self.location = {}, None
        self.lanes = {}
        for tag, text in blocks(path):
            if tag == 'header':
                self.root_attrs = ET.fromstring(text[text.rfind('<net '):] + '</net>').attrib
            elif tag:
                e = ET.fromstring(text)
                if tag == 'edge':
                    self.edges[e.get('id')] = e
                    for lane in e.findall('lane'):
                        self.lanes[lane.get('id')] = lane
                elif tag == 'junction':
                    self.nodes[e.get('id')] = e
                elif tag == 'type':
                    self.types[e.get('id')] = e
                elif tag == 'tlLogic':
                    self.lights[e.get('id')] = e
                elif tag == 'connection':
                    self.connections.append(e)
                elif tag == 'location':
                    self.location = e
        self.normal = {k: e for k, e in self.edges.items() if e.get('from')}
        self.outgoing = defaultdict(list)
        for c in self.connections:
            self.outgoing[(c.get('from'), c.get('fromLane'))].append(c)

    def width(self, edge, lane):
        return float(lane.get('width', self.types.get(edge.get('type'), ET.Element('type')).get('width', '3.2')))

    def coord(self, node):
        n = self.nodes[node]
        return float(n.get('x')), float(n.get('y'))

    def cut(self, nodes):
        """Keep exact local geometry and controls; terminate only outer roads."""
        import copy
        root = ET.Element('net', self.root_attrs)
        if self.location is not None:
            root.append(copy.deepcopy(self.location))
        root.extend(copy.deepcopy(list(self.types.values())))
        normal = {k: e for k, e in self.normal.items() if e.get('from') in nodes or e.get('to') in nodes}
        inside = {k: e for k, e in self.edges.items() if k.startswith(':') and k[1:].rsplit('_', 1)[0] in nodes}
        root.extend(copy.deepcopy(list(inside.values()) + list(normal.values())))
        connections = [c for c in self.connections if
                       (c.get('from') in normal and normal[c.get('from')].get('to') in nodes)
                       or c.get('from') in inside]
        tls = {c.get('tl') for c in connections if c.get('tl')}
        root.extend(copy.deepcopy([self.lights[t] for t in sorted(tls)]))
        root.extend(copy.deepcopy([n for k, n in self.nodes.items() if k in nodes or
                                  (k.startswith(':') and k[1:].rsplit('_', 2)[0] in nodes)]))
        ends = {e.get(a) for e in normal.values() for a in ('from', 'to')} - nodes
        for n in sorted(ends):
            inc = [l.get('id') for e in normal.values() if e.get('to') == n for l in e.findall('lane')]
            x, y = self.coord(n)
            ET.SubElement(root, 'junction', id=n, type='dead_end', x=str(x), y=str(y),
                          incLanes=' '.join(inc), intLanes='')
        root.extend(copy.deepcopy(connections))
        return root

    def paths(self, nodes):
        """Every edge path through the site; lanes may change on normal edges."""
        incident = {k: e for k, e in self.normal.items() if e.get('from') in nodes or e.get('to') in nodes}
        entering = {k for k, e in incident.items() if e.get('from') not in nodes}
        allowed = defaultdict(set)
        first_lanes = defaultdict(set)
        for c in self.connections:
            a, b = c.get('from'), c.get('to')
            if a in incident and b in incident and incident[a].get('to') in nodes:
                allowed[a].add(b)
                first_lanes[a, b].add(c.get('fromLane'))
        result = []
        def walk(path):
            edge = path[-1]
            if incident[edge].get('to') not in nodes:
                for lane in sorted(first_lanes[path[0], path[1]]):
                    result.append(dict(edges=path, start_lane=lane))
                return
            for next_edge in sorted(allowed[edge]):
                if next_edge in path:
                    raise ValueError('Cycle in site paths; cannot silently truncate')
                walk(path + [next_edge])
        for edge in sorted(entering):
            walk([edge])
        return result
