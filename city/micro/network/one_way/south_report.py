"""Read-only wait-graph hypotheses, collision locations and paired south results."""
import collections,csv,gzip,json,math,xml.etree.ElementTree as E
from common import HERE,WORK,opened,save,digest
from move_ends import points,nearest
from check_patch import components
S=WORK/'south'


def candidate_graph(case,folder,snapshot):
    with opened(S/f'{case}.net.xml.gz') as f:net=E.parse(f).getroot()
    roads={e.get('id'):e for e in net.findall('edge')};lanes={l.get('id'):l for e in roads.values() for l in e.findall('lane')}
    nodes={j.get('id'):j for j in net.findall('junction')};links=collections.defaultdict(list);rootlinks={}
    for c in net.findall('connection'):
        a=dict(c.attrib);links[a['from']+'_'+a['fromLane']].append(a)
        if not a['from'].startswith(':') and a.get('via'):
            node=roads[a['from']].get('to');q=a['via'].rsplit('_',2);rootlinks[node,int(q[-2])+int(q[-1])]=a
    with gzip.open(folder/'cars.csv.gz','rt') as f:cars={c['id']:c for c in csv.DictReader(f)}
    with gzip.open(folder/'lockups.json.gz','rt') as f:diag=json.load(f)
    since={r['id']:r['stopped_since'] for r in diag['final_standing']}
    frame=E.parse(snapshot).getroot();now=float(frame.get('time'));active={};bylane=collections.defaultdict(list)
    for v in frame:
        if float(v.get('speed'))>=.1:continue
        id=v.get('id');lane=v.get('lane');pos=nearest(points(lanes[lane].get('shape')),(float(v.get('x')),float(v.get('y'))),float(lanes[lane].get('length')))[1]
        r=dict(id=id,lane=lane,pos=pos,edge=lane.rsplit('_',1)[0],since_interval=[since[id],since[id]+1] if id in since else None)
        active[id]=r;bylane[lane].append(r)
    for id,r in active.items():
        r['crossing']=roads[r['edge']].get('to') if not r['edge'].startswith(':') else r['edge'][1:].rsplit('_',1)[0]
        r['planned_route']=cars[id]['route']
        if r['edge'].startswith(':'):
            parent=next((a for a in rootlinks.values() if a.get('via')==r['lane']),None)
            r['movement']=[parent['from'],parent['to']] if parent else ['UNKNOWN', 'UNKNOWN']
    for group in bylane.values():group.sort(key=lambda r:r['pos'])
    graph={id:set() for id in active};reasons={}
    def add(a,b,why):
        if a!=b:graph[a].add(b);reasons[a,b]=why
    for lane,group in bylane.items():
        for i,r in enumerate(group):
            id=r['id']
            if i+1<len(group) and group[i+1]['pos']-r['pos']<=8:add(id,group[i+1]['id'],'same-lane occupied space');continue
            if not r['edge'].startswith(':') and float(lanes[lane].get('length'))-r['pos']>10:continue
            route=cars[id]['route'].split();driven=cars[id]['driven_route'].split();occ=sum(e==r['edge'] for e in driven)
            indexes=[i for i,e in enumerate(route) if e==r['edge']]
            index=indexes[min(max(occ-1,0),len(indexes)-1)] if indexes else None
            nxt=route[index+1] if index is not None and index+1<len(route) else None
            choices=[a for a in links[lane] if nxt is None or a['to']==nxt]
            if not r['edge'].startswith(':'):r['movement']=[r['edge'],nxt]
            for c in choices:
                for dest in [c.get('via'),c['to']+'_'+c['toLane']]:
                    for other in bylane.get(dest,[]):
                        if other['pos']<=13:add(id,other['id'],'occupied downstream path/exit')
                if r['edge'].startswith(':'):
                    parents=[(node,idx,a) for (node,idx),a in rootlinks.items() if a.get('via')==lane]
                    for node,idx,parent in parents:
                        rr=nodes[node].findall('request')
                        for k,bit in enumerate(rr[idx].get('foes')[::-1]):
                            if bit=='1' and (node,k) in rootlinks:
                                foe=rootlinks[node,k]
                                for other in bylane.get(foe.get('via'),[]):add(id,other['id'],'occupied conflicting internal path (candidate)')
                                for other in bylane.get(foe['to']+'_'+foe['toLane'],[]):
                                    if other['pos']<=5:add(id,other['id'],'foe exit vehicle tail inside junction (5 m body ASSUMED)')
                    continue
                if not c.get('via'):continue
                node=roads[r['edge']].get('to');j=nodes[node]
                if j.get('type')=='traffic_light':continue
                q=c['via'].rsplit('_',2);idx=int(q[-2])+int(q[-1]);requests=j.findall('request')
                if idx>=len(requests):continue
                response=requests[idx].get('response')[::-1]
                for k,bit in enumerate(response):
                    if bit!='1' or (node,k) not in rootlinks:continue
                    foe=rootlinks[node,k]
                    for dest in [foe.get('via'),foe['from']+'_'+foe['fromLane']]:
                        for other in bylane.get(dest,[]):
                            if dest.startswith(':') or float(lanes[dest].get('length'))-other['pos']<=10:add(id,other['id'],'priority response to occupied foe (candidate)')
    labels,sizes=components(graph);groups=collections.defaultdict(list)
    for id,label in labels.items():
        if sizes[label]>1:groups[label].append(id)
    output=[]
    for group in groups.values():
        if not set(group)&since.keys():continue
        output.append(dict(time=now,members=[active[id] for id in group],dependencies=[dict(car=a,blocker=b,cause=reasons[a,b]) for a in group for b in graph[a] if b in group]))
    return output


def verify_morning(folder,r,cars):
    """Recompute saved metrics instead of trusting aggregate JSON."""
    assert len(cars)==r['scheduled']
    assert len({c['id'] for c in cars})==len(cars)
    flags=['entered','waiting_to_enter','active','arrived','stood300','moved_on_after300s','bridge_north','bridge_south']
    for c in cars:
        assert all(c[k] in ('True','False') for k in flags)
        entered=c['entered']=='True';arrived=c['arrived']=='True'
        assert (c['waiting_to_enter']=='True')==(not entered)
        assert (c['active']=='True')==(entered and not arrived)
        assert not arrived or entered
        assert c['route']
        assert not (c['moved_on_after300s']=='True') or c['stood300']=='True'
        assert float(c['departDelay'])>=0 and float(c['timeLoss'])>=0
    for k in flags:assert sum(c[k]=='True' for c in cars)==r[k],k
    for k in ['departDelay','timeLoss']:
        assert abs(sum(float(c[k]) for c in cars)/len(cars)-r['mean_'+k])<1e-6,k
    due=[c for c in cars if float(c['scheduled_depart'])<3600]
    finished=sum(c['arrived']=='True' for c in due)
    assert (len(due),finished)==(r['due_before_0900'],r['due_finished'])
    assert r['area_rule_pass']==(finished>=.95*len(due))
    assert digest(folder/'queues.csv.gz')==r['queue_sha256']
    with gzip.open(folder/'queues.csv.gz','rt') as f:queues=list(csv.DictReader(f))
    places=collections.Counter(q['minute'] for q in queues)
    assert queues and set(places.values())=={6}
    assert all(0<int(q['samples'])<=60 and float(q['mean_stopped'])>=0 for q in queues)
    events=E.parse(folder/'collisions.xml').getroot().findall('collision')
    assert len(events)==r['collisions']
    assert dict(collections.Counter(e.get('lane') for e in events))==r['collisions_by_lane']
    assert (folder/'sumo.log').read_text().count('Teleporting vehicle')==r['lifts']
    cmd=json.loads((folder/'command.json').read_text())
    for key,value in [('--threads','1'),('--time-to-teleport','-1'),('--seed',str(r['seed'])),('--tripinfo-output.write-unfinished','true'),('--tripinfo-output.write-undeparted','true')]:
        assert cmd[cmd.index(key)+1]==value
    assert float(cmd[cmd.index('--end')+1])==r['end']
    assert int((folder/'memory.txt').read_text().splitlines()[1].split()[-1])>=4000


def report():
    rows=[];collisions=[];hypotheses=[];pair_schedules={}
    with gzip.open(S/'demand100.json.gz','rt') as f:ledger=json.load(f)
    expected={r['id'] for r in ledger['rows']}
    for case in ['before','wide']:
        parent=S/'learning'/case
        sig=json.loads((parent/'signature.json').read_text())
        assert sig['net']==digest(S/f'{case}.net.xml.gz')
        assert sig['trips']==digest(S/('demand100.xml' if case=='before' else 'wide_trips.xml'))
        days=[json.loads(line) for line in (parent/'days.jsonl').read_text().splitlines()]
        assert [d['day'] for d in days]==list(range(1,11))
        for kind in ['learning','evaluation']:
            folders=sorted((S/'learning'/case/'records').glob('day_*')) if kind=='learning' else [S/'evaluation'/f'{case}_{s}' for s in range(7201,7221)]
            assert len(folders)==(10 if kind=='learning' else 20)
            for folder in folders:
                r=json.loads((folder/('done.json' if kind=='evaluation' else 'result.json')).read_text())
                if kind=='evaluation':assert r['signature']['net']==digest(S/f'{case}.net.xml.gz')
                assert digest(folder/'cars.csv.gz')==r['per_car_sha256']
                with gzip.open(folder/'cars.csv.gz','rt') as f:cars=list(csv.DictReader(f))
                assert {c['id'] for c in cars}==expected and len(cars)==r['scheduled']
                departures={x['id']:float(x['depart']) for x in ledger['rows']}
                assert all(float(c['scheduled_depart'])==departures[c['id']] for c in cars)
                assert r['scheduled']==r['arrived']+r['active']+r['waiting_to_enter']
                assert (r['case'],r['kind'])==(case,kind)
                expected_seed=7201+folders.index(folder) if kind=='evaluation' else 42001+folders.index(folder)
                assert r['seed']==expected_seed
                verify_morning(folder,r,cars)
                if kind=='evaluation':
                    frozen=S/'learning'/case/'frozen.rou.xml'
                    assert r['signature']['routes']==digest(frozen)
                    planned={v.get('id'):v.find('route').get('edges') for v in E.parse(frozen).getroot().findall('vehicle')}
                    assert all(c['route']==planned[c['id']] for c in cars)
                if kind=='evaluation':pair_schedules[case,r['seed']]={c['id']:c['scheduled_depart'] for c in cars}
                rows.append(r)
                for c in E.parse(folder/'collisions.xml').getroot():
                    lane=c.get('lane');place=lane[1:].rsplit('_',2)[0] if lane.startswith(':') else lane.rsplit('_',1)[0]
                    collisions.append(dict(case=case,kind=kind,seed=r['seed'],place=place,**c.attrib))
                snap=S/'snapshots'/(('learning/'+case+'/'+folder.name) if kind=='learning' else 'evaluation/'+folder.name)/'final.xml'
                if (folder/'final.xml').exists():snap=folder/'final.xml'
                if r['active'] and snap.exists():
                    cycles=candidate_graph(case,folder,snap)
                    with gzip.open(folder/'candidate_cycles.json.gz','wt') as f:json.dump(cycles,f)
                    if cycles:hypotheses.append(dict(case=case,kind=kind,seed=r['seed'],components=len(cycles),example=cycles[0]))
    for seed in range(7201,7221):assert pair_schedules['before',seed]==pair_schedules['wide',seed]
    with gzip.open(HERE/'evidence/south_runs.json.gz','wt') as f:json.dump(rows,f)
    fields=['case','kind','seed','scheduled','entered','waiting_to_enter','active','arrived','stood300','moved_on_after300s','bridge_north','bridge_south','mean_departDelay','mean_timeLoss','due_before_0900','due_finished','area_rule_pass','collisions']
    with open(HERE/'evidence/south_runs.csv','w') as f:
        writer=csv.DictWriter(f,fields);writer.writeheader();writer.writerows({k:r[k] for k in fields} for r in rows)
    with gzip.open(HERE/'evidence/south_collisions.csv.gz','wt') as f:
        fields=list(collisions[0]) if collisions else ['case','kind','seed','place'];writer=csv.DictWriter(f,fields);writer.writeheader();writer.writerows(collisions)
    with gzip.open(HERE/'evidence/south_cycles.json.gz','wt') as f:json.dump(hypotheses,f)
    summary={}
    for case in ['before','wide']:
        evals=[r for r in rows if r['case']==case and r['kind']=='evaluation']
        summary[case]=dict(all_finished=sum(r['arrived']==r['scheduled'] for r in evals),area_pass=sum(r['area_rule_pass'] for r in evals),
            **{k:[min(r[k] for r in evals),max(r[k] for r in evals)] for k in ['arrived','waiting_to_enter','active','stood300','mean_departDelay','mean_timeLoss','bridge_north','bridge_south','collisions']})
    save(HERE/'evidence/south_summary.json',dict(status='VERIFIED SOFTWARE TEST; no city exam',summary=summary,candidate_cycle_runs=len(hypotheses),projection=json.loads((S/'preparation.json').read_text())))
    print('SOUTH COMPLETE',json.dumps(summary), 'candidate cycle runs',len(hypotheses),flush=True)


if __name__=='__main__':
    import argparse
    from pathlib import Path
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=S)
    S=parser.parse_args().out.resolve()
    if not S.is_relative_to(WORK):raise ValueError('study must stay under work/one_way')
    report()
