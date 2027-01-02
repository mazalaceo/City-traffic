"""Check whether changed waiting bodies newly intrude into any other movement."""
import json
import xml.etree.ElementTree as ET

from inventory import HERE, Map, passenger, points, write_csv
from laboratory import connection, external_connections, path_body, ribbon


def standing(m, row, before_entry=False):
    c = connection(m,row)
    names,_ = m.path(c)
    if before_entry or len(names)==1:
        return path_body(m,c,-0.1)
    first = m.lanes[names[0]]
    from shapely.geometry import LineString
    distance = LineString(points(first.get('shape'))).length*(1-0.1/float(first.get('length')))
    return path_body(m,c,max(0,distance))


def build():
    rows = []
    summary = []
    for record in json.loads((HERE/'laboratories.json').read_text()):
        original = Map(ET.parse(HERE/'maps'/record['variants']['base']['file']).getroot())
        target = connection(original,record['row'])
        old = standing(original,record['row'])
        for mode,info in record['variants'].items():
            if mode=='base' or not info['status'].startswith('ASSUMED'):
                continue
            changed = Map(ET.parse(HERE/'maps'/info['file']).getroot())
            new = standing(changed,record['row'],mode=='before')
            increases = 0
            for c in external_connections(original,record['row']['junction']):
                if c is target:
                    continue
                names,_ = original.path(c)
                if not all(passenger(original.lanes[v]) for v in names):
                    continue
                lane = ribbon(original,c)
                a,b = old.intersection(lane).area,new.intersection(lane).area
                same = c.get('from')==target.get('from') and c.get('fromLane')==target.get('fromLane')
                regression = b > a+1e-6 and not same
                increases += regression
                rows.append(dict(case=record['case'],junction=record['row']['junction'],variant=mode,
                                 other_from=c.get('from'),other_to=c.get('to'),
                                 other_from_lane=c.get('fromLane'),other_to_lane=c.get('toLane'),
                                 same_approach_following=same,before_area_m2=round(a,6),after_area_m2=round(b,6),
                                 increased_independent_intrusion=regression,
                                 status='SOFTWARE TEST; MAPPED paths; ASSUMED standing rectangle; actual conflict UNKNOWN'))
            summary.append(dict(case=record['case'],variant=mode,increased_independent_intrusions=increases))
    write_csv(HERE/'other_path_waiting_checks.csv',rows)
    (HERE/'waiting_audit.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary,indent=2))


if __name__ == '__main__':
    build()
