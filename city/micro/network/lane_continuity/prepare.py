"""Copy complete junctions from the finished net and clip every route visit."""
import argparse
import gzip
import json
from collections import defaultdict
from pathlib import Path
import xml.etree.ElementTree as ET

from survey import group, rank, vehicles


def elements(path):
    with gzip.open(path) as stream:
        parser = ET.iterparse(stream, events=('start', 'end'))
        _, root = next(parser)
        yield root
        depth = 0
        for event, el in parser:
            if event == 'start':
                depth += 1
            else:
                depth -= 1
                if not depth:
                    yield el
                    root.clear()


def index(path, evidence=None):
    edges, links, signals = {}, defaultdict(list), defaultdict(set)
    for el in elements(path):
        if el.tag == 'edge' and not el.get('function'):
            lanes = el.findall('lane')
            if evidence is not None:
                for field in [el, *lanes]:
                    for key in field.keys():
                        if 'turn' in key.lower() or 'lanes' in key.lower():
                            evidence.add(key)
                evidence.update(p.get('key') for p in el.iter('param'))
            closed = [int(lane.get('index')) for lane in lanes
                      if set(lane.get('disallow', '').split()) & {'all', 'passenger'}
                      or not set(lane.get('allow', 'all').split()) & {'all', 'passenger'}]
            edges[el.get('id')] = (el.get('from'), el.get('to'), len(lanes),
                                   float(lanes[-1].get('length')), closed)
        if el.tag == 'connection' and el.get('from') in edges:
            a, b = el.get('from'), el.get('to')
            if el.get('tl'):
                signals[el.get('tl')].add(edges[a][1])
            i, j = int(el.get('fromLane')), int(el.get('toLane'))
            if el.get('dir') not in ('t', 'T') and i not in edges[a][4] and j not in edges[b][4]:
                links[a, b].append((i, j))
    return edges, links, signals


def junctions(members, edges, signals):
    core = {edges[e][1] for row in members for e in row['roads'].split()[:-1]}
    for controlled in signals.values():
        if controlled & core:
            core.update(controlled)
    return core


def extract(path, cores, edges, signals, work):
    # Keep even the very short internal paths and the original right of way.
    roots = {}
    visits = defaultdict(set)
    fringe = defaultdict(set)
    owners = defaultdict(set)
    for site, core in cores.items():
        for node in core:
            owners[node].add(site)
        for name, (src, dst, *_) in edges.items():
            if src in core or dst in core:
                visits[name].add(site)
                fringe[src].add(site)
                fringe[dst].add(site)
    incoming = defaultdict(list)
    for el in elements(path):
        key = el.get('id', '')
        if el.tag == 'net':
            roots = {s: ET.Element('net', dict(el.attrib)) for s in cores}
            continue
        if el.tag in ('location', 'type'):
            keep = cores
        elif el.tag == 'edge' and not key.startswith(':'):
            keep = visits.get(key, ())
            for s in keep:
                incoming[s, el.get('to')].extend(l.get('id') for l in el.findall('lane'))
        elif el.tag in ('edge', 'junction') and key.startswith(':'):
            # Internal junction IDs end in a link index and a lane number.
            keep = owners.get(key[1:].rsplit('_', 2 if el.tag == 'junction' else 1)[0], ())
        elif el.tag == 'junction':
            keep = owners.get(key, set())
            for s in fringe.get(key, set()) - keep:
                ET.SubElement(roots[s], 'junction', id=key, type='dead_end',
                              x=el.get('x'), y=el.get('y'), shape=el.get('shape', ''),
                              incLanes=' '.join(incoming[s, key]), intLanes='')
        elif el.tag == 'connection':
            src = el.get('from')
            node = src[1:].rsplit('_', 1)[0] if src.startswith(':') else edges[src][1]
            keep = owners.get(node, ())
        elif el.tag == 'tlLogic':
            keep = {s for s, core in cores.items() if core & signals[key]}
        else:
            continue
        for s in keep:
            roots[s].append(el)
    for s, root in roots.items():
        ET.indent(root)
        ET.ElementTree(root).write(work / str(s) / 'before.net.xml', encoding='utf-8')
    return visits


def clips(roads, visits, cores, edges):
    """A new visit also starts when two boundary edges meet outside the cut."""
    starts = {}
    for i, e in enumerate(roads):
        here = visits.get(e, ())
        for site in list(starts):
            if site not in here or edges[e][0] not in cores[site]:
                yield site, starts.pop(site), i
        for site in here:
            starts.setdefault(site, i)
    for site, first in starts.items():
        yield site, first, len(roads)


def local_routes(path, visits, cores, edges, work):
    roots = {s: ET.Element('routes') for s in cores}
    for attrs, roads in vehicles(path):
        seen = defaultdict(int)
        for site, first, end in clips(roads, visits, cores, edges):
            car = attrs.copy()
            if seen[site]:
                car['id'] += '.' + str(seen[site])
            seen[site] += 1
            if first:
                car.pop('departPos', None)
                car.pop('departSpeed', None)
            if end < len(roads):
                car.pop('arrivalPos', None)
            el = ET.SubElement(roots[site], 'vehicle', car)
            ET.SubElement(el, 'route', edges=' '.join(roads[first:end]))
    for s, root in roots.items():
        ET.indent(root)
        ET.ElementTree(root).write(work / str(s) / 'cars.rou.xml')
        print('Site', s, 'junctions', len(cores[s]), 'visits', len(root))


def prepare(folder, work):
    rows = rank(folder)
    sites = group(rows)
    path = folder / 'working.net.xml.gz'
    edges, links, signals = index(path)
    cores = {}
    for members in sites:
        site = members[0]['site']
        if site <= 10 or members[0]['rank'] <= 10:
            directory = work / str(site)
            directory.mkdir(parents=True, exist_ok=True)
            cores[site] = junctions(members, edges, signals)
            (directory / 'targets.json').write_text(json.dumps(members))
    visits = extract(path, cores, edges, signals, work)
    local_routes(folder / 'routes.rou.xml', visits, cores, edges, work)
    return rows, edges, links


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('folder', type=Path)
    parser.add_argument('work', type=Path)
    args = parser.parse_args()
    prepare(args.folder, args.work)
