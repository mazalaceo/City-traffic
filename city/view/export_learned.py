"""Choose log-based clips and exactly replay full learned schedules. SOFTWARE TEST."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time
import xml.etree.ElementTree as ET

from build import make_page
from export_place import fingerprint

SUMO = '/usr/local/lib/python3.13/site-packages/sumo/bin/sumo'
PLACES = [
    ('chingeltei', 'Чингэлтэйн өргөн чөлөө · Chingeltei Avenue', ['13131463703']),
    ('sambuu', 'Их тойруу / Самбуугийн · Ikh Toiruu / Sambuu', ['1653176512', '200778676']),
    ('zaluuchuud', 'Их тойруу / Залуучуудын · Ikh Toiruu / Zaluuchuud',
     ['1054352853', '8708814705', '8708814706']),
]
LIFT = re.compile(r"Teleporting vehicle '([^']+)'; (.*?), lane='([^']+)', time=(\d+\.\d+)")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def lifts(path):
    return [dict(id=m[1], reason=m[2], lane=m[3], time=float(m[4]))
            for m in LIFT.finditer(path.read_text())]


def options(path):
    opener = gzip.open if path.suffix == '.gz' else open
    with opener(path, 'rt') as source:
        head = source.read(16000)
    start = head.index('<sumoConfiguration')
    stop = head.index('</sumoConfiguration>') + len('</sumoConfiguration>')
    return ET.fromstring(head[start:stop])


def shape(text):
    return [list(map(float, p.split(','))) for p in text.split()]


def read_net(path):
    with gzip.open(path) as source:
        return ET.parse(source).getroot()


def local_events(events, ends, keys):
    def here(lane):
        node = lane[1:].rsplit('_', 2)[0] if lane.startswith(':') else ends[lane.rsplit('_', 1)[0]]
        return any(key in node for key in keys)
    return [e for e in events if here(e['lane'])]


def choose(data, net):
    ends = {e.get('id'): e.get('to') for e in net.findall('edge')}
    runs = sorted(p for p in (data / 'N_s42').iterdir() if p.name.startswith(('day_', 'chance')))
    require(len(runs) == 15, 'expected 15 N_s42 runs')
    all_events = {r.name: lifts(r / 'sumo.log') for r in runs}
    clips = []
    census = {}
    for slug, name, keys in PLACES:
        rows = [(len(local_events(all_events[r.name], ends, keys)), r.name) for r in runs]
        jammed = sorted(row for row in rows if row[0])
        require(jammed, f'no lifts at {slug}')
        _, run = jammed[(len(jammed) - 1) // 2]
        ev = local_events(all_events[run], ends, keys)
        end = float(options(data / 'N_s42' / run / 'tripinfo.xml').find('time/end').get('value'))
        start = int(max(0, min(ev[0]['time'] - 600, end - 720)))
        census[slug] = dict(jammed=len(jammed), total=len(rows), counts=dict((r, n) for n, r in rows))
        calm = sorted(r for n, r in rows if n == 0)
        require(slug == 'chingeltei' or calm, f'no morning without local lifts at {slug}')
        for mood, selected in [('jam', run)] + ([] if slug == 'chingeltei' else [('calm', calm[0])]):
            clips.append(dict(slug=slug, place=name, keys=keys, mood=mood, run=selected,
                              start=start, stop=start + 720, jammed=len(jammed), total=15))
    return clips, census


def geometry(net, clip):
    nodes = [j for j in net.findall('junction') if not j.get('id').startswith(':')
             and any(k in j.get('id') for k in clip['keys'])]
    cx = sum(float(n.get('x')) for n in nodes) / len(nodes)
    cy = sum(float(n.get('y')) for n in nodes) / len(nodes)
    # Include nearby whole lanes. The filter changes output only, never demand.
    lanes = []
    edges = set()
    for edge in net.findall('edge'):
        for lane in edge.findall('lane'):
            points = shape(lane.get('shape'))
            if any(abs(x-cx) < 180 and abs(y-cy) < 180 for x, y in points):
                edges.add(edge.get('id'))
                lanes.append(dict(id=lane.get('id'), edge=edge.get('id'),
                    index=int(lane.get('index')), width=float(lane.get('width', '3.2')),
                    internal=edge.get('id').startswith(':'), shape=points))
    lane_ids = {l['id'] for l in lanes}
    all_links = []
    lights = []
    offset = 0
    programs = {p.get('id'): p for p in net.findall('tlLogic')}
    connections = {}
    for c in net.findall('connection'):
        connections.setdefault(c.get('tl'), []).append(c)
    for light, program in programs.items():
        links = []
        for c in connections.get(light, []):
            frm, to = c.get('from') + '_' + c.get('fromLane'), c.get('to') + '_' + c.get('toLane')
            if c.get('tl') == light and frm in lane_ids and to in lane_ids:
                p = next(l['shape'][-1] for l in lanes if l['id'] == frm)
                links.append(dict(i=offset + int(c.get('linkIndex')), **{'from':frm},
                                  to=to, dir=c.get('dir'), x=p[0], y=p[1]))
        if links:
            lights.append(light)
            all_links.extend(links)
            offset += len(program.find('phase').get('state'))
    junctions = [dict(id=n.get('id'), shape=shape(n.get('shape'))) for n in net.findall('junction')
                 if n.get('shape') and not n.get('id').startswith(':')
                 and abs(float(n.get('x'))-cx) < 220 and abs(float(n.get('y'))-cy) < 220]
    return dict(lanes=lanes, junctions=junctions, crossings=[], links=all_links, phases=[]), edges, lights, (cx, cy)


def trip_rows(path):
    rows = {}
    for _, e in ET.iterparse(path):
        if e.tag == 'tripinfo':
            require(e.get('id') not in rows, 'duplicate trip ID')
            rows[e.get('id')] = {k:v for k,v in e.attrib.items() if k != 'devices'}
            e.clear()
    return rows


def replay(data, net_path, work, run, edges, lights):
    source = data / 'N_s42' / run
    out = work / run
    out.mkdir(parents=True, exist_ok=True)
    config = options(source / 'tripinfo.xml')
    require({e.tag for section in config for e in section} <= {
        'net-file','route-files','tripinfo-output','tripinfo-output.write-unfinished',
        'tripinfo-output.write-undeparted','begin','end','time-to-teleport','log','no-step-log','seed'},
        'unhandled original option; do not silently drop it')
    day = int(run[-2:])
    routes = data / 'N_s42' / f'day_{day:03}' / 'routes.rou.xml'
    selection = out / 'edges.txt'
    selection.write_text('\n'.join(sorted(edges)))
    additional = ET.Element('additional')
    for light in sorted(lights):
        ET.SubElement(additional, 'timedEvent', type='SaveTLSStates', source=light,
                      dest=str((out / 'lights.xml').resolve()))
    ET.ElementTree(additional).write(out / 'record.add.xml')
    if not lights:
        (out / 'lights.xml').write_text('<tlsStates/>')
    args = [SUMO, '-n', str(net_path), '-r', str(routes)]
    for section in config:
        for e in section:
            if section.tag not in ('input', 'output', 'report'):
                args += ['--' + e.tag, e.get('value')]
    args += ['--threads','1','--no-step-log','true','--log',str(out/'sumo.log'),
             '--tripinfo-output',str(out/'tripinfo.xml'),'--tripinfo-output.write-unfinished','true',
             '--tripinfo-output.write-undeparted','true','--fcd-output',str(out/'fcd.xml.gz'),
             '--fcd-output.signals','true','--fcd-output.filter-edges.input-file',str(selection),
             '--additional-files',str(out/'record.add.xml')]
    if not (out / 'verified.json').exists():
        started = time.monotonic()
        with (out/'console.txt').open('w') as console:
            subprocess.run(args, stdout=console, stderr=subprocess.STDOUT, check=True, timeout=1200,
                           env={**os.environ, 'OMP_NUM_THREADS':'1', 'OPENBLAS_NUM_THREADS':'1'})
    require(lifts(out/'sumo.log') == lifts(source/'sumo.log'), f'{run}: lift mismatch')
    expected, actual = trip_rows(source/'tripinfo.xml'), trip_rows(out/'tripinfo.xml')
    require(actual == expected, f'{run}: trip outcomes mismatch')
    check_recorded_sources(out, source, net_path, routes)
    proof_path = out/'verified.json'
    elapsed = (json.loads(proof_path.read_text())['seconds'] if proof_path.exists()
               else round(time.monotonic()-started, 2))
    proof = dict(run=run, lifts=len(lifts(out/'sumo.log')), trips=len(actual),
        seconds=elapsed, trip_attributes_match=True, full_lift_sequence_match=True,
        net_sha256=hashlib.sha256(net_path.read_bytes()).hexdigest(),
        routes_sha256=hashlib.sha256(routes.read_bytes()).hexdigest(),
        behaviour={e.tag:e.get('value') for section in config
                   if section.tag not in ('input','output','report') for e in section})
    proof_path.write_text(json.dumps(proof, indent=2))
    print((out/'verified.json').read_text(), flush=True)
    return out, routes, int(config.find('random_number/seed').get('value'))


def check_recorded_sources(out, original, net_path, routes):
    """Bind cached positions to the run settings before trusting their labels."""
    saved = options(out/'tripinfo.xml')
    original_config = options(original/'tripinfo.xml')
    expected = {e.tag:e.get('value') for section in original_config
                if section.tag not in ('input','output','report') for e in section}
    actual = {e.tag:e.get('value') for section in saved
              if section.tag not in ('input','output','report') for e in section}
    actual.pop('threads', None)
    require(actual == expected, 'replay behaviour options mismatch')
    threads = saved.find('processing/threads')
    require(threads is not None and threads.get('value') == '1', 'replay thread count mismatch')
    for key,path in [('net-file',net_path),('route-files',routes)]:
        require(Path(saved.find('input/'+key).get('value')).resolve() == path.resolve(),
                'replay input path mismatch: '+key)
    require(ET.tostring(options(out/'fcd.xml.gz')) == ET.tostring(saved),
            'position output configuration mismatch')
    proof = json.loads((out/'verified.json').read_text()) if (out/'verified.json').exists() else {}
    for key,path in [('net_sha256',net_path),('routes_sha256',routes)]:
        if (out/'verified.json').exists():
            require(key in proof, 'cached input hash missing: '+key)
        if key in proof:
            require(proof[key] == hashlib.sha256(path.read_bytes()).hexdigest(),
                    'cached input bytes mismatch: '+key)


def schedules(path):
    return {e.get('id'): (float(e.get('depart')), e.find('route').get('edges').split())
            for e in ET.parse(path).findall('vehicle')}


def export_clip(clip, trace, center, out, routes, seed, net_path, net_root, target, light_ids):
    paths = schedules(routes)
    lane_index = {l['id']: i for i,l in enumerate(trace['lanes'])}
    entries, current, seen, stopped = [], {}, {}, {}
    samples = 0
    # Evidence at the last recorded position before each logged removal.
    local = local_events(lifts(out/'sumo.log'),
                         {e.get('id'):e.get('to') for e in net_root.findall('edge')}, clip['keys'])
    events, last_position = [], {}
    with gzip.open(out/'fcd.xml.gz') as source:
        for _, frame in ET.iterparse(source):
            if frame.tag != 'timestep':
                continue
            t = int(float(frame.get('time')))
            if t >= clip['stop']:
                break
            visible = [v for v in frame if v.get('lane') in lane_index]
            stopped = {v.get('id'): stopped.get(v.get('id'),t) for v in visible
                       if round(float(v.get('speed'))*10) < 5}
            if t >= clip['start']:
                require(t == clip['start'] + samples, 'missing FCD sample')
                samples += 1
                k = t - clip['start']
                for v in visible:
                    name = v.get('id')
                    car = current.get(name)
                    if car is None or car['start'] + len(car['x']) != k:
                        seen[name] = seen.get(name,0) + 1
                        car = dict(id=name if seen[name] == 1 else f'{name}#{seen[name]}',
                            type=v.get('type'), length=5, width=1.8, start=k,
                            **{'from':paths[name][1][0]}, to=paths[name][1][-1],
                            initial_stand_s=t-stopped.get(name,t),
                            x=[],y=[],a=[],v=[],l=[],s=[])
                        if seen[name] > 1:
                            car['recording_gap'] = True
                        current[name] = car
                        entries.append(car)
                    values = [round(float(v.get(a))*10) for a in ['x','y']]
                    values += [round(float(v.get('angle'))) % 360, round(float(v.get('speed'))*10),
                               lane_index[v.get('lane')],int(v.get('signals'))]
                    for key,value in zip(make_page.COLUMNS,values):
                        car[key].append(value)
            for e in local:
                if e['time'] == t and clip['start'] <= t < clip['stop']:
                    p = last_position.get(e['id'])
                    require(p is not None and p[0] == t-1, 'lift lacks preceding recorded position')
                    events.append(dict(second=t-1-clip['start'], x=p[1], y=p[2],
                        vehicle=e['id'], lift_second=t-clip['start'],
                        reason=f"Car {e['id']} stood still for 5 minutes and is lifted out one second later. The simulator's reason: {e['reason']}."))
            for v in visible:
                last_position[v.get('id')] = (t,float(v.get('x')),float(v.get('y')))
            frame.clear()
    require(samples == 720, 'incomplete recording')
    states = {}
    for _, e in ET.iterparse(out/'lights.xml'):
        if e.tag == 'tlsState':
            t = int(float(e.get('time')))
            if clip['start'] <= t < clip['stop']:
                states.setdefault(e.get('id'),{})[t] = e.get('state')
            e.clear()
    # Geometry assigned signal offsets in network order; use that same order here.
    light_order = light_ids
    require(all(light in states for light in light_order), 'missing local light output')
    trace['phases'] = []
    for t in range(clip['start'],clip['stop']):
        state = ''.join(states[light][t] for light in light_order)
        if not trace['phases'] or trace['phases'][-1][1] != state:
            trace['phases'].append([t-clip['start'],state])
    from pyproj import Proj
    location = net_root.find('location')
    ox,oy = map(float,location.get('netOffset').split(','))
    lon,lat = Proj(location.get('projParameter'))(center[0]-ox,center[1]-oy,inverse=True)
    label = 'a morning with a jam' if clip['mood'] == 'jam' else 'a calmer morning'
    watch = {'chingeltei': 'Watch the side road: one car wants to turn left and waits for a gap in the traffic. ',
             'sambuu': 'Watch the middle: cars stand inside the junction, also while their light is green. ',
             'zaluuchuud': 'Watch the middle: cars stand between and inside the junctions. '}[clip['slug']]
    description = (watch + 'A pink square marks a car that stood still for 5 minutes; the program then lifts it out of the jam.'
                   if clip['mood'] == 'jam' else
                   'The same place at the same time on another simulated morning. No car stood still here for 5 minutes, but there can still be queues.')
    facts = [dict(status='VERIFIED',source='N_s42 original SUMO logs and exact replay',
                  text=f"{clip['jammed']}/15 runs have local logged lifts in the N_s42 cohort (five mornings, three simulator seeds each). Full lift sequence and trip attributes match. This is a SOFTWARE TEST, not street evidence."),
             dict(status='MAPPED',source='OpenStreetMap via v25p',text='Road geometry and junction locations.'),
             dict(status='ASSUMED',source='LEARNED_PLAN.md and AGENTS.md',text='30% model trips. Clock starts at 08:00. Vehicle size 5 m by 1.8 m. Real causes unknown.'),
             dict(status='VERIFIED',source='TASK.md',text='Map v25p is not accepted. No simulation has passed an exam.'),
             dict(status='VERIFIED',source='original SUMO configuration',text='Original 300-second lift setting is preserved to reproduce a failure, not repair it.')]
    start = clip['start']
    trace.update(format='ubtrace',version=1,vehicles=entries,meta=dict(
        title=clip['place']+' · '+label, place=clip['place'], lat=lat,lon=lon,
        scenario=clip['run']+' · '+label, rule=label, seed=seed,
        schedule_sha256=fingerprint(paths,seed), diagnostic=True,
        warning='UNVALIDATED DIAGNOSTIC SIMULATION - not real traffic',
        run_version='v25p · not accepted',share=0.3,t0=start,step_s=1,n_steps=720,
        clock_start=f'{8+start//3600:02}:{start//60%60:02}:{start%60:02}',sumo_version='1.29.0',
        net_sha256=hashlib.sha256(net_path.read_bytes()).hexdigest(),
        trips_sha256=hashlib.sha256(routes.read_bytes()).hexdigest(),facts=facts,
        jams=events, description=description, learned=dict(clip),
        view_bounds=[[center[0]-120,center[1]-120],[center[0]+120,center[1]+120]],
        context=f"Software test, not real traffic. A jam like this happened here in {clip['jammed']} of {clip['total']} simulated mornings. Only 30% of the model's cars drive here. Our map is not accepted yet."))
    require(clip['mood'] != 'jam' or events, 'jam clip has no lift marker')
    packed = make_page.checked_data(trace)
    require(len(packed)+100 < 3_000_000, 'packed recording exceeds 3 MB')
    target.write_text(json.dumps(trace,ensure_ascii=False,separators=(',',':')))
    print(target.name, len(entries), 'car segments,',len(events),'lift markers,',len(packed),'packed bytes',flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data',type=Path)
    parser.add_argument('net',type=Path)
    parser.add_argument('work',type=Path)
    parser.add_argument('--select-only',action='store_true')
    parser.add_argument('--run',help='Replay only this selected source run')
    args = parser.parse_args()
    args.work.mkdir(parents=True,exist_ok=True)
    net = read_net(args.net)
    clips,census = choose(args.data,net)
    (args.work/'selection.json').write_text(json.dumps(dict(clips=clips,census=census),ensure_ascii=False,indent=2))
    print(json.dumps(dict(clips=clips,census=census),ensure_ascii=False,indent=2),flush=True)
    if args.select_only:
        return
    drawings_by_clip = {(c['slug'],c['mood']):geometry(net,c) for c in clips}
    # Free the city drawing before SUMO starts. Keep only road ends and map coordinates.
    small_net = ET.Element('net')
    small_net.append(ET.Element('location', dict(net.find('location').attrib)))
    for edge in net.findall('edge'):
        if edge.get('to'):
            ET.SubElement(small_net,'edge',id=edge.get('id'),to=edge.get('to'))
    del edge, net
    import gc
    gc.collect()
    if args.run:
        require(args.run in {c['run'] for c in clips}, 'run is not in the fixed selection')
    for run in dict.fromkeys(c['run'] for c in clips):
        if args.run and run != args.run:
            continue
        group = [c for c in clips if c['run'] == run]
        drawings = [drawings_by_clip[c['slug'],c['mood']] for c in group]
        edges = set().union(*(d[1] for d in drawings))
        lights = set().union(*(d[2] for d in drawings))
        out,routes,seed = replay(args.data,args.net,args.work,run,edges,lights)
        for c,d in zip(group,drawings):
            export_clip(c,d[0],d[3],out,routes,seed,args.net,small_net,args.work/(c['slug']+'-'+c['mood']+'.json'),d[2])


if __name__ == '__main__':
    main()
