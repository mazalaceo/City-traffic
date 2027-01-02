"""MAPPED road bearings and ASSUMED 25-degree physical-arm groups."""
import csv
import gzip
import json
import math
import xml.etree.ElementTree as ET
from common import EVIDENCE


def apart(a,b):
    return abs((a-b+180)%360-180)


def main():
    path = EVIDENCE / 'places.csv'
    with path.open() as stream:
        rows = list(csv.DictReader(stream))
    maps = {r:ET.parse(gzip.open(EVIDENCE/(r+'.net.xml.gz'),'rb')).getroot() for r in ('R16','R28','R40')}
    for row in rows:
        bearings = []
        for e in maps[row['report']].findall('edge'):
            if e.get('from') == row['node'] or e.get('to') == row['node']:
                shape = [tuple(map(float,p.split(',')[:2])) for p in e.find('lane').get('shape').split()]
                a,b = shape[:2] if e.get('from') == row['node'] else shape[-2:][::-1]
                bearing = math.degrees(math.atan2(b[1]-a[1],b[0]-a[0]))%360
                bearings.append((e.get('id'),round(bearing,2)))
        groups = []
        for edge,bearing in sorted(bearings,key=lambda x:x[1]):
            group = next((g for g in groups if all(apart(bearing,b)<=25 for _,b in g)),None)
            if group is None:
                groups.append([(edge,bearing)])
            else:
                group.append((edge,bearing))
        if len(groups)>1 and all(apart(a,b)<=25 for _,a in groups[0] for _,b in groups[-1]):
            groups[0] += groups.pop()
        row['graph_neighbour_arms'] = row.get('arms',row.get('graph_neighbour_arms'))
        row['arms'] = row['graph_neighbour_arms']
        row['physical_arm_groups_assumed'] = len(groups)
        row['outward_bearings_deg_mapped'] = json.dumps(bearings)
        row['arm_groups_assumed'] = json.dumps(groups)
    with path.open('w',newline='') as stream:
        writer=csv.DictWriter(stream,rows[0]);writer.writeheader();writer.writerows(rows)
    print('Added bearings and physical-arm groups for',len(rows),'mapped candidate nodes; 25-degree grouping ASSUMED.')


if __name__ == '__main__':
    main()
