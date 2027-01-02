"""Observed stand times and candidate wait cycles; dependency causes remain ASSUMED."""
import collections,gzip,json,math,xml.etree.ElementTree as E
from common import opened,save
from move_ends import points,nearest


def cycles(graph):
    found=[];done=set()
    for start in graph:
        path=[];seen={};v=start
        while v in graph and v not in done:
            if v in seen:
                loop=path[seen[v]:];found.append(loop);break
            seen[v]=len(path);path.append(v);v=graph[v]
        done.update(path)
    return found


def diagnose(folder,target,net):
    with opened(net) as f:root=E.parse(f).getroot()
    lanes={l.get('id'):dict(l.attrib) for e in root.findall('edge') for l in e.findall('lane')}
    external={e.get('id'):e for e in root.findall('edge') if e.get('from')}
    links=collections.defaultdict(list)
    for c in root.findall('connection'):links[c.get('from')+'_'+c.get('fromLane')].append(dict(c.attrib))
    routes={v.get('id'):v.find('route').get('edges').split() for v in E.parse(folder/'routes.rou.xml').getroot().findall('vehicle')}
    geometries={k:points(l['shape']) for k,l in lanes.items()}
    cmd=json.loads((folder/'command.json').read_text());end=float(cmd[cmd.index('--end')+1])
    state={};observed={};frames=[]
    def snapshot(now,vehicles):
        capture=int(now)%60==0 or now>=end-1
        active={};bylane=collections.defaultdict(list)
        for v in vehicles:
            id=v.get('id');speed=float(v.get('speed'));prev=state.get(id)
            since=prev[1] if prev and prev[0]==now-1 and prev[2] and speed<.1 else now
            state[id]=(now,since,speed<.1)
            if speed>=.1 or not capture:continue
            lane=v.get('lane');xy=(float(v.get('x')),float(v.get('y')))
            pos=nearest(geometries[lane],xy,float(lanes[lane]['length']))[1]
            edge=lane.rsplit('_',1)[0]
            r=dict(id=id,lane=lane,edge=edge,pos=pos,stopped_since=since,stopped_s=now-since+1,x=xy[0],y=xy[1])
            active[id]=r;bylane[lane].append(r)
        if not capture:return
        for group in bylane.values():group.sort(key=lambda r:r['pos'])
        graph={};why={}
        for lane,group in bylane.items():
            for i,r in enumerate(group):
                if r['stopped_s']<300:continue
                candidates=[]
                if i+1<len(group) and group[i+1]['pos']-r['pos']<=8:
                    candidates=[(group[i+1]['id'],'same-lane space')]
                else:
                    if float(lanes[lane]['length'])-r['pos']>10:continue
                    route=routes[r['id']];edge=r['edge']
                    if edge in route:
                        k=route.index(edge);destination=route[k+1] if k+1<len(route) else None
                    else:destination=None
                    options=[c for c in links[lane] if destination is None or c['to']==destination]
                    for c in options:
                        nextlane=c.get('via',c['to']+'_'+c['toLane'])
                        for other in bylane.get(nextlane,[]):
                            if other['pos']<=8:candidates.append((other['id'],'downstream space'))
                        if c.get('via'):
                            for other in bylane.get(c['to']+'_'+c['toLane'],[]):
                                if other['pos']<=8:candidates.append((other['id'],'downstream exit space'))
                if candidates:
                    blocker,kind=sorted(candidates)[0];graph[r['id']]=blocker;why[r['id']]=kind
        for loop in cycles(graph):
            canonical=tuple(sorted(loop));row=observed.setdefault(canonical,dict(first_snapshot=now,last_snapshot=now,snapshots=0,members=[]))
            row['last_snapshot']=now;row['snapshots']+=1
            row['members']=[dict(active[id],blocks_on=graph[id],dependency=why[id],route=routes[id]) for id in loop]
        if active:frames.append(dict(time=now,standing300=sum(r['stopped_s']>=300 for r in active.values())))
    with opened(folder/'fcd.xml.gz') as f:
        parser=E.iterparse(f,events=('start','end'));_,top=next(parser)
        for event,t in parser:
            if event=='end' and t.tag=='timestep':
                snapshot(float(t.get('time')),t.findall('vehicle'))
                if float(t.get('time'))>=end-1:E.ElementTree(t).write(target/'final.xml')
                t.clear();top.clear()
    # A candidate priority cycle can be hidden behind an occupied junction path.
    # Preserve the actual final blocked heads for independent examination.
    heads=[]
    last=max((r[0] for r in state.values()),default=0)
    for id,(t,since,stopped) in state.items():
        if t==last and stopped and t-since>=299:heads.append(dict(id=id,stopped_since=since,stopped_s=t-since+1,route=routes[id]))
    result=dict(status='VERIFIED trajectory observations; wait dependencies ASSUMED (8 m spacing, 10 m stop-line thresholds)',
                cycles=list(observed.values()),standing_timeline=frames,final_standing=heads,
                limitations='Space-only candidate graph; priority/traffic-light blocking and lane changes require a direct SUMO blocker query. Absence of a cycle here does not prove absence of deadlock.')
    with gzip.open(target/'lockups.json.gz','wt') as f:json.dump(result,f)
    save(target/'diagnostic_counts.json',dict(candidate_cycles=len(observed),final_standing=len(heads)))
