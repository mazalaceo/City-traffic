"""TRIPS REPORT NEW_TRIPS [--net OLD]: move removed ends to nearest legal same way."""
import argparse
import csv
import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from common import PREFIXES, opened

LEGAL_WAYS = {'1321626623': '1527901559', '1526720477': '1526814849',
              '1526814848': '1526814848', '1513454028': '1513454028'}

DEFAULT_NET = '/home/lane/data/v25p/working.net.xml.gz'


def way(edge):
    m = re.match(r'-?(\d+)', edge)
    return m[1] if m else edge


def points(shape):
    return [tuple(map(float, p.split(',')[:2])) for p in shape.split()]


def point_at(shape, pos, length):
    lengths = [math.dist(a, b) for a, b in zip(shape, shape[1:])]
    offset = max(0, min(pos / length, 1)) * sum(lengths)
    for a, b, d in zip(shape, shape[1:], lengths):
        if offset <= d:
            r = offset / d if d else 0
            return tuple(x + r * (y - x) for x, y in zip(a, b))
        offset -= d
    return shape[-1]


def nearest(shape, point, length):
    total = sum(math.dist(a, b) for a, b in zip(shape, shape[1:]))
    best, done = (math.inf, 0), 0
    for a, b in zip(shape, shape[1:]):
        d = math.dist(a, b)
        r = min(1, max(0, sum((p-x)*(y-x) for p,x,y in zip(point,a,b)) / d**2)) if d else 0
        near = tuple(x + r * (y-x) for x,y in zip(a,b))
        best = min(best, (math.dist(near, point), (done + r*d) / total * length))
        done += d
    return best


def ring_roads(net):
    roads = {}
    bases = set(LEGAL_WAYS) | set(LEGAL_WAYS.values()) | {'653884074'}
    with opened(net) as f:
        for _, e in ET.iterparse(f):
            if e.tag == 'edge':
                eid = e.get('id')
                if way(eid) in bases:
                    lane = e.find('lane')
                    roads[eid] = dict(shape=points(lane.get('shape')), length=float(lane.get('length')),
                                      start=e.get('from'), end=e.get('to'))
                e.clear()
    return roads


def position(value, length, field):
    if value is None or value in ('base', 'max'):
        return length if field == 'arrivalPos' or value == 'max' else min(5.1, length)
    try:
        v = float(value)
    except ValueError:
        raise ValueError('cannot map a random or symbolic end position: ' + value) from None
    v = length + v if v < 0 else v
    if not 0 <= v <= length:
        raise ValueError('position outside source lane')
    return v


def move_end(edge, value, field, roads):
    if not edge.startswith(PREFIXES) and edge != '-653884074#1':
        return edge, value, None
    road = roads[edge]
    pos = position(value, road['length'], field)
    point = point_at(road['shape'], pos, road['length'])
    candidates = [(nearest(r['shape'], point, r['length']), e) for e, r in roads.items()
                  if not e.startswith('-') and way(e) == LEGAL_WAYS.get(way(edge), way(edge))]
    if not candidates:
        raise ValueError('no legal same street: ' + edge)
    (distance, newpos), newedge = min(candidates)
    newpos = round(newpos, 6)
    return newedge, str(newpos), dict(old_edge=edge, old_pos=pos, new_edge=newedge,
                                        new_pos=newpos, extra_metres=round(distance, 6))


def move(trips, report, target, net=DEFAULT_NET):
    if Path(target).exists() or Path(report).exists():
        raise ValueError('refusing to overwrite output')
    roads = ring_roads(net)
    tree = ET.parse(trips)
    rows, ids = [], []
    root = tree.getroot()
    for t in root:
        if t.tag != 'trip':
            raise ValueError('expected trips only; routed vehicles must be cut first')
        ids.append((t.get('id'), t.get('depart')))
        for field, posfield in [('from', 'departPos'), ('to', 'arrivalPos')]:
            newedge, newpos, row = move_end(t.get(field), t.get(posfield), posfield, roads)
            if row:
                t.set(field, newedge); t.set(posfield, newpos)
                if field == 'from':
                    t.set('departLane', 'best')
                rows.append(dict(status='VERIFIED geometry; ASSUMED nearest lane-0 rule', id=t.get('id'),
                                 end=field, **row))
    if len({i for i, _ in ids}) != len(ids):
        raise ValueError('duplicate trip ids')
    assert ids == [(t.get('id'), t.get('depart')) for t in root]
    tree.write(target, encoding='utf-8', xml_declaration=True)
    fields = ['status','id','end','old_edge','old_pos','new_edge','new_pos','extra_metres']
    with open(report, 'w') as f:
        writer = csv.DictWriter(f, fields); writer.writeheader(); writer.writerows(rows)
    return dict(trips=len(ids), moved_ends=len(rows))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('trips'); p.add_argument('report'); p.add_argument('new_trips')
    p.add_argument('--net', default=DEFAULT_NET)
    a = p.parse_args()
    print(move(a.trips, a.report, a.new_trips, a.net))


def reference_lanes(path):
    """First external lane per edge, for physical end projection."""
    with opened(path) as f:
        return {e.get("id"):e.find("lane").attrib for e in ET.parse(f).getroot().findall("edge") if e.get("from")}
