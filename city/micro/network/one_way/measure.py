"""Per-car accounting, consecutive standstills and minute queues. SOFTWARE TEST."""
import collections
import csv
import gzip
import json
import xml.etree.ElementTree as ET
from pathlib import Path
from common import digest, opened, save

PLACES={'bridge_north':['40003556'],'bridge_south':['1321626622'],
        'west_ring':['1526814848'],'south_east_ring':['1527901559'],
        'north_ring':['1526814849'],'bridge_signal':['653884074#0','-1136910766#1','-653884074#3~19']}


def fcd(path,places=PLACES):
    edge_places={}
    cars={};queues=collections.defaultdict(lambda:collections.Counter());frames=collections.Counter()
    with opened(path) as f:
        context=ET.iterparse(f,events=('start','end'));_,root=next(context)
        for event,t in context:
            if event!='end' or t.tag!='timestep':continue
            now=float(t.get('time'));minute=int(now//60);frames[minute]+=1
            counts=collections.Counter()
            for v in t.findall('vehicle'):
                vid=v.get('id');edge=v.get('lane').rsplit('_',1)[0];speed=float(v.get('speed'))
                r=cars.setdefault(vid,dict(last=-2,stopped=0,stood300=False,moved_on_after300s=False,
                                          stand_edges=set(),bridge_north=False,bridge_south=False,
                                          used_new_street=False,driven=[]))
                if not r['driven'] or r['driven'][-1]!=edge:
                    r['driven'].append(edge)
                r['bridge_north'] |= edge=='40003556'
                r['bridge_south'] |= edge=='1321626622'
                r['used_new_street'] |= edge in ('extra_street','-extra_street')
                if speed<0.1:
                    r['stopped']=r['stopped']+1 if now-r['last']==1 else 1
                    if r['stopped']>=300:
                        r['stood300']=True;r['stand_edges'].add(edge)
                    if edge not in edge_places:
                        edge_places[edge]=[p for p,prefixes in places.items() if any(edge.startswith(q) for q in prefixes)]
                    for place in edge_places[edge]:counts[place]+=1
                else:
                    if r['stood300']:r['moved_on_after300s']=True
                    r['stopped']=0
                r['last']=now
            for place in places:
                q=queues[minute,place];q['sum']+=counts[place];q['max']=max(q['max'],counts[place]);q['last']=counts[place]
            t.clear();root.clear()
    return cars,queues,frames


def measure(folder,target,end,places=PLACES):
    folder=Path(folder);target=Path(target);target.mkdir(parents=True,exist_ok=True)
    schedule={v.get('id'):dict(v.attrib) for v in ET.parse(folder/'routes.rou.xml').getroot().findall('vehicle')}
    planned={v.get('id'):v.find('route').get('edges') for v in ET.parse(folder/'routes.rou.xml').getroot().findall('vehicle')}
    trips={t.get('id'):dict(t.attrib) for t in ET.parse(folder/'tripinfo.xml').getroot().findall('tripinfo')}
    if schedule.keys()!=trips.keys():
        raise ValueError('missing or extra SUMO trip records')
    cars,queues,frames=fcd(folder/'fcd.xml.gz',places)
    if cars.keys()-schedule.keys():raise ValueError('unknown car in FCD')
    routes={v.get('id'):v.findall('.//route')[-1].get('edges') for v in ET.parse(folder/'vehroute.xml').getroot().findall('vehicle')}
    counts=collections.Counter();stands=collections.Counter();rows=[]
    for vid,source in schedule.items():
        t=trips[vid];depart=float(t['depart']);entered=depart>=0
        arrived=entered and float(t['arrival'])>=0 and not t.get('vaporized')
        r=cars.get(vid,{})
        if entered and not r:raise ValueError('entered car missing from FCD: '+vid)
        wait=float(t['departDelay']) if entered else max(0,end-float(source['depart']))
        duration=float(t['duration']) if entered else 0
        loss=float(t['timeLoss']) if entered else 0
        counts['scheduled']+=1;counts['entered']+=entered;counts['waiting_to_enter']+=not entered
        counts['active']+=entered and not arrived;counts['arrived']+=arrived
        counts['stood300']+=r.get('stood300',False)
        counts['moved_on_after300s']+=r.get('moved_on_after300s',False)
        counts['bridge_north']+=r.get('bridge_north',False);counts['bridge_south']+=r.get('bridge_south',False)
        counts['used_new_street']+=r.get('used_new_street',False)
        counts['departDelay_sum']+=wait;counts['timeLoss_sum']+=loss
        stands.update(r.get('stand_edges',set()))
        rows.append(dict(id=vid,scheduled_depart=source['depart'],depart=depart,entered=entered,
                         waiting_to_enter=not entered,active=entered and not arrived,arrived=arrived,
                         departDelay=wait,timeLoss=loss,travel_time=wait+duration,
                         travel_is_lower_bound=not arrived,stood300=r.get('stood300',False),
                         moved_on_after300s=r.get('moved_on_after300s',False),
                         bridge_north=r.get('bridge_north',False),bridge_south=r.get('bridge_south',False),
                         used_new_street=r.get('used_new_street',False),
                         route=routes.get(vid,planned[vid]),driven_route=' '.join(r.get('driven',[])),
                         stand_edges=' '.join(sorted(r.get('stand_edges',set())))))
    with gzip.open(target/'cars.csv.gz','wt') as f:
        w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)
    with gzip.open(target/'queues.csv.gz','wt') as f:
        w=csv.writer(f);w.writerow(['minute','place','mean_stopped','max_stopped','last_stopped','samples'])
        for (minute,place),q in sorted(queues.items()):
            w.writerow([minute,place,q['sum']/frames[minute],q['max'],q['last'],frames[minute]])
    log=(folder/'sumo.log').read_text()
    collisions=ET.parse(folder/'collisions.xml').getroot().findall('collision')
    result=dict(status='VERIFIED SOFTWARE TEST; no traffic exam',**counts,
                lifts=log.count('Teleporting vehicle'),collisions=len(collisions),
                stand_places=dict(stands),end=end,per_car_sha256=digest(target/'cars.csv.gz'),
                queue_sha256=digest(target/'queues.csv.gz'))
    assert counts['scheduled']==counts['waiting_to_enter']+counts['active']+counts['arrived']
    result['mean_departDelay']=counts['departDelay_sum']/counts['scheduled']
    result['mean_timeLoss']=counts['timeLoss_sum']/counts['scheduled']
    save(target/'result.json',result)
    return result
