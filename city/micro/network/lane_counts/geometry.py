"""Shared lane references and endpoint continuity checks."""
import collections
import math
from common import points


def edges(root):
    return {e.get("id"):e for e in root.findall("edge") if not e.get("function")}


def structure(root):
    road = edges(root)
    lanes = {l.get('id'):l for e in root.findall('edge') for l in e.findall('lane')}
    links = root.findall('connection')
    errors = []
    all_edges = {e.get('id'):e for e in root.findall('edge')}
    plans = {t.get('id'):t for t in root.findall('tlLogic')}
    counts = collections.Counter()
    for c in links:
        for field,index in [('from','fromLane'),('to','toLane')]:
            lane = c.get(field)+'_'+c.get(index)
            if lane not in lanes:
                errors.append('missing lane '+lane)
        if c.get('via') and c.get('via') not in lanes:
            errors.append('missing via '+c.get('via'))
        if not c.get('from').startswith(':'):
            if c.get('from') in road:
                counts[road[c.get('from')].get('to')] += 1
        if c.get('tl'):
            n = int(c.get('linkIndex'))
            if n < 0 or c.get('tl') not in plans or any(n >= len(p.get('state')) for p in plans[c.get('tl')].findall('phase')):
                errors.append('invalid light index '+str(c.attrib))
    for j in root.findall('junction'):
        for lane in (j.get('incLanes','')+' '+j.get('intLanes','')).split():
            if lane not in lanes:
                errors.append('junction missing lane '+lane)
        req = j.findall('request')
        if not j.get('id','').startswith(':') and counts[j.get('id')] and not req:
            errors.append('missing right-of-way table '+j.get('id'))
        if req:
            if [int(r.get('index')) for r in req] != list(range(len(req))) or len(req) != counts[j.get('id')]:
                errors.append('right-of-way count '+j.get('id'))
            for r in req:
                if any(len(r.get(k,'')) != len(req) for k in ('foes','response')):
                    errors.append('right-of-way bit width '+j.get('id'))
    return errors


def geometry_gaps(root, tolerance=.1):
    """ASSUMED 0.1 m rounding tolerance; actual endpoints must meet."""
    lanes = {l.get('id'):l for e in root.findall('edge') for l in e.findall('lane')}
    gaps = []
    for c in root.findall('connection'):
        source = c.get('from')+'_'+c.get('fromLane')
        target = c.get('via') or c.get('to')+'_'+c.get('toLane')
        if source not in lanes or target not in lanes:
            continue
        gap = math.dist(points(lanes[source].get('shape'))[-1], points(lanes[target].get('shape'))[0])
        if gap > tolerance:
            gaps.append(dict(source=source,target=target,gap_m=round(gap,5)))
    return gaps


