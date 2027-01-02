"""Inventory every short pair and its connected group without reading run outcomes."""
import collections
import csv
import gzip
import json
import math
import random
from pathlib import Path

from model import HERE, NET, ROUTES, Network, attrs, blocks, classify, digest, save
from cut_area import vehicles


def inventory(netfile=NET, routes=ROUTES, out=HERE):
    out = Path(out)
    evidence = out / 'evidence'
    evidence.mkdir(parents=True, exist_ok=True)
    _, parts = blocks(netfile)
    net = Network(parts)
    neighbours = collections.defaultdict(set)
    for e in net.edges.values():
        if e['from'] != e['to']:
            neighbours[e['from']].add(e['to'])
            neighbours[e['to']].add(e['from'])
    pairs = collections.defaultdict(list)
    for eid, e in net.edges.items():
        a, b = sorted((e['from'], e['to']))
        if a != b and len(neighbours[a]) >= 3 and len(neighbours[b]) >= 3:
            if min(float(l['length']) for l in e['lanes']) < 5:
                pairs[a, b].append(eid)
    parent = {}
    def root(n):
        parent.setdefault(n, n)
        if parent[n] != n:
            parent[n] = root(parent[n])
        return parent[n]
    for a, b in pairs:
        parent[root(b)] = root(a)
    sets = collections.defaultdict(set)
    for n in sorted(parent):
        sets[root(n)].add(n)
    groups = [sorted(s) for s in sorted(sets.values(), key=lambda x: tuple(sorted(x)))]
    group_of = {n: i for i, ns in enumerate(groups) for n in ns}
    pair_of = {e: p for p in pairs for n in p for e in net.at[n]
               if {net.edges[e]['from'], net.edges[e]['to']} == set(p)}
    edge_group = {e: i for i, ns in enumerate(groups) for e in net.inner(ns)}
    pair_cars, group_cars, edge_cars = collections.Counter(), collections.Counter(), collections.Counter()
    short_cars = collections.Counter()
    short_of = {e:p for p,edges in pairs.items() for e in edges}
    count = 0
    source_ids=set()
    for v in vehicles(routes):
        if v.get('id') in source_ids:raise ValueError('duplicate source vehicle ID')
        source_ids.add(v.get('id'))
        count += 1
        line = v.find('route').get('edges').split()
        unique = set(line)
        pair_cars.update({pair_of[e] for e in unique if e in pair_of})
        short_cars.update({short_of[e] for e in unique if e in short_of})
        group_cars.update({edge_group[e] for e in unique if e in edge_group})
        edge_cars.update(unique & edge_group.keys())
    split_file = HERE.parent / 'split_crossings' / 'pairs.csv'
    split_pairs = {tuple(sorted((r['junction_a'], r['junction_b'])))
                   for r in csv.DictReader(split_file.open())}
    short_file = HERE.parent / 'short_links' / 'evidence' / 'short_links.csv'
    short_edges = {r['edge'] for r in csv.DictReader(short_file.open())}
    repair_dir = HERE.parent / 'junction_repair'
    repair_ids = json.loads((repair_dir / 'provisional_v25p.json').read_text())
    repair_places = {p['place']:set(p['nodes']) for p in json.loads((repair_dir / 'places.json').read_text()) if p['place'] in repair_ids}
    def overlap(nodes):
        arms = {e for n in nodes for e in net.at[n]}
        return [str(i)+(':crossing' if set(nodes)&ns else ':incident-arm')
                for i,ns in repair_places.items()
                if set(nodes)&ns or arms & {e for n in ns for e in net.at[n]}]
    rows = []
    for i, nodes in enumerate(groups):
        paths = net.paths(nodes)
        category, reason = classify(net, nodes)
        inner = sorted(net.inner(nodes))
        incident=sorted({e for n in nodes for e in net.at[n]})
        streets=[dict(id=e,**{k:net.edges[e].get(k,'UNKNOWN') for k in ('from','to','type','priority')},
                      lanes=[{k:l.get(k,'not explicit') for k in ('speed','allow','disallow','width','length')}
                             for l in net.edges[e]['lanes']]) for e in incident]
        lights=sorted({c['tl'] for e in incident if net.edges[e]['to'] in nodes
                       for c in net.next[e] if 'tl' in c})
        rows.append(dict(id=f'g{i:04}', nodes=nodes, category=category, reason=reason,
                         status='VERIFIED(v25p fields/routes); MAPPED(OSM projected centres); ASSUMED(geometry screen)',
                         streets=streets,lights=lights,
                         cars=group_cars[i], internal=inner,
                         ways=sorted({(p[0], p[1]) for p in paths}),
                         lane_paths=len({p[:4] for p in paths}),
                         controls={n: net.nodes[n]['type'] for n in nodes},
                         v25x=overlap(nodes)))
    # Large exact tables are compressed; their decompressed format is plain JSON/CSV.
    with gzip.open(evidence / 'groups.json.gz', 'wt') as f:
        json.dump(rows, f, separators=(',', ':'))
    with gzip.open(evidence / 'pairs.csv.gz', 'wt', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['status','a','b','group','mapped_centres_m','directions_lengths_m',
                         'classes','controls','cars','direction_cars','split_crossings','short_links',
                         'pair_width_a_m','pair_width_b_m','category','v25x_ledger_overlap','cars_short_directions',
                         'group_width_a_m','group_width_b_m','group_clearance_m'])
        for (a, b), short in sorted(pairs.items()):
            i = group_of[a]
            directions = sorted(e for e in net.at[a]
                                if {net.edges[e]['from'], net.edges[e]['to']} == {a, b})
            distance = math.dist(tuple(float(net.nodes[a][k]) for k in ('x','y')),
                                 tuple(float(net.nodes[b][k]) for k in ('x','y')))
            lengths = ';'.join(e+':'+','.join(l['length'] for l in net.edges[e]['lanes']) for e in directions)
            writer.writerow(['VERIFIED(v25p);MAPPED(OSM centres);ASSUMED(width rule)',a,b,rows[i]['id'],
                             round(distance,3),lengths,
                             ';'.join(sorted({net.edges[e].get('type','UNKNOWN') for e in directions})),
                             net.nodes[a]['type']+';'+net.nodes[b]['type'],pair_cars[a,b],
                             ';'.join(e+':'+str(edge_cars[e]) for e in directions),
                             (a,b) in split_pairs,bool(set(directions)&short_edges),
                             net.width(a,{a,b}),net.width(b,{a,b}),rows[i]['category'],';'.join(rows[i]['v25x']) or 'none in published ledger',short_cars[a,b],
                             net.width(a,set(groups[i])),net.width(b,set(groups[i])),
                             round(distance-(net.width(a,set(groups[i]))+net.width(b,set(groups[i])))/2,3)
                             if min(net.width(a,set(groups[i])),net.width(b,set(groups[i])))>0 else 'UNKNOWN'])
    used = [r for r in rows if r['cars'] > 100]
    chosen = random.Random(20270102).sample(used, 12)
    sample = dict(status='ASSUMED fixed selection; VERIFIED inventory membership',
                  random_seed=20270102, seeds=list(range(91001,91041)), groups=chosen,
                  net_sha256=digest(netfile),routes_sha256=digest(routes))
    path = evidence / 'selection.json'
    if path.exists():
        old = json.loads(path.read_text())
        if [(g['id'],g['nodes']) for g in old['groups']] != [(g['id'],g['nodes']) for g in sample['groups']]:
            raise ValueError('selection changed; refusing overwrite')
        # Enrich metadata without changing the frozen sample.
        sample['groups'] = [g | {'v25x':overlap(g['nodes'])} for g in old['groups']]
    save(path, sample)
    positive = next((r for r in rows if {'3166477699','10000000058348'} <= set(r['nodes'])), None)
    slip = [r for r in rows if set(r['nodes']) & {'158818796','1709516939','1601410428'}]
    summary = dict(status='VERIFIED source inventory; SOFTWARE TEST inputs only',
                   net_sha256=sample['net_sha256'], routes_sha256=sample['routes_sha256'],
                   pairs=len(pairs),reported_pairs=2100,difference=len(pairs)-2100,
                   groups=len(groups),chains=sum(len(ns)>2 for ns in groups),
                   pairs_under_1m=sum(any(float(l['length'])<1 for e in es for l in net.edges[e]['lanes']) for es in pairs.values()),
                   source_cars=count,unique_source_ids=len(source_ids),pairs_over_100=sum(n>100 for n in pair_cars.values()),
                   groups_over_100=len(used),pairs_short_directions_over_100=sum(n>100 for n in short_cars.values()),
                   pairs_short_directions_at_least_100=sum(n>=100 for n in short_cars.values()),
                   pairs_short_directions_exactly_100=[list(p) for p,n in short_cars.items() if n==100],categories=dict(collections.Counter(r['category'] for r in rows)),
                   positive_control=positive,slip_lane=slip,
                   v25x=dict(status='VERIFIED published recipe membership; actual map unavailable',
                              source='junction_repair/provisional_v25p.json + places.json; add_lights/evidence/base.json',
                              repair_ids=repair_ids,groups_with_overlap=sum(bool(r['v25x']) for r in rows)))
    save(evidence / 'inventory.json',summary)
    print(json.dumps({k:v for k,v in summary.items() if k not in ('positive_control','slip_lane')},sort_keys=True))
    print('Selected:', ', '.join(r['id']+':'+r['category'] for r in chosen),flush=True)
    return summary


if __name__ == '__main__':
    inventory()
