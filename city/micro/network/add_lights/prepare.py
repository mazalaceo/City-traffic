"""MAPPED cut-outs and provisional locations, fixed without demand outcomes."""
from collections import defaultdict
import csv
import gzip
import json
import math
import xml.etree.ElementTree as ET
from common import HERE, NET, EVIDENCE, attrs, blocks, digest, save
from places import index, R43

R16 = 'cluster_1054352960_305120738'
GROUPS = {
    'R16': [R16],
    'R28': ['13068207336', '12057347771', '13068207351', '13068207352',
            '13068207355', '13915121015', '8887372675', '8887372690'],
    'R40': ['1774294551', '6218999807', '2097040872', '2098139380',
            '2531768553', '456720817', '8647328634'],
    'R43': [R43],
}


def definitions():
    out = []
    for report, nodes in GROUPS.items():
        for i, node in enumerate(nodes):
            # The two primary-road points form the inferred divided crossing.
            if report == 'R40' and i == 1:
                continue
            parts = nodes[:2] if report == 'R40' and i == 0 else [node]
            out.append(dict(id=report if i == 0 else report + '_' + node, report=report, nodes=parts,
                            certainty='sure' if report == 'R16' else 'inferred; highly probable light' if report == 'R43'
                            else 'ambiguous; local confirmation required',
                            location_admissible=report in ('R16', 'R43'),
                            label='PROVISIONAL; timing UNKNOWN'))
    return out


def cut(source, nodes, edges, area, output):
    selected = {k for k, e in edges.items() if e['from'] in area or e['to'] in area}
    endpoints = {v for k in selected for v in (edges[k]['from'], edges[k]['to'])}
    kept, tls, controls, boundary_lanes = [], {}, set(), defaultdict(list)
    header = None
    for tag, text in blocks(source):
        a = attrs(text)
        keep = False
        if tag == 'header':
            header = text[text.index('<net '):]
        elif tag == 'edge':
            if 'function' in a:
                keep = a['id'][1:].rsplit('_', 1)[0] in area
            else:
                keep = a['id'] in selected
                if keep:
                    boundary_lanes[a['to']].extend(l.get('id') for l in ET.fromstring(text).findall('lane'))
        elif tag == 'junction':
            owner = a['id'][1:].rsplit('_', 2)[0] if a['id'].startswith(':') else a['id']
            keep = owner in area
        elif tag == 'connection':
            keep = (a['from'][1:].rsplit('_', 1)[0] in area if a['from'].startswith(':')
                    else a['from'] in selected and edges[a['from']]['to'] in area)
            if keep and a.get('tl'):
                controls.add(a['tl'])
        elif tag == 'tlLogic':
            tls[a['id']] = text
        elif tag in ('location', 'type'):
            keep = True
        if keep:
            kept.append((tag, text))
    with gzip.open(output, 'wt') as stream:
        stream.write('<?xml version="1.0" encoding="UTF-8"?>\n' + header)
        inserted = boundary = False
        for tag, text in kept:
            if tag == 'junction' and not inserted:
                for controller in sorted(controls):
                    stream.write(tls[controller])
                inserted = True
            if tag == 'connection' and not boundary:
                for node in sorted(endpoints - area):
                    a = nodes[node]
                    element = ET.Element('junction', id=node, type='dead_end', x=a['x'], y=a['y'],
                                         incLanes=' '.join(boundary_lanes[node]), intLanes='')
                    stream.write('    ' + ET.tostring(element, encoding='unicode') + '\n')
                boundary = True
            stream.write(text)
        stream.write('</net>\n')
    return selected


def main():
    nodes, edges, lights, _, _ = index(NET)
    specs = definitions()
    summaries = {}
    for report, targets in GROUPS.items():
        centres = [nodes[n]['xy'] for n in targets]
        area = {n for n, a in nodes.items() if min(math.dist(a['xy'], c) for c in centres) <= 600}
        output = EVIDENCE / (report + '.net.xml.gz')
        selected = cut(NET, nodes, edges, area, output)
        summaries[report] = dict(radius_m=600, nodes=len(area), edges=len(selected),
                                 net_content_sha256=digest(output, True))
        print(report, len(area), 'junctions', len(selected), 'roads', output.stat().st_size, 'bytes')
    for spec in specs:
        centre = [sum(nodes[n]['xy'][i] for n in spec['nodes']) / len(spec['nodes']) for i in (0, 1)]
        nearest = min((math.dist(nodes[n]['xy'], centre), cid)
                      for cid, light in lights.items() for n in light.get('nodes', ()))[1]
        spec.update(centre=centre, nearest_controller=nearest, cycle=lights[nearest]['cycle'],
                    neighbour_phases=lights[nearest]['phases'])
    save(EVIDENCE / 'sites.json', specs)
    save(EVIDENCE / 'cuts.json', dict(status='MAPPED (OpenStreetMap); ASSUMED 600 m boundary',
                                     source_content_sha256=digest(NET, True), reports=summaries))
    path = EVIDENCE / 'places.csv'
    with path.open() as stream:
        rows = list(csv.DictReader(stream))
    for row in rows:
        report, node = row['report'], row['node']
        if report == 'R16':
            if node == R16:
                reason = 'Unique nearby named secondary-street crossing; already one joined node across divided Peace Avenue. Supplied audit calls place sure.'
            elif row['type'] == 'traffic_light':
                reason = 'Existing different major crossing; 242 m from school but 289 m from the reported candidate. Not a missing light.'
            elif int(row['arms']) == 2:
                reason = 'Two-arm lane-count transition, no crossing road.'
            elif 'Added' in row['roads'] and 'trunk_link' in row['roads']:
                reason = 'One-way ramp merge/diverge of the existing western light, no independent crossing street.'
            else:
                reason = 'Unnamed residential access on one carriageway; no mapped named cross-street. Does not fit as closely as joined named crossing; audit place sure retained.'
        elif report == 'R28':
            reason = ('Named Ar Zaisan crossing, plausible, but nearer unnamed campus-side accesses also fit; not unique.'
                      if node == '13068207336' else
                      'Unnamed residential crossing on the named street within 250 m of a supplied campus landmark; cannot exclude from report wording. Equally unresolved alternative.')
        else:
            reason = ('One of two offset primary-road arms across divided avenue; must share control if this is the place. Separate points cannot be treated as a single isolated light.'
                      if node in GROUPS['R40'][:2] else
                      'Residential crossing on named avenue, nearer landmark than or comparable to primary-road candidate; cannot exclude from report wording. Equally unresolved alternative.')
        row['reason'] = reason
        row['status'] = 'MAPPED (OpenStreetMap); ASSUMED place interpretation; REPORTED light'
    with path.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, rows[0])
        writer.writeheader()
        writer.writerows(rows)


if __name__ == '__main__':
    main()
