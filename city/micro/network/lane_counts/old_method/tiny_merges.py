"""Synchronized unimpeded merge arrivals, both insertion orders, with solo controls."""
import json
import os
import xml.etree.ElementTree as ET
from common import HERE,BIN,save,run
from checks import memory


def trial(case,root,items,depart):
    edges={e.get('id'):e for e in root.findall('edge')};cars=ET.Element('routes')
    ET.SubElement(cars,'vType',id='probe',sigma='0',speedFactor='1')
    names={};target=items[0][1][1]
    for i,(role,key) in enumerate(items):
        names[role]=f'v{i}';lane=edges[key[0]].findall('lane')[int(key[2])]
        v=ET.SubElement(cars,'vehicle',id=f'v{i}',type='probe',depart=str(depart[role]),departPos=str(float(lane.get('length'))-1),departSpeed='0',departLane=key[2])
        ET.SubElement(v,'route',edges=key[0]+' '+key[1])
    # Loading order follows departures, reversing IDs still reverses SUMO insertion order.
    vehicles=cars.findall('vehicle')
    for v in vehicles:cars.remove(v)
    cars.extend(sorted(vehicles,key=lambda v:float(v.get('depart'))))
    ET.ElementTree(cars).write('tiny.rou.xml');memory()
    run([BIN/'sumo','-n',f'{case}.net.xml','-r','tiny.rou.xml','--end','120','--seed','42016','--threads','1',
         '--time-to-teleport','-1','--collision.action','warn','--collision.check-junctions','true','--no-step-log','true',
         '--fcd-output','tiny.fcd.xml','--collision-output','tiny.collisions.xml'],HERE/'work')
    entered={}
    for _,t in ET.iterparse('tiny.fcd.xml'):
        if t.tag!='timestep':continue
        for v in t.findall('vehicle'):
            role=next(k for k,n in names.items() if n==v.get('id'))
            if v.get('lane').rsplit('_',1)[0]==target and role not in entered:entered[role]=float(t.get('time'))
        t.clear()
    return entered,len(ET.parse('tiny.collisions.xml').getroot().findall('collision'))


def main():
    os.chdir(HERE/'work');results=[]
    for case in ('two','flare'):
        root=ET.parse(f'{case}.net.xml').getroot();rules=json.loads((HERE/f'evidence/{case}_merge_rules.json').read_text())
        for n,r in enumerate(rules):
            items=[('winner',r['winner']),('loser',r['loser'])]
            solo={role:trial(case,root,[(role,key)],{role:0})[0][role] for role,key in items}
            sync=max(solo.values());depart={role:sync-solo[role] for role in solo}
            for reverse in (False,True):
                entered,collisions=trial(case,root,list(reversed(items)) if reverse else items,depart)
                delay={role:entered.get(role,120)-sync for role in solo}
                ok=collisions==0 and set(entered)==set(solo) and entered['winner']<entered['loser'] and delay['loser']>=1 and delay['winner']<=1
                row=dict(case=case,merge=n,reverse_order=reverse,solo_arrival=solo,depart=depart,unimpeded_merge_arrival=sync,
                         entered=entered,yield_delay_s=delay,collisions=collisions,passed=ok)
                results.append(row);save(HERE/'evidence/round3_tiny.json',results);print('TINY',row,flush=True)
    if not all(r['passed'] for r in results):raise RuntimeError('Simultaneous merge-arrival priority proof failed')


if __name__=='__main__':main()
