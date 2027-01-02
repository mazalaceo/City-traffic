"""Resume fixed local SOFTWARE TESTS; preserve every completed run immediately."""
import collections
import gzip
import json
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from model import HERE, digest, save
from process import simulate


def fingerprint(net,routes):
    return dict(net=digest(net),routes=digest(routes),
                code={name:digest(HERE/name) for name in ('evaluate.py','process.py','model.py','PLAN.md')},
                selection=digest(HERE/'evidence'/'selection.json'))


def summarize(result,scheduled,end):
    records=result.pop('records',[])
    if len({r['id'] for r in records})!=len(records):raise ValueError('duplicate tripinfo ID')
    if set(scheduled)!={r['id'] for r in records}:raise ValueError('missing/extra scheduled tripinfo')
    counts=collections.Counter();wait=collections.Counter();loss=collections.Counter()
    compact=[]
    for r in records:
        depart,arrival=float(r['depart']),float(r['arrival'])
        state='finished' if arrival>=0 else 'unfinished_on_road' if depart>=0 else 'waiting_outside'
        delay=float(r['departDelay'])
        road=float(r['timeLoss'])
        if state=='waiting_outside':
            delay=max(0,end-scheduled[r['id']]);road=0
        if delay<0 or road<0:raise ValueError('negative delay measurement')
        counts[state]+=1;wait[state]+=delay;loss[state]+=road
        compact.append([r['id'],state,delay,road])
    collisions=result.pop('collisions',[])
    places=collections.Counter()
    for c in collisions:
        # SUMO's collision lane and longitudinal position; no victim position is invented.
        places[(c.get('lane','UNKNOWN'),c.get('pos','UNKNOWN'),c.get('type','UNKNOWN'))]+=1
    result.update(status='VERIFIED SOFTWARE TEST; no exam passed',scheduled=len(scheduled),
                  counts=dict(counts),unfinished=len(scheduled)-counts['finished'],
                  lockup_screen=counts['finished']!=len(scheduled),
                  waiting_to_enter_s=dict(wait),delay_on_road_s=dict(loss),
                  collision_count=len(collisions),collision_places=[list(p)+[n] for p,n in sorted(places.items())],
                  end_s=end,unfinished_delays='lower bounds; never-entered road delay unknown, recorded 0 so far')
    return result,compact


def evaluate(batch_seconds=900):
    started=time.monotonic()
    evidence=HERE/'evidence';work=HERE/'.work'
    selection=json.loads((evidence/'selection.json').read_text())
    gates=json.loads((evidence/'gates.json').read_text())
    progress=[]
    for g in selection['groups']:
        gid=g['id'];case=work/gid
        before_routes=case/'before.rou.xml'
        cars=ET.parse(before_routes).getroot().findall('vehicle')
        scheduled={v.get('id'):float(v.get('depart')) for v in cars}
        if len(scheduled)!=len(cars):raise ValueError('duplicate scheduled IDs')
        end=max(scheduled.values(),default=0)+1800
        variants=[('before',case/'before.net.xml.gz',before_routes)]
        if gates[gid]['status']=='GATES_PASSED':
            variants.append(('after',HERE/gates[gid]['candidate'],case/'after.rou.xml'))
        for seed in selection['seeds']:
            for variant,net,routes in variants:
                folder=case/'evaluation'/f'{variant}_{seed}'
                finished=folder/'result.json'
                expected=fingerprint(net,routes)|dict(seed=seed,end=end)
                if finished.exists():
                    result=json.loads(finished.read_text())
                    if result['inputs']!=expected:raise ValueError('stale completed run: '+str(finished.relative_to(HERE)))
                    if digest(folder/'cars.json.gz')!=result['cars_sha256']:raise ValueError('damaged car record')
                else:
                    if time.monotonic()-started>=batch_seconds:
                        print('CHECKPOINT: rerun to continue',flush=True)
                        return False
                    result=simulate(net,routes,folder,seed,end)
                    if result['returncode']:
                        save(folder/'failure.json',result)
                        raise ValueError('SUMO failed: '+str(folder.relative_to(HERE)))
                    result,records=summarize(result,scheduled,end)
                    with gzip.open(folder/'cars.json.gz.tmp','wt') as f:json.dump(records,f,separators=(',',':'))
                    (folder/'cars.json.gz.tmp').replace(folder/'cars.json.gz')
                    result.update(inputs=expected,cars_sha256=digest(folder/'cars.json.gz'))
                    save(finished,result)
                progress.append(dict(group=gid,variant=variant,seed=seed,
                                     scheduled=result['scheduled'],unfinished=result['unfinished'],
                                     lockup_screen=result['lockup_screen'],
                                     waiting_to_enter_s=result['waiting_to_enter_s'],
                                     delay_on_road_s=result['delay_on_road_s'],
                                     collision_count=result['collision_count'],
                                     collision_places=result['collision_places']))
                # Only our reproducible per-run bulk files are discarded after atomic save.
                for name in ('tripinfo.xml','collisions.xml','console.txt'):
                    (folder/name).unlink(missing_ok=True)
            if seed%10==0:
                print(gid,seed,'complete; variants',len(variants),flush=True)
        save(evidence/'runs.json.gz.tmp.json',dict(status='intermediate summary',runs=len(progress)))
    # Detailed compact rows are compressed to keep evidence below the limit.
    with gzip.open(evidence/'runs.json.gz.tmp','wt') as f:json.dump(progress,f,separators=(',',':'))
    (evidence/'runs.json.gz.tmp').replace(evidence/'runs.json.gz')
    (evidence/'runs.json.gz.tmp.json').unlink(missing_ok=True)
    summary=[]
    for g in selection['groups']:
        gid=g['id'];row=dict(group=gid,nodes=g['nodes'],category=g['category'],gate=gates[gid]['status'],
                             refusal=gates[gid].get('reason'),cases={})
        for variant in ('before','after'):
            runs=[r for r in progress if r['group']==gid and r['variant']==variant]
            if not runs:continue
            row['cases'][variant]=dict(runs=len(runs),scheduled_visits=runs[0]['scheduled'],
                unfinished_runs=sum(r['lockup_screen'] for r in runs),
                unfinished_visits=sum(r['unfinished'] for r in runs),
                collisions=sum(r['collision_count'] for r in runs),
                mean_waiting_to_enter_s=sum(sum(r['waiting_to_enter_s'].values()) for r in runs)/sum(r['scheduled'] for r in runs),
                mean_delay_on_road_s=sum(sum(r['delay_on_road_s'].values()) for r in runs)/sum(r['scheduled'] for r in runs))
        if 'after' in row['cases']:
            a,b=row['cases']['before'],row['cases']['after']
            oldplaces={tuple(p[:3]) for r in progress if r['group']==gid and r['variant']=='before' for p in r['collision_places']}
            newplaces={tuple(p[:3]) for r in progress if r['group']==gid and r['variant']=='after' for p in r['collision_places']}
            row['new_collision_places']=sorted(newplaces-oldplaces)
            row['performance_gate']=(a['runs']==b['runs']==40 and b['unfinished_runs']<=a['unfinished_runs'] and not newplaces-oldplaces)
        else:row['performance_gate']='NOT RUN: no accepted after drawing'
        summary.append(row)
    save(evidence/'evaluation.json',dict(status='VERIFIED SOFTWARE TESTS; no exam passed',groups=summary,runs=len(progress)))
    print('Saved',len(progress),'completed runs',flush=True)
    return True


if __name__=='__main__':
    raise SystemExit(0 if evaluate() else 75)
