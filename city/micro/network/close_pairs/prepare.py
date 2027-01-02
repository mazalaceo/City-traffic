"""Cut the fixed sample and positive control, using existing cut_area.py."""
import copy
import gzip
import json
import math
import os
import xml.etree.ElementTree as ET
from pathlib import Path
from model import HERE, NET, ROUTES, Network, attrs, blocks, digest, save, write_map
import cut_area
from make_one_way import prune
from join_groups import join_many
from move_trips import remap


def prepare():
    evidence=HERE/'evidence';work=HERE/'.work'
    work.mkdir(exist_ok=True)
    selection=json.loads((evidence/'selection.json').read_text())
    inventory=json.loads((evidence/'inventory.json').read_text())
    if selection['net_sha256']!=digest(NET) or selection['routes_sha256']!=digest(ROUTES):
        raise ValueError('source changed')
    groups=selection['groups']+[inventory['positive_control']]
    head,parts=blocks(NET);net=Network(parts)
    union=set()
    for g in groups:
        case=work/g['id'];case.mkdir(exist_ok=True)
        target=case/'before.net.xml.gz'
        x=sum(float(net.nodes[n]['x']) for n in g['nodes'])/len(g['nodes'])
        y=sum(float(net.nodes[n]['y']) for n in g['nodes'])/len(g['nodes'])
        rect=(x-300,y-300,x+300,y+300)
        if not target.exists():
            cut_area.network(NET,target,rect=rect)
        info=json.loads(Path(str(target)+'.area.json').read_text())
        if info['result_sha256']!=digest(target) or info['source_sha256']!=selection['net_sha256'] or info['rectangle']!=list(rect):
            raise ValueError('stale cut-out: '+g['id'])
        union.update(info['selected'])
        g['source']=str(target.resolve())
        print('Cut',g['id'],len(info['selected']),'streets',flush=True)
    unionfile=work/'union.net.xml.gz'
    if not unionfile.exists():
        out,_=prune(head,parts,net.edges.keys()-union,cut=True)
        nodes={net.edges[e][k] for e in union for k in ('from','to')}
        lights={attrs(t)['tl'] for tag,t in out if tag=='connection' and 'tl' in attrs(t)}
        out=[(tag,t) for tag,t in out if not
             (tag=='junction' and not attrs(t)['id'].startswith(':') and attrs(t)['id'] not in nodes
              or tag=='tlLogic' and attrs(t)['id'] not in lights)]
        write_map(unionfile,head,out)
    # Demand: all contiguous route visits, with fixed external free-driving entry times.
    selected={g['id']:set(json.loads(Path(g['source']+'.area.json').read_text())['selected']) for g in groups}
    which={}
    for gid,edges in selected.items():
        for e in edges:which.setdefault(e,set()).add(gid)
    cars={g['id']:[] for g in groups};ledgers={g['id']:[] for g in groups}
    lengths={e:float(a['lanes'][0]['length']) for e,a in net.edges.items()}
    times={e:lengths[e]/float(a['lanes'][0]['speed']) for e,a in net.edges.items()}
    types=[]
    with cut_area.opened(ROUTES) as f:
        for _,e in ET.iterparse(f):
            if e.tag=='vType':types.append(copy.deepcopy(e));e.clear()
            elif e.tag=='vehicle':e.clear()
    for v in cut_area.vehicles(ROUTES):
        line=v.find('route').get('edges').split()
        touched=set().union(*(which[e] for e in line if e in which)) if any(e in which for e in line) else set()
        if not touched:continue
        cumulative=[];elapsed=0
        for i,e in enumerate(line):
            cumulative.append(elapsed)
            distance=lengths[e]
            if i==0:distance-=cut_area.position(v.get('departPos'),lengths[e],'departPos')
            elapsed+=max(0,distance)/lengths[e]*times[e]
        for gid in sorted(touched):
            visits=list(cut_area.segments(line,selected[gid]))
            for j,(a,b) in enumerate(visits):
                car=copy.deepcopy(v)
                car.set('id',v.get('id') if len(visits)==1 else v.get('id')+'.visit'+str(j))
                car.set('depart',v.get('depart') if a==0 else f'{float(v.get("depart"))+cumulative[a]:.3f}')
                for child in list(car):car.remove(child)
                ET.SubElement(car,'route',edges=' '.join(line[a:b]))
                if a:
                    car.set('departPos','base');car.set('departSpeed','0');car.set('departLane','best')
                if b<len(line):car.set('arrivalPos','max')
                cars[gid].append(car)
                ledgers[gid].append(dict(id=car.get('id'),source_id=v.get('id'),source_depart=v.get('depart'),
                                         begin=a,end=b,route=line[a:b],depart=car.get('depart'),
                                         entry_rule='VERIFIED original schedule' if a==0 else 'ASSUMED external length/speed'))
    for g in groups:
        case=work/g['id'];target=case/'before.rou.xml'
        if not target.exists():
            root=ET.Element('routes');root.extend(copy.deepcopy(types))
            root.extend(sorted(cars[g['id']],key=lambda c:(float(c.get('depart')),c.get('id'))))
            temporary=case/'before.rou.xml.tmp'
            ET.ElementTree(root).write(temporary,encoding='utf-8',xml_declaration=True)
            temporary.replace(target)
            with gzip.open(case/'visits.json.gz.tmp','wt') as f:json.dump(ledgers[g['id']],f,separators=(',',':'))
            (case/'visits.json.gz.tmp').replace(case/'visits.json.gz')
        print('Demand',g['id'],len(cars[g['id']]),'visits',flush=True)
    gatefile=work/'joins_review'/'gates.json'
    reports=join_many(unionfile,groups,work/'joins_review')
    for g in groups:
        gid=g['id'];r=reports[gid]
        if r['status']=='GATES_PASSED':
            case=work/gid
            try:
                if (case/'after.rou.xml').exists():
                    moved=json.loads((case/'moved_ends.json').read_text())
                    expected=dict(source_sha256=digest(case/'before.rou.xml'),target_sha256=digest(case/'after.rou.xml'),
                                  oldmap_sha256=digest(case/'before.net.xml.gz'),newmap_sha256=digest(HERE/r['candidate']),
                                  code_sha256=digest(HERE/'move_trips.py'))
                    if any(moved.get(k)!=v for k,v in expected.items()):raise ValueError('stale translated trips')
                else:
                    moved=remap(case/'before.rou.xml',case/'after.rou.xml',case/'before.net.xml.gz',
                                HERE/r['candidate'],case/'moved_ends.json')
                r['moved_ends']=len(moved['moved_ends']);r['visits']=moved['vehicles']
            except (ValueError,OSError) as exc:
                r.update(status='REFUSED',reason='trip gate: '+str(exc))
        print(gid,r['status'],r['reason'][:200],flush=True)
    save(evidence/'gates.json',reports)
    print('Positive control gate:',reports[inventory['positive_control']['id']]['status'],flush=True)
    return reports


if __name__=='__main__':prepare()
