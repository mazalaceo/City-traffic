"""A transparent lane screen, not a score or a list of authorized repairs."""
import collections
import csv
import gzip
import json
import math
import re
import pyproj
from common import DATA, HERE, MAIN, TARGET, attrs, blocks, digest, points, save, way

WIDTH = 3.2  # VERIFIED SUMO default lane width; explicit lanes checked below.
STEP = 100.0  # ASSUMED search grid in metres.


def at(line, fraction):
    lengths = [math.dist(a, b) for a, b in zip(line, line[1:])]
    left = sum(lengths) * fraction
    for a, b, length in zip(line, line[1:], lengths):
        if left <= length and length:
            return tuple(x + (y - x) * left / length for x, y in zip(a, b))
        left -= length
    return line[-1]


def carriageway_line(lanes):
    """Centre between the outer lane centres, independent of reference-line spread."""
    left, right = points(lanes[0]['shape']), points(lanes[-1]['shape'])
    fractions = {0.0, 1.0}
    for line in (left, right):
        sizes = [math.dist(a,b) for a,b in zip(line,line[1:])]
        total = sum(sizes)
        done = 0.0
        for size in sizes:
            done += size
            if total:
                fractions.add(done/total)
    return [tuple((x+y)/2 for x,y in zip(at(left,f),at(right,f))) for f in sorted(fractions)]


def turn_fields(tags, negative, one):
    key = 'turn:lanes:backward' if negative else 'turn:lanes:forward'
    if key in tags:
        return {key:tags[key]}
    return {'turn:lanes':tags['turn:lanes']} if one and 'turn:lanes' in tags else {}


def distance(p, line):
    best = math.inf
    for a, b in zip(line, line[1:]):
        size = math.dist(a, b) ** 2
        t = max(0, min(1, sum((p[k] - a[k]) * (b[k] - a[k]) for k in (0, 1)) / size)) if size else 0
        best = min(best, math.dist(p, tuple(a[k] + t * (b[k] - a[k]) for k in (0, 1))))
    return best


def lane_tag(tags, negative=False):
    key = 'lanes:backward' if negative else 'lanes:forward'
    value = tags.get(key)
    if value and value.isdigit():
        return int(value)
    total = tags.get('lanes', '')
    if not total.isdigit():
        return None
    if tags.get('oneway') in ('yes', '1', 'true', '-1'):
        return int(total)
    other = tags.get('lanes:forward' if negative else 'lanes:backward', '')
    if other.isdigit():
        both = int(tags.get('lanes:both_ways', '0')) if tags.get('lanes:both_ways', '0').isdigit() else 0
        return int(total) - int(other) - both
    return int(total) // 2 if int(total) % 2 == 0 and 'lanes:both_ways' not in tags else None


def write_csv(name, rows, fields=None):
    path = HERE / 'evidence' / name
    compressed=name in ('wide.csv','count_sources.csv','local_questions.csv')
    stream=gzip.open(str(path)+'.gz','wt',newline='') if compressed else path.open('w',newline='')
    with stream as f:
        writer = csv.DictWriter(f, fieldnames=fields or list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def screen(roads, tags, incidence, lights=()):
    grid = collections.defaultdict(set)
    for i, r in roads.items():
        for f in (0, .25, .5, .75, 1):
            p = at(r['line'], f)
            grid[int(p[0] // STEP), int(p[1] // STEP)].add(i)
    rows = []
    for i, r in sorted(roads.items()):
        t = tags.get(way(i), {})
        one = (t.get('oneway') in ('yes', '1', 'true', '-1') or t.get('junction') == 'roundabout'
               or not t and not r['reverse'])
        expected = lane_tag(t, i.startswith('-'))
        provenance = ('MAPPED tag matches' if expected == r['n'] else
                      'UNKNOWN tag/map mismatch' if expected is not None else
                      'ASSUMED default candidate; builder provenance UNKNOWN' if not t and r['n'] == 1 else
                      'ASSUMED converter default; builder origin UNKNOWN' if not any(k.startswith('lanes') for k in t) else
                      'UNKNOWN untagged/converter-derived count')
        continuation, jumps = [], []
        for node in (r['from'], r['to']):
            near = [roads[j] for j in incidence[node] if j != i and j in roads and
                    r['name'] and roads[j]['name'] == r['name'] and
                    ((r['to'] == node and roads[j]['from'] == node) or (r['from'] == node and roads[j]['to'] == node)) and
                    not (roads[j]['from'] == r['to'] and roads[j]['to'] == r['from'])]
            continuation += [q['id'] for q in near if tags.get(way(q['id']), {}).get('oneway', 'no') in ('no', '0', 'false')
                             and tags.get(way(q['id']), {}).get('lanes') == str(r['n']) and q['n'] * 2 == r['n']]
            # Exclude same-road reverse halves when counting junction arms.
            arms = {frozenset((roads[j]['from'], roads[j]['to'])) for j in incidence[node] if j in roads}
            if len(arms) == 2 and all(j in roads for j in incidence[node]):
                jumps += [q['id'] for q in near if q['n'] != r['n']]
        widening = 'yes' if r['length'] <= 60 and r['to'] in lights and any(roads[j]['n'] < r['n'] for j in jumps) else 'unknown'
        p, v = at(r['line'], .5), tuple(r['line'][-1][k] - r['line'][0][k] for k in (0, 1))
        choices = set()
        for f in (.25, .5, .75):
            sample = at(r['line'], f)
            x, y = int(sample[0] // STEP), int(sample[1] // STEP)
            choices |= set().union(*(grid[x + dx, y + dy] for dx in (-1, 0, 1) for dy in (-1, 0, 1)))
        pairs = []
        for j in choices - {i}:
            q = roads[j]
            if way(j) == way(i) or q['name'] != r['name'] or not r['name']:
                continue
            if tags.get(way(j), {}).get('oneway') not in ('yes', '1', 'true', '-1'):
                continue
            w = tuple(q['line'][-1][k] - q['line'][0][k] for k in (0, 1))
            norm = math.hypot(*v) * math.hypot(*w)
            if not norm or sum(a*b for a,b in zip(v,w)) / norm > -.9:
                continue
            gaps = [distance(at(r['line'], f), q['line']) for f in (.25, .5, .75)]
            # Reject apparent pairs whose longitudinal overlap is too short.
            if max(gaps) < 30 and max(gaps) - min(gaps) < 5:
                pairs.append((sum(gaps) / 3, j, min(gaps), max(gaps)))
        pair = min(pairs) if pairs else None
        contradiction = 'unknown'
        gap, required = '', ''
        if pair:
            gap = round(pair[0], 2)
            required = (r['n'] + roads[pair[1]]['n']) * WIDTH / 2
            # 0.5 m margin is ASSUMED measurement tolerance; median width UNKNOWN.
            contradiction = 'yes' if pair[3] + .5 < required else 'no' if pair[2] - .5 >= required else 'unknown'
        conflicts = []
        directional_turns = turn_fields(t, i.startswith('-'), one)
        for key, value in directional_turns.items():
            if len(value.split('|')) != r['n']:
                conflicts.append(f'{key} has {len(value.split("|"))} fields')
        width = t.get('width', '').removesuffix(' m')
        usable_width = one and bool(re.fullmatch(r'\d+(\.\d+)?', width))
        if usable_width and float(width) + .5 < r['n'] * WIDTH:
            conflicts.append('width below mapped lanes x 3.2 m')
        d = 'yes' if conflicts else 'no' if (usable_width or directional_turns) else 'unknown'
        group = ('contradicted by a city text' if way(i) in TARGET else
                 'the map contradicts itself' if conflicts or jumps and widening != 'yes' or contradiction == 'yes' or
                 expected is not None and expected != r['n'] and widening != 'yes' else
                 'no contradiction')
        related = {k:v for k,v in t.items() if any(s in k for s in ('lane', 'width', 'direction', 'oneway', 'divider', 'median', 'placement'))}
        rows.append(dict(edge=i, street=r['name'] or 'UNKNOWN', osm_way=way(i) if way(i) in tags else 'UNKNOWN',
                         map_way=way(i), place_xy=f'{p[0]:.2f},{p[1]:.2f}', length_m=round(r['length'], 2), lanes=r['n'],
                         oneway='yes' if one else 'no', lanes_tag=t.get('lanes', 'UNKNOWN'),
                         related_tags=json.dumps(related, ensure_ascii=False, separators=(',', ':')),
                         count_source=provenance, count_vs_tag='unknown' if expected is None else 'yes' if expected != r['n'] else 'no', a_same_undivided_total='yes' if continuation else 'unknown',
                         a_edges=' '.join(sorted(set(continuation))), b_halves_do_not_fit=contradiction,
                         b_opposite=pair[1] if pair else 'UNKNOWN', b_gap_m=gap, b_minimum_m=required,
                         c_jump_without_crossing='yes' if jumps else 'no', c_edges=' '.join(sorted(set(jumps))),
                         short_widening=widening, ends_at_mapped_light='yes' if r['to'] in lights else 'no', d_tag_conflict=d, d_reason='; '.join(conflicts), group=group,
                         evidence='MAPPED v25p + osm/roads.json; ASSUMED screen thresholds'))
    return rows


def main():
    (HERE / 'evidence').mkdir(exist_ok=True)
    source = DATA / 'v25p/working.net.xml.gz'
    osm = json.loads((DATA / 'osm/roads.json').read_text())['elements']
    tags = {str(w['id']):w.get('tags', {}) for w in osm if w['type'] == 'way'}
    nodes = {n['id'] for n in osm if n['type'] == 'node' and 'lat' in n and 'lon' in n}
    missing = [{'way':w['id'], 'missing_nodes':[n for n in w.get('nodes', []) if n not in nodes],
                'has_inline_geometry':'geometry' in w} for w in osm if w['type'] == 'way' and
               any(n not in nodes for n in w.get('nodes', []))]
    roads, incidence, widths = {}, collections.defaultdict(list), collections.Counter()
    lights = set()
    for tag, text in blocks(source):
        if tag == 'junction' and attrs(text).get('type','').startswith('traffic_light'):
            lights.add(attrs(text)['id'])
        if tag != 'edge':
            continue
        a = attrs(text)
        if 'function' in a:
            continue
        # Keep all external incidence, including local roads, to avoid false no-crossing claims.
        for node in (a['from'], a['to']):
            incidence[node].append(a['id'])
        kind = a.get('type', '').replace('highway.', '').split('_link')[0]
        if kind not in MAIN or a.get('type', '').endswith('_link'):
            continue
        lanes = [attrs(l.strip()) for l in text.splitlines() if l.strip().startswith('<lane ')]
        car = [l for l in lanes if 'passenger' not in l.get('disallow', '').split() and
               ('allow' not in l or 'passenger' in l['allow'].split())]
        if not car:
            continue
        for l in lanes:
            widths[l.get('width', '3.20 default')] += 1
        line = carriageway_line(lanes)
        roads[a['id']] = dict(a, id=a['id'], name=a.get('name', ''), n=len(lanes), cars=len(car), line=line,
                              length=float(lanes[0]['length']))
    for i,r in roads.items():
        r['reverse'] = ('-' + i if not i.startswith('-') else i[1:]) in roads
    rows = screen(roads, tags, incidence, lights)
    location = next(attrs(text) for tag,text in blocks(source) if tag == 'location')
    offset = tuple(map(float,location['netOffset'].split(',')))
    convert = pyproj.Transformer.from_crs(location['projParameter'],'EPSG:4326',always_xy=True)
    for r in rows:
        x,y = map(float,r['place_xy'].split(','))
        lon,lat = convert.transform(x-offset[0],y-offset[1])
        r['lat'],r['lon'] = round(lat,6),round(lon,6)
    wide = [r for r in rows if r['oneway'] == 'yes' and r['lanes'] >= 3]
    few = [r for r in rows if (lane_tag(tags.get(r['map_way'], {}), r['edge'].startswith('-')) or 0) > r['lanes'] or
           r['c_jump_without_crossing'] == 'yes' and any(roads[j]['n'] > r['lanes'] and roads[j]['length'] > 60 for j in r['c_edges'].split()) or
           r['d_tag_conflict'] == 'yes' and any(k.startswith('turn:lanes') and len(v.split('|')) > r['lanes']
                                                        for k,v in turn_fields(tags.get(r['map_way'],{}),r['edge'].startswith('-'),r['oneway']=='yes').items())]
    defaults = [r for r in rows if not r['count_source'].startswith('MAPPED')]
    write_csv('wide.csv', wide)
    write_csv('too_few.csv', few, list(rows[0]))
    write_csv('short_widenings.csv',[r for r in rows if r['short_widening']=='yes'],list(rows[0]))
    write_csv('count_sources.csv', [{k:r[k] for k in ('edge','osm_way','map_way','lanes','lanes_tag','count_source')}
                                    for r in defaults], ['edge','osm_way','map_way','lanes','lanes_tag','count_source'])
    questions = []
    for r in {r['edge']:r for r in wide + few}.values():
        if r['group'] == 'the map contradicts itself':
            questions.append(dict(edge=r['edge'], street=r['street'], place_xy=r['place_xy'],lat=r['lat'],lon=r['lon'],
                                  link=(f'https://www.openstreetmap.org/way/{r["osm_way"]}#map=19/{r["lat"]}/{r["lon"]}'
                                        if r['osm_way'] != 'UNKNOWN' else f'https://www.openstreetmap.org/#map=19/{r["lat"]}/{r["lon"]}'),
                                  question='How many marked driving lanes are there in this direction away from the junction?',
                                  status='MAPPED contradiction; street answer UNKNOWN'))
    write_csv('local_questions.csv', questions, ['edge','street','place_xy','lat','lon','link','question','status'])
    save(HERE / 'evidence/geometry.json', dict(status='VERIFIED osm/roads.json structure',
         ways=len(tags), inline_geometry=sum('geometry' in w for w in osm if w['type']=='way'),
         explanation='Geometry reconstructed from referenced OSM nodes when all are present; missing nodes listed.',
         incomplete=missing))
    report = dict(status='VERIFIED local file screen; MAPPED road claims; ASSUMED thresholds',
                  inputs={'v25p':digest(source), 'roads':digest(DATA / 'osm/roads.json')},
                  main_edges=len(rows), wide_edges=len(wide), wide_ways=len({r['osm_way'] for r in wide if r['osm_way'] != 'UNKNOWN'}),
                  wide_unknown_osm_ways=sum(r['osm_way']=='UNKNOWN' for r in wide),
                  wide_groups=dict(collections.Counter(r['group'] for r in wide)), too_few_edges=len(few),
                  count_sources=dict(collections.Counter(r['count_source'] for r in rows)), widths=dict(widths),
                  geometry_incomplete_ways=len(missing), local_questions=len(questions))
    save(HERE / 'evidence/audit.json', report)
    print(json.dumps({k:v for k,v in report.items() if k not in ('inputs','widths')}, ensure_ascii=False))


if __name__ == '__main__':
    main()
