"""MAPPED candidate inventory, without reading any demand or simulation outcome."""
import csv
import json
import math
import xml.etree.ElementTree as ET
import pyproj
from common import DATA, NET, EVIDENCE, attrs, blocks, digest, save

SPECS = {
    'R16': ('Энх тайваны өргөн чөлөө', [2321950628]),
    'R28': ('Зайсангийн гудамж', [4316553792, 5093492121]),
    'R40': ('Ард Аюушийн өргөн чөлөө', [3901498601]),
}
R43 = 'cluster_13131463703_13830563348_2083723203_2083723205_#1more'


def index(path):
    nodes, edges, lights = {}, {}, {}
    projection = offset = current = None
    for tag, text in blocks(path):
        a = attrs(text)
        if tag == 'location':
            projection = pyproj.Proj(a['projParameter'])
            offset = [float(v) for v in a['netOffset'].split(',')]
        elif tag == 'edge' and 'function' not in a:
            e = ET.fromstring(text)
            a['lanes'] = [dict(l.attrib) for l in e.findall('lane')]
            edges[a['id']] = a
        elif tag == 'junction' and not a['id'].startswith(':'):
            a['xy'] = [float(a['x']), float(a['y'])]
            lon, lat = projection(a['xy'][0] - offset[0], a['xy'][1] - offset[1], inverse=True)
            a['lat'], a['lon'] = lat, lon
            nodes[a['id']] = a
        elif tag == 'tlLogic':
            e = ET.fromstring(text)
            lights[a['id']] = dict(cycle=sum(float(p.get('duration')) for p in e.findall('phase')),
                                     phases=[dict(p.attrib) for p in e.findall('phase')])
        elif tag == 'connection' and a.get('tl') and a['from'] in edges:
            lights[a['tl']].setdefault('nodes', set()).add(edges[a['from']]['to'])
    return nodes, edges, lights, projection, offset


def heading(points):
    a, b = points
    return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 360


def main():
    nodes, edges, lights, projection, offset = index(NET)
    pool = {e['id']: e for e in json.loads((DATA / 'places.json').read_text())['elements']}
    rows, landmarks, candidates = [], {}, {}
    incident = {n: [] for n in nodes}
    for e in edges.values():
        incident[e['from']].append(e)
        incident[e['to']].append(e)
    for report, (street, ids) in SPECS.items():
        landmarks[report] = []
        for lid in ids:
            p = pool[lid]
            x, y = projection(p['lon'], p['lat'])
            landmarks[report].append(dict(id=lid, lat=p['lat'], lon=p['lon'], name=p['tags'].get('name'),
                                           xy=[x + offset[0], y + offset[1]]))
        found = []
        for nid, n in nodes.items():
            roads = incident[nid]
            if not any(e.get('name') == street for e in roads):
                continue
            distances = {str(p['id']): round(math.dist(n['xy'], p['xy']), 2) for p in landmarks[report]}
            if min(distances.values()) > 250:
                continue
            arms = sorted({e['to'] if e['from'] == nid else e['from'] for e in roads})
            row = dict(report=report, node=nid, lat=round(n['lat'], 7), lon=round(n['lon'], 7),
                       distance_m=json.dumps(distances), arms=len(arms), type=n['type'],
                       roads=json.dumps([dict(id=e['id'], name=e.get('name', ''),
                                             road_class=e.get('type', ''), lanes=len(e['lanes']),
                                             direction='in' if e['to'] == nid else 'out',
                                             neighbour=e['from'] if e['to'] == nid else e['to'])
                                         for e in roads], ensure_ascii=False),
                       status='MAPPED (OpenStreetMap); ASSUMED interpretation pending', reason='PENDING geometry review')
            rows.append(row)
            found.append(nid)
        candidates[report] = sorted(found)
    with (EVIDENCE / 'places.csv').open('w', newline='') as stream:
        w = csv.DictWriter(stream, rows[0])
        w.writeheader()
        w.writerows(rows)
    save(EVIDENCE / 'landmarks.json', dict(status='MAPPED (OpenStreetMap)', landmarks=landmarks,
                                         inputs={'net_content_sha256': digest(NET, True),
                                                 'places_sha256': digest(DATA / 'places.json')}))
    # Keep a compact review printout; the CSV retains each directional road.
    for r in rows:
        names = sorted({e['name'] or '('+e['road_class']+')' for e in json.loads(r['roads'])})
        print(r['report'], r['node'], r['lat'], r['lon'], r['distance_m'], r['arms'], names)
    n = nodes[R43]
    print('R43', R43, n['lat'], n['lon'], [(e['id'], e.get('name'), len(e['lanes'])) for e in incident[R43]])
    save(EVIDENCE / 'candidates.json', candidates)


if __name__ == '__main__':
    main()
