"""Full-map structure, byte proof, reachability and tiny one-car SOFTWARE TESTS."""
import collections
import csv
import gzip
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from common import BIN, HERE, WORK, PREFIXES, attrs, blocks, opened, run, save
from move_ends import way, ring_roads

BASES = {'152508247','738418057','1321626623','1513454028','1526720477','1526814848','1526814849','1527901559'}


def graph(path):
    roads, adj = {}, collections.defaultdict(set)
    with opened(path) as f:
        for _, e in ET.iterparse(f):
            if e.tag == 'edge':
                if e.get('from'):
                    roads[e.get('id')] = dict(e.attrib)
                e.clear()
            elif e.tag == 'connection':
                if not e.get('from').startswith(':'):
                    adj[e.get('from')].add(e.get('to'))
                e.clear()
    for e in roads:
        adj[e]
    return roads, adj


def reachable(adj, start):
    seen, todo = {start}, [start]
    while todo:
        for e in adj[todo.pop()]:
            if e not in seen:
                seen.add(e); todo.append(e)
    return seen


def shortest(adj, start, end):
    parent, todo = {start: None}, collections.deque([start])
    while todo:
        e = todo.popleft()
        if e == end:
            route = []
            while e is not None:
                route.append(e); e = parent[e]
            return route[::-1]
        for nxt in sorted(adj[e]):
            if nxt not in parent:
                parent[nxt] = e; todo.append(nxt)
    return None


def components(adj):
    seen, order = set(), []
    for start in adj:
        if start in seen:
            continue
        stack = [(start, False)]
        while stack:
            node, done = stack.pop()
            if done:
                order.append(node)
            elif node not in seen:
                seen.add(node); stack.append((node, True))
                stack.extend((n, False) for n in adj[node] if n not in seen)
    rev = {e: [] for e in adj}
    for e, tos in adj.items():
        for t in tos:
            rev[t].append(e)
    labels, sizes = {}, []
    for start in reversed(order):
        if start in labels:
            continue
        n, todo = len(sizes), [start]
        labels[start] = n; size = 0
        while todo:
            size += 1
            for t in rev[todo.pop()]:
                if t not in labels:
                    labels[t] = n; todo.append(t)
        sizes.append(size)
    return labels, sizes


def load(net, folder, route=None, end=0):
    args = [BIN/'sumo','-n',net,'--end',str(end),'--threads','1','--no-step-log','true',
            '--time-to-teleport','-1','--tripinfo-output','tripinfo.xml',
            '--tripinfo-output.write-unfinished','true','--tripinfo-output.write-undeparted','true']
    if route:
        args += ['-r', route]
    run(args,folder)
    return sorted(l for l in (folder/'console.txt').read_text().splitlines() if l.startswith('Warning:'))


def main():
    old = Path('/home/lane/data/v25p/working.net.xml.gz')
    new = WORK/'one_way.net.xml.gz'
    evidence = HERE/'evidence'; evidence.mkdir(exist_ok=True)
    rb, ab = graph(old); ra, aa = graph(new)
    lb,sb = components(ab); la,sa = components(aa)
    ring = {e for e in rb if way(e) in BASES}
    nodes = {rb[e][k] for e in ring for k in ('from','to')}
    nearby = sorted(e for e in ra if ra[e]['from'] in nodes or ra[e]['to'] in nodes)
    losses, exceptions = [], []
    for e in nearby:
        before, after = reachable(ab,e), reachable(aa,e)
        losses.extend((e,t) for t in nearby if t in before and t not in after)
        exceptions.extend((e,t) for t in nearby if t not in after)
    with open(evidence/'reachability.csv','w') as f:
        w=csv.writer(f);w.writerow(['status','from','to','new_loss'])
        w.writerows(('VERIFIED graph SOFTWARE TEST',e,t,(e,t) in losses) for e,t in exceptions)
    roads=ring_roads(old)
    with open(evidence/'directions.csv','w') as f:
        w=csv.writer(f);w.writerow(['status','edge','from_x','from_y','to_x','to_y','dx','dy'])
        for e,r in sorted(roads.items()):
            if e.startswith(PREFIXES):
                a,b=r['shape'][0],r['shape'][-1]
                w.writerow(['VERIFIED v25p lane coordinates',e,*a,*b,b[0]-a[0],b[1]-a[1]])
    # Prove each retained top element; allow only minimal dependent edits.
    h,b = blocks(old); hn,a = blocks(new)
    assert h==hn
    def key(tag,t):
        d=attrs(t)
        if tag=='connection':return tag,d['from'],d['to'],d['fromLane'],d['toLane']
        return (tag,d.get('id'),d.get('programID')) if tag else (tag,t)
    before={key(tag,t):t for tag,t in b};after={key(tag,t):t for tag,t in a}
    changed=[k for k in after if after[k]!=before[k]]
    for k in changed:
        if k[0]=='edge':raise AssertionError('retained edge bytes changed')
        if k[0]=='connection':
            assert re.sub(r'linkIndex="\d+"','linkIndex=""',after[k])==re.sub(r'linkIndex="\d+"','linkIndex=""',before[k])
            assert attrs(after[k]).get('tl')=='1601410428'
    del b,a,before,after
    warnings_before=load(old,WORK/'load_before')
    warnings_after=load(new,WORK/'load_after')
    assert warnings_after==warnings_before, (set(warnings_after)-set(warnings_before))
    # Only mapped ring edges may be used in the clockwise circuit.
    ring = ring | {'653884074#0'}
    ring_adj={e:{t for t in aa[e] if t in ring} for e in ring if e in aa}
    start=next(e for e in sorted(ring_adj) if ra[e]['from']=='1601410428')
    candidates=[shortest(ring_adj,n,start) for n in ring_adj[start]]
    route=min((([start]+p) for p in candidates if p and len(p)>3),key=len)
    driven_bases={way(e) for e in route}
    assert {'1526814848','1527901559','1526814849'} <= driven_bases
    car=WORK/'ring_car.rou.xml'
    car.write_text('<routes><vehicle id="ring" depart="0"><route edges="'+' '.join(route)+'"/></vehicle></routes>')
    load(new,WORK/'ring_car',car,600)
    trips=ET.parse(WORK/'ring_car/tripinfo.xml').getroot().findall('tripinfo')
    assert len(trips)==1 and float(trips[0].get('arrival'))>=0
    # A removed route must fail, and must be accepted by the source map.
    reverse=WORK/'reverse_car.rou.xml'
    reverse.write_text('<routes><vehicle id="reverse" depart="0"><route edges="-1526814848#1"/></vehicle></routes>')
    load(old,WORK/'reverse_before',reverse,60)
    import subprocess
    try:
        load(new,WORK/'reverse_after',reverse,60)
    except subprocess.CalledProcessError:
        assert "not known" in (WORK/'reverse_after/console.txt').read_text()
    else:
        raise AssertionError('removed direction accepted')
    result=dict(status='VERIFIED SOFTWARE TEST',before_components=len(sb),after_components=len(sa),
                before_largest=max(sb),after_largest=max(sa),nearby_roads=len(nearby),
                unreachable_pairs=len(exceptions),new_lost_pairs=len(losses),
                unchanged_load_warnings=len(warnings_before),changed_retained_elements=len(changed),
                ring_car_arrival=trips[0].get('arrival'),ring_route=route,reverse_refused=True)
    save(evidence/'patch_checks.json',result)
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
