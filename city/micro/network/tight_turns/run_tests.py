"""Sequential, resumable isolated comparisons; each result is a SOFTWARE TEST."""
import argparse
import fcntl
import hashlib
import json
import math
import os
import subprocess
import time
import xml.etree.ElementTree as ET
from pathlib import Path

from inventory import HERE, Map, digest
from laboratory import body, connection, ribbon

SUMO = '/usr/local/lib/python3.13/site-packages/sumo/bin/sumo'
GAPS = (2, 4, 8)
SEEDS = range(61001, 61021)


def memory():
    while True:
        output = subprocess.check_output(['free','-m'], text=True)
        available = int(next(l for l in output.splitlines() if l.startswith('Mem:')).split()[-1])
        if available >= 4000:
            return available
        print(f'Waiting: available memory {available} MB < 4000 MB', flush=True)
        time.sleep(30)


def routes(path, row, through, gap, control):
    root = ET.Element('routes')
    ET.SubElement(root,'vType', id='car', vClass='passenger', length='5', width='1.8',
                  minGap='2.5', sigma='0.5', speedFactor='1', speedDev='0')
    cars = [('flow'+str(i),float(t),through.get('from'),through.get('to'),through.get('fromLane'))
            for i,t in enumerate(range(0,59,gap))]
    if not control:
        cars.append(('turn',12.0,row['from_edge'],row['to_edge'],str(row['from_lane'])))
    for name,depart,a,b,lane in sorted(cars,key=lambda x:(x[1],x[0])):
        v = ET.SubElement(root,'vehicle', id=name,type='car', depart=str(depart),
                          departLane=lane, departPos='base', departSpeed='max')
        ET.SubElement(v,'route', edges=f'{a} {b}')
    ET.ElementTree(root).write(path,encoding='utf-8',xml_declaration=True)
    return len(cars)


def metrics(fcd, trips, collisions, m, row, through):
    turnpath = set(m.path(connection(m,row))[0])
    through_c = next(c for c in m.connections if c.attrib == through)
    road = ribbon(m,through_c)
    started = cleared = None
    stopped = overlap_frames = moving_frames = stopped_overlap_frames = 0
    max_area = 0.0
    pairs = set()
    max_stopped_area = 0.0
    trace = []
    snapshots = []
    events = [c.attrib for c in ET.parse(collisions).getroot().findall('collision')]
    event_times = {round(float(c['time']),1) for c in events}
    for _,step in ET.iterparse(fcd):
        if step.tag != 'timestep':
            continue
        t = float(step.get('time'))
        cars = step.findall('vehicle')
        turn = next((v for v in cars if v.get('id') == 'turn'),None)
        if turn is not None:
            x,y,a,v = (float(turn.get(k)) for k in ('x','y','angle','speed'))
            lane = turn.get('lane')
            if lane in turnpath and started is None:
                started = t
            if started is not None and lane == row['to_edge']+'_'+str(row['to_lane']) and float(turn.get('pos')) >= 5 and cleared is None:
                cleared = t
            outline = body(x,y,a)
            area = outline.intersection(road).area
            max_area = max(area,max_area)
            if v < 0.1 and area > 1e-6:
                stopped += 1
                max_stopped_area = max(area,max_stopped_area)
                trace.append(dict(t=t,lane=lane,pos=turn.get('pos'),x=x,y=y,angle=a,area=round(area,6)))
            else:
                moving_frames += area > 1e-6
            overlap = False
            for other in cars:
                if other is turn:
                    continue
                ox,oy,oa = (float(other.get(k)) for k in ('x','y','angle'))
                if (x-ox)**2+(y-oy)**2 < 144 and outline.intersection(body(ox,oy,oa)).area > 1e-6:
                    pairs.add(other.get('id')); overlap = True
            overlap_frames += overlap
            stopped_overlap_frames += overlap and v < 0.1
            if round(t,1) in event_times:
                snapshots.append(dict(time=t,cars=[z.attrib for z in cars]))
        step.clear()
    info = [v.attrib for v in ET.parse(trips).getroot().findall('tripinfo')]
    result = dict(scheduled=None,entered=sum(float(v['depart']) >= 0 for v in info),
                  finished=sum(float(v['arrival']) >= 0 for v in info),
                  waiting_to_enter=sum(float(v['depart']) < 0 for v in info),
                  unfinished_trips=[v for v in info if float(v['arrival']) < 0],
                  departDelay_sum_s=sum(max(0,float(v['departDelay'])) for v in info),
                  timeLoss_sum_s=sum(max(0,float(v['timeLoss'])) for v in info),
                  turn_trip=next((v for v in info if v['id']=='turn'),None),
                  collision_events=events,collision_count=len(events),
                  stopped_intrusion_frames=stopped, stopped_intrusion_s=round(stopped*0.2,3),
                  max_stopped_intrusion_area_m2=round(max_stopped_area,6),
                  max_intrusion_area_m2=round(max_area,6), moving_intrusion_frames=moving_frames,
                  overlap_frames=overlap_frames, overlap_pairs=sorted(pairs),
                  stopped_overlap_frames=stopped_overlap_frames,
                  collision_snapshots=snapshots,
                  enter_internal_s=started, rear_clear_s=cleared,
                  clearance_s=round(cleared-started,3) if started is not None and cleared is not None else None,
                  first_stopped_intrusion=trace[0] if trace else None)
    return result


def one(record, mode, gap, seed, control, work, target):
    net = HERE/'maps'/record['variants'][mode]['file']
    assert digest(net) == record['variants'][mode]['sha256']
    rou = work/'routes.xml'
    scheduled = routes(rou,record['row'],record['through'],gap,control)
    outputs = {k:work/(k+'.xml') for k in ('fcd','trips','collisions')}
    m = Map(ET.parse(net).getroot())
    def free_time(c):
        names = [c.get('from')+'_'+c.get('fromLane')]+m.path(c)[0]+[c.get('to')+'_'+c.get('toLane')]
        return sum(float(m.lanes[v].get('length'))/float(m.lanes[v].get('speed')) for v in names)
    through_c = next(c for c in m.connections if c.attrib == record['through'])
    end = math.ceil(120+free_time(through_c)+free_time(connection(m,record['row'])))
    command = [SUMO,'-n',str(net),'-r',str(rou),'--seed',str(seed),
               '--begin','0','--end',str(end),'--step-length','0.2','--threads','1',
               '--time-to-teleport','-1','--collision.action','warn',
               '--collision.check-junctions','true','--collision-output',str(outputs['collisions']),
               '--fcd-output',str(outputs['fcd']),'--tripinfo-output',str(outputs['trips']),
               '--tripinfo-output.write-unfinished','true','--tripinfo-output.write-undeparted','true',
               '--no-step-log','true','--duration-log.disable','true',
               '--xml-validation','local','--xml-validation.net','local','--xml-validation.routes','local']
    # Analysis products have their own schema; changes to execution code invalidate saved runs.
    identity = dict(map_sha256=digest(net), routes_sha256=digest(rou),
                    code_sha256={p:digest(HERE/p) for p in ('inventory.py','laboratory.py','run_tests.py')},
                    sumo_version=subprocess.check_output([SUMO,'--version'],text=True).splitlines()[0],
                    command=command)
    fingerprint = hashlib.sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()
    if target.exists():
        saved = json.loads(target.read_text())
        if saved['fingerprint'] != fingerprint:
            raise ValueError(f'input/code changed: refusing stale result {target.name}')
        return False
    available = memory()
    begin = time.monotonic()
    completed = subprocess.run(command,capture_output=True,text=True,timeout=1200,
                               env={**os.environ,'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1',
                                    'SUMO_HOME':str(Path(SUMO).parent.parent)})
    if completed.returncode:
        raise RuntimeError(completed.stdout+completed.stderr)
    result = metrics(**outputs,m=m,row=record['row'],through=record['through'])
    result.update(status='SOFTWARE TEST; ASSUMED isolated demand and car; MAPPED inner geometry',
                  case=record['case'],mode=mode,gap_s=gap,seed=seed,control=control,
                  scheduled=scheduled,available_memory_mb=available,
                  end_s=end,
                  wall_s=round(time.monotonic()-begin,3),fingerprint=fingerprint,inputs=identity,
                  sumo_stdout=completed.stdout,sumo_stderr=completed.stderr)
    result['pass'] = (result['collision_count']==0 and result['finished']==scheduled and
                      result['overlap_frames']==0 and result['stopped_intrusion_frames']==0)
    temp = target.with_suffix('.tmp')
    with open(temp,'w') as f:
        json.dump(result,f,separators=(',',':')); f.write('\n'); f.flush(); os.fsync(f.fileno())
    temp.replace(target)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cases',nargs='*',type=int)
    parser.add_argument('--seeds',nargs='*',type=int)
    parser.add_argument('--modes',nargs='*',default=['base','move','before'])
    args = parser.parse_args()
    work = HERE/'work'; work.mkdir(exist_ok=True)
    results = HERE/'runs'; results.mkdir(exist_ok=True)
    with open(work/'simulation.lock','w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        records = json.loads((HERE/'laboratories.json').read_text())
        completed = skipped = 0
        for r in records:
            if 'variants' not in r or args.cases is not None and r['case'] not in args.cases:
                continue
            for mode in args.modes:
                for gap in GAPS:
                    for seed in args.seeds or SEEDS:
                        for control in (True,False):
                            target = results/f'{r["case"]:02d}_{mode}_{gap}_{seed}_{"control" if control else "turn"}.json'
                            fresh = one(r,mode,gap,seed,control,work,target)
                            completed += fresh; skipped += not fresh
                print(f'case {r["case"]:02d} {mode}: saved {completed}, resumed {skipped}',flush=True)
        print(f'finished: saved {completed}, resumed {skipped}',flush=True)


if __name__ == '__main__':
    main()
