"""Solo-calibrated two-car merge tests in both identifier orders."""
import json
import xml.etree.ElementTree as ET
from common import HERE,BIN,run,save
from local_redraw import WORK
from local_checks import memory


def trial(case,pair,order,departures,label):
    folder=WORK/'tiny'/f'{case}_{label}_{order}';folder.mkdir(parents=True,exist_ok=True)
    net=ET.parse(WORK/f'{case}.net.xml').getroot();roads={e.get('id'):e for e in net.findall('edge') if not e.get('function')}
    routes=ET.Element('routes');ET.SubElement(routes,'vType',id='probe',sigma='0',speedFactor='1')
    for n,d in sorted(departures.items(),key=lambda x:(x[1],x[0] if order==0 else -x[0])):
        k=pair[n];lane=roads[k[0]].findall('lane')[int(k[2])];pos=max(0,float(lane.get('length'))-1)
        v=ET.SubElement(routes,'vehicle',type='probe',id=('a' if n==order else 'b'),depart=str(d),departLane=k[2],departPos=str(pos),departSpeed='0')
        ET.SubElement(v,'route',edges=k[0]+' '+k[1])
    ET.ElementTree(routes).write(folder/'routes.xml')
    memory();result=run([BIN/'sumo','-n',WORK/f'{case}.net.xml','-r','routes.xml','--seed','42','--step-length','.1','--end','180','--time-to-teleport','-1','--collision.action','warn','--collision.check-junctions','true','--no-step-log','true','--fcd-output','trace.xml','--collision-output','collisions.xml'],folder)
    (folder/'console.txt').write_text(result.stdout+result.stderr)
    entry={}
    for t in ET.parse(folder/'trace.xml').getroot().findall('timestep'):
        for v in t.findall('vehicle'):
            for n in departures:
                if v.get('id')==('a' if n==order else 'b') and v.get('lane','').rsplit('_',1)[0]==pair[n][1]:entry.setdefault(n,float(t.get('time')))
    collisions=len(ET.parse(folder/'collisions.xml').getroot().findall('collision'))
    (folder/'trace.xml').unlink()
    return entry,collisions


def main():
    rows=[]
    for case in ('two','flare'):
        checked=json.loads((HERE/f'evidence/local_{case}_checks.json').read_text())
        if not checked['admitted']:raise RuntimeError('Candidate gates failed')
        for n,rule in enumerate(checked['merge_rules']):
            pair=[rule['winner'],rule['loser']];solo=[]
            for stream in (0,1):
                entry,c=trial(case,pair,0,{stream:0},f'{n}_solo{stream}');solo.append(entry[stream])
            meet=max(solo)+2;depart={i:round(meet-solo[i],1) for i in (0,1)}
            # SUMO insertion at time zero need not translate exactly. Calibrate
            # at the actual nonzero departure times, using SOLO runs only.
            for attempt in range(4):
                actual=[]
                for stream in (0,1):
                    entry,c=trial(case,pair,0,{stream:depart[stream]},f'{n}_cal{attempt}_{stream}');actual.append(entry[stream])
                meet=max(actual)
                if max(actual)-min(actual)<.05:break
                depart={i:round(depart[i]+meet-actual[i],1) for i in (0,1)}
            else:raise RuntimeError('Solo arrival synchronization failed')
            for order in (0,1):
                entry,c=trial(case,pair,order,depart,f'{n}_paired');delay={i:entry.get(i,180)-meet for i in (0,1)}
                rows.append(dict(case=case,pair=n,order=order,scheduled_free_entry=meet,departures=depart,delay=delay,collisions=c,passed=c==0 and delay[1]>.05 and abs(delay[0])<.2))
                print('tiny',case,n,order,delay,'collisions',c,flush=True)
    save(HERE/'evidence/local_tiny.json',rows)
    if not all(r['passed'] for r in rows):raise SystemExit(1)


if __name__=='__main__':main()
