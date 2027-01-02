"""Independently check saved schedules, car totals, collisions and resource records."""
import collections
import csv
import gzip
import json
import math
import subprocess
import xml.etree.ElementTree as ET
from model import BIN, HERE, digest, save


def require(condition,message):
    if not condition:raise ValueError(message)


def audit():
    evidence=HERE/'evidence';work=HERE/'.work'
    selection=json.loads((evidence/'selection.json').read_text())
    gates=json.loads((evidence/'gates.json').read_text())
    checked=0;scheduled_total=0;min_memory=None;max_wall=0
    commands=[];verified=collections.defaultdict(list);places=collections.Counter();place_seeds=collections.defaultdict(set)
    for group in selection['groups']:
        gid=group['id'];case=work/gid
        before=case/'before.rou.xml'
        cars=ET.parse(before).getroot().findall('vehicle')
        schedule={c.get('id'):c.get('depart') for c in cars}
        require(len(schedule)==len(cars),'duplicate schedule ID: '+gid)
        with gzip.open(case/'visits.json.gz','rt') as f:visits=json.load(f)
        require(schedule=={v['id']:v['depart'] for v in visits},'visit schedule differs: '+gid)
        variants=['before']+(['after'] if gates[gid]['status']=='GATES_PASSED' else [])
        for variant in variants:
            routes=case/(variant+'.rou.xml')
            actual={c.get('id'):c.get('depart') for c in ET.parse(routes).getroot().findall('vehicle')}
            require(actual==schedule,'translated identity or departure differs: '+gid)
            net=case/'before.net.xml.gz' if variant=='before' else HERE/gates[gid]['candidate']
            for seed in selection['seeds']:
                folder=case/'evaluation'/f'{variant}_{seed}'
                require((folder/'result.json').exists(),'unfinished run: '+str(folder.relative_to(HERE)))
                r=json.loads((folder/'result.json').read_text())
                require(r['scheduled']==len(schedule),'scheduled trip total differs')
                require(r['inputs']['seed']==seed,'seed mismatch')
                require(r['inputs']['net']==digest(net) and r['inputs']['routes']==digest(routes),'map/routes changed')
                require(r['inputs']['selection']==digest(evidence/'selection.json'),'frozen selection changed')
                require(all(digest(HERE/name)==value for name,value in r['inputs']['code'].items()),'measuring code changed')
                archive=folder/'cars.json.gz'
                require(digest(archive)==r['cars_sha256'],'car archive changed')
                with gzip.open(archive,'rt') as f:rows=json.load(f)
                require(len(rows)==len(schedule) and {v[0] for v in rows}==set(schedule),'lost/duplicate car')
                counts=collections.Counter();wait=collections.Counter();road=collections.Counter()
                for car,state,delay,loss in rows:
                    counts[state]+=1;wait[state]+=delay;road[state]+=loss
                require(dict(counts)==r['counts'],'car state totals differ')
                require(dict(wait)==r['waiting_to_enter_s'],'entrance delay total differs')
                require(dict(road)==r['delay_on_road_s'],'road delay total differs')
                unfinished=sum(v for k,v in counts.items() if k!='finished')
                require(unfinished==r['unfinished'] and bool(unfinished)==r['lockup_screen'],'unfinished total differs')
                require(sum(p[-1] for p in r['collision_places'])==r['collision_count'],'collision places do not sum')
                command=json.loads((folder/'command.json').read_text())
                for option,value in [('--threads','1'),('--time-to-teleport','-1'),('--seed',str(seed)),('--collision.action','warn')]:
                    require(command[command.index(option)+1]==value,'recorded option differs: '+option)
                available=int((folder/'memory.txt').read_text().splitlines()[1].split()[-1])
                require(available>=4000 and r['wall_s']<=1200,'resource limit exceeded')
                min_memory=available if min_memory is None else min(min_memory,available)
                max_wall=max(max_wall,r['wall_s']);checked+=1;scheduled_total+=len(schedule)
                verified[gid,variant].append(r)
                for lane,position,kind,events in r['collision_places']:
                    place=(gid,variant,lane,position,kind)
                    places[place]+=events;place_seeds[place].add(seed)
                commands.append(dict(group=gid,variant=variant,seed=seed,
                                     cwd=str(folder.relative_to(HERE)),argv=command,inputs=r['inputs'],
                                     available_memory_mb=available,native_wall_s=r['wall_s']))
                require(not (folder/'tripinfo.xml').exists(),'finished raw output was not cleaned')
    summary=json.loads((evidence/'evaluation.json').read_text())
    require(summary['runs']==checked,'summary run total differs')
    by_group={g['group']:g for g in summary['groups']}
    require(set(by_group)=={g['id'] for g in selection['groups']},'summary groups differ')
    for (gid,variant),runs in verified.items():
        case=by_group[gid]['cases'][variant]
        expected=dict(runs=len(runs),scheduled_visits=runs[0]['scheduled'],
                      unfinished_runs=sum(r['lockup_screen'] for r in runs),
                      unfinished_visits=sum(r['unfinished'] for r in runs),
                      collisions=sum(r['collision_count'] for r in runs))
        require(all(case[k]==v for k,v in expected.items()),'summary count differs: '+gid)
        visits=sum(r['scheduled'] for r in runs)
        for output,key in [('mean_waiting_to_enter_s','waiting_to_enter_s'),('mean_delay_on_road_s','delay_on_road_s')]:
            value=sum(sum(r[key].values()) for r in runs)/visits
            require(math.isclose(value,case[output],rel_tol=1e-12,abs_tol=1e-8),'summary delay differs: '+gid)
    with gzip.open(evidence/'collision_places.csv.gz.tmp','wt',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['status','group','variant','lane','position_m','type','events','seeds'])
        for place,events in sorted(places.items()):
            writer.writerow(['VERIFIED SUMO SOFTWARE TEST',*place,events,' '.join(map(str,sorted(place_seeds[place])))])
    (evidence/'collision_places.csv.gz.tmp').replace(evidence/'collision_places.csv.gz')
    with gzip.open(evidence/'commands.json.gz.tmp','wt') as f:
        json.dump(commands,f,separators=(',',':'))
    (evidence/'commands.json.gz.tmp').replace(evidence/'commands.json.gz')
    version_text=subprocess.check_output([str(BIN/'sumo'),'--version'],text=True,stderr=subprocess.STDOUT,timeout=1200)
    version=next(line for line in version_text.splitlines() if line.startswith('Eclipse SUMO sumo '))
    root_report=HERE.parents[3]/'REPORT.md'
    own_bytes=sum(p.stat().st_size for p in HERE.rglob('*') if p.is_file())+root_report.stat().st_size
    evidence_bytes=sum(p.stat().st_size for p in evidence.rglob('*') if p.is_file())
    require(own_bytes<400_000_000 and evidence_bytes<1_500_000,'storage limit exceeded')
    report=dict(status='VERIFIED saved SOFTWARE TEST audit; no traffic exam',runs=checked,
                scheduled_visit_instances=scheduled_total,sumo_version=version,sumo_binary_sha256=digest(BIN/'sumo'),
                min_available_memory_mb=min_memory,
                max_native_wall_s=max_wall,own_bytes_before_audit=own_bytes,evidence_bytes_before_audit=evidence_bytes,
                schedule_and_car_totals_match=True,group_summaries_match=True,collision_places_sum=True,root_report_included=True)
    save(evidence/'audit.json',report)
    print('Audit:',checked,'runs;',scheduled_total,'scheduled visit instances; all totals match',flush=True)
    print('Resources:',min_memory,'MB minimum available;',max_wall,'s maximum native runtime',flush=True)
    print('Storage before audit output:',own_bytes,'own bytes;',evidence_bytes,'evidence bytes',flush=True)
    return report


if __name__=='__main__':audit()
