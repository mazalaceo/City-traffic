"""ASSUMED open-boundary learned visits; no city trips are changed or removed."""
from collections import Counter
import json
import xml.etree.ElementTree as ET
from common import DATA, EVIDENCE, WORK, digest, elements, save, settings

FAMILIES = ('N_s42', 'N_s7', 'D_s42', 'D_s7')


def segments(edges, selected, connections=None):
    start = None
    for i in range(len(edges) + 1):
        inside = i < len(edges) and edges[i] in selected
        if inside and start is not None and connections is not None and (edges[i-1], edges[i]) not in connections:
            yield start, i
            start = i
        if inside and start is None:
            start = i
        if not inside and start is not None:
            yield start, i
            start = None


def main():
    selected, connections = {}, {}
    for report in ('R16', 'R28', 'R40', 'R43'):
        selected[report] = {e.get('id') for e in elements(EVIDENCE / (report + '.net.xml.gz'))
                            if e.tag == 'edge' and e.get('function') is None}
        connections[report] = {(e.get('from'), e.get('to')) for e in elements(EVIDENCE / (report + '.net.xml.gz'))
                               if e.tag == 'connection' and not e.get('from').startswith(':')}
    for family in FAMILIES:
        source = DATA / 'learned' / family / 'day_020'
        original = {}
        types = []
        for e in elements(source / 'routes.rou.xml'):
            if e.tag == 'vType':
                types.append(ET.tostring(e, encoding='unicode'))
            elif e.tag == 'vehicle':
                original[e.get('id')] = dict(e.attrib)
            elif e.tag in ('flow', 'trip'):
                raise ValueError('Individual routes required')
        visits = {r: [] for r in selected}
        missing = {r: Counter() for r in selected}
        fragments = Counter()
        for v in elements(source / 'vehroute.xml'):
            if v.tag != 'vehicle':
                continue
            route = v.find('route')
            if route is None:
                group = v.find('routeDistribution')
                options = [] if group is None else [e for e in group if e.get('exitTimes')]
                if len(options) != 1:
                    raise ValueError('Ambiguous learned route')
                route = options[0]
            edges = route.get('edges').split()
            exits = [float(x) for x in route.get('exitTimes', '').split()]
            if len(exits) > len(edges) or v.get('id') not in original:
                raise ValueError('Invalid learned record')
            for report, keep in selected.items():
                for a, b in segments(edges, keep, connections[report]):
                    if a == 0:
                        depart = float(original[v.get('id')]['depart'])
                    elif a - 1 < len(exits) and exits[a - 1] >= 0:
                        depart = exits[a - 1]
                    else:
                        missing[report][edges[a]] += 1
                        continue
                    if depart >= 5399:
                        raise ValueError('Boundary arrival outside source horizon')
                    attributes = {k: value for k, value in original[v.get('id')].items()
                                  if k not in ('fromTaz', 'toTaz') and not k.startswith('arrival')}
                    attributes.update(id=f'{v.get("id")}__{a}', depart=f'{depart:.2f}')
                    if a:
                        attributes.update(departLane='best', departPos='base', departSpeed='0')
                    if b == len(edges):
                        attributes.update({k: value for k, value in original[v.get('id')].items()
                                           if k.startswith('arrival')})
                    vehicle = ET.Element('vehicle', attributes)
                    ET.SubElement(vehicle, 'route', edges=' '.join(edges[a:b]))
                    visits[report].append((depart, attributes['id'], vehicle))
                    fragments[report] += b - a == 1
        for report, rows in visits.items():
            out = WORK / 'demand' / (report + '_' + family + '.rou.xml')
            out.parent.mkdir(exist_ok=True)
            root = ET.Element('routes')
            root.extend(ET.fromstring(t) for t in types)
            root.extend(v for _, _, v in sorted(rows))
            ET.ElementTree(root).write(out, encoding='utf-8', xml_declaration=True)
            meta = dict(status='VERIFIED recorded learned visits; ASSUMED open boundary', report=report,
                        family=family, day=20, scheduled=len(rows), one_edge_visits=fragments[report],
                        unreached_boundaries=dict(missing[report]), city_scheduled=len(original),
                        source_routes_sha256=digest(source / 'routes.rou.xml'),
                        source_vehroute_sha256=digest(source / 'vehroute.xml'),
                        source_options=settings(source / 'tripinfo.xml'), routes_sha256=digest(out))
            # Source path strings are not kept; filenames identify the supplied family/day.
            for k in ('net-file', 'route-files', 'additional-files', 'tripinfo-output', 'vehroute-output', 'log'):
                meta['source_options'].pop(k, None)
            save(out.with_suffix('.json'), meta)
            print(report, family, len(rows), 'visits;', sum(missing[report].values()), 'unreached boundaries;',
                  fragments[report], 'single-edge visits', flush=True)


if __name__ == '__main__':
    main()
