"""Measure sharp passenger connections without running cars."""
import collections
import csv
import gzip
import hashlib
import json
import math
import random
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = Path('/home/lane/data/v25p')
NET = DATA / 'working.net.xml.gz'
ROUTES = DATA / 'routes.rou.xml'
MAIN = {'highway.trunk', 'highway.primary', 'highway.secondary', 'highway.tertiary'}
NAMED = ('-1526720477~4', '1000000016535#1', '0', '0')


def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1048576), b''):
            h.update(block)
    return h.hexdigest()


def points(text):
    return [tuple(map(float, p.split(','))) for p in text.split()]


def unit(a, b):
    x, y = b[0] - a[0], b[1] - a[1]
    length = math.hypot(x, y)
    if not length:
        raise ValueError('zero segment')
    return x / length, y / length


def tangent(shape, last=False):
    pairs = list(zip(shape, shape[1:]))
    for a, b in reversed(pairs) if last else pairs:
        if math.dist(a, b) > 1e-8:
            return unit(a, b)
    raise ValueError('lane has no heading')


def minimum_radius(shape):
    radii = []
    for a, b, c in zip(shape, shape[1:], shape[2:]):
        cross = abs((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]))
        if cross > 1e-7:
            radii.append(math.dist(a, b)*math.dist(b, c)*math.dist(a, c)/(2*cross))
    return min(radii) if radii else math.inf


def passenger(lane):
    if lane.get('allow') is not None:
        return 'passenger' in lane.get('allow').split() or lane.get('allow') == 'all'
    return not ({'passenger', 'all'} & set(lane.get('disallow', '').split()))


class Map:
    def __init__(self, root):
        self.root = root
        self.edges = {e.get('id'): e for e in root.findall('edge')}
        self.lanes = {l.get('id'): l for e in self.edges.values() for l in e.findall('lane')}
        self.junctions = {j.get('id'): j for j in root.findall('junction')}
        self.connections = root.findall('connection')
        self.follow = {(c.get('from'), c.get('fromLane'), c.get('to'), c.get('toLane')): c
                       for c in self.connections if c.get('from').startswith(':')}

    def path(self, connection):
        via = connection.get('via')
        lanes = []
        while via:
            if via in lanes:
                raise ValueError('internal cycle')
            lanes.append(via)
            lane = self.lanes[via]
            edge = via.rsplit('_', 1)[0]
            c = self.follow[(edge, lane.get('index'), connection.get('to'), connection.get('toLane'))]
            via = c.get('via')
        shape = []
        for name in lanes:
            for p in points(self.lanes[name].get('shape')):
                if not shape or p != shape[-1]:
                    shape.append(p)
        return lanes, shape


def write_csv(path, rows):
    if not rows:
        return
    with open(path, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def route_uses(path):
    uses = collections.Counter()
    vehicles = 0
    with open(path, 'rb') as f:
        context = ET.iterparse(f, events=('start', 'end'))
        _, root = next(context)
        for event, e in context:
            if event == 'end' and e.tag == 'vehicle':
                routes = e.findall('route')
                if len(routes) != 1:
                    raise ValueError('expected exactly one assigned route per vehicle')
                seq = routes[0].get('edges').split()
                uses.update(zip(seq, seq[1:]))
                vehicles += 1
                root.clear()
    return uses, vehicles


def build():
    import pyproj
    m = Map(ET.parse(gzip.open(NET)).getroot())
    uses, vehicles = route_uses(ROUTES)
    loc = m.root.find('location')
    offset = tuple(map(float, loc.get('netOffset').split(',')))
    transform = pyproj.Transformer.from_crs(loc.get('projParameter'), 'EPSG:4326', always_xy=True)
    rows = []
    true_t = collections.Counter()
    total = 0
    for c in m.connections:
        if c.get('from').startswith(':'):
            continue
        a, b = m.edges[c.get('from')], m.edges[c.get('to')]
        la = m.lanes[c.get('from')+'_'+c.get('fromLane')]
        lb = m.lanes[c.get('to')+'_'+c.get('toLane')]
        internal, shape = m.path(c)
        if not all(passenger(l) for l in [la, lb]+[m.lanes[v] for v in internal]):
            continue
        total += 1
        n = uses[(a.get('id'), b.get('id'))]
        if c.get('dir') == 't':
            true_t['lane_turns'] += 1
            true_t['used_lane_turns'] += bool(n)
            continue
        pa, pb = points(la.get('shape')), points(lb.get('shape'))
        u, v = tangent(pa, True), tangent(pb)
        angle = math.degrees(math.acos(max(-1, min(1, u[0]*v[0]+u[1]*v[1]))))
        if angle < 150:
            continue
        dx, dy = pb[0][0]-pa[-1][0], pb[0][1]-pa[-1][1]
        side, along = u[0]*dy-u[1]*dx, u[0]*dx+u[1]*dy
        node = m.junctions[a.get('to')]
        lon, lat = transform.transform(float(node.get('x'))-offset[0], float(node.get('y'))-offset[1])
        radius = minimum_radius(shape)
        arc_length = sum(math.dist(p,q) for p,q in zip(shape,shape[1:]))
        # A path turning by angle needs at least radius * angle of travel.
        radius_bound = arc_length/math.radians(angle)
        screen_radius = min(radius,radius_bound)
        entry = tangent(shape)
        exit_heading = tangent(shape,True)
        heading_gap = lambda x,y: math.degrees(math.acos(max(-1,min(1,x[0]*y[0]+x[1]*y[1]))))
        rows.append(dict(junction=node.get('id'), x=node.get('x'), y=node.get('y'),
                         lon=round(lon, 7), lat=round(lat, 7), from_edge=a.get('id'), to_edge=b.get('id'),
                         from_lane=c.get('fromLane'), to_lane=c.get('toLane'),
                         from_name=a.get('name', 'UNKNOWN'), to_name=b.get('name', 'UNKNOWN'),
                         from_class=a.get('type', 'UNKNOWN'), to_class=b.get('type', 'UNKNOWN'),
                         heading_deg=round(angle, 4), sideways_m=round(side, 4), lengthwise_m=round(along, 4),
                         path_length_m=round(sum(float(m.lanes[v].get('length')) for v in internal), 4),
                         drawn_length_m=round(arc_length, 4),
                         min_radius_m=round(radius, 4) if math.isfinite(radius) else 'INF',
                         entry_heading_jump_deg=round(heading_gap(u,entry),4),
                         exit_heading_jump_deg=round(heading_gap(exit_heading,v),4),
                         radius_upper_bound_m=round(radius_bound,4),
                         radius_screen_m=round(screen_radius,4),
                         below_9m=screen_radius < 3.6, below_10m=screen_radius < 4.1,
                         below_11m=screen_radius < 4.6, below_12m=screen_radius < 5.1,
                         direction=c.get('dir'), light=bool(c.get('tl')), light_id=c.get('tl', ''),
                         edge_pair_uses=n, lane_uses='UNKNOWN',
                         kind='b' if abs(side) < 8 else 'c',
                         main_road=a.get('type') in MAIN or b.get('type') in MAIN,
                         internal_lanes=' '.join(internal),
                         geometry_status='MAPPED OpenStreetMap-derived v25p',
                         uses_status='VERIFIED routes.rou.xml edge pairs', physical_street_identity='UNKNOWN'))
    rows.sort(key=lambda r: (r['junction'], r['from_edge'], r['to_edge'], r['from_lane'], r['to_lane']))
    write_csv(HERE/'inventory.csv', rows)
    candidates = [r for r in rows if r['kind'] == 'b' and r['edge_pair_uses'] > 0]
    sample = random.Random(20270102).sample(candidates, 20)
    named = next(r for r in rows if tuple(r[k] for k in ('from_edge','to_edge','from_lane','to_lane')) == NAMED)
    if named not in sample:
        sample.append(named)
    (HERE/'sample.json').write_text(json.dumps(sample, indent=2)+'\n')
    summary = dict(status='SOFTWARE TEST; MAPPED geometry; VERIFIED file counts',
                   net_sha256=digest(NET), routes_sha256=digest(ROUTES), vehicles=vehicles,
                   passenger_lane_connections=total, true_t=dict(true_t),
                   true_t_edge_pair_uses=sum(uses[p] for p in {(c.get('from'),c.get('to')) for c in m.connections
                       if c.get('dir') == 't' and not c.get('from').startswith(':')
                       and passenger(m.lanes[c.get('from')+'_'+c.get('fromLane')])
                       and passenger(m.lanes[c.get('to')+'_'+c.get('toLane')])}),
                   counts={})
    for kind in ('b', 'c'):
        group = [r for r in rows if r['kind'] == kind]
        pairs = {(r['from_edge'], r['to_edge']) for r in group}
        summary['counts'][kind] = dict(lane_turns=len(group), used_lane_turns=sum(r['edge_pair_uses'] > 0 for r in group),
                                    edge_pairs=len(pairs), distinct_edge_pair_uses=sum(uses[p] for p in pairs),
                                    main_lane_turns=sum(r['main_road'] for r in group),
                                    radius_below={str(d):sum(r[f'below_{d}m'] for r in group) for d in (9,10,11,12)})
    summary['named'] = named
    (HERE/'inventory_summary.json').write_text(json.dumps(summary, indent=2)+'\n')
    print(json.dumps({k:v for k,v in summary.items() if k != 'named'}, indent=2))


if __name__ == '__main__':
    build()
