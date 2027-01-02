"""Make one-crossing laboratories and narrowly scoped waiting-point variants."""
import copy
import gzip
import json
import math
import xml.etree.ElementTree as ET

from shapely.geometry import LineString, Polygon

from inventory import HERE, NET, NAMED, Map, digest, passenger, points, tangent


def shape_text(shape):
    return ' '.join(f'{x:.6f},{y:.6f}' for x, y in shape)


def body(x, y, angle, length=5, width=1.8):
    """SUMO position is front centre; angle is clockwise from north."""
    a = math.radians(angle)
    u, v = (math.sin(a), math.cos(a)), (math.cos(a), -math.sin(a))
    return Polygon([(x-back*u[0]+side*v[0], y-back*u[1]+side*v[1])
                    for back, side in ((0, width/2), (length, width/2),
                                       (length, -width/2), (0, -width/2))])


def path_body(m, c, distance):
    """Heading is the chord from rear path position to front, as in SUMO FCD."""
    incoming = points(m.lanes[c.get('from')+'_'+c.get('fromLane')].get('shape'))
    _, path = m.path(c)
    road = LineString(incoming+path)
    offset = LineString(incoming).length+distance
    front = road.interpolate(offset)
    rear = road.interpolate(max(0,offset-5))
    angle = math.degrees(math.atan2(front.x-rear.x, front.y-rear.y))
    return body(front.x,front.y,angle)


def external_connections(m, node):
    return [c for c in m.connections if not c.get('from').startswith(':')
            and m.edges[c.get('from')].get('to') == node]


def connection(m, row):
    return next(c for c in m.connections if all(c.get(k) == str(row[v]) for k, v in
                [('from','from_edge'),('to','to_edge'),('fromLane','from_lane'),('toLane','to_lane')]))


def request_index(m, node, c):
    lanes, _ = m.path(c)
    return m.junctions[node].get('intLanes').split().index(lanes[-1])


def through_choice(m, row):
    turn = connection(m, row)
    j = m.junctions[row['junction']]
    ti = request_index(m, row['junction'], turn)
    req = j.findall('request')[ti]
    _, turnshape = m.path(turn)
    straight = []
    for c in external_connections(m, row['junction']):
        if c.get('dir') != 's':
            continue
        lanes, shape = m.path(c)
        if any(not passenger(m.lanes[v]) for v in lanes+[c.get('from')+'_'+c.get('fromLane'),c.get('to')+'_'+c.get('toLane')]):
            continue
        i = request_index(m, row['junction'], c)
        yields = req.get('response')[-1-i] == '1'
        named = row['from_edge'] == NAMED[0] and c.get('from') == '1526814849~1' and c.get('to') == '1526814849~2'
        distance = LineString(turnshape).distance(LineString(shape))
        same_approach = c.get('from') == row['from_edge'] and c.get('fromLane') == str(row['from_lane'])
        straight.append((not named, same_approach, not yields, distance, c.get('from'), c.get('fromLane'), c))
    return min(straight, key=lambda x:x[:-1])[-1] if straight else None


def isolate(m, node):
    """Keep the exact inner network and extend only dead-end boundaries."""
    root = ET.Element('net', m.root.attrib)
    location = m.root.find('location')
    if location is not None:
        root.append(copy.deepcopy(location))
    edges = [e for e in m.edges.values() if e.get('from') == node or e.get('to') == node]
    if any(e.get('from') == e.get('to') for e in edges):
        raise ValueError('self loop cannot be an isolated incident road')
    conns = external_connections(m, node)
    inner = {v.rsplit('_', 1)[0] for c in conns for v in m.path(c)[0]}
    for name in sorted(inner):
        root.append(copy.deepcopy(m.edges[name]))
    boundaries = []
    for n, e in enumerate(sorted(edges, key=lambda e:e.get('id'))):
        e = copy.deepcopy(e)
        incoming = e.get('to') == node
        name = f'boundary_{n}'
        e.set('from' if incoming else 'to', name)
        e.attrib.pop('shape', None)
        for lane in e.findall('lane'):
            shape = points(lane.get('shape'))
            extra = max(0, 150-float(lane.get('length')))
            u = tangent(shape, last=not incoming)
            p = shape[0] if incoming else shape[-1]
            q = (p[0]+(-1 if incoming else 1)*extra*u[0], p[1]+(-1 if incoming else 1)*extra*u[1])
            if extra:
                shape = [q]+shape if incoming else shape+[q]
            lane.set('shape', shape_text(shape))
            lane.set('length', str(float(lane.get('length'))+extra))
        root.append(e)
        p = points(e.find('lane').get('shape'))[0 if incoming else -1]
        boundaries.append(ET.Element('junction', id=name, type='dead_end', x=str(p[0]), y=str(p[1]),
                                     incLanes='' if incoming else ' '.join(l.get('id') for l in e.findall('lane')),
                                     intLanes='', shape=shape_text([p])))
    lights = {c.get('tl') for c in conns if c.get('tl')}
    for light in m.root.findall('tlLogic'):
        if light.get('id') in lights:
            root.append(copy.deepcopy(light))
    root.append(copy.deepcopy(m.junctions[node]))
    for j in m.junctions.values():
        if j.get('type') == 'internal' and j.get('id') in {l.get('id') for e in root.findall('edge') for l in e.findall('lane')}:
            root.append(copy.deepcopy(j))
    root.extend(boundaries)
    for c in m.connections:
        if c in conns or c.get('from') in inner:
            root.append(copy.deepcopy(c))
    return root


def split_polyline(shape, distance):
    before = [shape[0]]
    for i, (a, b) in enumerate(zip(shape, shape[1:])):
        length = math.dist(a, b)
        if distance < length:
            q = (a[0]+(b[0]-a[0])*distance/length, a[1]+(b[1]-a[1])*distance/length)
            return before+[q], [q]+shape[i+1:]
        before.append(b)
        distance -= length
    raise ValueError('split outside path')


def ribbon(m, c):
    names, shape = m.path(c)
    first = m.lanes[c.get('from')+'_'+c.get('fromLane')]
    last = m.lanes[c.get('to')+'_'+c.get('toLane')]
    shape = points(first.get('shape'))+shape+points(last.get('shape'))
    width = max(float(m.lanes[v].get('width', '3.2')) for v in names)
    return LineString(shape).buffer(width/2, cap_style=2)


def variant(root, row, mode, through):
    root = copy.deepcopy(root)
    if mode == 'base':
        return root, 'VERIFIED unchanged inner crossing'
    m = Map(root)
    c = connection(m, row)
    lanes, shape = m.path(c)
    if len(lanes) == 1:
        return root, 'NOT APPLICABLE: no internal waiting split; unchanged'
    if len(lanes) != 2 or any(len(m.edges[v.rsplit('_',1)[0]].findall('lane')) != 1 for v in lanes):
        raise ValueError('unsupported shared or multiple internal split')
    a, b = (m.lanes[v] for v in lanes)
    j = m.junctions[row['junction']]
    if mode == 'move':
        limit = sum(math.dist(p,q) for p,q in zip(points(a.get('shape')), points(a.get('shape'))[1:]))
        through_c = next(x for x in m.connections if x.attrib == through.attrib)
        road = ribbon(m, through_c)
        safe = []
        for k in range(1, max(1, int(limit*10))):
            distance = k/10
            first, second = split_polyline(shape, distance)
            if path_body(m,c,distance).intersection(road).area < 1e-7:
                safe.append((distance, first, second))
        if not safe:
            return root, 'NOT APPLICABLE: no body-clear earlier internal waiting point; unchanged'
        distance, first, second = safe[-1]
        total = float(a.get('length'))+float(b.get('length'))
        # Use the shape arc ratio to retain the original total simulation length.
        arc = sum(math.dist(p,q) for p,q in zip(shape,shape[1:]))
        a.set('length', str(total*distance/arc))
        b.set('length', str(total*(1-distance/arc)))
        a.set('shape', shape_text(first))
        b.set('shape', shape_text(second))
        wait = m.junctions[lanes[1]]
        wait.set('x', str(first[-1][0])); wait.set('y', str(first[-1][1]))
        return root, f'ASSUMED earlier wait at drawn path {distance:.1f} m'
    if mode != 'before':
        raise ValueError(mode)
    turn_index = request_index(m, row['junction'], c)
    a.set('shape', shape_text(shape))
    a.set('length', str(float(a.get('length'))+float(b.get('length'))))
    root.remove(m.edges[lanes[1].rsplit('_',1)[0]])
    root.remove(m.junctions[lanes[1]])
    following = m.follow[(lanes[0].rsplit('_',1)[0], a.get('index'), c.get('to'), c.get('toLane'))]
    following.attrib.pop('via')
    following.set('state', 'M')
    for link in list(root.findall('connection')):
        if link.get('from') == lanes[1].rsplit('_',1)[0]:
            root.remove(link)
    j.findall('request')[turn_index].set('cont', '0')
    for node in root.findall('junction'):
        for key in ('intLanes', 'incLanes'):
            if key in node.attrib:
                node.set(key, ' '.join(dict.fromkeys(lanes[0] if x == lanes[1] else x for x in node.get(key).split())))
    return root, 'ASSUMED turn unchanged; wait before crossing; target continuation=0'


def structure(root, changed, row, mode):
    """Compare logical turns, request tables, all unrelated paths and external roads."""
    a, b = Map(root), Map(changed)
    node = row['junction']
    ca, cb = connection(a,row), connection(b,row)
    target = lambda c: tuple(c.get(k) for k in ('from','to','fromLane','toLane'))
    before = {target(c):c for c in external_connections(a,node)}
    after = {target(c):c for c in external_connections(b,node)}
    assert before.keys() == after.keys()
    for key in before:
        assert before[key].attrib == after[key].attrib
        if key != target(ca):
            al, ashape = a.path(before[key]); bl, bshape = b.path(after[key])
            assert al == bl and ashape == bshape
            for x,y in zip(al,bl):
                assert a.lanes[x].attrib == b.lanes[y].attrib
    for name,e in a.edges.items():
        if not name.startswith(':'):
            assert ET.tostring(e) == ET.tostring(b.edges[name])
    for tag in ('tlLogic',):
        assert [ET.tostring(e) for e in root.findall(tag)] == [ET.tostring(e) for e in changed.findall(tag)]
    aj, bj = a.junctions[node], b.junctions[node]
    assert {k:v for k,v in aj.attrib.items() if k != 'intLanes'} == {k:v for k,v in bj.attrib.items() if k != 'intLanes'}
    ai = request_index(a,node,ca)
    assert len(aj.findall('request')) == len(bj.findall('request'))
    for i,(x,y) in enumerate(zip(aj.findall('request'),bj.findall('request'))):
        expected = dict(x.attrib)
        if mode == 'before' and len(a.path(ca)[0]) > 1 and i == ai:
            expected['cont'] = '0'
        assert y.attrib == expected
    # The concatenated path must be unchanged, apart from extra split points.
    assert LineString(a.path(ca)[1]).hausdorff_distance(LineString(b.path(cb)[1])) < 2e-6
    assert abs(sum(float(a.lanes[x].get('length')) for x in a.path(ca)[0]) -
               sum(float(b.lanes[x].get('length')) for x in b.path(cb)[0])) < 1e-6
    return 'VERIFIED structural gates passed'


def build():
    m = Map(ET.parse(gzip.open(NET)).getroot())
    sample = json.loads((HERE/'sample.json').read_text())
    folder = HERE/'maps'; folder.mkdir(exist_ok=True)
    ledger = []
    for i,row in enumerate(sample):
        root = isolate(m,row['junction'])
        local = Map(root)
        through = through_choice(local,row)
        if through is None:
            ledger.append(dict(case=i,row=row,status='UNKNOWN: no straight through connection; not simulated'))
            continue
        turn = connection(local,row)
        ti = request_index(local,row['junction'],turn)
        si = request_index(local,row['junction'],through)
        req = local.junctions[row['junction']].findall('request')
        record = dict(case=i,row=row,through=through.attrib,turn_index=ti,through_index=si,
                      through_foe_turn=req[si].get('foes')[-1-ti],
                      turn_yields_through=req[ti].get('response')[-1-si], variants={})
        record['through_relation'] = ('ASSUMED following traffic only; no independent SUMO straight connection exists'
                                      if through.get('from') == row['from_edge'] and through.get('fromLane') == str(row['from_lane'])
                                      else 'VERIFIED independent incoming lane')
        for mode in ('base','move','before'):
            new,status = variant(root,row,mode,through)
            gate = structure(root,new,row,mode)
            path = folder/f'{i:02d}_{mode}.net.xml'
            ET.indent(new)
            ET.ElementTree(new).write(path, encoding='utf-8', xml_declaration=True)
            record['variants'][mode] = dict(file=path.name,status=status,gate=gate,sha256=digest(path))
        record['endpoint_move'] = 'NOT TESTED: UNKNOWN mapped kerb/crossing position; no supplied evidence justifies a unique endpoint'
        ledger.append(record)
    (HERE/'laboratories.json').write_text(json.dumps(ledger,indent=2)+'\n')
    print(json.dumps([dict(case=r['case'],junction=r['row']['junction'],
                           variants={k:v['status'] for k,v in r.get('variants',{}).items()},
                           status=r.get('status','VERIFIED built')) for r in ledger],indent=2))


if __name__ == '__main__':
    build()
