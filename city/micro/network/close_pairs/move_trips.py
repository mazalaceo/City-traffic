"""Translate vanished pieces without dropping vehicles or changing schedules."""
import argparse
import copy
import json
import math
import xml.etree.ElementTree as ET
from pathlib import Path
from model import Network, blocks, digest, points, save


def point_at(lane,pos):
    p=points(lane['shape'])
    spans=[math.dist(a,b) for a,b in zip(p,p[1:])]
    total=sum(spans)
    distance=pos/max(float(lane['length']),.001)*total
    for a,b,length in zip(p,p[1:],spans):
        if distance<=length and length:
            t=max(0,distance/length)
            return (a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1]))
        distance-=length
    return p[-1]


def project(lane,point):
    p=points(lane['shape'])
    total=sum(math.dist(a,b) for a,b in zip(p,p[1:]))
    best=(float('inf'),0);along=0
    for a,b in zip(p,p[1:]):
        dx,dy=b[0]-a[0],b[1]-a[1]
        length=math.hypot(dx,dy)
        t=max(0,min(1,((point[0]-a[0])*dx+(point[1]-a[1])*dy)/(length*length))) if length else 0
        q=(a[0]+t*dx,a[1]+t*dy)
        best=min(best,(math.dist(point,q),along+t*length))
        along+=length
    return best[1]/max(total,.001)*float(lane['length']),best[0]


def numeric(value,lane,departure):
    length=float(lane['length'])
    if value is None:
        return min(5.1,length) if departure else length
    if value=='max':return length
    if value=='base' and departure:return min(5.1,length)
    try:
        pos=float(value)
    except ValueError:
        raise ValueError('symbolic endpoint needs explicit position: '+value) from None
    if not math.isfinite(pos):raise ValueError('non-finite endpoint position')
    pos=pos if pos>=0 else length+pos
    if not 0<=pos<=length:raise ValueError('endpoint outside lane')
    return pos


def remap(source,target,oldmap,newmap,ledger):
    before,after=Network(blocks(oldmap)[1]),Network(blocks(newmap)[1])
    gone=before.edges.keys()-after.edges.keys()
    tree=ET.parse(source);root=tree.getroot()
    if any(child.tag not in ('vehicle','trip','vType') for child in root):
        raise ValueError('only explicit vehicles/trips and vehicle types are supported')
    moved=[];route_changes=[];count=0;identities=[]
    for car in root:
        if car.tag not in ('vehicle','trip'):
            continue
        count+=1
        identities.append((car.get('id'),car.get('depart')))
        route=car.find('route')
        if car.tag=='vehicle' and route is None:
            raise ValueError('named routes/distributions need explicit inline routes')
        line=route.get('edges').split() if route is not None else [car.get('from'),car.get('to')]
        if car.findall('.//stop'):
            raise ValueError('stops require their own position ledger')
        retained=[e for e in line if e not in gone]
        if not retained:
            # A trip entirely on vanished pieces needs a legal outward continuation.
            todo=[line[-1]];seen=set();exits=set()
            while todo:
                e=todo.pop()
                if e in seen:continue
                seen.add(e)
                for c in before.next[e]:
                    if c['to'] in gone:todo.append(c['to'])
                    else:exits.add(c['to'])
            if not exits:
                raise ValueError('no legal surviving endpoint for '+car.get('id'))
            retained=[min(exits)]
        if route is not None:
            for a,b in zip(retained,retained[1:]):
                if not any(c['to']==b for c in after.next[a]):
                    raise ValueError('translated route disconnected: '+car.get('id'))
            if retained!=line:
                route_changes.append(dict(id=car.get('id'),removed=[e for e in line if e in gone]))
            route.set('edges',' '.join(retained))
        else:
            car.set('from',retained[0]);car.set('to',retained[-1])
        for departure,index,key in ((True,0,'departPos'),(False,-1,'arrivalPos')):
            old,new=line[index],retained[index]
            if old==new and before.edges[old]['lanes']==after.edges[new]['lanes']:
                continue
            # Lane 0 is an ASSUMED endpoint reference; no unknown lane is invented.
            lane_key='departLane' if departure else 'arrivalLane'
            lane_value=car.get(lane_key,'0')
            lane_index=int(lane_value) if lane_value.isdigit() else 0
            if lane_index>=len(before.edges[old]['lanes']):
                raise ValueError('invalid endpoint lane')
            oldlane=before.edges[old]['lanes'][lane_index]
            newlane=after.edges[new]['lanes'][min(lane_index,len(after.edges[new]['lanes'])-1)]
            oldpos=numeric(car.get(key),oldlane,departure)
            point=point_at(oldlane,oldpos)
            pos,dist=project(newlane,point)
            # A departure requires a whole car to fit on the lane.
            if departure and pos<5.1:
                pos=min(5.1,float(newlane['length']))
                dist=math.dist(point,point_at(newlane,pos))
            car.set(key,f'{pos:.3f}')
            moved.append(dict(id=car.get('id'),end='start' if departure else 'end',old_edge=old,
                              new_edge=new,old_pos_m=oldpos,new_pos_m=pos,distance_m=dist,
                              status='VERIFIED geometric projection; ASSUMED lane-0 reference where unspecified'))
    if identities!=[(c.get('id'),c.get('depart')) for c in root if c.tag in ('trip','vehicle')]:
        raise ValueError('identity or departure changed')
    for car in root:
        if car.tag=='vehicle' and len(car.find('route').get('edges').split())==1:
            if car.get('departPos','').replace('.','',1).isdigit() and car.get('arrivalPos','').replace('.','',1).isdigit():
                if float(car.get('departPos'))>float(car.get('arrivalPos')):
                    raise ValueError('projected single-edge endpoints are reversed: '+car.get('id'))
    if len({i for i,d in identities})!=count:
        raise ValueError('duplicate vehicle identity')
    target=Path(target)
    if target.exists():raise ValueError('refusing overwrite')
    temporary=target.with_suffix(target.suffix+'.tmp')
    tree.write(temporary,encoding='utf-8',xml_declaration=True)
    temporary.replace(target)
    report=dict(status='VERIFIED translation; SOFTWARE TEST',vehicles=count,lost=0,
                moved_ends=moved,route_changes=route_changes,changed_routes=len(route_changes),source_sha256=digest(source),target_sha256=digest(target),
                oldmap_sha256=digest(oldmap),newmap_sha256=digest(newmap),
                code_sha256=digest(Path(__file__).resolve()))
    save(ledger,report)
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('source','target','oldmap','newmap','ledger'):p.add_argument(key,type=Path)
    print(json.dumps(remap(**vars(p.parse_args())),indent=2))


if __name__=='__main__':main()
