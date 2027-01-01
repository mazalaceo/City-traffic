"""Declared merge priority, chosen from classes and approach side before replay."""
import csv
import json
import math
import xml.etree.ElementTree as ET
from common import HERE,points,save
from priority import indexed

RANK={'motorway':5,'trunk':4,'primary':3,'secondary':2,'tertiary':1,'residential':0,'service':0,'unclassified':0}
PAIRS=[(['-1000000043572','1010694249~10','0','0'],['-1000000043573','1010694249~10','0','0']),
       (['-198680844#5~4','1428339672#1','0','0'],['443496061#4~16','1428339672#1','0','0'])]


def choose(root,pair):
    edges={e.get('id'):e for e in root.findall('edge') if not e.get('function')}
    data=[]
    for key in pair:
        e=edges[key[0]];line=points(e.findall('lane')[int(key[2])].get('shape'))
        dx,dy=line[-1][0]-line[-2][0],line[-1][1]-line[-2][1]
        data.append(dict(link=list(key),road_class=e.get('type','').replace('highway.',''),heading_deg=math.degrees(math.atan2(dy,dx)),
                         name=e.get('name','UNKNOWN'),vector=(dx,dy),synthetic=abs(int(key[0].split('#')[0].split('~')[0]))>=10**12))
    ra,rb=[RANK.get(d['road_class']) for d in data]
    if ra is None or rb is None:raise ValueError('Unknown priority class')
    if ra!=rb:loser=0 if ra<rb else 1;reason='lower road class yields'
    else:
        a,b=[d['vector'] for d in data];cross=a[0]*b[1]-a[1]*b[0]
        if abs(cross)<1e-8:raise ValueError('Equal-class collinear merge needs signs/design evidence')
        loser=0 if cross>0 else 1;reason='same class: stream with other on its right yields'
    for d in data:d.pop('vector')
    return dict(status='ASSUMED ordinary traffic rule, specified before runs',streams=data,loser=data[loser]['link'],winner=data[1-loser]['link'],reason=reason,
                lights='none on these links; both may arrive together',
                local_street_truth='Synthetic identifiers are builder-generated; real-street identity UNKNOWN. Not proven converter artefacts; neither deleted.')


def apply(root):
    idx=indexed(root);connections={tuple(c.get(k) for k in ('from','to','fromLane','toLane')):c for c in root.findall('connection')}
    rules=[]
    for pair in PAIRS:
        r=choose(root,pair);loser,winner=tuple(r['loser']),tuple(r['winner'])
        j,i=idx[loser];other,k=idx[winner]
        if j is not other:raise ValueError('Merge at different junctions')
        for n,m in ((i,k),(k,i)):
            req=j.findall('request')[n];bits=list(req.get('foes'));bits[-1-m]='1';req.set('foes',''.join(bits))
            bits=list(req.get('response'));bits[-1-m]='1' if n==i else '0';req.set('response',''.join(bits))
        connections[loser].set('state','m');connections[winner].set('state','M')
        rules.append(r)
    return rules


def localization():
    p=HERE/'evidence';rows=list(csv.DictReader((p/'round2_collisions.csv').open()))
    incoming={}
    for demand in ('D_s42','N_s42'):
        root=ET.parse(HERE/f'work/{demand}.rou.xml').getroot()
        incoming[demand]={v.get('id'):v.find('route').get('edges').split() for v in root.findall('vehicle')}
    result=[]
    nodes={}
    root=ET.parse(HERE/'work/before.net.xml').getroot()
    edges={e.get('id'):e for e in root.findall('edge') if not e.get('function')}
    for row in rows:
        lane=row.get('lane','');edge=lane.rsplit('_',1)[0]
        pair=[]
        for role in ('collider','victim'):
            route=incoming[row['demand']].get(row[role],[])
            junction_id=lane[1:].rsplit('_',2)[0] if lane.startswith(':') else None
            before=([a+' -> '+b for a,b in zip(route,route[1:]) if a in edges and edges[a].get('to')==junction_id]
                    if junction_id else [route[i-1] for i,e in enumerate(route) if e==edge and i>0])
            pair.append('|'.join(before) or 'UNKNOWN')
        junction=lane[1:].rsplit('_',2)[0] if lane.startswith(':') else edges.get(edge,ET.Element('x')).get('from','UNKNOWN')
        at=next((n for n,(a,b) in enumerate(PAIRS) if edge==a[1] or junction==edges[a[1]].get('from')),None)
        result.append(dict(demand=row['demand'],case=row['case'],seed=row['seed'],time=row['time'],lane=lane,
                           place=junction,streams=' / '.join(pair),declared_merge=at is not None))
    totals={}
    for case in ('before','two','flare'):
        selected=[r for r in result if r['case']==case];hits=sum(r['declared_merge'] for r in selected)
        totals[case]=dict(events=len(selected),at_two_merges=hits,share=hits/len(selected) if selected else 0)
    save(p/'round3_collision_locations.json',dict(status='VERIFIED recorded collision lanes; planned route predecessors, ambiguous repeats shown',totals=totals,events=result))
    print('VERIFIED pre-run localization',totals)


if __name__=='__main__':localization()
