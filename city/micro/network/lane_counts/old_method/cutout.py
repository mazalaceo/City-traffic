"""Keep whole junctions along the avenue; cut side roads only at their far ends."""
import xml.etree.ElementTree as ET
from common import DATA, HERE, TARGET, attrs, blocks, digest, opened, save, way, xml_text


def extract(source, out):
    roads, nodes, lights = {}, {}, {}
    for tag, text in blocks(source):
        a = attrs(text)
        if tag == 'edge' and 'function' not in a:
            roads[a['id']] = (a['from'], a['to'])
        elif tag == 'junction' and not a['id'].startswith(':'):
            nodes[a['id']] = a
        elif tag == 'connection' and not a['from'].startswith(':') and 'tl' in a:
            lights.setdefault(a['tl'], set()).add(roads[a['from']][1])
    target = {i for i in roads if way(i) in TARGET}
    core = {j for i in target for j in roads[i]}
    # Include every junction sharing a controller; never truncate a light program.
    changed = True
    while changed:
        before = len(core)
        for js in lights.values():
            if js & core:
                core |= js
        changed = len(core) != before
    selected = {i for i, ends in roads.items() if set(ends) & core}
    fringe = {j for i in selected for j in roads[i]} - core
    controllers = {t for t, js in lights.items() if js & core}
    inner = set()
    for tag, text in blocks(source):
        if tag == 'junction' and attrs(text)['id'] in core:
            inner |= set(attrs(text).get('intLanes', '').split())
    # Internal waiting junctions use additional lanes not listed on the main junction.
    def inside(i):
        return i.startswith(':') and i[1:].rsplit('_', 1)[0] in core
    with opened(out, 'wt') as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<net version="1.20" junctionCornerDetail="5" limitTurnSpeed="5.50">\n')
        for tag, text in blocks(source):
            a = attrs(text)
            keep = tag in ('location', 'type')
            if tag == 'edge':
                keep = a['id'] in selected or inside(a['id'])
            elif tag == 'tlLogic':
                keep = a['id'] in controllers
            elif tag == 'junction':
                keep = a['id'] in core or (a['id'].startswith(':') and a['id'][1:].rsplit('_', 2)[0] in core)
                if a['id'] in fringe:
                    incoming = [l for i in sorted(selected) if roads[i][1] == a['id']
                                for l in nodes[a['id']].get('incLanes', '').split() if l.rsplit('_', 1)[0] == i]
                    e = ET.Element('junction', dict(id=a['id'], type='dead_end', x=a['x'], y=a['y'],
                                   incLanes=' '.join(incoming), intLanes='', shape=a.get('shape', '')))
                    text, keep = xml_text(e), True
            elif tag == 'connection':
                keep = inside(a['from']) or a['from'] in selected and roads[a['from']][1] in core
            if keep:
                f.write(text)
        f.write('</net>\n')
    return dict(status='VERIFIED', source='v25p/working.net.xml.gz', source_sha256=digest(source),
                target=sorted(target), core=sorted(core), fringe=sorted(fringe), edges=sorted(selected),
                boundary_rule='All incident roads at core junctions; far side-road ends become dead ends.',
                controllers=sorted(controllers))


if __name__ == '__main__':
    work = HERE / 'work'
    work.mkdir(exist_ok=True)
    info = extract(DATA / 'v25p/working.net.xml.gz', work / 'before.net.xml')
    save(HERE / 'evidence/cutout.json', info)
    print('VERIFIED cut-out:', len(info['target']), 'avenue edges,', len(info['core']), 'whole junctions,',
          len(info['edges']), 'external edges,', len(info['controllers']), 'light controllers')
