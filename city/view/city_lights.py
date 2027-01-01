"""Mapped stop lines for a simulator's exact signal/link pair."""
import gzip
import xml.etree.ElementTree as ET


def stop_lines(net):
    lanes, signals = {}, {}
    with gzip.open(net) as source:
        for _, e in ET.iterparse(source):
            if e.tag == 'lane':
                lanes[e.get('id')] = list(map(float, e.get('shape').split()[-1].split(',')))
            if e.tag == 'connection' and e.get('tl') is not None:
                key = (e.get('tl'), int(e.get('linkIndex')))
                signals.setdefault(key, []).append(lanes[e.get('from')+'_'+e.get('fromLane')])
            if e.tag in ('edge', 'junction', 'connection', 'tlLogic'):
                e.clear()
    return signals


def red_target(raw, lines):
    light = next(l for l in raw['tls'] if l[3] in ('r','R') and 0 <= l[2] <= 10)
    points = lines[(light[0], light[1])]
    point = min(points, key=lambda p: (p[0]-light[4])**2+(p[1]-light[5])**2)
    return [light[0], *point]
