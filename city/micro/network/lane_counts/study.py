"""Sequential, resumable cut-out replay. Each result is a SOFTWARE TEST."""
import collections
import csv
import json
import re
import time
import xml.etree.ElementTree as ET
from common import BIN,HERE,digest,run,save
from checks import memory,warning_lines

WORK=HERE/'work'
END=5399
SEEDS=(42016,42017,42018,42019,42020)
CASES=('before','two','flare')


def measure(path,schedule):
    counts=collections.Counter();delay=0.0;seen=set()
    for _,t in ET.iterparse(path):
        if t.tag!='tripinfo':
            continue
        i=t.get('id')
        if i not in schedule or i in seen:
            raise AssertionError('Unknown or duplicate visit '+str(i))
        seen.add(i)
        depart=float(t.get('depart'));arrival=float(t.get('arrival'))
        if depart<0:
            counts['never_entered']+=1
            delay+=max(0,END-schedule[i])
        else:
            counts['entered']+=1
            counts['finished' if arrival>=0 else 'unfinished']+=1
            delay+=max(0,float(t.get('departDelay')))+max(0,float(t.get('timeLoss')))
        t.clear()
    if seen!=set(schedule):
        raise AssertionError(f'{len(set(schedule)-seen)} missing scheduled visits')
    total=len(schedule)
    return dict(scheduled=total,entered=counts['entered'],finished=counts['finished'],
                unfinished=counts['unfinished'],never_entered=counts['never_entered'],
                unfinished_share=(counts['unfinished']+counts['never_entered'])/total,
                delay_s=round(delay,3),delay_per_scheduled_s=round(delay/total,5))


def morning(demand,case,seed):
    net=WORK/f'{case}.net.xml'
    routes=WORK/f'{demand}{".flare" if case=="flare" else ""}.rou.xml'
    signature=dict(net=digest(net),routes=digest(routes),seed=seed,end=END,version=2,
                   analysis_sha256=digest(HERE/'study.py'),helpers_sha256=digest(HERE/'common.py'),
                   sumo_binary_sha256=digest(BIN/'sumo'),
                   options='threads 1; teleport -1; collision warn; junction collision checks true; route-steps 0')
    target=HERE/f'evidence/round2_runs/{demand}_{case}_{seed}.json'
    if target.exists():
        previous=json.loads(target.read_text())
        if previous.get('signature')==signature:
            print('RESUMED',demand,case,seed,flush=True)
            return previous
    folder=WORK/'runs'/f'{demand}_{case}_{seed}'
    folder.mkdir(parents=True,exist_ok=True)
    memory_text=memory()
    (folder/'memory.txt').write_text(memory_text)
    relative_net='../../'+net.name;relative_routes='../../'+routes.name
    command=[BIN/'sumo','-n',relative_net,'-r',relative_routes,'--begin','0','--end',str(END),
             '--seed',str(seed),'--threads','1','--time-to-teleport','-1',
             '--collision.action','warn','--collision.check-junctions','true',
             '--collision-output','collisions.xml','--route-steps','0',
             '--no-step-log','true','--duration-log.statistics','true','--log','sumo.log',
             '--tripinfo-output','tripinfo.xml','--tripinfo-output.write-unfinished','true',
             '--tripinfo-output.write-undeparted','true']
    start=time.monotonic()
    result=run(command,folder)
    console=result.stdout+result.stderr
    (folder/'console.txt').write_text(console)
    schedule={v.get('id'):float(v.get('depart')) for v in ET.parse(routes).getroot().findall('vehicle')}
    counts=measure(folder/'tripinfo.xml',schedule)
    collisions=len(ET.parse(folder/'collisions.xml').getroot().findall('collision'))
    warnings=dict(warning_lines(console))
    teleports=len(re.findall('Teleporting vehicle',console))
    report=dict(status='VERIFIED SOFTWARE TEST; no real traffic validation',demand=demand,case=case,seed=seed,
                signature=signature,command=[str(x.name) if hasattr(x,'name') else str(x) for x in command],
                wall_s=round(time.monotonic()-start,3),collisions=collisions,teleports=teleports,warnings=warnings,
                **counts)
    save(target,report)
    print(demand,case,seed,'scheduled',counts['scheduled'],'finished',counts['finished'],
          'delay/car',counts['delay_per_scheduled_s'],'collisions',collisions,'warnings',sum(warnings.values()),flush=True)
    return report


def summarize(rows,prefix='round2_'):
    out=[]
    for demand in ('D_s42','N_s42'):
        for case in CASES:
            data=[r for r in rows if r['demand']==demand and r['case']==case]
            paired=[]
            for r in data:
                base=next(b for b in rows if b['demand']==demand and b['case']=='before' and b['seed']==r['seed'])
                paired.append(r['delay_per_scheduled_s']-base['delay_per_scheduled_s'])
            out.append(dict(demand=demand,case=case,seeds=len(data),scheduled_per_seed=data[0]['scheduled'],
                       finished_min=min(r['finished'] for r in data),finished_max=max(r['finished'] for r in data),
                       unfinished_share_max=max(r['unfinished_share'] for r in data),
                       delay_mean_s=round(sum(r['delay_per_scheduled_s'] for r in data)/len(data),5),
                       delay_min_s=min(r['delay_per_scheduled_s'] for r in data),
                       delay_max_s=max(r['delay_per_scheduled_s'] for r in data),
                       paired_delay_delta_min_s=round(min(paired),5),paired_delay_delta_max_s=round(max(paired),5),
                       collisions=sum(r['collisions'] for r in data),teleports=sum(r['teleports'] for r in data),
                       warning_count=sum(sum(r['warnings'].values()) for r in data)))
    with (HERE/f'evidence/{prefix}summary.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,list(out[0]),lineterminator='\n');writer.writeheader();writer.writerows(out)
    save(HERE/f'evidence/{prefix}study.json',dict(status='VERIFIED SOFTWARE TEST',completed_runs=len(rows),
         interpretation='Five seeds of each one learned morning; not independent learned mornings; no admission verdict.',
         summary=out))
    print('VERIFIED summarized',len(rows),'archived run records; no simulations launched by summarize()',flush=True)


def main():
    for case in ('two','flare'):
        check=json.loads((HERE/f'evidence/{case}_checks.json').read_text())
        if not check['admitted']:
            raise RuntimeError(case+' candidate is blocked by admission checks')
        if check['candidate_sha256']!=digest(WORK/f'{case}.net.xml'):
            raise RuntimeError(case+' candidate differs from checked input')
        if not (HERE/f'evidence/{case}_bytes.json').exists():
            raise RuntimeError(case+' full text patch not checked')
    rows=[]
    for demand in ('D_s42','N_s42'):
        for seed in SEEDS:
            for case in CASES:
                rows.append(morning(demand,case,seed))
    summarize(rows)


if __name__=='__main__':
    main()
