"""Independently match packed learned clips to replay positions, lights and source logs."""
import argparse
import base64
import gzip
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from build import PREFIX, make_page
from export_learned import lifts, options, require, trip_rows, choose, geometry, check_recorded_sources
from verify_place import schedule


def check_drawing(trace, drawing):
    for field in ('lanes','junctions','crossings','links'):
        require(trace[field] == drawing[field], 'incomplete or changed geometry: '+field)


def verify(data, net_path, work, app):
    with gzip.open(net_path) as source:
        net = ET.parse(source).getroot()
    selected, census = choose(data, net)
    required_clips = {(c['slug'],c['mood']):c for c in selected}
    seen = set()
    rows = json.loads((app/'manifest.js').read_text().removeprefix(PREFIX).rstrip(';\n'))
    checked_runs = set()
    for row in rows:
        if not row.get('learned'):
            continue
        trace = make_page.unpack(base64.b64decode((app/row['file']).read_text().split('"')[-2]))
        require(not make_page.check(trace), 'invalid packed clip')
        meta = trace['meta']
        clip = meta['learned']
        key = clip['slug'],clip['mood']
        require(key not in seen and required_clips.get(key) == clip, 'selection or frequency mismatch')
        seen.add(key)
        require(row.get('learned') == clip, 'manifest selection mismatch')
        require(meta['place'] == clip['place'] and row['place'] == clip['place'], 'place label mismatch')
        require(f"{clip['jammed']} of {clip['total']}" in meta['context'], 'displayed frequency mismatch')
        require(meta['share'] == .3 and meta['run_version'] == 'v25p · not accepted', 'displayed model settings mismatch')
        require((meta['t0'],meta['step_s'],meta['n_steps']) == (clip['start'],1,720), 'clip window mismatch')
        drawing,_,_,_ = geometry(net,clip)
        check_drawing(trace,drawing)
        run = clip['run']
        replay = work/run
        original = data/'N_s42'/run
        if run not in checked_runs:
            require(lifts(replay/'sumo.log') == lifts(original/'sumo.log'), 'full lift mismatch')
            require(trip_rows(replay/'tripinfo.xml') == trip_rows(original/'tripinfo.xml'), 'full trip mismatch')
            checked_runs.add(run)
        routes = data/'N_s42'/f'day_{int(run[-2:]):03}'/'routes.rou.xml'
        seed = int(options(original/'tripinfo.xml').find('random_number/seed').get('value'))
        check_recorded_sources(replay, original, net_path, routes)
        trips = schedule(routes)
        digest = hashlib.sha256(json.dumps([seed,trips],ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
        require(meta['seed'] == seed and meta['schedule_sha256'] == digest, 'schedule mismatch')
        require(meta['trips_sha256'] == hashlib.sha256(routes.read_bytes()).hexdigest(), 'route file mismatch')
        ends = {name:(start,stop) for name,_,start,stop in trips}
        lanes = [l['id'] for l in trace['lanes']]
        expected = [{} for _ in range(meta['n_steps'])]
        stops = {}
        for car in trace['vehicles']:
            name = car['id'].rsplit('#',1)[0] if car.get('recording_gap') else car['id']
            require(ends[name] == (car['from'],car['to']), 'car travel endpoints mismatch')
            for j in range(len(car['x'])):
                k = car['start']+j
                require(name not in expected[k], 'duplicate car sample')
                expected[k][name] = (car['x'][j],car['y'][j],car['a'][j],car['v'][j],lanes[car['l'][j]],car['s'][j])
            stops[name,car['start']] = car.get('initial_stand_s',0)
        stopped = {}
        samples = 0
        with gzip.open(replay/'fcd.xml.gz') as source:
            for _,frame in ET.iterparse(source):
                if frame.tag != 'timestep':
                    continue
                t = int(float(frame.get('time')))
                if t >= clip['stop']:
                    break
                cars = [v for v in frame if v.get('lane') in lanes]
                stopped = {v.get('id'):stopped.get(v.get('id'),t) for v in cars if round(float(v.get('speed'))*10)<5}
                if t >= clip['start']:
                    k = t-clip['start']
                    raw = {v.get('id'):(round(float(v.get('x'))*10),round(float(v.get('y'))*10),
                        round(float(v.get('angle')))%360,round(float(v.get('speed'))*10),
                        v.get('lane'),int(v.get('signals'))) for v in cars}
                    require(raw == expected[k], f'{row["file"]}: positions at {t}')
                    for name in raw:
                        if (name,k) in stops:
                            require(stops[name,k] == t-stopped.get(name,t), 'initial stop mismatch')
                    samples += 1
                frame.clear()
        require(samples == 720, 'missing clip samples')
        log_events = lifts(original/'sumo.log')
        road_ends = {e.get('id'):e.get('to') for e in net.findall('edge')}
        local = set()
        for e in log_events:
            lane = e['lane']
            node = (lane[1:].rsplit('_',2)[0] if lane.startswith(':')
                    else road_ends[lane.rsplit('_',1)[0]])
            if any(key in node for key in clip['keys']) and clip['start'] <= e['time'] < clip['stop']:
                local.add((e['id'],e['time']))
        require(len(local) == len(meta['jams']), 'duplicate or missing lift marker')
        require(local == {(e['vehicle'],e['lift_second']+clip['start']) for e in meta['jams']},
                'missing or extra local lift marker')
        for event in meta['jams']:
            require(event['second'] + 1 == event['lift_second'], 'marker must precede lift by one sample')
            require(any(e['id'] == event['vehicle'] and e['time'] == event['lift_second']+clip['start']
                        for e in log_events), 'marker not in original log')
            k = int(event['second'])
            p = expected[k][event['vehicle']]
            require((p[0]/10,p[1]/10) == (round(event['x']*10)/10,round(event['y']*10)/10), 'marker position mismatch')
        light_samples = {}
        for _,e in ET.iterparse(replay/'lights.xml'):
            if e.tag == 'tlsState':
                light_samples[e.get('id'),int(float(e.get('time')))] = e.get('state')
                e.clear()
        # Recover each exported signal index using its original connection.
        require(meta['net_sha256'] == hashlib.sha256(net_path.read_bytes()).hexdigest(), 'map file mismatch')
        mapping = {}
        for link in trace['links']:
            for c in net.findall('connection'):
                if (c.get('from')+'_'+c.get('fromLane'),c.get('to')+'_'+c.get('toLane'),c.get('dir')) == (link['from'],link['to'],link['dir']) and c.get('tl'):
                    mapping[link['i']] = (c.get('tl'),int(c.get('linkIndex')))
                    break
            require(link['i'] in mapping, 'unmatched signal movement')
        phases = dict(trace['phases'])
        state = ''
        for k in range(720):
            state = phases.get(k,state)
            for i,(light,j) in mapping.items():
                require(state[i] == light_samples[light,k+clip['start']][j], 'signal mismatch')
        print(row['file'],run,'720 position and signal samples matched;',len(meta['jams']),'logged lift markers')
    require(seen == set(required_clips), 'missing selected recording')
    require(len([r for r in rows if r.get('learned')]) == 5, 'expected five learned clips')
    print(len(checked_runs),'full replays match all source lift events and trip attributes')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data',type=Path)
    parser.add_argument('net',type=Path)
    parser.add_argument('work',type=Path)
    parser.add_argument('--app',type=Path,default=Path(__file__).parent)
    args = parser.parse_args()
    verify(args.data,args.net,args.work,args.app)
