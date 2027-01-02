"""Read model fields; reuse the existing text-preserving map reader."""
import collections
import math
import os
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'one_way'))
from common import BIN, attrs, blocks, digest, opened, replace, run, save, write_map

DATA = Path(os.environ.get('DATA', str(Path.home() / 'data')))
NET = DATA / 'v25p' / 'working.net.xml.gz'
ROUTES = DATA / 'v25p' / 'routes.rou.xml'


def points(text):
    return [tuple(map(float, p.split(',')[:2])) for p in text.split()]


class Network:
    def __init__(self, parts):
        self.edges, self.nodes, self.types = {}, {}, {}
        self.next = collections.defaultdict(list)
        self.at = collections.defaultdict(set)
        for tag, text in parts:
            a = attrs(text)
            if tag == 'edge' and 'from' in a:
                e = ET.fromstring(text)
                self.edges[a['id']] = a | {'lanes': [dict(l.attrib) for l in e.findall('lane')]}
                for n in (a['from'], a['to']):
                    self.at[n].add(a['id'])
            elif tag == 'junction' and not a['id'].startswith(':'):
                self.nodes[a['id']] = a
            elif tag == 'type':
                self.types[a['id']] = a
            elif tag == 'connection' and not a['from'].startswith(':'):
                self.next[a['from']].append(a)

    def inner(self, nodes):
        return {e for n in nodes for e in self.at[n]
                if {self.edges[e]['from'], self.edges[e]['to']} <= set(nodes)}

    def controlled(self, nodes):
        return (any(self.nodes[n]['type'].startswith('traffic_light') for n in nodes)
                or any('tl' in c for n in nodes for e in self.at[n]
                       if self.edges[e]['to'] == n for c in self.next[e]))

    def paths(self, nodes):
        """Composed lane paths, keeping different external lane endpoints."""
        nodes = set(nodes)
        inner = self.inner(nodes)
        incoming = {e for n in nodes for e in self.at[n]
                    if self.edges[e]['to'] in nodes and self.edges[e]['from'] not in nodes}
        result = set()
        for edge in incoming:
            for lane in range(len(self.edges[edge]['lanes'])):
                todo, seen = [(edge, str(lane), True)], set()
                while todo:
                    e, index, priority = todo.pop()
                    if (e, index, priority) in seen:
                        continue
                    seen.add((e, index, priority))
                    for c in self.next[e]:
                        if c['fromLane'] != index:
                            continue
                        good = priority and c.get('state') in ('M', 'O')
                        if c['to'] in inner:
                            todo.append((c['to'], c['toLane'], good))
                        else:
                            result.add((edge, c['to'], str(lane), c['toLane'], good))
        return result

    def back(self, a, b):
        x, y = self.edges[a], self.edges[b]
        # Require an actual reversed street ID, not merely the same far node.
        return a.lstrip('-') == b.lstrip('-') and a != b and x['from'] == y['to']

    def width(self, node, excluded):
        by_neighbour = collections.defaultdict(float)
        for edge in self.at[node]:
            e = self.edges[edge]
            other = e['from'] if e['to'] == node else e['to']
            if other in excluded:
                continue
            default = self.types.get(e.get('type'), {}).get('width', '3.2')
            by_neighbour[other] += sum(float(l.get('width', default)) for l in e['lanes'])
        return max(by_neighbour.values(), default=0)


def classify(net, nodes):
    if net.controlled(nodes):
        return 'b_light', 'light: list only'
    inner = net.inner(nodes)
    gaps, missing = [], False
    for e in inner:
        a = net.edges[e]
        u, v = a['from'], a['to']
        d = math.dist(tuple(float(net.nodes[u][k]) for k in ('x', 'y')),
                      tuple(float(net.nodes[v][k]) for k in ('x', 'y')))
        wu, wv = net.width(u, set(nodes)), net.width(v, set(nodes))
        missing |= min(wu, wv) <= 0
        gaps.append(d - (wu + wv) / 2)
    if missing or not inner:
        return 'd_unclear', 'missing outside width or internal street'
    if any(g >= 7.5 for g in gaps):
        return 'c_outline', 'mapped clearance may hold a car: propose smaller outlines'
    if any(float(l['length']) >= 7.5 for e in inner for l in net.edges[e]['lanes']):
        return 'd_unclear', 'another internal lane has storage; do not swallow a real gap'
    return 'a_possible', 'geometry screen only; physical identity UNKNOWN'
