"""All-pair waiting-car clearance audit, then one upstream-only repair rule."""
import csv
import json
import math
import sys
import xml.etree.ElementTree as ET
try:
    from shapely.geometry import LineString,Point,Polygon
    from shapely.ops import nearest_points,substring
except ModuleNotFoundError:
    sys.path.insert(0,'/opt/pylib')
    from shapely.geometry import LineString,Point,Polygon
    from shapely.ops import nearest_points,substring
from common import HERE,points,save
from priority import indexed

HALF=0.9
CAR=5.0
MARGIN=0.1


def model(root):
    lanes={l.get('id'):l for e in root.findall('edge') for l in e.findall('lane')}
    edges={e.get('id'):e for e in root.findall('edge') if not e.get('function')}
    onward={(c.get('from')+'_'+c.get('fromLane'),c.get('to'),c.get('toLane')):c for c in root.findall('connection') if c.get('from').startswith(':')}
    idx=indexed(root);out={}
    plans={t.get('id'):[p.get('state') for p in t.findall('phase')] for t in root.findall('tlLogic')}
    for c in root.findall('connection'):
        if c.get('from').startswith(':'):continue
        key=tuple(c.get(k) for k in ('from','to','fromLane','toLane'))
        chain=[];via=c.get('via');curve=[];first_length=0
        while via:
            chain.append(via);ps=points(lanes[via].get('shape'))
            if not curve:first_length=LineString(ps).length
            curve+=ps if not curve else ps[1:]
            via=onward[via,c.get('to'),c.get('toLane')].get('via')
        if len(curve)<2:continue
        incoming=points(lanes[c.get('from')+'_'+c.get('fromLane')].get('shape'))
        full=LineString(incoming+curve[1:]);offset=LineString(incoming).length
        line=LineString(curve);j,i=idx[key]
        out[key]=dict(connection=c,chain=chain,line=line,full=full,offset=offset,wait=first_length if len(chain)>1 else 0,
                      junction=j,index=i,lanes=lanes,plans=plans)
    return out


def point_angle(line,s):
    a=line.interpolate(max(0,s-.05));b=line.interpolate(min(line.length,s+.05))
    return math.degrees(math.atan2(b.y-a.y,b.x-a.x))


def meeting(a,b):
    x=a['line'].intersection(b['line']);mode='intersection'
    if x.is_empty:
        if a['line'].distance(b['line'])>2*HALF:return None
        p,q=nearest_points(a['line'],b['line']);mode='swept proximity'
    else:
        # Earliest encounter is conservative for paths meeting more than once.
        coords=[]
        def collect(g):
            if g.geom_type=='Point':coords.append(g)
            elif g.geom_type in ('LineString','LinearRing'):
                coords.extend([Point(g.coords[0]),Point(g.coords[-1])])
            elif hasattr(g,'geoms'):
                for part in g.geoms:collect(part)
        collect(x)
        if not coords:return None
        p=min(coords,key=a['line'].project);q=p
    return a['line'].project(p),b['line'].project(q),mode


def clearance(a,b,wait):
    # Rigid normal passenger car: front bumper centre, backward tangent, 5m body.
    s=a['offset']+wait;front=a['full'].interpolate(s);behind=a['full'].interpolate(max(0,s-.05))
    dx,dy=front.x-behind.x,front.y-behind.y;norm=math.hypot(dx,dy)
    if norm==0:raise ValueError('Undefined waiting-car orientation')
    dx,dy=dx/norm,dy/norm;nx,ny=-dy*HALF,dx*HALF
    body=Polygon([(front.x+nx,front.y+ny),(front.x-nx,front.y-ny),
                  (front.x-CAR*dx-nx,front.y-CAR*dy-ny),(front.x-CAR*dx+nx,front.y-CAR*dy+ny)])
    return body.distance(b['line'])-HALF


def simultaneous(a,b):
    ca,cb=a['connection'],b['connection'];ta,tb=ca.get('tl'),cb.get('tl')
    if not ta and not tb:return True
    if ta!=tb:return 'UNKNOWN mixed controllers'
    return any(s[int(ca.get('linkIndex'))] in 'Gg' and s[int(cb.get('linkIndex'))] in 'Gg' for s in a['plans'][ta])


def measure(a,b):
    meet=meeting(a,b)
    if meet is None:return None
    sa,sb,mode=meet
    req=a['junction'].findall('request')[a['index']]
    waits=req.get('response')[-1-b['index']]=='1'
    gap=clearance(a,b,a['wait'])
    angle=abs((point_angle(a['line'],sa)-point_angle(b['line'],sb)+180)%360-180)
    return dict(waits=waits,other_waits=b['junction'].findall('request')[b['index']].get('response')[-1-a['index']]=='1',simultaneous_green=simultaneous(a,b),wait_m=a['wait'],meeting_m=sa,stand_off_m=sa-a['wait'],angle_deg=angle,
                free_width_m=gap,body_clearance_m=gap,protrudes=gap<0,meeting_kind=mode)


def write(name,rows):
    with (HERE/'evidence'/name).open('w',newline='') as f:
        fields=list(rows[0]) if rows else ['case','link','other']
        w=csv.DictWriter(f,fields,lineterminator='\n');w.writeheader();w.writerows(rows)


def audit(case):
    original=ET.parse(HERE/'work/before.net.xml').getroot();tree=ET.parse(HERE/f'work/{case}.net.xml');root=tree.getroot()
    old,new=model(original),model(root)
    mapping={tuple(r['new']):tuple(r['old']) for r in json.loads((HERE/f'evidence/{case}_path_mapping.json').read_text())}
    changed=set(json.loads((HERE/f'evidence/{case}_patch.json').read_text())['affected_junctions'])
    rows=[];worse=[];constraints={}
    for key,a in new.items():
        if a['junction'].get('id') not in changed:continue
        for other,b in new.items():
            if key==other or a['junction'] is not b['junction'] or (key[0],key[2])==(other[0],other[2]):continue
            after=measure(a,b)
            before=measure(old[mapping[key]],old[mapping[other]]) if key in mapping and other in mapping else None
            if before is None and after is None:continue
            row=dict(case=case,junction=a['junction'].get('id'),link=' '.join(key),other=' '.join(other),
                     status='VERIFIED model geometry; ASSUMED 5m x 1.8m car',
                     **{'old_'+k:(before[k] if before else 'UNKNOWN') for k in (after or before)},
                     **{'new_'+k:(after[k] if after else 'NONE') for k in (after or before)})
            is_worse=bool(after and (not before or after['body_clearance_m']<before['body_clearance_m']-.1 or
                          after['stand_off_m']<before['stand_off_m']-.1 or after['protrudes'] and not before['protrudes']))
            row['worse']=is_worse;rows.append(row)
            if is_worse:worse.append(row)
            if after and is_worse and (after['waits'] or len(a['chain'])>1):
                required=before['stand_off_m'] if before else 0
                constraints.setdefault(key,[]).append((other,required))
    # For each affected waiting link, enforce ALL interacting-path constraints.
    for key in list(constraints):
        rules=[];a=new[key]
        for other,b in new.items():
            if key==other or a['junction'] is not b['junction'] or (key[0],key[2])==(other[0],other[2]):continue
            after=measure(a,b)
            if after is None:continue
            before=measure(old[mapping[key]],old[mapping[other]]) if key in mapping and other in mapping else None
            rules.append((other,before['stand_off_m'] if before else 0))
        constraints[key]=rules
    # Both tables exist BEFORE any repair or vehicle trial.
    write(f'round4_{case}_pairs.csv',rows);write(f'round4_{case}_worse.csv',worse)
    repairs=[];blocked=[]
    for key,rules in constraints.items():
        a=new[key];chosen=None
        for candidate in sorted({0.0}|{max(0,a['wait']-step*.1) for step in range(int(a['wait']/.1)+1)},reverse=True):
            if all(meeting(a,new[b])[0]-candidate>=distance-.01 and clearance(a,new[b],candidate)>=MARGIN for b,distance in rules):
                chosen=candidate;break
        if chosen is not None and abs(chosen-a['wait'])<.00001:
            continue
        if chosen is None or len(a['chain'])!=2 or chosen<=.001:
            blocked.append(dict(link=list(key),reason='No sampled internal solution with fixed curves/road ends; external stop or new waiting topology would be needed',old_wait=a['wait'],constraints=len(rules),
                                latest_allowed_wait=min(meeting(a,new[b])[0]-distance for b,distance in rules)))
            continue
        first,second=a['chain'];line=a['line'];split=[substring(line,0,chosen),substring(line,chosen,line.length)]
        for lane,part in zip((first,second),split):
            e=a['lanes'][lane];e.set('shape',' '.join(f'{x:.5f},{y:.5f}' for x,y in part.coords));e.set('length',f'{part.length:.5f}')
        for j in root.findall('junction'):
            if j.get('id')==second:
                p=line.interpolate(chosen);j.set('x',str(p.x));j.set('y',str(p.y))
        repairs.append(dict(link=list(key),before=a['wait'],after=chosen,foes=[list(b) for b,d in rules]))
    # The draft remains separate; blocked geometry never replaces an admitted map.
    tree.write(HERE/f'work/{case}.round4.draft.xml',encoding='utf-8',xml_declaration=True)
    report=dict(status='VERIFIED geometric audit; no vehicle run yet',case=case,pairs=len(rows),worse=len(worse),repairs=repairs,blocked=blocked,
                admitted=not blocked,priorities_changed=False,speeds_changed=False)
    save(HERE/f'evidence/round4_{case}_geometry.json',report)
    print(case,'VERIFIED pairs',len(rows),'worse',len(worse),'repairs',len(repairs),'blocked',len(blocked),flush=True)
    return report


if __name__=='__main__':
    reports=[audit(case) for case in ('two','flare')]
    if not all(r['admitted'] for r in reports):sys.exit(1)
