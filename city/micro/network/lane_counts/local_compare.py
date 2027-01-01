"""Serial resumable original/control comparisons; no admission from static tests alone."""
import copy
import gzip
import json
import time
import xml.etree.ElementTree as ET
from common import HERE,BIN,digest,run,save
from local_redraw import WORK
from local_checks import memory
from local_visits import make
from old_method import flare
from measure import measure

SEEDS=list(range(42016,42021))+list(range(45016,45021))
JOINING=('13131426159','cluster_13131463703_13830563348_2083723203_2083723205_#1more')


def routes(demand,area):
    make(demand)
    original=ET.parse(WORK/'before.net.xml').getroot()
    lengths={e.get('id'):float(e.find('lane').get('length')) for e in original.findall('edge') if not e.get('function')}
    splits={r['edge']:r for r in area['splits']}
    tree=ET.parse(WORK/f'{demand}.rou.xml')
    for v in tree.getroot().findall('vehicle'):
        line=v.find('route').get('edges').split();expanded=[]
        for edge in line:
            if edge in splits:
                r=splits[edge];expanded.extend([edge,r['inner']] if r['incoming'] else [r['inner'],edge])
            else:expanded.append(edge)
        for field,edge,first in [('departPos',line[0],True),('arrivalPos',line[-1],False)]:
            value=v.get(field,'')
            if edge not in splits or not value.replace('.','',1).isdigit():continue
            position=float(value);half=lengths[edge]/2
            if first:
                if position>=half:expanded=expanded[1:];v.set(field,str(position-half))
            elif position<=half:expanded=expanded[:-1]
            else:v.set(field,str(position-half))
        v.find('route').set('edges',' '.join(expanded))
    tree.write(WORK/f'{demand}.control.rou.xml',encoding='utf-8')


def observations(path):
    sums={};peaks={};stopped={};ever=set();steps=0
    context=ET.iterparse(gzip.open(path),events=('start','end'));_,root=next(context)
    for event,t in context:
        if event!='end' or t.tag!='timestep':continue
        steps+=1;queues={};present=set()
        for v in t.findall('vehicle'):
            i=v.get('id');present.add(i);lane=v.get('lane');edge=lane.rsplit('_',1)[0].removesuffix('.redraw')
            if edge==flare.TAIL:edge=flare.PREVIOUS
            halted=float(v.get('speed'))<=.1
            stopped[i]=stopped.get(i,0)+1 if halted else 0
            if stopped[i]>=300:ever.add(i)
            if halted and not edge.startswith(':'):queues[edge]=queues.get(edge,0)+1
        stopped={i:n for i,n in stopped.items() if i in present}
        for e,n in queues.items():sums[e]=sums.get(e,0)+n;peaks[e]=max(peaks.get(e,0),n)
        root.clear()
    return dict(stuck_cars=len(ever),steps=steps,queues={e:dict(mean=round(sums[e]/steps,5),maximum=peaks[e]) for e in sums})


def morning(demand,case,seed):
    folder=WORK/'runs'/f'{demand}_{case}_{seed}';folder.mkdir(parents=True,exist_ok=True)
    net=WORK/f'{case}.net.xml';route=WORK/f'{demand}{".control" if case in ("control","two") else ".flare" if case=="flare" else ""}.rou.xml'
    signature=dict(net=digest(net),routes=digest(route),code=digest(HERE/'local_compare.py'),seed=seed)
    out=HERE/f'evidence/local_measured/{demand}_{case}_{seed}.json'
    if out.exists():
        saved=json.loads(out.read_text())
        if saved['signature']==signature:return saved
    (folder/'memory.txt').write_text(memory());start=time.monotonic()
    command=[BIN/'sumo','-n',str(net),'-r',str(route),'--seed',str(seed),'--threads','1','--begin','0','--end','5399',
             '--time-to-teleport','-1','--collision.action','warn','--collision.check-junctions','true','--route-steps','0','--no-step-log','true',
             '--tripinfo-output','trips.xml','--tripinfo-output.write-unfinished','true','--tripinfo-output.write-undeparted','true','--collision-output','collisions.xml','--fcd-output','trace.xml.gz']
    result=run(command,folder);(folder/'console.txt').write_text(result.stdout+result.stderr)
    schedule={v.get('id'):float(v.get('depart')) for v in ET.parse(route).getroot().findall('vehicle')}
    measured=measure(folder/'trips.xml',schedule)
    events=[c.attrib for c in ET.parse(folder/'collisions.xml').getroot().findall('collision')]
    joining=[c for c in events if any(':'+j+'_' in c.get('lane','') for j in JOINING) or c.get('lane','').rsplit('_',1)[0] in ('1010694249~10','1428339672#1')]
    observed=observations(folder/'trace.xml.gz');(folder/'trace.xml.gz').unlink()
    record=dict(status='VERIFIED SOFTWARE TEST',signature=signature,demand=demand,case=case,seed=seed,**measured,**observed,
                collisions=events,joining_collisions=len(joining),wall_s=time.monotonic()-start)
    save(out,record)
    print(demand,case,seed,'collisions',len(events),'joining',len(joining),flush=True)
    return record


def main():
    if not all(r['passed'] for r in json.loads((HERE/'evidence/local_tiny.json').read_text())):raise RuntimeError('Tiny merge gate failed')
    for c in ('two','flare'):
        gate=json.loads((HERE/f'evidence/local_{c}_checks.json').read_text())
        proof=json.loads((HERE/f'evidence/local_{c}_bytes.json').read_text())
        if not gate['admitted'] or not proof['admitted'] or proof['candidate_sha256']!=digest(WORK/f'{c}.net.xml'):raise RuntimeError('Static/byte gate failed or stale')
    for d in ('D_s42','N_s42'):
        tree=ET.parse(WORK/f'{d}.control.rou.xml')
        for v in tree.getroot().findall('vehicle'):
            line=v.find('route').get('edges').split();expanded=[]
            for e in line:expanded.extend([e,flare.TAIL] if e==flare.PREVIOUS else [e])
            cut=136.15-flare.TAIL_LENGTH
            for field,edge,first in [('departPos',line[0],True),('arrivalPos',line[-1],False)]:
                value=v.get(field,'')
                if edge!=flare.PREVIOUS or not value.replace('.','',1).isdigit():continue
                pos=float(value)
                if first and pos>=cut:expanded=expanded[1:];v.set(field,str(pos-cut))
                elif not first and pos<=cut:expanded=expanded[:-1]
                elif not first:v.set(field,str(pos-cut))
            v.find('route').set('edges',' '.join(expanded))
        tree.write(WORK/f'{d}.flare.rou.xml',encoding='utf-8')
    rows=[]
    for d in ('D_s42','N_s42'):
        for seed in SEEDS:
            for c in ('before','control','two','flare'):rows.append(morning(d,c,seed))
    groups=[]
    for d in ('D_s42','N_s42'):
        reference=[r for r in rows if r['demand']==d and r['case'] in ('before','control')]
        limit=max(len(r['collisions']) for r in reference)
        for c in ('two','flare'):
            for start in (42016,45016):
                group=[r for r in rows if r['demand']==d and r['case']==c and start<=r['seed']<start+5]
                total=sum(len(r['collisions']) for r in group);joining=sum(r['joining_collisions'] for r in group)
                groups.append(dict(demand=d,case=c,first_seed=start,limit=limit,total=total,joining=joining,passed=joining==0 and total<=limit))
    save(HERE/'evidence/local_candidate_verdict.json',dict(status='VERIFIED SOFTWARE TEST',groups=groups,passing_cases=[c for c in ('two','flare') if all(r['passed'] for r in groups if r['case']==c)]))


if __name__=='__main__':main()
