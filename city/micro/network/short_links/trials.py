"""Sequential one-car and demand trials; never tune a boundary after a run."""

from collections import Counter, defaultdict
import csv
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

from common import BIN, HERE, SITES, Network, checksum, dump, elements, lifts, settings, vehicles, write_xml


def memory_available():
    result = subprocess.run(['free','-m'],capture_output=True,text=True,check=True)
    available = int(next(line for line in result.stdout.splitlines() if line.startswith('Mem:')).split()[-1])
    if available < 4000:
        raise RuntimeError(f'Only {available} MB available; need 4000 before simulation')
    running = subprocess.run(['ps','-eo','comm='],capture_output=True,text=True,check=True).stdout.split()
    if any(name in ('sumo','sumo-gui','netconvert','isolate','probe') for name in running):
        raise RuntimeError('Another simulation or converter is running; shared-machine rule')
    return available


def relative(path):
    return str(path.relative_to(Path.cwd()))


def build(work):
    import sumo
    root = Path(sumo.SUMO_HOME)
    deps = root.parent/'sumo_data/.libs'
    cmd = ['g++','-std=c++17','-O1','-I'+str(root/'include'),str(HERE/'isolate.cpp'),
           '-L'+str(root/'lib64'),'-lsumocpp','-lz','-Wl,-rpath,'+str(root/'lib64'),
           '-Wl,-rpath,'+str(deps),'-Wl,--disable-new-dtags','-o',str(work/'isolate')]
    subprocess.run(cmd,check=True,capture_output=True,text=True,timeout=1190)


def isolation(out,work):
    build(work)
    rows, manifests = [],[]
    drawings = json.loads((out/'drawings.json').read_text())
    for site in SITES:
        records = json.loads((out/f'{site}_paths.json').read_text())
        schedule = work/site/'paths.txt'
        schedule.write_text(''.join(f"p{i} {r['start_lane']} {' '.join(r['edges'])}\n" for i,r in enumerate(records)))
        cases = [('today',work/site/'site.net.xml')]
        # Rejected drawings remain inspection artefacts, never performance trials.
        for kind in ('room','joined'):
            if drawings[site][kind]['eligible']:
                cases.append((kind,work/site/f'{kind}.local.net.xml'))
        for kind,net in cases:
            for seed in (42,7,1042):
                folder = work/site/f'isolated_{kind}_{seed}'
                folder.mkdir(exist_ok=True)
                available = memory_available()
                command = [relative(work/'isolate'),relative(net),relative(schedule),relative(folder),str(seed)]
                start=time.monotonic()
                with (folder/'console.txt').open('w') as console:
                    result=subprocess.run(command,stdout=console,stderr=subprocess.STDOUT,timeout=1190)
                if result.returncode:
                    raise RuntimeError('One-car process failed; generated console gives details')
                trials=list(csv.DictReader((folder/'paths.csv').open()))
                for r in trials:
                    rows.append(dict(site=site,drawing=kind,seed=seed,**r))
                manifests.append(dict(site=site,drawing=kind,seed=seed,command=command,
                                      available_mb=available,seconds=round(time.monotonic()-start,3),
                                      schedule_sha256=checksum(schedule),net_sha256=checksum(net),
                                      output_sha256=checksum(folder/'paths.csv')))
                print('VERIFIED one-car',site,kind,seed,len(trials),'trials',flush=True)
    failures=[r for r in rows if r['entered']!='1' or r['finished']!='1' or int(r['lifts']) or
              int(r['collisions']) or int(r['longest_stop_s'])>=300]
    dump(out/'isolation.json',dict(status='VERIFIED SOFTWARE TEST',trials=len(rows),passed=len(rows)-len(failures),
                                 failures=failures,runs=manifests))
    with (out/'isolation.csv').open('w',newline='') as stream:
        writer=csv.DictWriter(stream,rows[0]);writer.writeheader();writer.writerows(rows)
    return failures


def visits(path,keep,connections):
    """Contiguous local visits. A route that exits and returns is not discarded."""
    start=None
    for i,edge in enumerate(path):
        if edge not in keep:
            if start is not None:
                yield start,i
                start=None
        elif start is None:
            start=i
        elif (path[i-1],edge) not in connections:
            yield start,i
            start=i
    if start is not None:
        yield start,len(path)


def schedule(source,net,target):
    import copy
    root=ET.Element('routes')
    links={(c.get('from'),c.get('to')) for c in net.connections if c.get('from') in net.normal}
    counts=Counter()
    for car in vehicles(source):
        if car.tag=='vType':
            root.append(copy.deepcopy(car))
            continue
        path=car.find('route').get('edges').split()
        counts['source_cars']+=1
        entered=False
        for start,end in visits(path,net.normal,links):
            entered=True
            a=dict(car.attrib)
            a['id']=car.get('id')+f'.{start}'
            if start:
                # Boundary conditions fixed in PLAN: do not keep a distant origin position.
                for field in ('departPos','departLane','departSpeed'):
                    a.pop(field,None)
            if end<len(path):
                for field in ('arrivalPos','arrivalLane','arrivalSpeed'):
                    a.pop(field,None)
            v=ET.SubElement(root,'vehicle',a)
            ET.SubElement(v,'route',edges=' '.join(path[start:end]))
            counts['local_visits']+=1
            counts['one_edge_visits']+=end-start==1
        counts['unique_local_cars']+=entered
    types=[e for e in root if e.tag=='vType']
    cars=sorted((e for e in root if e.tag=='vehicle'),key=lambda e:(float(e.get('depart')),e.get('id')))
    root[:]=types+cars
    write_xml(target,root)
    return dict(counts)


def measurements(folder,net,routes,end):
    sys.path.insert(0,str(HERE.parents[1]/'checks'))
    import overlaps
    # Existing rectangle, between-step, clip, SUMO and coverage rules are unchanged.
    overlap=overlaps.check_overlaps(str(folder),[str(routes)],str(net.path))
    scheduled={v.get('id'):v for v in vehicles(routes) if v.tag=='vehicle' and float(v.get('depart'))<end}
    stop_clock, longest, longcars = {},{},{}
    local_stops = {}
    previous_time = None
    site_nodes = set().union(*SITES.values())
    for step in elements(folder/'fcd.xml.gz'):
        if step.tag!='timestep':
            continue
        now = float(step.get('time'))
        if previous_time is not None and now - previous_time != 1:
            stop_clock = {}
        previous_time = now
        present=set()
        for car in step:
            vid=car.get('id');present.add(vid)
            clock=stop_clock.get(vid,0)+1 if float(car.get('speed'))<0.1 else 0
            stop_clock[vid]=clock
            longest[vid]=max(longest.get(vid,0),clock)
            if clock>=300:
                lane = car.get('lane')
                record = dict(car=vid,lane=lane,at=now,stop_s=clock)
                longcars.setdefault(vid,record)
                edge = net.edges[lane.rsplit('_',1)[0]]
                node = edge.get('to') if edge.get('from') else lane[1:].rsplit('_',2)[0]
                if node in site_nodes:
                    local_stops.setdefault((vid,lane),record)
        stop_clock={v:t for v,t in stop_clock.items() if v in present}
    delay=0.0;finished=entered=not_inserted=0;seen=set()
    insertion_wait_300s=0
    for trip in elements(folder/'tripinfo.xml'):
        if trip.tag!='tripinfo':
            continue
        vid=trip.get('id')
        if vid not in scheduled or vid in seen:
            raise ValueError('Unscheduled or duplicate trip record')
        seen.add(vid)
        route=scheduled[vid].find('route').get('edges').split()
        # A declared reference, not a measurement of physically attainable free flow.
        reference=sum(min(float(l.get('length'))/float(l.get('speed')) for l in net.normal[e].findall('lane')) for e in route)
        depart,arrival=float(trip.get('depart')),float(trip.get('arrival'))
        due=float(scheduled[vid].get('depart'))
        insertion_wait_300s += (depart if depart>=0 else end)-due >= 300
        elapsed=(arrival if arrival>=0 else end)-due
        delay+=max(0,elapsed-reference)
        finished+=arrival>=0
        entered+=depart>=0
        not_inserted+=depart<0
    if seen!=set(scheduled):
        raise ValueError('Missing due vehicles in trip output')
    source_events=lifts(folder/'sumo.log')
    local=list(local_stops.values())
    return dict(lifts=len(source_events),scheduled=len(scheduled),entered=entered,finished=finished,
                not_finished=len(scheduled)-finished,not_inserted=not_inserted,
                insertion_wait_300s=insertion_wait_300s,
                standing_300s=len(longcars),local_standing_300s=len({r['car'] for r in local}),
                local_stop_examples=local,delay_lower_s=round(delay,2),
                delay_upper_s=round(delay,2) if finished==len(scheduled) else None,
                delay_upper_unbounded=finished!=len(scheduled),overlap_status=overlap['status'],
                overlap_data=overlap['data'],overlap_messages=overlap['lines'])


def checked_resume(record, manifest, command, net, routes, counts):
    if (manifest['command'] != command or manifest['net_sha256'] != checksum(net)
            or manifest['route_sha256'] != checksum(routes) or record['demand'] != counts
            or 'insertion_wait_300s' not in record):
        raise ValueError('Interrupted-run inputs or recorder version differ')
    return record, manifest


def demand(data,out,work,resume=False):
    rows, commands=[],[]
    saved={}
    if resume:
        checkpoint=json.loads((out/'demand_runs.json').read_text())
        if len(checkpoint['runs']) != len(checkpoint['commands']):
            raise ValueError('Incomplete checkpoint manifest')
        for r,c in zip(checkpoint['runs'],checkpoint['commands']):
            k=(r['site'],r['morning'],r['seed'])
            if k in saved or k != (c['site'],c['morning'],c['seed']):
                raise ValueError('Duplicate or mismatched checkpoint')
            saved[k]=(r,c)
    gates={}
    source_lifts=json.loads((out/'source_site_lifts.json').read_text())
    for site,nodes in SITES.items():
        net=Network(work/site/'today.net.xml')
        runs=[]
        for day in range(16,21):
            source=data/'learned/N_s42'/f'day_{day:03}'
            options=settings(source/'tripinfo.xml')
            routes=work/site/f'day_{day}.rou.xml'
            counts=schedule(source/'routes.rou.xml',net,routes)
            for offset in (0,1000,2000):
                folder=work/site/'run'
                # This directory is created by this script and contains only its own output.
                seed=int(options['seed'])+offset
                end=float(options['end'])
                command=[str(BIN/'sumo'),'-n',relative(net.path),'-r',relative(routes),
                         '--seed',str(seed),'--begin','0','--end',str(end),'--threads','1',
                         '--time-to-teleport','-1','--collision.check-junctions','true','--collision.action','warn',
                         '--no-step-log','true','--log',relative(folder/'sumo.log'),
                         '--tripinfo-output',relative(folder/'tripinfo.xml'),
                         '--tripinfo-output.write-unfinished','true','--tripinfo-output.write-undeparted','true',
                         '--summary-output',relative(folder/'summary.xml'),
                         '--fcd-output',relative(folder/'fcd.xml.gz'),
                         '--fcd-output.attributes','x,y,angle,speed,pos,lane',
                         '--collision-output',relative(folder/'collisions.xml')]
                k=(site,day,seed)
                if k in saved:
                    record,manifest=checked_resume(*saved.pop(k),command,net.path,routes,counts)
                    rows.append(record); runs.append(record); commands.append(manifest)
                    print('VERIFIED resumed completed case',site,day,seed,flush=True)
                    continue
                if folder.exists():
                    shutil.rmtree(folder)
                folder.mkdir()
                available=memory_available()
                start=time.monotonic()
                with (folder/'console.txt').open('w') as console:
                    result=subprocess.run(command,stdout=console,stderr=subprocess.STDOUT,timeout=1190)
                if result.returncode:
                    raise RuntimeError('Demand simulation failed; generated console gives details')
                measures=measurements(folder,net,routes,end)
                label=f'day_{day:03}' if not offset else f'chance{offset}_{day}'
                original=source_lifts[f'N_s42/{label}/{site}']
                record=dict(site=site,morning=day,seed=seed,drawing='today',source_local_lifts=len(original),
                            demand=counts,**measures)
                rows.append(record);runs.append(record)
                commands.append(dict(site=site,morning=day,seed=seed,command=command,available_mb=available,
                                     seconds=round(time.monotonic()-start,3),route_sha256=checksum(routes),
                                     net_sha256=checksum(net.path),tripinfo_sha256=checksum(folder/'tripinfo.xml'),
                                     fcd_sha256=checksum(folder/'fcd.xml.gz')))
                dump(out/'demand_runs.json',dict(status='VERIFIED SOFTWARE TEST; TODAY only until reproduction gate',runs=rows,commands=commands))
                print('VERIFIED cut-out',site,day,seed,'source lifts',len(original),
                      'local 300s',measures['local_standing_300s'],'all 300s',measures['standing_300s'],
                      'unfinished',measures['not_finished'],'overlaps',measures['overlap_data']['overlaps'],flush=True)
        source_seeds={day:int(settings(data/'learned/N_s42'/f'day_{day:03}/tripinfo.xml')['seed'])
                      for day in range(16,21)}
        gates[site]=reproduction_gate(site,runs,source_lifts,source_seeds)
    if saved:
        raise ValueError('Checkpoint contains unexpected cases')
    dump(out/'reproduction.json',gates)
    return gates



def reproduction_gate(site, runs, source_lifts, source_seeds):
    """Require the same source morning/seed, not a lane pooled from other runs."""
    pooled={e['lane'] for key,events in source_lifts.items() if key.endswith('/'+site) for e in events}
    matched=[]
    pooled_count=0
    for row in runs:
        offset=row['seed']-source_seeds[row['morning']]
        if offset not in (0,1000,2000):
            raise ValueError('Unexpected seed in reproduction audit')
        label=f"day_{row['morning']:03}" if offset==0 else f"chance{offset}_{row['morning']}"
        original=source_lifts[f'N_s42/{label}/{site}']
        if len(original)!=row['source_local_lifts']:
            raise ValueError('Source lift count mismatch')
        lanes={event['lane'] for event in original}
        observed={event['lane'] for event in row['local_stop_examples']}
        pooled_count+=bool(observed & pooled)
        if observed & lanes:
            matched.append(dict(morning=row['morning'],seed=row['seed']))
    return dict(status='VERIFIED SOFTWARE TEST reproduction gate; same source morning and seed',
                runs=len(runs),runs_with_local_300s=sum(r['local_standing_300s']>0 for r in runs),
                pooled_source_lane_matching_runs=pooled_count,
                source_lane_matching_runs=len(matched),matched_cases=matched,reproduced=bool(matched),
                judgement='Only a necessary lane-level match; cause not established' if matched else 'Cut-out cannot judge; stop comparisons')


def run(data,out,work):
    failures=isolation(out,work)
    if failures:
        print('VERIFIED one-car failures:',len(failures),'; retained without filtering',flush=True)
    gates=demand(data,out,work)
    drawings=json.loads((out/'drawings.json').read_text())
    pending=[(site,kind) for site in SITES for kind in ('room','joined') if gates[site]['reproduced'] and drawings[site][kind]['eligible']]
    if pending:
        raise RuntimeError('Eligible comparison remains to be executed: '+str(pending))
    print('VERIFIED workflow stopped at declared gates; no eligible repair comparison remains',flush=True)
