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
from measure import measure

SEEDS=list(range(42016,42021))+list(range(45016,45021))
JOINING=('13131426159','cluster_13131463703_13830563348_2083723203_2083723205_#1more')


def routes(demand,area):
    make(demand)
    original=ET.parse(WORK/'before.net.xml').getroot()
    lengths={e.get('id'):float(e.find('lane').get('length')) for e in original.findall('edge') if not e.get('function')}
    splits={r['edge']:r for r in area['splits']}
    control_roads={e.get('id'):e for e in ET.parse(WORK/'control.net.xml').getroot().findall('edge') if not e.get('function')}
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
            position=float(value);r=splits[edge]
            first_piece=edge if r['incoming'] else r['inner']
            half=float(control_roads[first_piece].find('lane').get('length'))
            if first:
                if position>=half:expanded=expanded[1:];v.set(field,str(position-half))
            elif position<=half:expanded=expanded[:-1]
            else:v.set(field,str(position-half))
        v.find('route').set('edges',' '.join(expanded))
    tree.write(WORK/f'{demand}.control.rou.xml',encoding='utf-8')


def morning(demand,case,seed):
    folder=WORK/'runs'/f'{demand}_{case}_{seed}';folder.mkdir(parents=True,exist_ok=True)
    net=WORK/f'{case}.net.xml';route=WORK/f'{demand}{".control" if case=="control" else ""}.rou.xml'
    signature=dict(net=digest(net),routes=digest(route),code=digest(HERE/'local_runs.py'),seed=seed)
    out=HERE/f'evidence/local_runs/{demand}_{case}_{seed}.json'
    if out.exists():
        saved=json.loads(out.read_text())
        if saved['signature']==signature:return saved
    (folder/'memory.txt').write_text(memory());start=time.monotonic()
    command=[BIN/'sumo','-n',str(net),'-r',str(route),'--seed',str(seed),'--threads','1','--begin','0','--end','5399',
             '--time-to-teleport','-1','--collision.action','warn','--collision.check-junctions','true','--route-steps','0','--no-step-log','true',
             '--tripinfo-output','trips.xml','--tripinfo-output.write-unfinished','true','--tripinfo-output.write-undeparted','true','--collision-output','collisions.xml']
    result=run(command,folder);(folder/'console.txt').write_text(result.stdout+result.stderr)
    schedule={v.get('id'):float(v.get('depart')) for v in ET.parse(route).getroot().findall('vehicle')}
    measured=measure(folder/'trips.xml',schedule)
    events=[c.attrib for c in ET.parse(folder/'collisions.xml').getroot().findall('collision')]
    joining=[c for c in events if any(':'+j+'_' in c.get('lane','') for j in JOINING) or c.get('lane','').rsplit('_',1)[0] in ('1010694249~10','1428339672#1')]
    record=dict(status='VERIFIED SOFTWARE TEST',signature=signature,demand=demand,case=case,seed=seed,**measured,
                collisions=events,joining_collisions=len(joining),wall_s=time.monotonic()-start)
    save(out,record)
    print(demand,case,seed,'collisions',len(events),'joining',len(joining),flush=True)
    return record


def main():
    gate=json.loads((HERE/'evidence/local_checks.json').read_text())
    if not gate['admitted'] or gate['control_sha256']!=digest(WORK/'control.net.xml'):raise RuntimeError('Static gates failed or stale')
    with gzip.open(HERE/'evidence/local_area.json.gz','rt') as f:area=json.load(f)
    for d in ('D_s42','N_s42'):routes(d,area)
    rows=[]
    for d in ('D_s42','N_s42'):
        for seed in SEEDS:
            for c in ('before','control'):rows.append(morning(d,c,seed))
    verdict=[]
    for d in ('D_s42','N_s42'):
        old=[r for r in rows if r['demand']==d and r['case']=='before']
        control=[r for r in rows if r['demand']==d and r['case']=='control']
        limit=max(len(r['collisions']) for r in old)
        for start in (42016,45016):
            group=[r for r in control if start<=r['seed']<start+5]
            verdict.append(dict(demand=d,first_seed=start,old_limit=limit,collisions=sum(len(r['collisions']) for r in group),joining=sum(r['joining_collisions'] for r in group),passed=not any(r['joining_collisions'] for r in group) and sum(len(r['collisions']) for r in group)<=limit))
    save(HERE/'evidence/local_run_verdict.json',dict(status='VERIFIED SOFTWARE TEST',groups=verdict,passed=all(v['passed'] for v in verdict)))


if __name__=='__main__':main()
