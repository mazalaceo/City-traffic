"""VERIFIED retained entrance lengths and counts; no geometry or demand edits."""
from collections import Counter
import csv
import gzip
import json
import xml.etree.ElementTree as ET
from common import EVIDENCE, WORK
from demand import FAMILIES


def main():
    rows=[]
    for report in ('R16','R28','R40','R43'):
        with gzip.open(EVIDENCE/(report+'.net.xml.gz'),'rb') as stream:
            root=ET.parse(stream).getroot()
        edges={e.get('id'):e for e in root.findall('edge') if e.get('function') is None}
        for family in FAMILIES:
            route_path=WORK/'demand'/(report+'_'+family+'.rou.xml')
            cars=ET.parse(route_path).getroot().findall('vehicle')
            counts,single=Counter(),Counter()
            for car in cars:
                route=car.find('route').get('edges').split()
                kind='original start' if car.get('id').rsplit('__',1)[-1]=='0' else 'truncated boundary'
                key=route[0],kind
                counts[key]+=1
                single[key]+=len(route)==1
            for (edge,kind),n in sorted(counts.items()):
                lanes=edges[edge].findall('lane')
                lengths=[float(l.get('length')) for l in lanes]
                rows.append(dict(report=report,family=family,entrance_edge=edge,start_kind=kind,
                    scheduled_visits=n,single_edge_visits=single[edge,kind],lanes=len(lanes),
                    shortest_lane_m=min(lengths),longest_lane_m=max(lengths),
                    status='VERIFIED supplied map lengths; MAPPED topology; ASSUMED open boundary'))
    with gzip.open(EVIDENCE/'boundaries.csv.gz','wt',newline='') as stream:
        writer=csv.DictWriter(stream,rows[0]);writer.writeheader();writer.writerows(rows)
    missing=[]
    for p in sorted((WORK/'demand').glob('*.json')):
        meta=json.loads(p.read_text())
        missing.append(dict(report=meta['report'],family=meta['family'],
                            unknown_unreached_boundaries=meta['unreached_boundaries']))
    from common import save
    save(EVIDENCE/'boundary_unknowns.json',dict(status='VERIFIED unavailable learned boundary arrivals remain UNKNOWN',families=missing))
    print('Boundary inventory:',len(rows),'entrance/family/kind rows;',
          sum(r['shortest_lane_m']<100 for r in rows),'have a lane shorter than 100 m (diagnostic only).')


if __name__=='__main__':
    main()
