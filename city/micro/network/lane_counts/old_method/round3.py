"""Sequential matched SOFTWARE TESTS and ten extra baseline seeds per demand."""
import gzip
import json
import time
import xml.etree.ElementTree as ET
from common import HERE,BIN,digest,run,save
from checks import memory
from measure import measure

WORK=HERE/'work'


def observations(path):
    sums={};peaks={};stopped={};ever=set();steps=0
    context=ET.iterparse(gzip.open(path),events=('start','end'));_,root=next(context)
    for event,t in context:
        if event!='end' or t.tag!='timestep':continue
        steps+=1;queues={};present=set()
        for v in t.findall('vehicle'):
            i=v.get('id');present.add(i);lane=v.get('lane');edge=lane.rsplit('_',1)[0]
            halted=float(v.get('speed'))<=.1
            stopped[i]=stopped.get(i,0)+1 if halted else 0
            if stopped[i]>=300:ever.add(i)
            if halted and not edge.startswith(':'):queues[edge]=queues.get(edge,0)+1
        stopped={i:n for i,n in stopped.items() if i in present}
        for e,n in queues.items():sums[e]=sums.get(e,0)+n;peaks[e]=max(peaks.get(e,0),n)
        root.clear()
    return dict(stuck_cars=len(ever),steps=steps,queues={e:dict(mean=round(sums[e]/steps,5),maximum=peaks[e]) for e in sums})


def morning(demand,case,seed):
    folder=WORK/'round3'/f'{demand}_{case}_{seed}';folder.mkdir(parents=True,exist_ok=True)
    net=WORK/f'{case}.net.xml';routes=WORK/f'{demand}{".flare" if case=="flare" else ""}.rou.xml'
    signature=dict(net=digest(net),routes=digest(routes),seed=seed,code=digest(HERE/'round3.py'))
    target=HERE/f'evidence/round3_runs/{demand}_{case}_{seed}.json'
    if target.exists():
        r=json.loads(target.read_text())
        if r['signature']==signature:return r
    (folder/'memory.txt').write_text(memory());start=time.monotonic()
    command=[BIN/'sumo','-n','../../'+net.name,'-r','../../'+routes.name,'--seed',str(seed),'--threads','1','--begin','0','--end','5399',
        '--time-to-teleport','-1','--collision.action','warn','--collision.check-junctions','true','--route-steps','0','--no-step-log','true',
        '--tripinfo-output','trips.xml','--tripinfo-output.write-unfinished','true','--tripinfo-output.write-undeparted','true',
        '--collision-output','collisions.xml','--fcd-output','trace.xml.gz']
    result=run(command,folder)
    (folder/'console.txt').write_text(result.stdout+result.stderr)
    schedule={v.get('id'):float(v.get('depart')) for v in ET.parse(routes).getroot().findall('vehicle')}
    measured=measure(folder/'trips.xml',schedule);observed=observations(folder/'trace.xml.gz')
    collisions=[c.attrib for c in ET.parse(folder/'collisions.xml').getroot().findall('collision')]
    merge_events=[c for c in collisions if c['lane'].rsplit('_',1)[0] in ('1010694249~10','1428339672#1') or
        ':13131426159_' in c['lane'] or ':cluster_13131463703_13830563348_2083723203_2083723205_#1more_' in c['lane']]
    r=dict(status='VERIFIED SOFTWARE TEST',demand=demand,case=case,seed=seed,signature=signature,**measured,**observed,
           collisions=collisions,merge_collisions=len(merge_events),wall_s=round(time.monotonic()-start,3))
    save(target,r);(folder/'trace.xml.gz').unlink()
    print(demand,case,seed,'collisions',len(collisions),'merge',len(merge_events),'delay',r['delay_per_scheduled_s'],'stuck',r['stuck_cars'],flush=True)
    return r


def main():
    for c in ('two','flare'):
        r=json.loads((HERE/f'evidence/{c}_checks.json').read_text())
        if not r['admitted'] or r['candidate_sha256']!=digest(WORK/f'{c}.net.xml'):raise RuntimeError('Failed/stale map checks')
        proof=json.loads((HERE/f'evidence/{c}_bytes.json').read_text())
        if not proof['admitted']:raise RuntimeError('Whole-map proof not admitted')
    if not all(r['passed'] for r in json.loads((HERE/'evidence/round3_tiny.json').read_text())):raise RuntimeError('Tiny priority proof failed')
    rows=[]
    for d in ('D_s42','N_s42'):
        for s in range(42021,42031):rows.append(morning(d,'before',s))
        for s in range(42016,42021):
            for c in ('before','two','flare'):rows.append(morning(d,c,s))
    from finish3 import main as publish
    publish()


if __name__=='__main__':main()
