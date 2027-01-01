"""Make local-script pieces for the city player, only from a verified replay."""
import argparse
import base64
from collections import Counter
import gzip
import hashlib
import json
import math
from pathlib import Path
import shutil
import struct
import zlib
import xml.etree.ElementTree as ET

from city_reasons import cause, chain, UNKNOWN, RED, LEADER, YIELD, ROOM, LANE, ENTER, observation
from city_codec import encode
from city_map import compact
from city_routes import pack_routes
from city_features import features
from city_lights import stop_lines, red_target
from record_city import digest, save
from export_learned import require, lifts

HERE = Path(__file__).resolve().parent
PLAYER = HERE.parent / 'micro' / 'viewer'
ROW = struct.Struct('<HIiiHHHHHH')


def frames(path):
    data = gzip.decompress(path.read_bytes())
    offset = 0
    while offset < len(data):
        t, n = struct.unpack_from('<II', data, offset)
        offset += 8
        rows = [ROW.unpack_from(data, offset + i * ROW.size) for i in range(n)]
        offset += n * ROW.size
        yield t, rows
    require(offset == len(data), 'truncated position piece')


def script(path, key, data):
    compressor=zlib.compressobj(9,zlib.DEFLATED,31,8,zlib.Z_FILTERED) if key.startswith('positions-') else None
    standard=gzip.compress(data,mtime=0)
    packed=min([standard,compressor.compress(data)+compressor.flush()],key=len) if compressor else standard
    payload = base64.b64encode(packed).decode('ascii')
    path.write_text('CityData.receive(' + json.dumps(key) + ',"' + payload + '");\n')


def json_script(path, key, value):
    script(path, key, json.dumps(value, ensure_ascii=False, separators=(',', ':')).encode())


def geometry(net):
    """One road line per passenger edge; lane IDs retain their simulator index."""
    roads, lanes = [], []
    with gzip.open(net) as source:
        for _, e in ET.iterparse(source):
            if e.tag != 'edge':
                if e.tag in ('junction', 'connection', 'tlLogic'):
                    e.clear()
                continue
            edge_lanes = list(e.findall('lane'))
            passenger = [l for l in edge_lanes if 'passenger' not in l.get('disallow', '').split()
                         and (not l.get('allow') or 'passenger' in l.get('allow').split())]
            internal = e.get('id').startswith(':')
            road = len(roads) if passenger and not internal else -1
            if road >= 0:
                l = passenger[0]
                points = [[round(float(v), 1) for v in p.split(',')] for p in l.get('shape').split()]
                roads.append([e.get('id'), e.get('name', ''), points,
                              round(float(l.get('length')), 2), float(l.get('speed')),
                              e.get('from'), e.get('to')])
            for l in edge_lanes:
                # Lane name supplies the junction exactly for internal lanes.
                lanes.append([l.get('id'), road])
            e.clear()
    return roads, lanes


def cars(routes, ids, roads, raw):
    edge_index = {r[0]: i for i, r in enumerate(roads)}
    route_root=ET.parse(routes).getroot()
    require(not route_root.findall('vType'), 'custom car dimensions need an explicit recorder field')
    inputs = {e.get('id'): e for e in route_root.findall('vehicle')}
    require(all(e.get('type','DEFAULT_VEHTYPE')=='DEFAULT_VEHTYPE' for e in inputs.values()),
            'custom vehicle type cannot use default dimensions')
    results = {}
    for _, e in ET.iterparse(raw / 'tripinfo.xml'):
        if e.tag == 'tripinfo':
            results[e.get('id')] = e.attrib.copy()
            e.clear()
    removed={}
    for event in lifts(raw/'sumo.log'):removed.setdefault(event['id'],event['time']+1)
    rows = []
    for id in ids:
        e, outcome = inputs[id], results[id]
        route = e.find('route').get('edges').split()
        require(all(edge in edge_index for edge in route), 'a scheduled road is missing')
        rows.append(dict(id=id, depart=float(e.get('depart')), route=[edge_index[r] for r in route],
                         length=5, width=1.8,  # VERIFIED SUMO DEFAULT_VEHTYPE dimensions.
                         actual_depart=float(outcome['depart']), arrival=float(outcome['arrival']),
                         depart_delay=float(outcome['departDelay']),
                         total_loss=float(outcome['timeLoss'])))
        if id in removed:rows[-1]['first_lift']=removed[id]
    return rows


def recorded_signals(frame):
    return [list(row) for row in dict.fromkeys((l[0],l[1],l[3]) for e in frame['cars'].values() for l in e['tls'])]


def pack(raw, net, routes, output, sample):
    proof = json.loads((raw / 'replay.json').read_text())
    require(proof['all_trip_attributes_match'] and proof['entire_lift_sequence_matches'], 'replay failed')
    require(digest(net) == proof['inputs'][net.name] and digest(routes) == proof['inputs'][routes.name],
            'different map or routes')
    require(all(digest(raw / n) == h for n, h in proof['outputs'].items()), 'changed raw outputs')
    output.mkdir(parents=True, exist_ok=True)
    (output/'run.js').unlink(missing_ok=True)
    roads, lanes = geometry(net)
    light_lines = stop_lines(net)
    ids = (raw / 'ids.txt').read_text().splitlines()
    require([l[0] for l in lanes] == (raw / 'lanes.txt').read_text().splitlines(), 'lane order differs')
    vehicles = cars(routes, ids, roads, raw)
    lookup = {id: i for i, id in enumerate(ids)}
    meta = dict(format='citytrace', version=1, status='VERIFIED SOFTWARE TEST',
                source=json.loads((raw / 'selection.json').read_text())['selected'],
                t0=2, end=5398, step=2, query_step=5, chunk=300, share=0.3,
                bounds=[0, 0, 73040.9, 49570.44], roads=roads, lanes=lanes,
                interpolation=json.loads((raw / 'interpolation.json').read_text()),
                facts=[['VERIFIED', 'SUMO queries; exact trip and lift replay'],
                       ['MAPPED', 'OpenStreetMap via v25p; street situation unknown'],
                       ['ASSUMED', 'Demand, display thresholds and conservative explanation rules']])
    json_script(output / 'map.js', 'map', compact(meta))
    # Routes are independent pieces; selecting a car loads just its group.
    for start in range(0, len(vehicles), 512):
        json_script(output / f'cars-{start // 512}.js', f'cars-{start // 512}', pack_routes(vehicles[start:start + 512]))
    catalog = [[v['id'], v['depart'], v['actual_depart'], v['arrival'], v['route'][0]] for v in vehicles]
    json_script(output / 'catalog.js', 'catalog', catalog)
    cache_path=output/'position-cache.json'
    cache=json.loads(cache_path.read_text()) if cache_path.exists() else {}
    counts, roots, audit = Counter(), Counter(), []
    audited = set();used_lanes=set()
    peak = (0, 0)
    for path in sorted(raw.glob('positions-*.bin.gz'), key=lambda p: int(p.name.split('-')[1].split('.')[0])):
        k = int(path.name.split('-')[1].split('.')[0])
        piece_audits=0
        # The raw binary is already compact; wrapping it avoids JSON number overhead.
        position_file=output/f'positions-{k}.js'
        binding=dict(raw=digest(path),codec=digest(HERE/'city_codec.py'))
        saved=cache.get(str(k),{})
        if not(position_file.exists() and saved.get('raw')==binding['raw'] and saved.get('codec')==binding['codec'] and saved.get('script')==digest(position_file)):
            script(position_file,f'positions-{k}',encode(list(frames(path))))
        cache[str(k)]={**binding,'script':digest(position_file)};save(cache_path,cache)
        qrows = []
        with gzip.open(raw / f'queries-{k}.jsonl.gz', 'rt') as source:
            for line in source:
                frame = json.loads(line)
                rows = []
                for id, evidence in frame['cars'].items():
                    code, targets = cause(evidence)
                    target = red_target(evidence, light_lines) if code == RED else [lookup[x] for x in targets]
                    rows.append([lookup[id], code, target, evidence['wait'],observation(evidence,detail=False) if code==0 else ''])
                    if evidence['wait'] > 10:
                        counts[code] += 1
                        resolved = chain(id, frame['cars'])
                        roots[resolved['code']] += 1
                        if len(audit) < 36 and piece_audits < 2 and id not in audited:
                            audit.append(dict(time=frame['time'], id=id, result=resolved,
                                              raw={v:frame['cars'][v] for v in resolved['chain']}))
                            audited.add(id)
                            piece_audits+=1
                pending = [lookup[v] for v in frame['pending']]
                qrows.append([frame['time'], rows, pending,recorded_signals(frame)])
        json_script(output / f'reasons-{k}.js', f'reasons-{k}', qrows)
        for t, rows in frames(path):
            used_lanes.update(r[1] for r in rows)
            if len(rows) > peak[1]:
                peak = t, len(rows)
    require(len(audit) >= 20, 'fewer than twenty auditable city cars')
    summary = dict(status='VERIFIED SOFTWARE TEST', direct_counts=dict(counts), root_counts=dict(roots),
                   unknown_root_share=roots[UNKNOWN] / sum(roots.values()),
                   observations=sum(roots.values()), audited_cars=len(audit),
                   peak_time=peak[0], peak_cars=peak[1], interpolation=meta['interpolation'])
    save(HERE / 'city-audit.json', audit)
    save(HERE / 'city-proof.json', {**summary, 'selection': json.loads((raw / 'selection.json').read_text()),
                                  'replay': {k:proof[k] for k in ('trips','lifts','seconds',
                                             'all_trip_attributes_match','entire_lift_sequence_matches')}})
    turn_lanes={lanes[i][0] for i in used_lanes}
    json_script(output/'junctions.js','junctions',features(net,roads,used=turn_lanes))
    meta.pop('roads'); meta.pop('lanes')
    meta.update(summary)
    copy_player(output)
    make_sample(raw, sample, roads, lanes, vehicles, light_lines)
    json_script(sample/'junctions.js','junctions',features(net,roads,json.loads(gzip.decompress(base64.b64decode((sample/'run.js').read_text().split('"')[-2]))) ['bounds'],used=turn_lanes))
    json_script(output / 'run.js', 'run', meta)
    size = sum(p.stat().st_size for p in output.iterdir() if p.is_file())
    if size>60_000_000:
        (output/'run.js').unlink()
    require(size <= 60_000_000, f'package too large: {size} bytes')
    summary.update(package_bytes=size)
    save(output / 'checks.json', summary)
    # Include the check file itself; the byte count settles after its digits do.
    while summary['package_bytes']!=sum(p.stat().st_size for p in output.iterdir() if p.is_file()):
        summary['package_bytes']=sum(p.stat().st_size for p in output.iterdir() if p.is_file())
        save(output/'checks.json',summary)
    require(summary['package_bytes']<=60_000_000,'package including checks exceeds sixty MB')
    print(json.dumps(summary, indent=2), flush=True)


def copy_player(output):
    for name in ('city.html', 'city.css', 'city_data.js', 'city_logic.js', 'city_draw.js', 'city_app.js', 'city_words.js', 'inflate.js'):
        shutil.copyfile(PLAYER / name, output / ('index.html' if name == 'city.html' else name))
    page=output/'index.html'
    text=page.read_text()
    text=text.replace('    <a href="city.html?sample=1" id="sampleLink">Open the five-minute district sample</a>\n','')
    text=text.replace('    <a href="../../../index.html" id="back">Existing map and 11 recordings</a>\n','')
    page.write_text(text)


def make_sample(raw, output, roads, lanes, vehicles, light_lines):
    """Fixed district and first five minutes, never chosen for a pleasing queue."""
    output.mkdir(parents=True, exist_ok=True)
    # MAPPED district around the named Sambuu junction, chosen without car counts.
    centers=[r[2][-1] for r in roads if '1653176512' in (r[6] or '')]
    require(centers, 'mapped district junction is missing')
    cx=sum(p[0] for p in centers)/len(centers);cy=sum(p[1] for p in centers)/len(centers)
    box = [cx-1250,cy-1250,cx+1250,cy+1250]
    road_ids = {i for i,r in enumerate(roads) if any(box[0] <= x <= box[2] and box[1] <= y <= box[3] for x,y in r[2])}
    selected, samples = set(), []
    for t, rows in frames(raw / 'positions-0.bin.gz'):
        local = [r for r in rows if box[0]*10 <= r[2] <= box[2]*10 and box[1]*10 <= r[3] <= box[3]*10]
        selected.update(r[0] for r in local)
        samples.append((t, local))
    require(selected, 'empty district sample')
    # Keep global indices; map lines outside this rectangle are absent in the sample.
    local_roads = [r if i in road_ids else None for i,r in enumerate(roads)]
    used_lanes = {r[1] for _, rows in samples for r in rows}
    local_lanes = [l if i in used_lanes else None for i,l in enumerate(lanes)]
    meta = dict(format='citytrace', version=1, sample=True, t0=2, end=300, step=2, query_step=5,
                chunk=300, bounds=box, roads=local_roads, lanes=local_lanes, share=0.3,
                status='VERIFIED SOFTWARE TEST: district extract; outside-area causes may be unknown')
    json_script(output / 'map.js', 'map', compact(meta))
    json_script(output / 'run.js', 'run', {k:v for k,v in meta.items() if k not in ('roads','lanes')})
    catalog = [[v['id'],v['depart'],v['actual_depart'],v['arrival'],v['route'][0]] for v in vehicles]
    json_script(output / 'catalog.js', 'catalog', catalog)
    groups = {i//512 for i in selected}
    for group in groups:
        values=[v if group*512+i in selected else None for i,v in enumerate(vehicles[group*512:group*512+512])]
        json_script(output / f'cars-{group}.js', f'cars-{group}', pack_routes(values))
    binary = encode(samples)
    script(output / 'positions-0.js', 'positions-0', binary)
    canonical=b''.join(struct.pack('<II',t,len(rows))+b''.join(ROW.pack(*r) for r in sorted(rows)) for t,rows in samples)
    save(output/'checks.json',dict(status='VERIFIED (raw simulator rows); SOFTWARE TEST',
                                 rows_sha256=hashlib.sha256(canonical).hexdigest()))
    qrows = []
    lookup = {v['id']:i for i,v in enumerate(vehicles)}
    with gzip.open(raw / 'queries-0.jsonl.gz', 'rt') as source:
        for line in source:
            f = json.loads(line)
            wanted = {id for id in f['cars'] if lookup[id] in selected}
            for id in list(wanted):
                wanted.update(chain(id,f['cars'])['chain'])
            rows=[]
            for id in wanted:
                e=f['cars'][id]; code,targets=cause(e)
                rows.append([lookup[id],code,red_target(e, light_lines) if code==RED else [lookup[v] for v in targets],e['wait'],observation(e,detail=False) if code==0 else ''])
            qrows.append([f['time'],rows,[],recorded_signals(f)])
    json_script(output / 'reasons-0.js', 'reasons-0', qrows)
    copy_player(output)
    size=sum(p.stat().st_size for p in output.iterdir())
    require(size<2_000_000, f'district sample exceeds 2 MB: {size}')
    print('VERIFIED district sample bytes:',size, 'cars:',len(selected), flush=True)


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('raw','net','routes','output','sample'):
        p.add_argument(name,type=Path)
    a=p.parse_args()
    pack(a.raw,a.net,a.routes,a.output,a.sample)
