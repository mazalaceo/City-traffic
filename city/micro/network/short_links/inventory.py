"""Inventory of short directed links and bounded lift neighbourhoods."""

from collections import Counter
import csv
import math
from common import MAIN, SITES, checksum, dump, lifts, settings, vehicles, write_xml, xy


def prepare(net, data, out, work):
    from shapely.geometry import LineString, Point
    from shapely.strtree import STRtree
    main_nodes = set()
    for e in net.normal.values():
        road_class = e.get('type', '').removeprefix('highway.').removesuffix('_link')
        if road_class in MAIN:
            main_nodes.update((e.get('from'), e.get('to')))
    short = {k: e for k, e in net.normal.items() if
             min(float(l.get('length')) for l in e.findall('lane')) < 5
             and e.get('from') != e.get('to') and {e.get('from'), e.get('to')} & main_nodes}
    names = sorted(short)
    lines = [LineString([net.coord(short[k].get('from')), net.coord(short[k].get('to'))]) for k in names]
    tree = STRtree(lines)
    lower, upper = Counter(), Counter()
    events, manifests, source_sites = [], [], {}
    checksums = {'map': checksum(net.path)}
    for family in ('N_s42', 'N_s7'):
        for label in sorted(p.name for p in (data / 'learned' / family).iterdir()
                            if p.name.startswith(('day_', 'chance1000_', 'chance2000_'))):
            folder = data / 'learned' / family / label
            found = lifts(folder / 'sumo.log')
            log_id = family + '/' + label
            checksums[log_id + '/sumo.log'] = checksum(folder / 'sumo.log')
            union_lo, union_hi = set(), set()
            local = {site: [] for site in SITES}
            for j, event in enumerate(found):
                lane = net.lanes[event['lane']]
                points = xy(lane.get('shape'))
                geometry = LineString(points) if len(points) > 1 else Point(points[0])
                definite, possible = [], []
                for i in tree.query(geometry.buffer(50)):
                    if lines[i].distance(geometry) <= 50:
                        upper[names[i]] += 1
                        possible.append(names[i])
                        if max(lines[i].distance(Point(p)) for p in points) <= 50:
                            lower[names[i]] += 1
                            definite.append(names[i])
                if possible:
                    union_hi.add(j)
                if definite:
                    union_lo.add(j)
                for site, nodes in SITES.items():
                    edge = net.edges[event['lane'].rsplit('_', 1)[0]]
                    node = edge.get('to') if edge.get('from') else event['lane'][1:].rsplit('_', 2)[0]
                    if node in nodes:
                        local[site].append(event)
            for site, records in local.items():
                source_sites[log_id + '/' + site] = records
            manifests.append(dict(morning=log_id, lifts=len(found), definite_union=len(union_lo), possible_union=len(union_hi)))
            events.extend(found)
    demands = {}
    schedule_rows = []
    for family in ('N_s42', 'N_s7'):
        for day in range(16, 21):
            key = f'{family}_{day}'
            folder = data / 'learned' / family / f'day_{day:03}'
            path = folder / 'routes.rou.xml'
            count, cars = Counter(), 0
            for car in vehicles(path):
                if car.tag != 'vehicle':
                    continue
                cars += 1
                count.update(set(car.find('route').get('edges').split()) & short.keys())
            demands[key] = count
            checksums[f'{family}/day_{day:03}/routes.rou.xml'] = checksum(path)
            config = settings(folder / 'tripinfo.xml')
            # Source paths are intentionally excluded from retained metadata.
            safe = {k: v for k, v in config.items() if k in
                    ('begin', 'end', 'seed', 'time-to-teleport', 'step-length', 'threads')}
            schedule_rows.append(dict(morning=key, cars=cars, options=safe))
            print('VERIFIED routes', key, cars, 'cars', flush=True)
    path = out / 'short_links.csv'
    fields = ['status', 'edge', 'from', 'to', 'type', 'drawn_lane_lengths_m', 'centre_distance_m',
              'from_control', 'to_control', 'lanes', 'widths_m', *demands.keys(), 'lifts_definite_50m', 'lifts_possible_50m']
    with path.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fields)
        writer.writeheader()
        for key in names:
            e = short[key]
            a, b = e.get('from'), e.get('to')
            writer.writerow(dict(status='VERIFIED (source map/routes/logs); physical position UNKNOWN',
                edge=key, **{'from': a, 'to': b}, type=e.get('type'),
                drawn_lane_lengths_m=' '.join(l.get('length') for l in e.findall('lane')),
                centre_distance_m=round(math.dist(net.coord(a), net.coord(b)), 3),
                from_control=net.nodes[a].get('type'), to_control=net.nodes[b].get('type'),
                lanes=len(e.findall('lane')), widths_m=' '.join(str(net.width(e, l)) for l in e.findall('lane')),
                **{d: demands[d][key] for d in demands}, lifts_definite_50m=lower[key], lifts_possible_50m=upper[key]))
    total = sum(row['lifts'] for row in manifests)
    summary = dict(status='VERIFIED SOFTWARE TEST inventory; map classification MAPPED (OpenStreetMap); spatial rule ASSUMED',
        short_directed_edges=len(names), mornings=manifests, total_lifts=total,
        definite_union=sum(r['definite_union'] for r in manifests), possible_union=sum(r['possible_union'] for r in manifests),
        definite_share=sum(r['definite_union'] for r in manifests)/total,
        possible_share=sum(r['possible_union'] for r in manifests)/total,
        distance_definition='50 m of node-centre segment; event position unknown on logged lane; lower/upper bounds',
        route_mornings=schedule_rows)
    dump(out / 'inventory.json', summary)
    dump(out / 'source_site_lifts.json', source_sites)
    dump(out / 'inputs.json', checksums)
    for site, nodes in SITES.items():
        write_xml(work / site / 'site.net.xml', net.cut(nodes))
        centre = net.coord('1653176512' if site == 'sambuu' else next(n for n in nodes if n.startswith('cluster')))
        area = {n for n in net.nodes if not n.startswith(':') and math.dist(centre, net.coord(n)) <= 600}
        root = net.cut(area)
        write_xml(work / site / 'today.net.xml', root)
        dump(out / f'{site}_boundary.json', dict(status='ASSUMED 600 m boundary; VERIFIED selected source nodes',
                                              centre=centre, radius_m=600, nodes=sorted(area)))
        dump(out / f'{site}_paths.json', net.paths(nodes))
    print('VERIFIED inventory', len(names), 'directed links;', total, 'lifts; union',
          summary['definite_union'], 'to', summary['possible_union'], flush=True)
    return summary
