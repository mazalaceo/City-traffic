"""Read-only proof of the required corridor nodes before the 15-node gate."""
from collections import defaultdict,deque
import csv
import xml.etree.ElementTree as ET
from common import DATA,HERE,TARGET,attrs,blocks,digest,save,way

ANCHORS=(
 'cluster_13131426197_14108944894_14108944895_14108971943_#5more',
 'cluster_13131426177_2087847371',
 'cluster_13131463703_13830563348_2083723203_2083723205_#1more',
)
LIMIT=15


def reachable(start,adj):
    seen={start};todo=[start]
    while todo:
        for node in adj[todo.pop()]:
            if node not in seen:seen.add(node);todo.append(node)
    return seen


def path(start,end,adj):
    queue=deque([(start,[start])]);seen={start}
    while queue:
        node,route=queue.popleft()
        if node==end:return route
        for nxt in sorted(adj[node]):
            if nxt not in seen:seen.add(nxt);queue.append((nxt,route+[nxt]))
    raise ValueError('No corridor path for required-node witness')


def required_nodes(roads,anchors):
    forward=defaultdict(set);backward=defaultdict(set)
    for a,b in roads.values():forward[a].add(b);backward[b].add(a)
    required=set(anchors);witness={}
    for a in anchors:
        for b in anchors:
            if a==b:continue
            between=reachable(a,forward)&reachable(b,backward)
            for node in sorted(between):
                required.add(node)
                route=path(a,node,forward)+path(node,b,forward)[1:]
                if node not in witness or (len(set(route))==len(route) and len(set(witness[node]))<len(witness[node])):witness[node]=route
    return required,witness


def inspect(source):
    corridor={};nodes={}
    # Only the four source ways define the corridor, not controller neighbours.
    for tag,text in blocks(source):
        a=attrs(text)
        if tag=='edge' and 'function' not in a and way(a['id']) in TARGET:
            corridor[a['id']]=(a['from'],a['to'])
    required,witness=required_nodes(corridor,ANCHORS)
    incoming=defaultdict(list);outgoing=defaultdict(list);lane_counts={}
    for tag,text in blocks(source):
        a=attrs(text)
        if tag=='edge' and 'function' not in a:
            if a['to'] in required:incoming[a['to']].append(a['id'])
            if a['from'] in required:outgoing[a['from']].append(a['id'])
            if a['to'] in required or a['from'] in required:
                lane_counts[a['id']]=len(ET.fromstring(text).findall('lane'))
        elif tag=='junction' and a['id'] in required:nodes[a['id']]=a
    ordinary={n for n in required if not n.startswith(':')}
    if ordinary!=set(nodes):raise ValueError('Required corridor node missing from source')
    rows=[]
    for n in sorted(ordinary):
        side=sorted((set(incoming[n])|set(outgoing[n]))-set(corridor))
        rows.append(dict(node=n,status='MAPPED v25p; VERIFIED source graph',type=nodes[n]['type'],
                         x=nodes[n]['x'],y=nodes[n]['y'],
                         reason='principal round-2 crossing' if n in ANCHORS else 'distinct mapped side-road crossing on the lane-changing corridor between principal crossings',
                         incoming=' '.join(sorted(incoming[n])),outgoing=' '.join(sorted(outgoing[n])),
                         side_roads=' '.join(side),witness=' -> '.join(witness.get(n,[n])),
                         corridor_lane_counts=' '.join(f'{i}:{lane_counts[i]}' for i in sorted(set(incoming[n]+outgoing[n])&set(corridor)))))
    return dict(status='VERIFIED area gate; MAPPED topology',source_sha256=digest(source),
                anchors=list(ANCHORS),limit=LIMIT,ordinary_nodes=sorted(ordinary),count=len(ordinary),
                admitted=len(ordinary)<=LIMIT,controller_expansion=False,boundary_expansion=False,
                corridor_edges=sorted(corridor),new_vehicle_runs=0),rows


def main():
    report,rows=inspect(DATA/'v25p/working.net.xml.gz')
    with (HERE/'evidence/round6_area.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');writer.writeheader();writer.writerows(rows)
    save(HERE/'evidence/round6_area.json',report)
    print(f"VERIFIED AREA: {report['count']} ordinary junctions required; cap {LIMIT}; admitted={report['admitted']}",flush=True)
    if not report['admitted']:raise SystemExit(1)


if __name__=='__main__':main()
