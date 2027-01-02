"""Give the one-way ring the full width of its street by day: two lanes instead of one on the south, east and north side.

MAPPED: OpenStreetMap says lanes=2 for ways 1321626623, 1527901559 and 1526814849, one-way from 06:00 to 23:00. Both lanes then run in one direction.
REPORTED (traffic control centre, ikon.mn/n/2rt4, January 2023): from the bridge only straight on or right, because the street to the left is one-way
towards the crossing. So the 13 m stub -653884074#1 goes as well.
ASSUMED: which lane leads where (see `lane_rule`); real lane markings are unknown.

How: the converter (netconvert) draws the wider streets on a small cut-out. Only the widened streets, the ends of the streets that touch them and their
crossings are copied from that drawing. Everything else keeps its original text, byte for byte."""
import argparse, collections, math, re, xml.etree.ElementTree as ET
from pathlib import Path
from common import BIN, attrs, blocks, digest, replace, run, save, write_map
from make_one_way import prune

RING = re.compile(r'(1527901559|1526814849)(~|$)')
STUB = '-653884074#1'


def heading(shape, at_end):
    p = [tuple(map(float, q.split(',')[:2])) for q in shape.split()]
    a, b = (p[-2], p[-1]) if at_end else (p[0], p[1])
    return math.atan2(b[1] - a[1], b[0] - a[0])


def turn(a, b):
    """Angle from direction a to direction b, left is positive."""
    return (b - a + math.pi) % (2 * math.pi) - math.pi


def lane_rule(f, t, roads, main):
    """Lane pairs for one allowed movement. f, t: road ids; main: the ring road that leaves this crossing (or None)."""
    nf = 2 if RING.match(f) else len(roads[f].findall('lane'))
    nt = 2 if RING.match(t) else len(roads[t].findall('lane'))
    if RING.match(f) and RING.match(t): return [(0, 0), (1, 1)]                     # stay in your lane
    out = heading(roads[t].find('lane').get('shape'), False); inn = heading(roads[f].findall('lane')[-1].get('shape'), True)
    if RING.match(f):                                                               # leaving the ring
        if main is None: return [(0, 0), (1, 1)] if nt == 2 else [(1, 0)]           # ring ends: slip road with two lanes; the stub from the left lane
        straight = heading(roads[main].find('lane').get('shape'), False)
        return [(1, nt - 1)] if turn(straight, out) > 0 else [(0, 0)]
    if RING.match(t):                                                               # entering the ring
        if nf == 2: return [(0, 0), (1, 1)]                                         # west side into the south side
        return [(0, 0 if turn(inn, out) <= math.pi / 6 else 1)]                     # left turn into the left lane, all others into the right lane
    return None                                                                     # movement does not use the ring: keep as it is


def draw(cut, work, keep=()):
    """Let the converter draw the wide ring on the cut-out; returns (drawing, touched crossings, wanted movements)."""
    _, parts = blocks(cut); work = Path(work); work.mkdir(parents=True, exist_ok=True)
    roads = {attrs(t)['id']: ET.fromstring(t) for g, t in parts if g == 'edge' and 'from' in attrs(t)}
    wide = sorted(e for e in roads if RING.match(e)); ends = {roads[e].get(k) for e in wide for k in ('from', 'to')}
    assert all(len(roads[e].findall('lane')) == 1 for e in wide), 'already widened'
    E = ET.Element('edges')
    for e in wide:                                                                  # street middle stays where it is, one lane on each side
        ET.SubElement(E, 'edge', id=e, numLanes='2', spreadType='center')
    ET.ElementTree(E).write(work / 'wide.edg.xml')
    N = ET.Element('nodes')                                                         # crossings that keep their old outline
    for a in (attrs(t) for g, t in parts if g == 'junction'):
        if a['id'] in keep: ET.SubElement(N, 'node', id=a['id'], x=a['x'], y=a['y'], shape=a['shape'])
    if len(N) != len(keep): raise ValueError('a crossing to keep is not in the cut-out')
    ET.ElementTree(N).write(work / 'outline.nod.xml')
    incoming = {e for e, r in roads.items() if r.get('to') in ends}
    old = [attrs(t) for g, t in parts if g == 'connection' and attrs(t)['from'] in incoming]
    movements = {(c['from'], c['to']) for c in old}; want = set(); C = ET.Element('connections')
    for f, t in sorted(movements):
        main = next((e for e in wide if roads[e].get('from') == roads[f].get('to')), None)
        rule = lane_rule(f, t, roads, main)
        want |= {(f, t, a, b) for a, b in rule} if rule else {(c['from'], c['to'], int(c['fromLane']), int(c['toLane'])) for c in old if (c['from'], c['to']) == (f, t)}
    for c in old:                                                                   # old lane pairs that the rule replaces
        if (c['from'], c['to'], int(c['fromLane']), int(c['toLane'])) not in want: ET.SubElement(C, 'delete', {k: c[k] for k in ('from', 'to', 'fromLane', 'toLane')})
    for f, t, a, b in sorted(want): ET.SubElement(C, 'connection', {'from': f, 'to': t, 'fromLane': str(a), 'toLane': str(b)})
    ET.ElementTree(C).write(work / 'turns.con.xml')
    run([BIN / 'netconvert', '--sumo-net-file', Path(cut).resolve(), *(['--node-files', (work / 'outline.nod.xml').resolve()] if keep else []), '--edge-files', (work / 'wide.edg.xml').resolve(), '--connection-files', (work / 'turns.con.xml').resolve(),
         '--output-file', (work / 'drawing.net.xml').resolve(), '--offset.disable-normalization', 'true', '--geometry.remove', 'false', '--no-turnarounds', 'true'], work)
    _, drawing = blocks(work / 'drawing.net.xml')
    got = {(a['from'], a['to'], int(a['fromLane']), int(a['toLane'])) for g, t in drawing if g == 'connection' and (a := attrs(t))['from'] in incoming}
    if got != want: raise ValueError(f'converter changed movements: missing {sorted(want - got)[:5]} extra {sorted(got - want)[:5]}')
    return drawing, ends, want


def graft(source, drawing, ends, target):
    """Copy the drawn streets and crossings into the source map; leave all other text alone."""
    head, parts = blocks(source); roads = {attrs(t)['id']: t for g, t in parts if g == 'edge' and 'from' in attrs(t)}
    drawn = {attrs(t)['id']: t for g, t in drawing if g == 'edge' and 'from' in attrs(t)}
    inside = lambda e: any(e.startswith(':' + n + '_') for n in ends)
    incident = {e for e, t in roads.items() if {attrs(t)['from'], attrs(t)['to']} & ends}; incoming = {e for e in incident if attrs(roads[e])['to'] in ends}
    if missing := incident - drawn.keys(): raise ValueError('cut-out is too small, missing ' + str(sorted(missing)))
    new_edge, moved = {}, {}
    for e in incident:
        ol, nl = ET.fromstring(roads[e]).findall('lane'), ET.fromstring(drawn[e]).findall('lane')
        if RING.match(e):
            for n in nl:
                if n.get('disallow') != ol[0].get('disallow') or n.get('speed') != ol[0].get('speed'): raise ValueError('permission or speed changed on ' + e)
            new_edge[e] = drawn[e]; continue
        if len(ol) != len(nl): raise ValueError('lane count changed on ' + e)
        pairs = iter(zip(ol, nl)); a = attrs(roads[e])
        def lane(m):
            o, n = next(pairs); p, q = o.get('shape').split(), n.get('shape').split()
            xy = lambda s: tuple(map(float, s.split(',')[:2]))
            if a['from'] not in ends and math.dist(xy(p[0]), xy(q[0])) > .02 or a['to'] not in ends and math.dist(xy(p[-1]), xy(q[-1])) > .02: raise ValueError('far end moved on ' + e)
            if o.get('speed') != n.get('speed') or o.get('disallow') != n.get('disallow'): raise ValueError('speed or permission changed on ' + e)
            moved[e] = round(float(n.get('length')) - float(o.get('length')), 2)
            return replace(replace(m[0], 'shape', n.get('shape')), 'length', n.get('length'))
        new_edge[e] = re.sub(r'<lane [^\n]*', lane, roads[e])
    add, nodes = collections.defaultdict(list), {}
    for g, t in drawing:
        a = attrs(t)
        if g == 'edge' and inside(a['id']) or g == 'junction' and inside(a['id']) or g == 'connection' and (a['from'] in incoming or inside(a['from'])): add[g].append((g, t))
        elif g == 'junction' and a['id'] in ends: nodes[a['id']] = t
    out, done, same = [], set(), 0
    for g, t in parts:
        if g in add and g not in done: out += add[g]; done.add(g)
        a = attrs(t); new = t
        if g in ('edge', 'junction') and inside(a['id']) or g == 'connection' and (a['from'] in incoming or inside(a['from'])): continue
        if g == 'edge': new = new_edge.get(a['id'], t)
        if g == 'junction': new = nodes.get(a['id'], t)
        if g == 'tlLogic' and a['id'] in ends: raise ValueError('a light would change')
        same += new == t; out.append((g, new))
    write_map(target, head, out)
    return dict(unchanged_elements=same, changed_streets=len(incident), crossings=sorted(ends), side_street_length_change_m=moved)


def make(source, cut, target, work, keep=()):
    """source: a one-way map (make_one_way.py); cut: its cut-out around the ring."""
    work = Path(work); made = {}
    for name, p in (('source', source), ('cut', cut)):                              # first the forbidden stub
        head, parts = blocks(p); out, ch = prune(head, parts, {STUB}); q = work / (name + '.net.xml.gz'); q.unlink(missing_ok=True); write_map(q, head, out); made[name] = q
    drawing, ends, want = draw(made['cut'], work / 'draw', keep); proof = graft(made['source'], drawing, ends, target)
    proof |= dict(status='SOFTWARE TEST', stub_removed=STUB, kept_outlines=list(keep), light_changes=ch, movements=len(want), source_sha256=digest(source), result_sha256=digest(target))
    save(str(target) + '.proof.json', proof); return proof


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for n in ('source', 'cut', 'target', 'work'): p.add_argument(n)
    p.add_argument('--keep', nargs='*', default=[], help='crossings that keep their old outline; 13912743044 stops a service lane from ending on the ring (see LOCKUPS.md)')
    print(make(**vars(p.parse_args())))
